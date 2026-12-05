"""Compatibility façade for the split local planning/tracking engine (R3-02).

Implementations live in ``local_motion.base`` (shared geometry), ``planner_core``
(search) and ``lite3_track`` (tracking). External callers and tests keep using
``import local_native``; ``track_segment``/``command`` stay patchable module
attributes because the ROS controller calls them through this module.
"""
import sys
from pathlib import Path

try:
    import local_motion  # noqa: F401  已安装或已在 PYTHONPATH 上
except ModuleNotFoundError:  # 源码树直跑：按标记找 Navigation 源根
    for _p in Path(__file__).resolve().parents:
        _candidate = _p / 'navigation' / 'algorithms' / 'common' / 'local_motion'
        if _candidate.is_dir():
            sys.path.insert(0, str(_candidate))
            break

from local_motion import base as _base
from local_motion.base import (  # noqa: F401
    SUPPORT_TOL_S, Config, LocalError, _ObstacleIndex, _distance, _near_boundary,
    _obstacles, _planned_contact, _projection_window, _segment_speed,
    _steppable_surfaces, _support_at, _support_contains_segment, _surface_blocks,
    _swept_hit, _xyz, associate, body_collision, dynamic_margin_extra)
from planner_core import _profile_limits, plan  # noqa: F401

rep = _base.rep
replace = _base.replace
asdict = _base.asdict


def _tracking_module():
    try:
        import lite3_track
        return lite3_track
    except ModuleNotFoundError:
        pass
    candidates = []
    source = next((p for p in Path(__file__).resolve().parents
                   if (p / 'navigation' / 'algorithms').is_dir()), None)
    if source is not None:
        candidates.append(source / 'navigation' / 'algorithms' / 'tracking' / 'lite3_tracking')
    try:
        import rospkg
        package = Path(rospkg.RosPack().get_path('lite3_tracking'))
        candidates.append(package.parent.parent / 'lib' / 'lite3_tracking')
    except Exception:  # 无 rospkg 或源包未索引：只按源码树查找
        pass
    for candidate in candidates:
        if candidate.is_dir():
            sys.path.insert(0, str(candidate))
            import lite3_track
            return lite3_track
    raise ModuleNotFoundError('lite3_track (lite3_tracking package)')


def track_segment(map_value, result, pose, now, obstacles, config=None, control_period_s=.05,
                  feedback_pose=None, uncertainty_m=0., previous_velocity=None, contact_egress=None):
    return _tracking_module().track_segment(
        map_value, result, pose, now, obstacles, config=config,
        control_period_s=control_period_s, feedback_pose=feedback_pose,
        uncertainty_m=uncertainty_m, previous_velocity=previous_velocity,
        contact_egress=contact_egress)


def command(result, now, map_id, map_version, localization_ok=True):
    return _tracking_module().command(result, now, map_id, map_version,
                                      localization_ok=localization_ok)
