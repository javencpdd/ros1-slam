#!/usr/bin/env python3
"""ROS1 topic adapter for the real support planner: map/start/goal in, Path out."""
import json
import math
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import support_planner  # noqa: E402
import ros_node as legacy  # noqa: E402
import route_contract  # noqa: E402  公共参考类型标识的唯一来源


def plan_request(map_value, start, goal, budget=20000, cancel=None,
                 min_clearance_m=None, robot_radius_m=None, robot_height_m=None,
                 goal_surface_id=None, traversability_map=None):
    return support_planner.plan(map_value, tuple(start), tuple(goal), budget=budget,
                                cancel=cancel,
                                min_clearance_m=min_clearance_m,
                                robot_radius_m=robot_radius_m,
                                robot_height_m=robot_height_m,
                                goal_surface_id=goal_surface_id,
                                traversability_map=traversability_map)


def map_from_message(text):
    value = json.loads(text)
    if isinstance(value, dict) and 'map' in value:
        value = value['map']
    if not isinstance(value, dict):
        raise ValueError('map message must be an object')
    return value


def new_planner_state():
    """Create the planner-input state used by the ROS adapter and pure tests."""
    return {'map': None, 'map_version': None, 'start': None, 'goal': None,
            'goal_seq': 0, 'goal_meta': None, 'goal_identity': {},
            'reference_identity': None, 'revoked_goal_seq': -1,
            'atomic_goal': False, 'atomic_start_seq': None}


def _finite_xyz(values, label):
    try:
        point = tuple(float(value) for value in values)
    except (TypeError, ValueError):
        raise ValueError('%s must contain finite xyz' % label)
    if len(point) != 3 or not all(math.isfinite(value) for value in point):
        raise ValueError('%s must contain finite xyz' % label)
    return point


def parse_goal_task_message(text, frame, require_route_binding=False):
    """Parse one atomic start+goal task without mutating planner state.

    ``start`` is optional for compatibility with older publishers.  New BT
    requests include it in this same object, so callback scheduling between
    the historical /start and goal topics can no longer separate a new leg
    from its new start pose.
    """
    value = json.loads(text)
    if not isinstance(value, dict):
        raise ValueError('goal task must be an object')
    goal = _finite_xyz((value['x'], value['y'], value.get('z', 0.0)), 'goal')
    if value.get('frame') != frame:
        raise route_contract.RouteError('E_PLAN_FRAME', 'goal frame differs from planner frame')
    meta = {k: int(value.get(k, 0)) for k in
            ('mission_id', 'path_revision', 'waypoint_index', 'execution_generation')}
    identity = {
        'session_id': str(value.get('session_id', '') or ''),
        'robot_id': str(value.get('robot_id', '') or ''),
        'map_id': str(value.get('map_id', '') or ''),
        'map_version': int(value.get('map_version', 0) or 0),
        'capability_version': str(value.get('capability_version', '') or ''),
        'reference_type': str(value.get('reference_type', '') or ''),
    }
    reference = value.get('reference_identity')
    if require_route_binding and reference is None:
        raise route_contract.RouteError('E_REFERENCE_IDENTITY', 'missing route identity')
    if reference is not None:
        reference = route_contract.reference_identity(reference, 'path')
        if (reference['goal_seq'] != meta['mission_id']
                or reference['execution_generation'] != meta['execution_generation']):
            raise route_contract.RouteError('E_REFERENCE_IDENTITY', 'mismatched goal envelope')
    start = None
    start_seq = None
    raw_start = value.get('start')
    if raw_start is not None:
        if not isinstance(raw_start, dict):
            raise ValueError('start must be an object')
        start_frame = str(raw_start.get('frame', frame) or frame)
        if start_frame != frame:
            raise route_contract.RouteError('E_PLAN_FRAME', 'start frame differs from planner frame')
        start = _finite_xyz((raw_start['x'], raw_start['y'], raw_start.get('z', 0.0)), 'start')
        start_seq = meta['mission_id']
        if 'seq' in raw_start and int(raw_start['seq']) != start_seq:
            raise route_contract.RouteError('E_REFERENCE_IDENTITY', 'start seq differs from goal seq')
    return {'goal': goal, 'meta': meta, 'identity': identity,
            'reference_identity': reference, 'start': start,
            'start_seq': start_seq}


