"""Execute a finite Support Route using the existing local-planner goal seam."""
import math
import time
from pathlib import Path
import sys

import local_native as native
from ros_node_signals import freshness

# route_contract 由 Support 组件（兼容包名 global_planning）提供，源码树只经 repo_paths 定位。
try:
    import route_contract
except ModuleNotFoundError:  # 源码树直跑：按标记找仓根，不数层数
    try:
        from repo_paths import find
        sys.path.insert(0, str(find('navigation/algorithms/planning/global/3d/support')))
    except ModuleNotFoundError:
        pass
    import route_contract


def _reject(shared, code, now):
    shared.update(last_error=code, reference_error=code, reference_error_at=now)
    return False


def _map_error(route, mapping):
    if not isinstance(mapping, dict) or (route['map']['map_id'], route['frame']) != (
            mapping.get('map_id'), mapping.get('frame')):
        return 'E_LOCAL_REFERENCE_MAP'
    if route['map']['map_version'] != mapping.get('map_version'):
        return 'E_LOCAL_REFERENCE_MAP_VERSION'
    return None


def _metadata(route, index):
    identity = route['identity']
    return dict(mission_id=identity['goal_seq'], path_revision=route['revision'],
                waypoint_index=index, execution_generation=identity['execution_generation'])


def _status(route, index):
    return dict(type_id=route['type_id'], reference_type='path', source='path',
                route_id=route['route_id'], revision=route['revision'],
                identity=route['identity'], waypoints=len(route['path']),
                transitions=len(route['transitions']), map_id=route['map']['map_id'],
                map_version=route['map']['map_version'],
                valid_until=route['validity']['valid_until'],
                surface_id=route['path'][index]['surface_id'], state='running',
                **_metadata(route, index))


def _view_error(route, shared, mapping, now=None):
    view = shared.get('traversability_view')
    if view is None:
        return 'E_TRAV_VIEW_MISSING' if shared.get('require_traversability_view') else None
    try:
        from navigation_traversability.map_v1 import (verify_view_for_map,
                                                       validate_view_time, MapError)
    except ModuleNotFoundError:
        return 'E_TRAV_VIEW_MISSING'
    try:
        index = verify_view_for_map(view, mapping)
        validate_view_time(view, now)
    except MapError as error:
        return getattr(error, 'code', 'E_TRAV_MAP_MISMATCH')
    bound = route.get('traversability')
    if not isinstance(bound, dict):
        return 'E_TRAV_VIEW_MISSING'
    if (bound.get('view_id') != view.get('view_id')
            or bound.get('content_sha256') != view.get('content_sha256')):
        return 'E_TRAV_DIGEST'
    if bound.get('capability_version') != route['capability']['capability_version']:
        return 'E_TRAV_POLICY_MISMATCH'
    for point in route.get('path') or []:
        sid = point.get('surface_id')
        surface = next((item for item in mapping.get('surfaces', [])
                        if item.get('surface_id') == sid), None)
        if surface is None:
            return 'E_LOCAL_REFERENCE_SUPPORT'
        res = mapping.get('resolution')
        xyz = point.get('xyz') or []
        if len(xyz) < 2 or not res:
            return 'E_LOCAL_REFERENCE_MALFORMED'
        ix = int(math.floor(float(xyz[0]) / res + 1e-9))
        iy = int(math.floor(float(xyz[1]) / res + 1e-9))
        if not index.cell_passable(sid, ix, iy):
            return 'E_TRAV_VIEW_BLOCKED'
    return None


