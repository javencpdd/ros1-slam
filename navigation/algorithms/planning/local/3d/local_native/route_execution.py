"""Execute a finite Support Route using the existing local-planner goal seam."""
import copy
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


def _reject(shared, code, now, detail=None):
    clear_pending(shared, revoke=True)
    shared.update(last_error=code, reference_error=code, reference_error_at=now,
                  reference_error_detail=detail or code)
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


def _live_runtime(shared, evaluation):
    runtime = shared.get('live_runtime')
    wall_at = shared.get('live_wall_at')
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
            'frame': ((shared.get('traversability_view') or {}).get('source') or {}).get('support_map', {}).get('frame'),
            'map_id': ((shared.get('traversability_view') or {}).get('source') or {}).get('support_map', {}).get('map_id'),
            'map_version': ((shared.get('traversability_view') or {}).get('source') or {}).get('support_map', {}).get('map_version'),
            'unknown_policy': 'keep_unknown',
            'capability_version': ((shared.get('traversability_view') or {}).get('capability') or {}).get('capability_version'),
            'tf': None,
            'publisher_generation': evaluation.get('publisher_generation'),
            'snapshot_digest': evaluation.get('snapshot_digest'),
            'snapshot_version': evaluation.get('snapshot_version'),
            'heartbeat_seq': evaluation.get('heartbeat_seq'),
        }
    return runtime


def _live_lease_value(lease):
    if isinstance(lease, (int, float)) and not isinstance(lease, bool) and lease > 0:
        return lease
    return None


def _runtime_subreason(evaluation, runtime, now, runtime_error):
    if not isinstance(evaluation, dict):
        return 'no_evaluation'
    if runtime_error == 'E_TRAV_LIVE_HOLD' and isinstance(evaluation, dict) \
            and evaluation.get('status') != 'ready':
        return str(evaluation.get('reason') or 'not_ready')
    if isinstance(runtime, dict):
        for key in ('fault_reason',):
            if runtime.get(key):
                return str(runtime[key])
        for key in ('stale', 'packet_lost', 'clock_regressed'):
            if runtime.get(key) is True:
                return key
        validity = runtime.get('validity')
        stamp = runtime.get('source_stamp')
        if isinstance(validity, dict) and 'max_age_s' in validity \
                and isinstance(stamp, (int, float)) and not isinstance(stamp, bool) \
                and isinstance(now, (int, float)) and not isinstance(now, bool) \
                and math.isfinite(float(stamp)) and math.isfinite(float(now)):
            age = float(now) - float(stamp)
            if age > float(validity.get('max_age_s') or 0.0) + 1e-9:
                return 'observation_expired'
            if age < -0.5:
                return 'observation_from_future'
    if isinstance(evaluation, dict) and evaluation.get('reason') \
            and evaluation.get('reason') != 'ready':
        return str(evaluation.get('reason'))
    return runtime_error or 'ready'