def apply_goal_task(state, text, frame, require_route_binding=False):
    """Atomically commit a parsed start+goal request into ``state``.

    All validation runs before the dictionary update, so a bad start can
    never leave half of a request installed in planner state.
    """
    parsed = parse_goal_task_message(text, frame, require_route_binding)
    reference = parsed['reference_identity']
    if reference is not None:
        previous = state.get('reference_identity')
        if reference['goal_seq'] <= state.get('revoked_goal_seq', -1) or (
                previous is not None and (
                    reference['execution_generation'] < previous['execution_generation']
                    or reference['goal_seq'] < previous['goal_seq']
                    or (reference['goal_seq'] == previous['goal_seq']
                        and (reference != previous or parsed['goal'] != state.get('goal'))))):
            raise route_contract.RouteError('E_REFERENCE_IDENTITY', 'stale or conflicting goal')
    state.update(atomic_goal=True, goal=parsed['goal'], goal_meta=parsed['meta'],
                 goal_identity=parsed['identity'], goal_seq=parsed['meta']['mission_id'],
                 reference_identity=reference)
    if parsed['start'] is not None:
        # A direct singleton goal_task may race with BT's authoritative one on
        # the shared topic.  An envelope without start must never erase a start
        # already supplied atomically; only an envelope carrying start changes
        # ownership.
        state['start'] = parsed['start']
        state['atomic_start_seq'] = parsed['start_seq']
    return parsed


def accept_start_pose(state, point, frame, seq, expected_frame):
    """Apply legacy /start only while no atomic request owns the start pose.

    ``seq`` is accepted for call compatibility but deliberately not trusted:
    ROS transports overwrite std_msgs/Header.seq with their own publication
    counter.  Once a goal_task supplied a start, all late /start callbacks are
    ignored until another goal_task replaces or clears the atomic input.
    """
    del seq
    if frame != expected_frame:
        raise ValueError('start frame mismatch')
    xyz = _finite_xyz(point, 'start')
    if state.get('atomic_start_seq') is not None:
        return False
    state['start'] = xyz
    return True