def _live_error(route, shared, now=None):
    if not shared.get('require_live_terrain'):
        return None
    view = shared.get('traversability_view')
    evaluation = shared.get('live_evaluation')
    if view is None:
        return 'E_TRAV_VIEW_MISSING'
    if not isinstance(evaluation, dict):
        return 'E_TRAV_LIVE_MISSING'
    wall_at = shared.get('live_wall_at')
    lease = shared.get('live_wall_lease')
    try:
        from navigation_traversability.live import live_route_check, live_runtime_error
    except ModuleNotFoundError:
        return 'E_TRAV_LIVE_MISSING'
    runtime = shared.get('live_runtime')
    if runtime is None and isinstance(evaluation, dict):
        runtime = {
            'source_stamp': evaluation.get('observation_stamp'),
            'received_wall': (wall_at if isinstance(wall_at, (int, float))
                              and not isinstance(wall_at, bool) and wall_at > 0
                              else time.monotonic()),
            'evaluated_at': evaluation.get('evaluated_at'),
            'evaluation_wall_at': evaluation.get('evaluated_wall_at'),
            'validity': evaluation.get('observation_validity'),
            'observation_id': evaluation.get('observation_id'),
            'frame': ((view.get('source') or {}).get('support_map') or {}).get('frame'),
            'map_id': ((view.get('source') or {}).get('support_map') or {}).get('map_id'),
            'map_version': ((view.get('source') or {}).get('support_map') or {}).get('map_version'),
            'unknown_policy': 'keep_unknown',
            'capability_version': (view.get('capability') or {}).get('capability_version'),
            'tf': None,
            'publisher_generation': evaluation.get('publisher_generation'),
            'snapshot_digest': evaluation.get('snapshot_digest'),
            'snapshot_version': evaluation.get('snapshot_version'),
            'heartbeat_seq': evaluation.get('heartbeat_seq'),
        }
    runtime_error = live_runtime_error(
        view, evaluation, runtime, now, time.monotonic(),
        wall_lease=lease if isinstance(lease, (int, float)) and not isinstance(lease, bool)
        and lease > 0 else None)
    if runtime_error:
        return runtime_error
    mapping = shared.get('map') or {}
    res = mapping.get('resolution')
    if not res:
        return 'E_LOCAL_REFERENCE_MALFORMED'
    cells = []
    for point in route.get('path') or []:
        xyz = point.get('xyz') or []
        if len(xyz) < 2:
            return 'E_LOCAL_REFERENCE_MALFORMED'
        cells.append((point.get('surface_id'),
                      int(math.floor(float(xyz[0]) / res + 1e-9)),
                      int(math.floor(float(xyz[1]) / res + 1e-9))))
    check = live_route_check(view, evaluation, cells, now=now, validated=True)
    if check.get('ok'):
        return None
    reason = str(check.get('reason') or 'E_TRAV_LIVE_HOLD')
    return reason.split(':', 1)[0] or 'E_TRAV_LIVE_HOLD'


def _point_supported(mapping, point, config):
    try:
        association = native.associate(mapping, point['xyz'], config, tol=config.support_tol_m)
    except (KeyError, TypeError, ValueError, OverflowError):
        return False
    return association['valid'] and association['surface_id'] == point['surface_id']


def _point_view_open(shared, point, config):
    view = shared.get('traversability_view')
    mapping = shared.get('map')
    if view is None:
        return True
    try:
        from navigation_traversability.map_v1 import verify_view_for_map, sweep_point_open
        index = verify_view_for_map(view, mapping)
        limits = ((view.get('capability') or {}).get('limits') or {})
        radius = max(float(config.radius_m),
                     float(limits.get('circumscribed_radius_m') or 0.0))
        return bool(sweep_point_open(
            view, index, tuple(point['xyz']), float(mapping['resolution']),
            radius, sid=point.get('surface_id')))
    except Exception:  # noqa: BLE001
        return False


def _point_obstacle_free(shared, point, config):
    mapping = shared.get('map') or {}
    view = shared.get('traversability_view')
    limits = (((view or {}).get('capability') or {}).get('limits') or {}) if view else {}
    radius = max(float(config.radius_m), float(limits.get('circumscribed_radius_m') or 0.0))
    height = max(float(config.height_m), float(limits.get('height_m') or 0.0))
    clearance = max(float(config.clearance_m),
                    float((limits.get('conditions') or {}).get('lateral_margin_m') or 0.0))
    pad = radius + clearance
    x, y, z = (float(v) for v in point['xyz'][:3])
    for obstacle in mapping.get('obstacles') or []:
        low, high = obstacle.get('min'), obstacle.get('max')
        if not (isinstance(low, list) and isinstance(high, list)
                and len(low) >= 3 and len(high) >= 3):
            continue
        if (low[0] - pad <= x <= high[0] + pad
                and low[1] - pad <= y <= high[1] + pad
                and low[2] - height <= z <= high[2] - 1e-9):
            return False
    return True


