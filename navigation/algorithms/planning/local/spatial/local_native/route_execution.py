"""Execute a finite Support Route using the existing local-planner goal seam."""
import math
from pathlib import Path
import sys

import local_native as native
from ros_node_signals import freshness

# route_contract 由 Support 组件（兼容包名 lite3_global_planning）提供，源码树只经 repo_paths 定位。
try:
    import route_contract
except ModuleNotFoundError:  # 源码树直跑：按标记找仓根，不数层数
    try:
        from repo_paths import find
        sys.path.insert(0, str(find('navigation/algorithms/planning/global/spatial/support')))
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


def _point_supported(mapping, point, config):
    try:
        association = native.associate(mapping, point['xyz'], config, tol=config.support_tol_m)
    except (KeyError, TypeError, ValueError, OverflowError):
        return False
    return association['valid'] and association['surface_id'] == point['surface_id']


def accept_route(shared, route, now, accept_goal, config):
    """Accept the complete v1 object. Route execution is selected by assembly."""
    try:
        route_contract.validate_reference_route(route)
    except (route_contract.RouteError, KeyError, TypeError, ValueError, OverflowError):
        return _reject(shared, 'E_LOCAL_REFERENCE_MALFORMED', now)
    if route['backend'] != 'support' or route.get('frame') != 'map':
        return _reject(shared, 'E_LOCAL_REFERENCE_TYPE', now)
    mapping = shared.get('map')
    reason = _map_error(route, mapping)
    if reason:
        return _reject(shared, reason, now)
    window = route.get('validity')
    if not window or not window['valid_from'] <= now < window['valid_until']:
        return _reject(shared, 'E_LOCAL_REFERENCE_EXPIRED', now)
    if not shared.get('route_execution'):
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
    if not accept_goal(shared, tuple(route['path'][0]['xyz']), _metadata(route, 0)):
        return False
    shared.update(active_route=route, reference=_status(route, 0),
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
        if not reason and not route['validity']['valid_from'] <= now < route['validity']['valid_until']:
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
    index = shared['reference']['waypoint_index']
    current = route['path'][index]
    if math.dist(pose, current['xyz']) > config.goal_tolerance_m:
        return
    association = native.associate(shared['map'], pose, config)
    if not association['valid'] or association['surface_id'] != current['surface_id']:
        return
    if index == len(route['path']) - 1:
        _stop_route(shared, route, 'completed', 'E_LOCAL_ROUTE_COMPLETE', now)
        return
    target = route['path'][index + 1]
    if not _point_supported(shared['map'], target, config):
        _stop_route(shared, route, 'invalidated', 'E_LOCAL_REFERENCE_SUPPORT', now)
        return
    if accept_goal(shared, tuple(target['xyz']), _metadata(route, index + 1)):
        shared['reference'] = _status(route, index + 1)
