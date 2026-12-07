"""独立看门狗：本地单调时钟、多链超时、时钟回跳按失败处理。

设计约束（05 §4.1 / SAF-07）：
1. 只用调用方传入的单调时钟（默认 `time.monotonic`），不读 ROS 时间；
2. 每条链独立 TTL，任一越界即报违规——不因别的链健康而放行；
3. 从未收到首拍（no_first_beat）按违规处理，避免"启动缺许可"被当成正常；
4. 时间回跳（now < last）无法证明新鲜，按违规处理，而不是把差值当 0；
5. 线程只负责按时 `poll`，判定逻辑在纯函数里，便于脱离线程测试。
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Callable, Dict, Iterable, List, Optional, Tuple

from .contracts import ContractViolation, Health

NO_FIRST_BEAT = 'no_first_beat'
CLOCK_REGRESSION = 'clock_regression'
EXPIRED = 'expired'


@dataclass(frozen=True)
class Violation:
    channel: str
    reason: str
    elapsed_s: Optional[float]


class Watchdog:
    """多链超时看门狗。`beat(name)` 记一次活跃；`poll(now)` 返回当前违规链。"""

    def __init__(self, channels: Dict[str, float], tick_s: float = 0.05,
                 clock: Callable[[], float] = time.monotonic):
        if not channels:
            raise ContractViolation('E_SAFETY_FIELD', 'watchdog needs at least one channel')
        for name, ttl in channels.items():
            if ttl <= 0:
                raise ContractViolation('E_SAFETY_FIELD', 'channel %s ttl must be positive' % name)
        self._channels = dict(channels)
        self._tick_s = float(tick_s)
        self._clock = clock
        self._last: Dict[str, float] = {}
        self._violating: set = set()
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._on_violation: Optional[Callable[[Tuple[Violation, ...]], None]] = None

    # ---- 证据面 -----------------------------------------------------
    def beat(self, channel: str, at: Optional[float] = None) -> None:
        if channel not in self._channels:
            raise ContractViolation('E_SAFETY_FIELD', 'unknown channel %s' % channel)
        stamp = self._clock() if at is None else float(at)
        with self._lock:
            self._last[channel] = stamp
            self._violating.discard(channel)

    def last(self, channel: str) -> Optional[float]:
        with self._lock:
            return self._last.get(channel)

    def channels(self) -> List[str]:
        return sorted(self._channels)

    # ---- 判定 -------------------------------------------------------
    def poll(self, now: Optional[float] = None) -> Tuple[Violation, ...]:
        stamp = self._clock() if now is None else float(now)
        found: List[Violation] = []
        with self._lock:
            snapshot = dict(self._last)
            for name, ttl in self._channels.items():
                last = snapshot.get(name)
                if last is None:
                    found.append(Violation(name, NO_FIRST_BEAT, None))
                    continue
                elapsed = stamp - last
                if elapsed < 0:
                    # 回跳不能当作"刚拍过"；按违规处理并留下读数，便于取证。
                    found.append(Violation(name, CLOCK_REGRESSION, elapsed))
                elif elapsed > ttl:
                    found.append(Violation(name, EXPIRED, elapsed))
            self._violating = {item.channel for item in found}
        found.sort(key=lambda item: item.channel)
        return tuple(found)

    def violating(self) -> Tuple[str, ...]:
        with self._lock:
            return tuple(sorted(self._violating))

    def healthy(self, now: Optional[float] = None) -> bool:
        return not self.poll(now)

    # ---- 线程 -------------------------------------------------------
    def start(self, on_violation: Callable[[Tuple[Violation, ...]], None]) -> None:
        """起独立线程；只在"违规集合发生变化"时回调，避免每拍刷屏。"""
        if self._thread is not None and self._thread.is_alive():
            raise ContractViolation('E_SAFETY_FIELD', 'watchdog already running')
        self._on_violation = on_violation
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name='safety-watchdog', daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        delivered: Tuple[str, ...] = ()
        while not self._stop.wait(self._tick_s):
            found = self.poll()
            current = tuple(item.channel for item in found)
            if current != delivered and self._on_violation is not None:
                try:
                    self._on_violation(found)
                except Exception:  # 回调异常不得杀死线程，也不能把动作当成已送达
                    continue
                delivered = current

    def stop(self, timeout: float = 1.0) -> bool:
        """停线程。返回是否确实停下；join 超时不得丢弃引用，否则 start() 会起第二根线程。"""
        self._stop.set()
        thread = self._thread
        if thread is None:
            return True
        thread.join(timeout)
        if thread.is_alive():
            return False
        self._thread = None
        return True


class HealthRegistry:
    """健康事实登记：只回答"事实是否新鲜且可用"，不授予运动权。"""

    def __init__(self) -> None:
        self._entries: Dict[str, Health] = {}
        self._lock = threading.Lock()

    def update(self, health: Health) -> None:
        with self._lock:
            self._entries[health.source_id] = health

    def get(self, source_id: str) -> Optional[Health]:
        with self._lock:
            return self._entries.get(source_id)

    def state_of(self, source_id: str, now: float) -> Tuple[str, Tuple[str, ...]]:
        """返回 (状态, 原因)；过期或缺失一律 unknown。"""
        entry = self.get(source_id)
        if entry is None:
            return 'unknown', ('missing',)
        if not entry.fresh(float(now)):
            return 'unknown', ('expired',)
        return entry.state, entry.reasons

    def require(self, sources: Iterable[str], now: float) -> Tuple[bool, str, Tuple[str, ...]]:
        """必需来源必须全部 fresh 且 healthy；degraded 视为不可用（可收紧，不放宽）。"""
        problems: List[str] = []
        for source_id in sources:
            state, reasons = self.state_of(source_id, now)
            if state != 'healthy':
                problems.append('%s:%s' % (source_id, state))
                continue
            if reasons:
                problems.append('%s:%s' % (source_id, ','.join(reasons)))
        if problems:
            return False, 'E_SAFETY_HEALTH_UNKNOWN', tuple(sorted(problems))
        return True, 'ok', ()


__all__ = ['Watchdog', 'HealthRegistry', 'Violation', 'NO_FIRST_BEAT', 'CLOCK_REGRESSION',
           'EXPIRED']