def live_diagnostics(shared, now=None, wall_now=None, route=None):
    """Return structured live-observation readiness diagnostics for status/trace."""
    view = shared.get('traversability_view')
    evaluation = shared.get('live_evaluation')
    runtime = _live_runtime(shared, evaluation)
    if wall_now is None:
        wall_now = time.monotonic()
    runtime_error = None
    if shared.get('require_live_terrain'):
        try:
            from navigation_traversability.live import live_runtime_error
        except ModuleNotFoundError:
            runtime_error = 'E_TRAV_LIVE_MISSING'
        else:
            runtime_error = live_runtime_error(
                view, evaluation, runtime, now, wall_now,
                wall_lease=_live_lease_value(shared.get('live_wall_lease')))
    ready = bool(
        shared.get('require_live_terrain')
        and view is not None and isinstance(evaluation, dict)
        and evaluation.get('status') == 'ready' and runtime_error is None)
    subreason = _runtime_subreason(evaluation, runtime, now, runtime_error)
    if not shared.get('require_live_terrain'):
        subreason = 'not_configured'
    elif runtime_error is None and not ready:
        subreason = 'not_ready'
    heartbeat_seq = None
    if isinstance(runtime, dict):
        heartbeat_seq = runtime.get('heartbeat_seq')
    if heartbeat_seq is None and isinstance(evaluation, dict):
        heartbeat_seq = evaluation.get('heartbeat_seq')
    pending = shared.get('pending_route')
    pending_at = shared.get('pending_route_at')
    pending_age = None
    if pending is not None and isinstance(pending_at, (int, float)) \
            and isinstance(now, (int, float)) and math.isfinite(float(now)) \
            and math.isfinite(float(pending_at)):
        pending_age = round(float(now) - float(pending_at), 3)
    return {
        'configured': bool(shared.get('require_live_terrain')),
        'ready': ready,
        'error': runtime_error,
        'subreason': subreason,
        'evaluation_status': evaluation.get('status') if isinstance(evaluation, dict) else None,
        'evaluation_reason': evaluation.get('reason') if isinstance(evaluation, dict) else None,
        'heartbeat_seq': heartbeat_seq,
        'source_stamp': runtime.get('source_stamp') if isinstance(runtime, dict) else None,
        'evaluated_at': (runtime.get('evaluated_at') if isinstance(runtime, dict)
                         else (evaluation.get('evaluated_at') if isinstance(evaluation, dict) else None)),
        'evaluation_wall_at': (runtime.get('evaluation_wall_at') if isinstance(runtime, dict) else None),
        'evaluation_ms': shared.get('live_evaluation_ms'),
        'evaluate_calls': shared.get('live_evaluate_calls'),
        'reused': shared.get('live_reused'),
        'seen_ready': bool(shared.get('live_seen_ready', False)),
        'fault_reason': runtime.get('fault_reason') if isinstance(runtime, dict) else None,
        'stale': bool(runtime.get('stale')) if isinstance(runtime, dict) else False,
        'packet_lost': bool(runtime.get('packet_lost')) if isinstance(runtime, dict) else False,
        'clock_regressed': bool(runtime.get('clock_regressed')) if isinstance(runtime, dict) else False,
        'last_error': shared.get('live_last_error'),
        'last_error_detail': shared.get('live_last_error_detail'),
        'pending': pending is not None,
        'pending_age_s': pending_age,
        'pending_deadline': shared.get('pending_deadline'),
        'pending_detail': shared.get('pending_live_detail'),
        'reference_pending': bool(shared.get('reference_pending')),
    }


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
        from navigation_traversability.live import live_runtime_error
    except ModuleNotFoundError:
        return 'E_TRAV_LIVE_MISSING'
    runtime = _live_runtime(shared, evaluation)
    runtime_error = live_runtime_error(
        view, evaluation, runtime, now, time.monotonic(),
        wall_lease=_live_lease_value(lease))
    if runtime_error:
        return runtime_error
    code, _detail = _route_cells_error(shared, route, now)
    return code


PENDING_LIVE_REASONS = frozenset((
    'E_TRAV_LIVE_SNAPSHOT_MISSING',
    'awaiting_heartbeat',
))


def revoke_pending(shared):
    pending = shared.get('pending_route')
    if not isinstance(pending, dict):
        return 0
    identity = pending.get('identity') if isinstance(pending.get('identity'), dict) else {}
    try:
        sequence = int(identity.get('goal_seq', 0) or 0)
    except (TypeError, ValueError):
        sequence = 0
    if sequence > 0:
        shared['revoked_mission'] = max(int(shared.get('revoked_mission', -1)), sequence)
    return sequence


def clear_pending(shared, revoke=False):
    if revoke:
        revoke_pending(shared)
    shared.update(pending_route=None, pending_route_at=-1e100,
                  pending_deadline=None, pending_live_detail=None,
                  reference_pending=False)


def cancel_pending(shared, now=None):
    had = shared.get('pending_route') is not None
    clear_pending(shared, revoke=True)
    if had:
        shared.update(reference_error=None, reference_error_at=now,
                      reference_error_detail='cancelled_while_pending')
    return had


def _pending_max_s(shared):
    value = shared.get('live_pending_max_s', 5.0)
    try:
        seconds = float(value)
    except (TypeError, ValueError):
        seconds = 5.0
    return seconds if math.isfinite(seconds) and seconds > 0 else 5.0


def _store_pending(shared, route, now, code, detail):
    validity = route.get('validity') or {}
    deadline = float(now) + _pending_max_s(shared)
    valid_until = validity.get('valid_until')
    if isinstance(valid_until, (int, float)) and not isinstance(valid_until, bool) \
            and math.isfinite(float(valid_until)):
        deadline = min(deadline, float(valid_until))
    shared.update(pending_route=copy.deepcopy(route), pending_route_at=now,
                  pending_deadline=deadline, pending_live_detail=str(detail),
                  reference_error=code, reference_error_at=now,
                  reference_error_detail='pending:' + str(detail),
                  reference_pending=True, last_error=code, goal=None, result=None)


