"""授权核心：启动 DISARMED、显式 enable、许可绑定执行代次、失效即 HOLD。

纯 stdlib、纯策略，不 import ROS。时间一律由调用方传入本地单调时钟（time.monotonic），
本模块不读 ROS 时间；这样"ROS 时钟停走不得延长许可"是结构性的，而不是靠调用方自觉。
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from enum import Enum
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from . import contracts
from .contracts import (DEFAULT_PERMIT_TTL_S, FROZEN_MAX_ANGULAR_RPS, FROZEN_MAX_LINEAR_MPS,
                       ContractViolation, MotionPermit)


# 许可 TTL 的硬上限：契约 §8 冻结 1.0 s，任何更长或无限的窗都视为缺陷（B4）。
PERMIT_TTL_MAX_S = 1.0


class SafetyState(str, Enum):
    DISARMED = 'DISARMED'
    READY = 'READY'
    ACTIVE = 'ACTIVE'
    HOLD = 'HOLD'
    STOPPING = 'STOPPING'
    STOPPED = 'STOPPED'
    FAULT = 'FAULT'
    ESTOP = 'ESTOP'


@dataclass(frozen=True)
class PreflightFacts:
    """启动前置事实；由 Robot profile / 能力查询 / 标定声明提供，本模块只做合取判定。"""

    robot_id: str
    capability_version: str
    profile_ok: bool
    calibration_ok: bool
    evidence: str = ''

    def ok(self) -> bool:
        return bool(self.robot_id and self.capability_version
                    and self.profile_ok and self.calibration_ok)


def limits_digest(max_linear_mps: Optional[float], max_angular_rps: Optional[float]) -> str:
    text = 'lin=%s;ang=%s' % (max_linear_mps, max_angular_rps)
    return hashlib.sha256(text.encode('utf-8')).hexdigest()[:16]


class AuthorizationCore:
    """状态机 + 许可生命周期。所有判定只读本地单调时间。"""

    def __init__(self, permit_ttl_s: float = DEFAULT_PERMIT_TTL_S):
        # B4：TTL 必须有限且不超过冻结的 1.0 s；Inf/NaN/更长的窗都会让失效保护形同虚设。
        value = float(permit_ttl_s)
        if not (0.0 < value <= PERMIT_TTL_MAX_S) or value != value or value == float('inf'):
            raise ValueError('permit_ttl_s must be finite and within (0, %.1f]' % PERMIT_TTL_MAX_S)
        self.permit_ttl_s = value
        self.state = SafetyState.DISARMED
        self.reason = 'startup'
        self.generation = 0
        self.permit: Optional[MotionPermit] = None
        self.facts: Optional[PreflightFacts] = None
        self._permit_seq = 0
        self._permit_req_seq = -1

    # ---- 前置与使能 -------------------------------------------------
    def _latched(self) -> bool:
        return self.state in (SafetyState.ESTOP, SafetyState.FAULT)

    def preflight(self, facts: PreflightFacts) -> Tuple[bool, str]:
        """刷新前置事实。**不得**清除 ESTOP/FAULT 锁存（2026-11-30 复核 B-1）。

        preflight 是周期性的画像/健康刷新，一次失败不能当作"复位"；
        离开锁存只有 `reset_estop()` 一条路。
        """
        self.facts = facts
        if self._latched():
            return False, ('E_SAFETY_ESTOP_LATCHED' if self.state is SafetyState.ESTOP
                           else 'E_SAFETY_NO_PERMIT')
        if not facts.ok():
            # 前置失效即结束本次执行：撤许可并换代次，旧候选不得在前置恢复后复活。
            if self.permit is not None:
                self.revoke('preflight_incomplete')
            self.permit = None
            self.state = SafetyState.DISARMED
            self.reason = 'preflight_incomplete'
            return False, 'E_SAFETY_NO_PERMIT'
        if self.state is SafetyState.DISARMED:
            self.reason = 'preflight_ok'
        return True, 'ok'

    def enable(self) -> Tuple[bool, str]:
        """显式使能，只到 READY；不代表允许运动。ACTIVE 时拒绝，不静默降级。"""
        if self.state is SafetyState.ESTOP:
            return False, 'E_SAFETY_ESTOP_LATCHED'
        if self.state is SafetyState.FAULT:
            return False, 'E_SAFETY_NO_PERMIT'
        if self.facts is None or not self.facts.ok():
            self.state = SafetyState.DISARMED
            self.reason = 'enable_without_preflight'
            return False, 'E_SAFETY_NO_PERMIT'
        if self.state is SafetyState.ACTIVE:
            # 已在执行中：enable 不是"重新开始"，也不许把 ACTIVE 打回 READY 而留着旧许可。
            return False, 'E_SAFETY_NO_PERMIT'
        self.state = SafetyState.READY
        self.reason = 'enabled'
        return True, 'ok'

    def disable(self, reason: str = 'disabled') -> Tuple[bool, str]:
        """人工禁用。**不得**清除 ESTOP/FAULT 锁存（2026-11-30 复核 B-2）。"""
        if self._latched():
            return False, ('E_SAFETY_ESTOP_LATCHED' if self.state is SafetyState.ESTOP
                           else 'E_SAFETY_NO_PERMIT')
        if self.permit is not None:
            # 人工禁用同样结束本次执行：换代次，避免禁用期后旧候选被重新选中。
            self.revoke(reason)
        self.permit = None
        self.state = SafetyState.DISARMED
        self.reason = reason
        return True, 'ok'

    # ---- 执行代次 ---------------------------------------------------
    def begin_execution(self) -> int:
        """新执行代次：单调递增，作废旧许可与旧候选。锁存态必须先复位。"""
        if self._latched():
            raise ContractViolation('E_SAFETY_ESTOP_LATCHED' if self.state is SafetyState.ESTOP
                                    else 'E_SAFETY_NO_PERMIT',
                                    'reset latch before new execution')
        self.generation += 1
        self.permit = None
        self._permit_seq = 0
        self._permit_req_seq = -1
        self.reason = 'execution_started'
        if self.state in (SafetyState.ACTIVE, SafetyState.HOLD, SafetyState.STOPPING,
                          SafetyState.STOPPED):
            self.state = SafetyState.READY
        return self.generation

    # ---- 许可 -------------------------------------------------------
    def grant(self, now: float, sources: Sequence[str], capabilities: Sequence[str],
              max_linear_mps: Optional[float] = None,
              max_angular_rps: Optional[float] = None,
              ttl_s: Optional[float] = None,
              *, request_seq: int) -> MotionPermit:
        if self.state is SafetyState.ESTOP:
            raise ContractViolation('E_SAFETY_ESTOP_LATCHED', 'estop latched')
        if self.facts is None or not self.facts.ok():
            raise ContractViolation('E_SAFETY_NO_PERMIT', 'preflight not satisfied')
        if self.state not in (SafetyState.READY, SafetyState.ACTIVE):
            raise ContractViolation('E_SAFETY_NO_PERMIT', 'state %s cannot grant' % self.state.value)
        linear = FROZEN_MAX_LINEAR_MPS if max_linear_mps is None else float(max_linear_mps)
        angular = FROZEN_MAX_ANGULAR_RPS if max_angular_rps is None else float(max_angular_rps)
        if linear > FROZEN_MAX_LINEAR_MPS or angular > FROZEN_MAX_ANGULAR_RPS:
            raise ContractViolation('E_SAFETY_LIMIT_WIDEN', 'grant exceeds frozen limits')
        if linear < 0 or angular < 0:
            raise ContractViolation('E_SAFETY_LIMIT_WIDEN', 'grant must be non-negative')
        if not sources or not capabilities:
            raise ContractViolation('E_SAFETY_NO_PERMIT', 'grant scope must not be empty')
        # B2：续租必须带新 seq；核心 API 不接受省略，省 seq 的调用直接拒绝。
        if isinstance(request_seq, bool) or not isinstance(request_seq, int) or request_seq < 0:
            raise ContractViolation('E_SAFETY_FIELD', 'request_seq must be a non-negative integer')
        if request_seq <= self._permit_req_seq:
            raise ContractViolation('E_SAFETY_SEQ_REPLAY',
                                    'permit request seq %s <= last %s'
                                    % (request_seq, self._permit_req_seq))
        ttl = self.permit_ttl_s if ttl_s is None else float(ttl_s)
        if not (0.0 < ttl <= PERMIT_TTL_MAX_S) or ttl != ttl or ttl == float('inf'):
            raise ContractViolation('E_SAFETY_PERMIT_WINDOW',
                                    'ttl must be finite and within (0, %.1f]' % PERMIT_TTL_MAX_S)
        self._permit_seq += 1
        self.permit = MotionPermit(
            permit_id='perm-g%d-%d' % (self.generation, self._permit_seq),
            robot_id=self.facts.robot_id,
            capability_version=self.facts.capability_version,
            execution_generation=self.generation,
            sources=tuple(sources),
            capabilities=tuple(capabilities),
            issued_wall=float(now),
            expires_wall=float(now) + ttl,
            limits_digest=limits_digest(linear, angular),
            max_linear_mps=linear,
            max_angular_rps=angular)
        self._permit_req_seq = request_seq
        self.state = SafetyState.ACTIVE
        self.reason = 'permit_granted'
        return self.permit

    def tick(self, now: float) -> Tuple[bool, str]:
        """许可时效检查：到期即 HOLD 并撤许可。返回 (still_valid, code)。"""
        if self.state is SafetyState.ESTOP:
            return False, 'E_SAFETY_ESTOP_LATCHED'
        if self.permit is None:
            return False, 'E_SAFETY_NO_PERMIT'
        if not self.permit.fresh(float(now)):
            self.revoke('E_SAFETY_PERMIT_EXPIRED')
            return False, 'E_SAFETY_PERMIT_EXPIRED'
        return True, 'ok'

    def check(self, now: float, source_id: str, capability: str,
              execution_generation: int) -> Tuple[bool, str]:
        """仲裁前的齐备性判定；返回 (allowed, code)，不修改状态（除到期撤权）。"""
        if self.state is SafetyState.ESTOP:
            return False, 'E_SAFETY_ESTOP_LATCHED'
        valid, code = self.tick(now)
        if not valid:
            return False, code
        assert self.permit is not None
        if int(execution_generation) != self.permit.execution_generation:
            return False, 'E_SAFETY_GEN_MISMATCH'
        if not self.permit.allows(source_id, capability):
            return False, 'E_SAFETY_SOURCE_UNKNOWN'
        if self.state is not SafetyState.ACTIVE:
            return False, 'E_SAFETY_NO_PERMIT'
        return True, 'ok'

    # ---- 撤销与故障 -------------------------------------------------
    def revoke(self, reason: str, bump_generation: bool = True) -> None:
        """撤许可。撤销即结束本次执行：换代次，让旧候选一并作废（INV-5）。

        B1：FAULT 与 ESTOP 都是锁存态，**普通撤权不得把它们改成 HOLD**——否则一次
        撤权就能绕过"复位只能走 reset_*"。锁存态下只清许可、记原因。
        只在"此前确有许可"时换代，避免超时重判把代次无限推高。
        """
        had_permit = self.permit is not None
        self.permit = None
        if self._latched():
            self.reason = reason
            return
        self.state = SafetyState.HOLD
        if bump_generation and had_permit:
            self.generation += 1
            # 与 begin_execution/fault/reset_* 一致：换代即开启新的请求序号域。
            self._permit_req_seq = -1
        self.reason = reason

    def hold(self, reason: str) -> None:
        self.revoke(reason)

    def fault(self, reason: str) -> None:
        """进故障：清许可并换代；ESTOP 锁存时只允许记录故障，不得降级。"""
        self.permit = None
        if self.state is SafetyState.ESTOP:
            # 复审 B1：tick 异常也会走 fault()；若此处把 ESTOP 改成 FAULT，
            # 随后 reset_fault() 就能绕过硬件/操作员急停的复位门。
            self.reason = '%s|estop_latched:%s' % (reason, self.reason)
            return
        self.state = SafetyState.FAULT
        self.generation += 1
        self._permit_seq = 0
        self._permit_req_seq = -1
        self.reason = reason

    def estop(self, reason: str = 'estop') -> None:
        self.permit = None
        self.state = SafetyState.ESTOP
        self.reason = reason

    def reset_estop(self) -> int:
        """急停复位：只能回 DISARMED，且**必须**换代（不得复用旧代次）。"""
        if self.state is not SafetyState.ESTOP:
            raise ContractViolation('E_SAFETY_RESET', 'not in estop')
        self.permit = None
        self.state = SafetyState.DISARMED
        self.reason = 'estop_reset'
        self.generation += 1
        self._permit_seq = 0
        self._permit_req_seq = -1
        return self.generation

    def reset_fault(self) -> int:
        """故障复位：同样只能回 DISARMED，且必须换代。"""
        if self.state is not SafetyState.FAULT:
            raise ContractViolation('E_SAFETY_RESET', 'not in fault')
        self.permit = None
        self.state = SafetyState.DISARMED
        self.reason = 'fault_reset'
        self.generation += 1
        self._permit_seq = 0
        self._permit_req_seq = -1
        return self.generation

    def health_restored(self, now: float) -> Tuple[bool, str]:
        """健康恢复不自动恢复运动：只回报"当前许可是否仍然有效"，永不授予新许可。

        处于 HOLD/STOPPED/FAULT 时恒返回未授权，调用方不得据此续跑旧任务。
        """
        if self.state is not SafetyState.ACTIVE or self.permit is None:
            return False, 'E_SAFETY_NO_PERMIT'
        if not self.permit.fresh(float(now)):
            self.revoke('E_SAFETY_PERMIT_EXPIRED')
            return False, 'E_SAFETY_PERMIT_EXPIRED'
        return True, 'ok'

    # ---- 观测 -------------------------------------------------------
    def snapshot(self) -> Dict[str, object]:
        return {'state': self.state.value, 'reason': self.reason,
                'generation': self.generation,
                'permit': None if self.permit is None else self.permit.to_dict()}


__all__ = ['SafetyState', 'PreflightFacts', 'AuthorizationCore', 'limits_digest']
