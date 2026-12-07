"""限幅与有限值校验：先拒非法值，再按冻结门值收紧，绝不放大。

门值与仓库现值一致（0.5 m/s / 1.0 rad/s / blind cap 0.1 / cap 超时 0.5s），本模块不新造阈值；
任何"比冻结值更宽"的请求都按 E_SAFETY_LIMIT_WIDEN 拒绝，而不是被静默截断。
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional

from .contracts import (FROZEN_MAX_ANGULAR_RPS, FROZEN_MAX_LINEAR_MPS, ContractViolation,
                       Twist, finite)

CAP_TIMEOUT_S = 0.5
BLIND_CAP_MPS = 0.1


@dataclass(frozen=True)
class LimitOutcome:
    twist: Twist
    max_linear_mps: Optional[float]
    max_angular_rps: Optional[float]
    cap_source: str
    limited: bool


def check_finite(twist: Twist) -> Twist:
    """NaN/Inf/bool 一律拒绝；bool 是 int 子类，必须先排除。"""
    for name in ('x', 'y', 'z', 'wz'):
        value = getattr(twist, name)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ContractViolation('E_SAFETY_NONFINITE', 'twist.%s must be a number' % name)
        if not math.isfinite(float(value)):
            raise ContractViolation('E_SAFETY_NONFINITE', 'twist.%s is not finite' % name)
    return twist


def clamp(twist: Twist, max_linear_mps: Optional[float],
          max_angular_rps: Optional[float]) -> Twist:
    """各向同性模长缩放，保方向；零向量保持零。入口先做有限值校验（不假定调用方已过滤）。"""
    check_finite(twist)
    linear = math.sqrt(twist.x ** 2 + twist.y ** 2 + twist.z ** 2)
    angular = math.sqrt(twist.wz ** 2)
    linear_scale = 1.0
    angular_scale = 1.0
    if max_linear_mps is not None:
        # 门值为 0 表示"只允许静止"：必须把线速度压到 0，而不是因为 >0.0 守卫而跳过。
        linear_scale = 0.0 if max_linear_mps <= 0.0 else (
            max_linear_mps / linear if linear > max_linear_mps else 1.0)
    if max_angular_rps is not None:
        angular_scale = 0.0 if max_angular_rps <= 0.0 else (
            max_angular_rps / angular if angular > max_angular_rps else 1.0)
    if linear_scale == 1.0 and angular_scale == 1.0:
        return twist
    return Twist(twist.x * linear_scale, twist.y * linear_scale, twist.z * linear_scale,
                 twist.wz * angular_scale)


def _bounded(value: Optional[float], frozen: float, where: str) -> Optional[float]:
    if value is None:
        return None
    number = finite(value, where)
    if number < 0:
        raise ContractViolation('E_SAFETY_LIMIT_WIDEN', '%s must be non-negative' % where)
    if number > frozen:
        raise ContractViolation('E_SAFETY_LIMIT_WIDEN', '%s %s exceeds frozen %s'
                                % (where, number, frozen))
    return number


def effective_cap(now: float, cap: Optional[float], cap_at: Optional[float],
                  cap_required: bool = True, cap_timeout_s: float = CAP_TIMEOUT_S,
                  blind_cap_mps: float = BLIND_CAP_MPS,
                  cap_configured: bool = False) -> tuple:
    """返回 (cap 值, 来源)。区分三态：未配置 / 已配置但未收到首包 / 已过期。

    - `cap_configured=False`：装配里没有 cap 通道，按静态门值走（'none'）；
    - 已配置但 `cap is None`（从未收到首包）与已过期同待遇：`cap_required` 时退 blind。
    这与旧 `safe_cmd_vel_mux.py` 的 `cap_stamp is None` 分支一致（2026-11-30 复核整改）。
    """
    if not cap_configured and cap is None:
        return None, 'none'
    if cap is None:
        if cap_required:
            return _bounded(blind_cap_mps, FROZEN_MAX_LINEAR_MPS, 'blind_cap'), 'blind'
        return None, 'none'
    fresh = cap_at is not None and 0.0 <= now - cap_at <= cap_timeout_s
    if fresh:
        return _bounded(cap, FROZEN_MAX_LINEAR_MPS, 'speed_cap'), 'dynamic'
    if cap_required:
        return _bounded(blind_cap_mps, FROZEN_MAX_LINEAR_MPS, 'blind_cap'), 'blind'
    return None, 'none'


def apply(twist: Twist, now: float,
          max_linear_mps: Optional[float] = None,
          max_angular_rps: Optional[float] = None,
          cap: Optional[float] = None, cap_at: Optional[float] = None,
          cap_required: bool = True, cap_configured: bool = False) -> LimitOutcome:
    """完整限幅流程：finite → 静态门值（缺省即冻结值，绝不"不限"）→ 动态 cap 取 min → 模长缩放。

    2026-11-30 复核整改：`max_linear_mps/max_angular_rps` 为 None 时取冻结门值，
    而不是"不做限制"——默认路径必须是收紧的。
    """
    check_finite(twist)
    linear = _bounded(FROZEN_MAX_LINEAR_MPS if max_linear_mps is None else max_linear_mps,
                      FROZEN_MAX_LINEAR_MPS, 'max_linear_mps')
    angular = _bounded(FROZEN_MAX_ANGULAR_RPS if max_angular_rps is None else max_angular_rps,
                       FROZEN_MAX_ANGULAR_RPS, 'max_angular_rps')
    cap_value, cap_source = effective_cap(float(now), cap, cap_at, cap_required,
                                          cap_configured=cap_configured)
    effective_linear = linear
    if cap_value is not None:
        effective_linear = cap_value if effective_linear is None else min(effective_linear, cap_value)
        if cap_source == 'none':
            cap_source = 'static'
    elif effective_linear is not None:
        cap_source = cap_source if cap_source == 'dynamic' else 'static'
    clamped = clamp(twist, effective_linear, angular)
    return LimitOutcome(twist=clamped, max_linear_mps=effective_linear,
                        max_angular_rps=angular, cap_source=cap_source,
                        limited=clamped != twist)


__all__ = ['LimitOutcome', 'check_finite', 'clamp', 'effective_cap', 'apply',
           'CAP_TIMEOUT_S', 'BLIND_CAP_MPS']