def _route_cells_error(shared, route, now):
    try:
        from navigation_traversability.live import live_route_check
    except ModuleNotFoundError:
        return 'E_TRAV_LIVE_MISSING', 'live_route_check unavailable'
    view = shared.get('traversability_view')
    evaluation = shared.get('live_evaluation')
    mapping = shared.get('map') or {}
    res = mapping.get('resolution')
    if not res:
        return 'E_LOCAL_REFERENCE_MALFORMED', 'missing map resolution'
    cells = []
    for point in route.get('path') or []:
        xyz = point.get('xyz') or []
        if len(xyz) < 2:
            return 'E_LOCAL_REFERENCE_MALFORMED', 'route point missing xyz'
        cells.append((point.get('surface_id'),
                      int(math.floor(float(xyz[0]) / res + 1e-9)),
                      int(math.floor(float(xyz[1]) / res + 1e-9))))
    check = live_route_check(view, evaluation, cells, now=now, validated=True)
    if check.get('ok'):
        return None, None
    reason = str(check.get('reason') or 'E_TRAV_LIVE_HOLD')
    code, _sep, detail = reason.partition(':')
    return code or 'E_TRAV_LIVE_HOLD', detail or (code or 'E_TRAV_LIVE_HOLD')


def _live_gate(shared, route, now):
    """Return (code, detail, recoverable_initial_pending)."""
    if not shared.get('require_live_terrain'):
        return None, None, False
    diag = live_diagnostics(shared, now=now)
    if diag.get('ready'):
        return _route_cells_error(shared, route, now) + (False,)
    evaluation = shared.get('live_evaluation')
    runtime_error = diag.get('error') or 'E_TRAV_LIVE_HOLD'
    subreason = str(diag.get('subreason') or 'not_ready')
    if diag.get('seen_ready'):
        return runtime_error, subreason, False
    if not isinstance(evaluation, dict):
        if shared.get('traversability_view') is not None:
            return runtime_error, 'no_evaluation', True
        return runtime_error, subreason, False
    if evaluation.get('status') != 'ready':
        reason = str(evaluation.get('reason') or '')
        faulted = bool(diag.get('fault_reason') or diag.get('stale')
                       or diag.get('packet_lost') or diag.get('clock_regressed'))
        if reason in PENDING_LIVE_REASONS and not faulted:
            return 'E_TRAV_LIVE_HOLD', reason, True
        if reason.startswith('E_TRAV_'):
            return reason, reason, False
        return 'E_TRAV_LIVE_HOLD', reason or subreason, False
    return runtime_error, subreason, False


def retry_pending_route(shared, now, accept_goal, config):
    """Revalidate the bounded pending route once live evidence advances."""
    pending = shared.get('pending_route')
    if pending is None:
        if shared.get('reference_pending'):
            shared.update(reference_pending=False)
        return None
    deadline = shared.get('pending_deadline')
    if isinstance(deadline, (int, float)) and not isinstance(deadline, bool) \
            and math.isfinite(float(deadline)) and now >= float(deadline):
        validity = pending.get('validity') or {}
        try:
            valid_until = float(validity['valid_until'])
        except (KeyError, TypeError, ValueError):
            valid_until = None
        if valid_until is not None and now >= valid_until:
            _reject(shared, 'E_LOCAL_REFERENCE_EXPIRED', now, 'pending_route_expired')
        else:
            detail = shared.get('pending_live_detail') or 'live_pending'
            _reject(shared, 'E_TRAV_LIVE_HOLD', now, 'pending_timeout:' + str(detail))
        return shared.get('reference_error')
    before = shared.get('generation')
    accepted = accept_route(shared, pending, now, accept_goal, config, internal_retry=True)
    if accepted:
        return None
    if shared.get('generation') != before:
        return None
    if shared.get('reference_pending'):
        return None
    return shared.get('reference_error')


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
        from navigation_traversability.map_v1 import (
            horizontal_envelope, sweep_point_open,
            verify_static_obstacle_path, verify_view_for_map)
        index = verify_view_for_map(view, mapping)
        envelope = horizontal_envelope(view, body_radius_m=config.radius_m,
                                       lateral_margin_m=config.clearance_m)
        res = float(mapping['resolution'])
        xyz = tuple(point['xyz'])
        verify_static_obstacle_path(view, mapping, [xyz], res, view_index=index,
                                    radius=envelope.obstacle_radius_m)
        return sweep_point_open(view, index, xyz, res, envelope.body_radius_m,
                                sid=point.get('surface_id'),
                                exempt_cells=index.static_box_cells)
    except Exception:  # noqa: BLE001
        return False


