"""命令仲裁：注册运动源、单写者选择、代次与序号隔离、双源与过期拒绝。

选择策略是"fail closed 且不降级"：
- 最高优先级的新鲜源若不在许可白名单内，**拒绝**而不是静默退到低优先级源
  （否则一次许可收紧会变成"换个源继续动"）；
- 两个独占源同时新鲜时拒绝（双源），不按优先级猜；
- 没有新鲜候选与"从未收到首包"同码（E_SAFETY_SOURCE_STALE），避免把缺数据当正常。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

from .contracts import ContractViolation, MotionRequest, Twist
from .limits import check_finite


@dataclass(frozen=True)
class SourceSpec:
    """运动源声明。

    `exclusive` 表示"独占权威"：两个独占源同时新鲜时不允许按优先级猜，必须拒绝。
    普通源之间按 priority 选择（沿用既有 7 源优先级语义）；同优先级并存也是冲突。
    """

    source_id: str
    priority: int
    ttl_s: float = 0.5
    exclusive: bool = False
    capability: str = 'planar_twist'


@dataclass(frozen=True)
class Candidate:
    source_id: str
    seq: int
    frame: str
    twist: Twist
    received_wall: float
    execution_generation: int
    ttl_s: float = 0.5
    capability: str = 'planar_twist'


@dataclass(frozen=True)
class Selection:
    allowed: bool
    code: str
    twist: Twist
    source_id: Optional[str] = None

    @property
    def zero(self) -> bool:
        return self.twist.is_zero


ZERO = Twist()


class Arbiter:
    def __init__(self, sources: Sequence[SourceSpec], expected_frame: str = 'base_link',
                 robot_id: Optional[str] = None,
                 capability_version: Optional[str] = None):
        if not sources:
            raise ContractViolation('E_SAFETY_FIELD', 'arbiter needs at least one source')
        self.expected_frame = expected_frame
        self.robot_id = robot_id
        self.capability_version = capability_version
        self._specs: Dict[str, SourceSpec] = {}
        self._candidates: Dict[str, Candidate] = {}
        self._last_seq: Dict[Tuple[str, int], int] = {}
        for spec in sources:
            self.register(spec)

    # ---- 源注册 -----------------------------------------------------
    def register(self, spec: SourceSpec) -> None:
        if spec.source_id in self._specs:
            raise ContractViolation('E_SAFETY_FIELD', 'duplicate source %s' % spec.source_id)
        if spec.ttl_s <= 0:
            raise ContractViolation('E_SAFETY_FIELD', 'source ttl must be positive')
        self._specs[spec.source_id] = spec

    def sources(self) -> List[SourceSpec]:
        return sorted(self._specs.values(), key=lambda spec: spec.priority)

    def drop(self, source_id: str) -> None:
        self._specs.pop(source_id, None)
        self._candidates.pop(source_id, None)

    # ---- 候选提交 ---------------------------------------------------
    def submit(self, request: MotionRequest, received_wall: float,
               expected_generation: Optional[int] = None) -> Candidate:
        spec = self._specs.get(request.source_id)
        if spec is None:
            raise ContractViolation('E_SAFETY_SOURCE_UNKNOWN',
                                    'unregistered source %s' % request.source_id)
        if request.frame != self.expected_frame:
            raise ContractViolation('E_SAFETY_FRAME', 'frame %s != %s'
                                    % (request.frame, self.expected_frame))
        if self.robot_id is not None and request.robot_id != self.robot_id:
            raise ContractViolation('E_SAFETY_IDENTITY', 'robot %s != %s'
                                    % (request.robot_id, self.robot_id))
        if self.capability_version is not None and request.capability_version != self.capability_version:
            raise ContractViolation('E_SAFETY_IDENTITY', 'capability %s != %s'
                                    % (request.capability_version, self.capability_version))
        if request.twist is None:
            raise ContractViolation('E_SAFETY_PAYLOAD', 'arbiter only accepts twist candidates')
        if (expected_generation is not None
                and request.identity.execution_generation != expected_generation):
            raise ContractViolation('E_SAFETY_GEN_MISMATCH',
                                    'candidate generation %s != current %s'
                                    % (request.identity.execution_generation, expected_generation))
        check_finite(request.twist)
        key = (request.source_id, request.identity.execution_generation)
        previous = self._last_seq.get(key)
        if previous is not None and request.seq <= previous:
            raise ContractViolation('E_SAFETY_SEQ_REPLAY',
                                    'seq %s <= last %s for %s' % (request.seq, previous,
                                                                  request.source_id))
        self._last_seq[key] = request.seq
        # 候选有效期取 "发布方声明" 与 "源表上限" 的较小值：声明不能把命令续命超过源策略。
        ttl = min(float(request.ttl_s), spec.ttl_s)
        candidate = Candidate(source_id=request.source_id, seq=request.seq,
                              frame=request.frame, twist=request.twist,
                              received_wall=float(received_wall),
                              execution_generation=request.identity.execution_generation,
                              ttl_s=ttl, capability=spec.capability)
        self._candidates[request.source_id] = candidate
        return candidate

    # ---- 选择 -------------------------------------------------------
    def select(self, now: float, allowed_sources: Sequence[str],
               execution_generation: int,
               capability: str = 'planar_twist') -> Selection:
        allowed = set(allowed_sources)
        seen: List[Candidate] = list(self._candidates.values())
        if not seen:
            return Selection(False, 'E_SAFETY_SOURCE_STALE', ZERO)

        same_generation = [item for item in seen
                          if item.execution_generation == execution_generation]
        if not same_generation:
            return Selection(False, 'E_SAFETY_GEN_MISMATCH', ZERO)

        capable = [item for item in same_generation if item.capability == capability]
        if not capable:
            # 来源存在但能力不符：单独成码，不混进"过期"，否则归因会被读错。
            return Selection(False, 'E_SAFETY_CAPABILITY', ZERO)

        fresh = [item for item in capable if self._fresh(item, now)]
        if not fresh:
            return Selection(False, 'E_SAFETY_SOURCE_STALE', ZERO)

        exclusive = [item for item in fresh if self._specs[item.source_id].exclusive]
        if len(exclusive) > 1:
            return Selection(False, 'E_SAFETY_DUAL_SOURCE', ZERO)
        priorities = [self._specs[item.source_id].priority for item in fresh]
        if len(priorities) != len(set(priorities)):
            # 同优先级并存没有可判据的取舍规则，按冲突拒绝，不按到达顺序猜。
            return Selection(False, 'E_SAFETY_DUAL_SOURCE', ZERO)

        chosen = min(fresh, key=lambda item: self._specs[item.source_id].priority)
        if chosen.source_id not in allowed:
            return Selection(False, 'E_SAFETY_SOURCE_UNKNOWN', ZERO)
        return Selection(True, 'ok', chosen.twist, chosen.source_id)

    def _fresh(self, candidate: Candidate, now: float) -> bool:
        spec = self._specs.get(candidate.source_id)
        if spec is None:
            return False
        ttl = min(candidate.ttl_s, spec.ttl_s)
        return 0.0 <= now - candidate.received_wall <= ttl

    def active_sources(self, now: float) -> List[str]:
        return sorted(item.source_id for item in self._candidates.values()
                      if self._fresh(item, now))


__all__ = ['SourceSpec', 'Candidate', 'Selection', 'Arbiter', 'ZERO']