def main():
    import rospy
    from geometry_msgs.msg import PoseStamped
    from nav_msgs.msg import Path
    from std_msgs.msg import String
    from std_srvs.srv import Trigger, TriggerResponse

    rospy.init_node('nav_support_planner_topic')
    frame = rospy.get_param('~frame', 'map')
    traversability_view = None
    view_path = str(rospy.get_param('~traversability_view_json', '') or '')
    require_view = bool(rospy.get_param('~require_traversability_view', False))
    if view_path or require_view:
        if not view_path:
            raise ValueError('require_traversability_view requires traversability_view_json')
        try:
            from navigation_traversability.map_v1 import load_preflight_view, verify_view_for_map
        except ModuleNotFoundError:
            for _p in Path(__file__).resolve().parents:
                _c = _p / 'navigation/algorithms/common/traversability'
                if _c.is_dir():
                    sys.path.insert(0, str(_c))
                    break
            from navigation_traversability.map_v1 import load_preflight_view, verify_view_for_map
        if str(rospy.get_param('~execution_domain', 'simulation')) != 'simulation':
            raise ValueError('traversability view is simulation-only')
        traversability_view = load_preflight_view(
            view_path,
            profile_path=str(rospy.get_param('~traversability_profile_json', '') or '') or None,
            policy_path=str(rospy.get_param('~traversability_policy_json', '') or '') or None,
            scenario=str(rospy.get_param('~traversability_scenario', '') or '') or None,
            target=str(rospy.get_param('~traversability_target', 'x86_sim')))
    budget = int(rospy.get_param('~budget', 20000))
    route_validity_s = float(rospy.get_param('~route_validity_s', 30.0))
    if not math.isfinite(route_validity_s) or route_validity_s <= 0:
        raise ValueError('route_validity_s must be positive finite')
    require_route_binding = rospy.get_param('~require_route_binding', False)
    if type(require_route_binding) is not bool:
        raise ValueError('require_route_binding must be a boolean')
    policy = {key: rospy.get_param('~' + key, None)
              for key in ('min_clearance_m', 'robot_radius_m', 'robot_height_m')}
    goal_surface_id = rospy.get_param('~surface_hint', None)
    from std_msgs.msg import String as _String
    path_meta_pub = rospy.Publisher(rospy.get_param('~path_meta_topic', '/nav/3d/global/path_meta'),
                                    _String, queue_size=10)
    path_task_pub = rospy.Publisher(rospy.get_param('~path_task_topic', '/nav/3d/global/path_task'),
                                    _String, queue_size=10)
    route_topic = rospy.get_param('~route_topic', '/nav/local/route')
    route_pub = rospy.Publisher(route_topic, _String, queue_size=5, latch=True)
    path_pub = rospy.Publisher(rospy.get_param('~path_topic', '/global_path'),
                               Path, queue_size=1, latch=True)
    status_pub = rospy.Publisher(rospy.get_param('~status_topic', '/global_path/status'),
                                 String, queue_size=10, latch=True)
    state = new_planner_state()
    lock = threading.RLock()
    job = {'generation': 0, 'cancel': None, 'route_key': None}

    def publish(value):
        status_pub.publish(String(data=json.dumps(value, ensure_ascii=False)))

    def identity_refusal(map_value, version, identity):
        """公共身份校验：只在该字段非空时生效，旧消息（无这些字段）行为不变。"""
        wanted_map = identity.get('map_id') or ''
        current_map = (map_value or {}).get('map_id') or ''
        if wanted_map and current_map and wanted_map != current_map:
            return 'E_PLAN_MAP_MISMATCH'
        wanted_version = int(identity.get('map_version') or 0)
        if wanted_version and version and wanted_version != int(version):
            return 'E_PLAN_MAP_VERSION'
        reference = identity.get('reference_type') or ''
        if reference and reference != 'path':
            return 'E_PLAN_REFERENCE_UNSUPPORTED'
        return None

    def run(map_value, start, goal, version, seq, meta, identity, reference, generation, cancel):
        route = None
        reason = None
        try:
            refused = identity_refusal(map_value, version, identity)
            if refused:
                raise route_contract.RouteError(refused, 'task binding differs from planner input')
            if reference is not None:
                if (reference['map_id'], reference['map_version']) != (map_value['map_id'], version):
                    raise route_contract.RouteError('E_REFERENCE_MAP', 'request map does not match')
                deadline = reference['created_at'] + reference.get('deadline_s', route_validity_s)
                if not reference['created_at'] - 0.5 <= rospy.get_time() < deadline:
                    raise route_contract.RouteError('E_REFERENCE_EXPIRED', 'planning request is not current')
            result = plan_request(map_value, start, goal, budget=budget,
                                  cancel=cancel.is_set,
                                  goal_surface_id=goal_surface_id,
                                  traversability_map=traversability_view, **policy)
            reason = result.get('reason')
            if reference is not None:
                now = rospy.get_time()
                if not reference['created_at'] - 0.5 <= now < deadline:
                    raise route_contract.RouteError('E_REFERENCE_EXPIRED', 'planning request expired')
                candidate = route_contract.support_reference(result, map_value, reference, generation)
                if candidate.get('outcome') == 'ALREADY_AT_GOAL':
                    reason = 'ALREADY_AT_GOAL'
                else:
                    candidate['validity'] = {'valid_from': now, 'valid_until': deadline}
                    route_contract.validate_reference_route(candidate)
                    route = candidate
        except Exception as error:
            with lock:
                if generation != job['generation']:
                    return
                path_pub.publish(Path())
                publish(dict(legacy.refusal(error), map_version=version))
            return
        points = legacy.to_path_points(result)
        message = Path()
        message.header.frame_id, message.header.stamp = frame, rospy.Time.now()
        message.header.seq = seq
        for x, y, z, _surface in points:
            pose = PoseStamped()
            pose.header = message.header
            pose.pose.position.x, pose.pose.position.y, pose.pose.position.z = x, y, z
            pose.pose.orientation.w = 1.
            message.poses.append(pose)
        with lock:
            if generation != job['generation'] or cancel.is_set():
                return
            if route is not None and rospy.get_time() >= route['validity']['valid_until']:
                publish({'ok': False, 'reason': 'E_REFERENCE_EXPIRED', 'map_version': version})
                return
            if meta:
                payload = dict(meta)
                payload['poses'] = [[round(x, 6), round(y, 6), round(z, 6)] for x, y, z, _s in points]
                path_task_pub.publish(_String(data=json.dumps(payload, ensure_ascii=False)))
                path_meta_pub.publish(_String(data=json.dumps(meta, ensure_ascii=False)))
            path_pub.publish(message)
            if route is not None:
                route_pub.publish(_String(data=json.dumps(route, ensure_ascii=False, allow_nan=False)))
            publish({'ok': True, 'reason': reason, 'points': len(points), 'map_version': version,
                     'expansions': result.get('expansions'), 'goal': list(goal),
                     'route_id': route['route_id'] if route else None})

    def replan():
        with lock:
            if state['map'] is None or state['start'] is None or state['goal'] is None:
                publish({'ok': False, 'reason': 'E_PLAN_NOT_READY',
                         'map_version': state['map_version']})
                return
            reference = state['reference_identity']
            route_key = None
            if reference is not None:
                # A finite Route is tied to the admitted request, not to each
                # subsequent start-pose heartbeat. A new request or map rebinds it.
                route_key = (reference['session_id'], reference['request_id'], reference['goal_seq'],
                             reference['execution_generation'], state['goal'],
                             state['map'].get('map_id'), state['map_version'])
                if job['route_key'] == route_key:
                    return
            snapshot = (state['map'], state['start'], state['goal'], state['map_version'],
                        state['goal_seq'], state['goal_meta'], state['goal_identity'], reference)
            rospy.loginfo('[global] replan snapshot seq=%s start=%s goal=%s route_key=%s',
                          snapshot[4], snapshot[1], snapshot[2], route_key)
            job['generation'] += 1
            if job['cancel'] is not None:
                job['cancel'].set()
            cancel = threading.Event()
            job.update(cancel=cancel, route_key=route_key)
            generation = job['generation']
            publish({'ok': False, 'reason': 'E_PLAN_RUNNING', 'map_version': snapshot[3]})
        threading.Thread(target=run, args=snapshot + (generation, cancel), daemon=True).start()

    def on_cancel(_request):
        with lock:
            if job['cancel'] is not None:
                job['cancel'].set()
            job.update(generation=job['generation'] + 1, route_key=None)
            state.update(goal=None, reference_identity=None,
                         revoked_goal_seq=max(state['revoked_goal_seq'], state['goal_seq']))
        publish({'ok': False, 'reason': 'E_PLAN_CANCELLED_REQUESTED'})
        return TriggerResponse(success=True, message='cancel requested')

    def on_map(message):
        try:
            value = map_from_message(message.data)
        except ValueError:
            publish({'ok': False, 'reason': 'E_PLAN_MAP_JSON'})
            return
        if traversability_view is not None:
            try:
                verify_view_for_map(traversability_view, value)
            except Exception as error:  # noqa: BLE001
                with lock:
                    state['map'], state['map_version'] = None, None
                publish({'ok': False, 'reason': getattr(error, 'code', 'E_TRAV_MAP_MISMATCH'),
                         'detail': str(error)})
                return
        with lock:
            state['map'], state['map_version'] = value, value.get('map_version')
            replan()

    def on_pose(key):
        def callback(message):
            if message.header.frame_id != frame:
                publish({'ok': False, 'reason': 'E_PLAN_FRAME'})
                return
            p = message.pose.position
            if key == 'start':
                try:
                    with lock:
                        accepted = accept_start_pose(
                            state, (p.x, p.y, p.z), message.header.frame_id,
                            getattr(message.header, 'seq', 0), frame)
                        if accepted:
                            replan()
                except ValueError:
                    publish({'ok': False, 'reason': 'E_PLAN_FRAME'})
                return
            with lock:
                state[key] = (p.x, p.y, p.z)
                replan()
        return callback

    rospy.Subscriber(rospy.get_param('~map_topic', '/nav_support_map'), String,
                     on_map, queue_size=1)
    rospy.Subscriber(rospy.get_param('~start_topic', '/nav/global/start'), PoseStamped,
                     on_pose('start'), queue_size=1)
    def on_goal_task(message):
        """Commit start, goal and identity in one callback invocation."""
        try:
            with lock:
                parsed = apply_goal_task(
                    state, message.data, frame, require_route_binding)
                rospy.loginfo(
                    '[global] atomic task seq=%s start=%s goal=%s',
                    state.get('goal_seq'), state.get('start'), state.get('goal'))
                replan()
        except (KeyError, TypeError, ValueError, AttributeError, route_contract.RouteError):
            publish({'ok': False, 'reason': 'E_REFERENCE_IDENTITY'})

    rospy.Subscriber(rospy.get_param('~goal_task_topic', '/nav/bt/goal_task'),
                     _String, on_goal_task, queue_size=5)

    def on_goal_meta(message):
        if require_route_binding or state.get('atomic_goal'):
            return          # ★原子模式下 legacy meta 不参与★
        try:
            value = json.loads(message.data)
        except Exception:
            return
        state['goal_meta'] = {k: int(value.get(k, 0)) for k in
                              ('mission_id', 'path_revision', 'waypoint_index', 'execution_generation')}

    rospy.Subscriber(rospy.get_param('~goal_meta_from_bt', '/nav/bt/goal_meta'),
                     _String, on_goal_meta, queue_size=10)

    _goal_cb = on_pose('goal')

    def on_goal(message):
        if require_route_binding or state.get('atomic_goal'):
            return          # ★原子目标已在用，legacy goal 不再改 state★
        # 记录任务代次后再走通用路径（顺序无关，但要保证 run() 读到的是本任务的值）
        try:
            state['goal_seq'] = int(getattr(message.header, 'seq', 0) or 0)
        except Exception:
            state['goal_seq'] = 0
        _goal_cb(message)

    rospy.Subscriber(rospy.get_param('~goal_topic', '/nav/global/goal'), PoseStamped,
                     on_goal, queue_size=1)
    rospy.Service(rospy.get_param('~cancel_service',
                                 rospy.get_name() + '/cancel'), Trigger, on_cancel)
    keep_alive_s = float(rospy.get_param('~keep_alive_s', 0.0))
    publish({'ok': True, 'waiting': True})
    deadline = time.monotonic() + keep_alive_s
    while not rospy.is_shutdown():
        if keep_alive_s > 0 and time.monotonic() >= deadline:
            break
        time.sleep(.05)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