def _point_obstacle_free(shared, point, config):
    mapping = shared.get('map') or {}
    view = shared.get('traversability_view')
    limits = (((view or {}).get('capability') or {}).get('limits') or {}) if view else {}
    height = max(float(config.height_m), float(limits.get('height_m') or 0.0))
    pad = config.radius_m + config.clearance_m
    if view is not None:
        from navigation_traversability.map_v1 import horizontal_envelope, MapError
        try:
            pad = horizontal_envelope(view, body_radius_m=config.radius_m,
                                      lateral_margin_m=config.clearance_m).obstacle_radius_m
        except MapError:
            return False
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


def descent_target(shared):
    # Only the explicitly enabled kinematic stair fixture uses this mode.
    if not shared.get('sim_contact_egress') or not shared.get('route_min_goal_m'):
        return False
    path = (shared.get('active_route') or {}).get('path', [])
    index = shared.get('route_target_index', 0)
    if not 0 <= index < len(path) - 1:
        return False
    start = max(0, shared.get('route_cursor', 0))
    return any(a['xyz'][2] > b['xyz'][2] and a['surface_id'] != b['surface_id']
               for a, b in zip(path[start:index+1], path[start+1:index+2]))


def descent_tolerance(mapping, config):
    # Resolve intermediate tread approach/landing cells before advancing.
    # The final goal and all acceptance tolerances stay unchanged.
    return min(config.goal_tolerance_m, mapping['resolution'] / 4.)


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

    if min_goal > 0 and pose is not None and shared.get('sim_contact_egress'):
        # A distance-only lookahead can jump over the last upper cell and
        # stop inside the old tread's clearance band. Keep the approach and
        # use an existing waypoint further onto the same, lower tread.
        path = route['path']
        for i in range(max(1, start_index), target_index + 1):
            upper, lower = path[i-1], path[i]
            if upper['xyz'][2] <= lower['xyz'][2] or upper['surface_id'] == lower['surface_id']:
                continue
            if (i > start_index
                    and math.dist(pose, upper['xyz']) > descent_tolerance(shared['map'], config)
                    and valid(i-1)):
                return i-1
            for j in range(i, len(path)):
                if path[j]['surface_id'] != lower['surface_id']:
                    break
                if (math.dist(path[j]['xyz'][:2], lower['xyz'][:2]) >= config.radius_m + config.clearance_m
                        and valid(j)):
                    return j
            break
    if valid(target_index):
        return target_index
    for index in range(start_index, len(route['path'])):
        if valid(index):
            return index
    return target_index


