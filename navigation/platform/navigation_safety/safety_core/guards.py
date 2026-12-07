"""守护：把健康事实与运动许可之间的"必要非充分"条件集中成纯策略。

定位（05 §4 Guards）：本模块只回答"这些必需条件现在是否成立"，
不重写规划器/算法的局部检查（碰撞、轨迹、步态机的真实判定仍留在各自组件）。
定位质量与 TF 的具体判据由 R2-03 接线，本模块只提供统一的取值口径，不在此重打时间戳。
"""
from __future__ import annotations

from typing import Iterable, Optional, Tuple

from .contracts import Health
from .watchdog import HealthRegistry


def require_healthy(registry: HealthRegistry, sources: Iterable[str],
                    now: float) -> Tuple[bool, str, Tuple[str, ...]]:
    """必需健康来源全部 fresh 且 healthy；空列表视为"不要求"，但仍返回 ok。"""
    names = tuple(sources)
    if not names:
        return True, 'ok', ()
    return registry.require(names, now)


def localization_motion_ok(health: Optional[Health], now: float) -> Tuple[bool, str]:
    """定位必须"新鲜且 non-degraded"才允许依赖定位的运动。

    这里不解析定位算法内部质量分（R2-03 的定位契约负责），只做安全侧的合取：
    没有事实、事实过期、或事实非 healthy，一律不允许。
    """
    if health is None:
        return False, 'E_SAFETY_HEALTH_UNKNOWN'
    if not health.fresh(float(now)):
        return False, 'E_SAFETY_HEALTH_UNKNOWN'
    if health.state != 'healthy':
        return False, 'E_SAFETY_HEALTH_UNKNOWN'
    if health.reasons:
        return False, 'E_SAFETY_HEALTH_UNKNOWN'
    return True, 'ok'


def stop_capability_ok(declared: str, manifest_stop: Optional[str]) -> Tuple[bool, str]:
    """候选声明的停止能力必须与装配声明一致；未知/不一致一律拒绝。"""
    if manifest_stop is None:
        return False, 'E_SAFETY_STOP_CAPABILITY'
    if declared != manifest_stop:
        return False, 'E_SAFETY_STOP_CAPABILITY'
    if declared not in ('service_stop', 'process_group_signal', 'none'):
        return False, 'E_SAFETY_STOP_CAPABILITY'
    return True, 'ok'


__all__ = ['require_healthy', 'localization_motion_ok', 'stop_capability_ok']