def _select_target(shared, route, start_index, pose, config):
    """Pick the next route waypoint, skipping ones whose body sweep is invalid."""
    min_goal = float(shared.get('route_min_goal_m', 0.0) or 0.0)
    last = len(route['path']) - 1
    start_index = min(max(int(start_index), 0), last)
    if min_goal <= 0.0 or pose is None:
        target_index = start_index
    else:
        target_index = last
        for index in range(start_index, len(route['path'])):
            xyz = route['path'][index]['xyz']
            if index == last or math.hypot(xyz[0] - pose[0], xyz[1] - pose[1]) >= min_goal:
                target_index = index
                break

    def valid(index):
        point = route['path'][index]
        if not _point_supported(shared['map'], point, config):
            return False
        if not _point_obstacle_free(shared, point, config):
            return False
        return _point_view_open(shared, point, config)

    if valid(target_index):
        return target_index
    for index in range(start_index, len(route['path'])):
        if valid(index):
            return index
    return target_index


def accept_route(shared, route, now, accept_goal, config):
    """Accept the complete v1 object. Route execution is selected by assembly."""
    try:
        route_contract.validate_reference_route(route)
    except route_contract.RouteError as error:
        code = getattr(error, 'code', '')
        if isinstance(code, str) and code.startswith(('E_TRAV_', 'E_ROUTE_')):
            if code.startswith('E_TRAV_'):
                return _reject(shared, code, now)
        return _reject(shared, 'E_LOCAL_REFERENCE_MALFORMED', now)
    except (KeyError, TypeError, ValueError, OverflowError):
        return _reject(shared, 'E_LOCAL_REFERENCE_MALFORMED', now)
    if route['backend'] not in ('support', 'pct') or route.get('frame') != 'map':
        return _reject(shared, 'E_LOCAL_REFERENCE_TYPE', now)
    mapping = shared.get('map')
    reason = _map_error(route, mapping)
    if reason:
        return _reject(shared, reason, now)
    window = route.get('validity')
    if not window or not float(window['valid_from']) - 0.5 <= now < window['valid_until']:
        return _reject(shared, 'E_LOCAL_REFERENCE_EXPIRED', now)
    view_error = _view_error(route, shared, mapping, now)
    if view_error:
        return _reject(shared, view_error, now)
    live_error = _live_error(route, shared, now)
    if live_error:
        return _reject(shared, live_error, now)
    if not shared.get('route_execution'):
        if shared.get('require_traversability_view'):
            return _reject(shared, 'E_LOCAL_ROUTE_REQUIRED', now)
        shared.update(reference=_status(route, 0), reference_error=None, reference_error_at=now)
        return True
    if route['capability'] != shared['route_capability']:
        return _reject(shared, 'E_LOCAL_REFERENCE_CAPABILITY', now)
    identity = route['identity']
    sequence = identity['goal_seq']
    if sequence <= 0 or sequence <= shared.get('revoked_mission', -1):
        return _reject(shared, 'E_LOCAL_TASK_REVOKED', now)
    previous = shared.get('active_route')
    if previous is not None:
        old = previous['identity']
        if (identity['execution_generation'] < old['execution_generation']
                or sequence < old['goal_seq']):
            return _reject(shared, 'E_LOCAL_STALE_TASK_VERSION', now)
        if (identity['session_id'] != old['session_id']
                and identity['execution_generation'] <= old['execution_generation']):
            return _reject(shared, 'E_LOCAL_REFERENCE_IDENTITY', now)
        if sequence == old['goal_seq']:
            if identity != old or route['route_id'] != previous['route_id']:
                return _reject(shared, 'E_LOCAL_REFERENCE_IDENTITY', now)
            if route['revision'] <= previous['revision']:
                if route == previous:
                    return True
                return _reject(shared, 'E_LOCAL_STALE_TASK_VERSION', now)
    if not _point_supported(mapping, route['path'][0], config):
        return _reject(shared, 'E_LOCAL_REFERENCE_SUPPORT', now)
    min_goal = float(shared.get('route_min_goal_m', 0.0) or 0.0)
    target_index = (_select_target(shared, route, 1, route['path'][0]['xyz'], config)
                    if min_goal > 0 else 0)
    target = route['path'][target_index]
    if not _point_supported(mapping, target, config):
        return _reject(shared, 'E_LOCAL_REFERENCE_SUPPORT', now)
    if not accept_goal(shared, tuple(target['xyz']), _metadata(route, target_index)):
        return False
    shared.update(active_route=route, reference=_status(route, 0),
                  route_cursor=0,
                  route_target_index=target_index,
                  reference_error=None, reference_error_at=now)
    return True