def accept_route(shared, route, now, accept_goal, config, internal_retry=False):
    """Accept the complete v1 object. Route execution is selected by assembly."""
    pending_before = shared.get('pending_route') if not internal_retry else None
    try:
        route_contract.validate_reference_route(route)
    except route_contract.RouteError as error:
        code = getattr(error, 'code', '')
        if isinstance(code, str) and code.startswith(('E_TRAV_', 'E_ROUTE_')):
            if code.startswith('E_TRAV_'):
                return _reject(shared, code, now, str(error))
        return _reject(shared, 'E_LOCAL_REFERENCE_MALFORMED', now, str(error))
    except (KeyError, TypeError, ValueError, OverflowError):
        return _reject(shared, 'E_LOCAL_REFERENCE_MALFORMED', now, 'route validation failed')
    if route['backend'] not in ('support', 'pct') or route.get('frame') != 'map':
        return _reject(shared, 'E_LOCAL_REFERENCE_TYPE', now, 'backend/frame mismatch')
    mapping = shared.get('map')
    reason = _map_error(route, mapping)
    if reason:
        return _reject(shared, reason, now, reason)
    window = route.get('validity')
    if not window or not float(window['valid_from']) - 0.5 <= now < window['valid_until']:
        return _reject(shared, 'E_LOCAL_REFERENCE_EXPIRED', now, 'route validity window')
    view_error = _view_error(route, shared, mapping, now)
    if view_error:
        return _reject(shared, view_error, now, view_error)
    if not shared.get('route_execution'):
        if shared.get('require_traversability_view'):
            return _reject(shared, 'E_LOCAL_ROUTE_REQUIRED', now, 'route_execution required')
        live_code, live_detail, pending = _live_gate(shared, route, now)
        if live_code:
            if pending and not internal_retry:
                _store_pending(shared, route, now, live_code, live_detail)
                return False
            if pending and internal_retry:
                shared.update(pending_live_detail=live_detail,
                              reference_error_detail='pending:' + live_detail)
                return False
            return _reject(shared, live_code, now, live_detail)
        shared.update(reference=_status(route, 0), reference_error=None,
                      reference_error_at=now, reference_error_detail=None)
        return True
    if route['capability'] != shared['route_capability']:
        return _reject(shared, 'E_LOCAL_REFERENCE_CAPABILITY', now, 'route capability')
    identity = route['identity']
    sequence = identity['goal_seq']
    if sequence <= 0 or sequence <= shared.get('revoked_mission', -1):
        return _reject(shared, 'E_LOCAL_TASK_REVOKED', now, 'task revoked')
    if isinstance(pending_before, dict) and isinstance(pending_before.get('identity'), dict):
        old_pending = pending_before['identity']
        try:
            old_generation = int(old_pending.get('execution_generation', 0))
            old_sequence = int(old_pending.get('goal_seq', 0))
            old_revision = int(pending_before.get('revision', 0))
        except (TypeError, ValueError):
            old_generation = old_sequence = old_revision = 0
        if identity['execution_generation'] < old_generation or sequence < old_sequence:
            return _reject(shared, 'E_LOCAL_STALE_TASK_VERSION', now,
                           'stale replacement for pending route')
        if sequence == old_sequence:
            if (identity != old_pending
                    or route.get('route_id') != pending_before.get('route_id')):
                return _reject(shared, 'E_LOCAL_REFERENCE_IDENTITY', now,
                               'pending route identity mismatch')
            if route.get('revision', 0) < old_revision or (
                    route.get('revision') == pending_before.get('revision')
                    and route != pending_before):
                return _reject(shared, 'E_LOCAL_STALE_TASK_VERSION', now,
                               'stale pending route revision')
    previous = shared.get('active_route')
    if previous is not None:
        old = previous['identity']
        if (identity['execution_generation'] < old['execution_generation']
                or sequence < old['goal_seq']):
            return _reject(shared, 'E_LOCAL_STALE_TASK_VERSION', now, 'stale task version')
        if (identity['session_id'] != old['session_id']
                and identity['execution_generation'] <= old['execution_generation']):
            return _reject(shared, 'E_LOCAL_REFERENCE_IDENTITY', now, 'route identity')
        if sequence == old['goal_seq']:
            if identity != old or route['route_id'] != previous['route_id']:
                return _reject(shared, 'E_LOCAL_REFERENCE_IDENTITY', now, 'route identity')
            if route['revision'] <= previous['revision']:
                if route == previous:
                    return True
                return _reject(shared, 'E_LOCAL_STALE_TASK_VERSION', now, 'stale revision')
    if not _point_supported(mapping, route['path'][0], config):
        return _reject(shared, 'E_LOCAL_REFERENCE_SUPPORT', now, 'start support')
    min_goal = float(shared.get('route_min_goal_m', 0.0) or 0.0)
    target_index = (_select_target(shared, route, 1, route['path'][0]['xyz'], config)
                    if min_goal > 0 else 0)
    target = route['path'][target_index]
    if not _point_supported(mapping, target, config):
        return _reject(shared, 'E_LOCAL_REFERENCE_SUPPORT', now, 'target support')
    live_code, live_detail, pending = _live_gate(shared, route, now)
    if live_code:
        if pending and not internal_retry:
            _store_pending(shared, route, now, live_code, live_detail)
            return False
        if pending and internal_retry:
            shared.update(pending_live_detail=live_detail,
                          reference_error_detail='pending:' + live_detail)
            return False
        return _reject(shared, live_code, now, live_detail)
    if not accept_goal(shared, tuple(target['xyz']), _metadata(route, target_index)):
        return _reject(shared, shared.get('last_error') or 'E_LOCAL_REFERENCE_IDENTITY',
                       now, 'goal rejected')
    shared.update(active_route=route, reference=_status(route, 0),
                  route_cursor=0,
                  route_target_index=target_index,
                  reference_error=None, reference_error_at=now,
                  reference_error_detail=None)
    clear_pending(shared)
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
    if shared.get('pending_route') is not None:
        retry_pending_route(shared, now, accept_goal, config)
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
    tolerance = (descent_tolerance(shared['map'], config) if descent_target(shared)
                 else config.goal_tolerance_m)
    if math.dist(pose, current['xyz']) > tolerance:
        return
    association = native.associate(shared['map'], pose, config)
    if not association['valid'] or association['surface_id'] != current['surface_id']:
        return
    if shared.get('sim_contact_egress'):
        # A target may be within the waypoint tolerance while the controller
        # is still exiting the previous tread. Do not preempt that transfer.
        result = shared.get('result') or {}
        points = result.get('trajectory') or []
        if len(points) >= 2 and points[0][2] > points[1][2]:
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