def check_active_route(shared, now):
    """Under the shared lock, revoke a route when its source time or map changes."""
    route = shared.get('active_route')
    if route is None or shared['reference']['state'] != 'running':
        return None
    reason = None
    if route['identity']['goal_seq'] <= shared.get('revoked_mission', -1):
        reason = shared.get('stop_reason') or 'E_LOCAL_TASK_REVOKED'
    else:
        reason = _map_error(route, shared.get('map'))
        if not reason:
            reason = _view_error(route, shared, shared.get('map'), now)
        if not reason:
            reason = _live_error(route, shared, now)
        if not reason and not (float(route['validity']['valid_from']) - 0.5) <= now < route['validity']['valid_until']:
            reason = 'E_LOCAL_REFERENCE_EXPIRED'
    if reason is not None:
        _stop_route(shared, route, 'invalidated', reason, now)
    return reason


def _stop_route(shared, route, state, reason, now):
    sequence = route['identity']['goal_seq']
    shared.update(goal=None, result=None, generation=shared['generation'] + 1,
                  revoked_mission=max(shared.get('revoked_mission', -1), sequence),
                  stop_latched=True, stop_reason=reason, last_error=reason,
                  reference=dict(shared['reference'], state=state))
    if state == 'invalidated':
        shared.update(reference_error=reason, reference_error_at=now)


def advance_route(shared, config, now, wall_now, max_age, accept_goal):
    """Advance one declared waypoint after fresh 3D feedback confirms its support."""
    route = shared.get('active_route')
    if route is None or shared['reference']['state'] != 'running':
        return
    if check_active_route(shared, now) or shared.get('stop_latched'):
        return
    pose = shared.get('pose')
    if pose is None or shared.get('pose_error') or freshness(
            wall_now, shared['pose_at'], shared['obstacles_at'],
            shared['localization_at'], shared['localization_ok'], max_age):
        return
    min_goal = float(shared.get('route_min_goal_m', 0.0) or 0.0)
    last = len(route['path']) - 1
    if min_goal > 0:
        index = min(int(shared.get('route_target_index', 0) or 0), last)
    else:
        index = shared['reference']['waypoint_index']
    current = route['path'][index]
    if math.dist(pose, current['xyz']) > config.goal_tolerance_m:
        return
    association = native.associate(shared['map'], pose, config)
    if not association['valid'] or association['surface_id'] != current['surface_id']:
        return
    if index == last:
        _stop_route(shared, route, 'completed', 'E_LOCAL_ROUTE_COMPLETE', now)
        return
    target_index = (_select_target(shared, route, index + 1, pose, config)
                    if min_goal > 0 else index + 1)
    target = route['path'][target_index]
    if not _point_supported(shared['map'], target, config):
        _stop_route(shared, route, 'invalidated', 'E_LOCAL_REFERENCE_SUPPORT', now)
        return
    if min_goal > 0:
        shared['route_cursor'] = index
    if accept_goal(shared, tuple(target['xyz']), _metadata(route, target_index)):
        shared['reference'] = _status(route, index if min_goal > 0 else index + 1)
        shared['route_target_index'] = target_index
