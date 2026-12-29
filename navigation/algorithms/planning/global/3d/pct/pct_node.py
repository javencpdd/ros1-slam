"""ROS adapter for the PCT planner (one solve per path, task and route)."""
import json
import math
import os
import sys
import threading
import time
from pathlib import Path

import rospy
from geometry_msgs.msg import PoseStamped
from nav_msgs.msg import Path as PathMessage
from std_msgs.msg import String

import pct_planner
from topic_node import parse_goal_task_message


def map_from_message(message):
    value = json.loads(message.data)
    if not isinstance(value, dict):
        raise pct_planner.PlannerError('E_PLAN_MAP_INVALID', 'map payload must be an object')
    return value


def yaw_of(quaternion):
    return math.atan2(2.0 * (quaternion.w * quaternion.z + quaternion.x * quaternion.y),
                      1.0 - 2.0 * (quaternion.y * quaternion.y + quaternion.z * quaternion.z))


def path_message(result, frame_id):
    path = PathMessage()
    path.header.stamp = rospy.Time.now()
    path.header.frame_id = frame_id
    for point in result['path']:
        pose = PoseStamped()
        pose.header = path.header
        pose.pose.position.x, pose.pose.position.y, pose.pose.position.z = point[:3]
        pose.pose.orientation.w = 1.0
        path.poses.append(pose)
    return path


def status_payload(ok, **fields):
    payload = {'ok': ok, 'backend': 'pct'}
    payload.update(fields)
    return json.dumps(payload, sort_keys=True, separators=(',', ':'))


def _bool_param(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in ('1', 'true', 'yes', 'on')
    return bool(value)


def main():
    rospy.init_node('pct_node')
    frame = rospy.get_param('~map_frame', rospy.get_param('~frame', 'map'))
    traversability_view = None
    view_path = str(rospy.get_param('~traversability_view_json', '') or '')
    require_view = _bool_param(rospy.get_param('~require_traversability_view', False))
    if view_path or require_view:
        try:
            from navigation_traversability.map_v1 import load_preflight_view
        except ModuleNotFoundError:
            for _p in Path(__file__).resolve().parents:
                _c = _p / 'navigation/algorithms/common/traversability'
                if _c.is_dir():
                    sys.path.insert(0, str(_c))
                    break
            from navigation_traversability.map_v1 import load_preflight_view
        if not view_path:
            raise ValueError('require_traversability_view requires traversability_view_json')
        if str(rospy.get_param('~execution_domain', 'simulation')) != 'simulation':
            raise ValueError('traversability view is simulation-only')
        traversability_view = load_preflight_view(
            view_path,
            profile_path=str(rospy.get_param('~traversability_profile_json', '') or '') or None,
            policy_path=str(rospy.get_param('~traversability_policy_json', '') or '') or None,
            scenario=str(rospy.get_param('~traversability_scenario', '') or '') or None,
            execution_domain='simulation',
            target=str(rospy.get_param('~traversability_target', 'x86_sim')))
    engine = rospy.get_param('~engine', os.environ.get('NAV_PCT_ENGINE', 'native'))
    if engine not in ('native', 'cpu'):
        raise ValueError('unknown PCT engine')
    if engine == 'native' and rospy.get_param('~execution_domain', 'simulation') != 'simulation':
        raise ValueError('native PCT is enabled only for x86 simulation')
    budget = int(rospy.get_param('~budget', 20000))
    min_clearance = rospy.get_param('~min_clearance_m', None)
    robot_radius = rospy.get_param('~robot_radius_m', None)
    robot_height = rospy.get_param('~robot_height_m', None)
    plan_period = float(rospy.get_param('~plan_period_s', 0.5))
    route_validity_s = float(rospy.get_param('~route_validity_s', 30.0))
    require_route = (traversability_view is not None
                     or _bool_param(rospy.get_param('~require_route_binding', False)))
    if not math.isfinite(route_validity_s) or route_validity_s <= 0:
        raise ValueError('route_validity_s must be positive finite')
    map_topic = rospy.get_param('~map_topic', '/nav_support_map')
    start_topic = rospy.get_param('~start_topic', '/nav/global/start')
    goal_topic = rospy.get_param('~goal_topic', '/nav/global/goal')
    plan_request_topic = rospy.get_param('~plan_request_topic', '/nav/global/plan_request')
    goal_identity_topic = rospy.get_param('~goal_identity_topic', '/nav/bt/goal_meta')
    goal_task_topic = rospy.get_param('~goal_task_topic', '/nav/bt/goal_task')
    cancel_topic = rospy.get_param('~cancel_topic', '/nav/local/cancel')
    path_topic = rospy.get_param('~path_topic', '/global_path')
    path_task_topic = rospy.get_param('~path_task_topic', '/nav/3d/global/path_task')
    route_topic = rospy.get_param('~route_topic', '/nav/local/route')
    status_topic = rospy.get_param('~status_topic', '/global_path/status')
    path_pub = rospy.Publisher(path_topic, PathMessage, queue_size=1)
    path_task_pub = rospy.Publisher(path_task_topic, String, queue_size=10)
    status_pub = rospy.Publisher(status_topic, String, queue_size=1, latch=True)
    route_pub = rospy.Publisher(route_topic, String, queue_size=1, latch=True)
    lock = threading.Lock()
    state = {'map': None, 'frame': frame, 'start': None, 'goal': None,
             'identity': None, 'route_identity': None, 'request': None, 'revision': 0,
             'atomic_start': False, 'atomic_goal': False, 'revoked_goal_seq': 0}
    cancellation = [threading.Event()]
    in_flight = [False]
    active = [None]
    pending = [False]
    last_started = [0.0]
    last_snapshot = [None]

    def trigger():
        with lock:
            if state['map'] is None or state['start'] is None or state['goal'] is None:
                return
            snapshot = {k: state[k] for k in ('map', 'frame', 'start', 'goal',
                                              'identity', 'route_identity', 'request')}
            if in_flight[0]:
                if snapshot != active[0] or cancellation[0].is_set():
                    cancellation[0].set()
                    pending[0] = True
                return
            now = time.monotonic()
            if (not cancellation[0].is_set() and snapshot == last_snapshot[0]
                    and now - last_started[0] < plan_period):
                return
            last_started[0] = now
            last_snapshot[0] = active[0] = snapshot
            cancellation[0] = threading.Event()
            cancel_event = cancellation[0]
            in_flight[0] = True

        def work():
            try:
                request = dict(snapshot['request'] or {})
                request.update(map=snapshot['map'], start=snapshot['start'], goal=snapshot['goal'],
                               traversability_map=traversability_view)
                # A legacy request may impose tighter limits than the launch.
                limit = request.get('budget', budget)
                if type(limit) is not int or limit < 1:
                    raise pct_planner.PlannerError('E_PLAN_INPUT', 'invalid budget')
                request['budget'] = min(limit, budget)
                for key, minimum in (('min_clearance_m', min_clearance),
                                     ('robot_radius_m', robot_radius), ('robot_height_m', robot_height)):
                    value = request.get(key)
                    if value is not None and (type(value) not in (int, float)
                                              or not math.isfinite(value) or value < 0):
                        raise pct_planner.PlannerError('E_PLAN_INPUT', 'invalid ' + key)
                    request[key] = minimum if value is None else (
                        value if minimum is None else max(minimum, value))
                identity = snapshot['identity']
                reference = snapshot['route_identity'] or identity
                route = None
                if reference and snapshot['request']:
                    result, route = pct_planner.plan_with_reference(
                        request, reference, revision=request.get('revision', 1),
                        cancel=cancel_event.is_set,
                        clock=rospy.get_time if snapshot['route_identity'] else time.monotonic,
                        default_validity_s=route_validity_s, engine=engine)
                else:
                    result = pct_planner.plan(
                        request['map'], request['start'], request['goal'], budget=request['budget'],
                        cancel=cancel_event.is_set, min_clearance_m=request['min_clearance_m'],
                        robot_radius_m=request['robot_radius_m'], robot_height_m=request['robot_height_m'],
                        goal_surface_id=request.get('goal_surface_id'),
                        start_surface_id=request.get('start_surface_id'),
                        traversability_map=traversability_view, engine=engine)
                message = path_message(result, snapshot['frame'])
                task = None
                if isinstance(identity, dict) and str(identity.get('mission_id')).isdigit():
                    task = {key: int(identity.get(key, 0)) for key in
                            ('mission_id', 'path_revision', 'waypoint_index', 'execution_generation')}
                    task['reference_type'] = 'path'
                    task['poses'] = [[round(float(v), 6) for v in p[:3]] for p in result['path']]
                # Worker and CUDA startup can outlive cancellation or a changed map.
                with lock:
                    if cancel_event.is_set() or rospy.is_shutdown() or any(
                            snapshot[k] != state[k] for k in snapshot):
                        return
                    path_pub.publish(message)
                    if task is not None:
                        path_task_pub.publish(String(json.dumps(task, ensure_ascii=False)))
                    if route is not None:
                        route_pub.publish(String(json.dumps(route, sort_keys=True)))
                    status_pub.publish(String(status_payload(
                        True, points=len(result['path']), length=result['length'], engine=engine,
                        expansions=result['expansions'], map_version=result['map_version'],
                        goal_seq=(reference or {}).get('goal_seq'),
                        transitions=result['transitions'], tomogram=result['tomogram'])))
            except Exception as error:  # noqa: BLE001
                with lock:
                    if not cancel_event.is_set() and not rospy.is_shutdown():
                        status_pub.publish(String(status_payload(
                            False, code=getattr(error, 'code', 'E_PLAN_INTERNAL'), engine=engine,
                            detail=getattr(error, 'detail', str(error)))))
            finally:
                with lock:
                    in_flight[0] = False
                    active[0] = None
                    again = pending[0]
                    pending[0] = False
                if again:
                    trigger()

        threading.Thread(target=work, daemon=True).start()

    def on_map(message):
        with lock:
            try:
                value = map_from_message(message)
                if traversability_view is not None:
                    from navigation_traversability.map_v1 import verify_view_for_map
                    verify_view_for_map(traversability_view, value)
                state['map'] = value
            except Exception as error:  # noqa: BLE001
                cancellation[0].set()
                state['map'] = None
                status_pub.publish(String(status_payload(False, code='E_PLAN_MAP_INVALID',
                                                         detail=str(error))))
                return
        trigger()

    def on_start(message):
        with lock:
            if state['atomic_start']:
                return
            state['start'] = (message.pose.position.x, message.pose.position.y,
                              message.pose.position.z)
        trigger()

    def on_goal(message):
        with lock:
            if require_route or state['atomic_goal']:
                return
            state['goal'] = (message.pose.position.x, message.pose.position.y,
                             message.pose.position.z)
        trigger()

    def on_request(message):
        with lock:
            if state['atomic_goal']:
                return
            try:
                request = json.loads(message.data)
            except Exception as error:  # noqa: BLE001
                status_pub.publish(String(status_payload(False, code='E_PLAN_INPUT',
                                                         detail=str(error))))
                return
            if isinstance(request, dict) and 'map' in request:
                state['map'] = request['map']
            if isinstance(request, dict) and 'start' in request:
                state['start'] = tuple(request['start'])
            if isinstance(request, dict) and 'goal' in request:
                state['goal'] = tuple(request['goal'])
            if isinstance(request, dict):
                state['request'] = request
                if 'reference_identity' in request:
                    state['identity'] = request['reference_identity']
                state['revision'] = int(request.get('revision', 1))
        trigger()

    def on_identity(message):
        try:
            payload = json.loads(message.data)
        except Exception as error:  # noqa: BLE001
            status_pub.publish(String(status_payload(False, code='E_PLAN_INPUT',
                                                     detail=str(error))))
            return
        with lock:
            if require_route or state['atomic_goal']:
                return
            if isinstance(payload, dict) and 'reference_identity' in payload:
                state['identity'] = payload['reference_identity']
            elif isinstance(payload, dict):
                state['identity'] = payload
        trigger()

    def on_goal_task(message):
        try:
            parsed = parse_goal_task_message(message.data, frame)
        except (KeyError, TypeError, ValueError, AttributeError, pct_planner.route_contract.RouteError):
            status_pub.publish(String(status_payload(False, code='E_PLAN_INPUT',
                                                     detail='malformed goal task')))
            return
        reference = parsed['reference_identity']
        if reference is None and require_route:
            return
        with lock:
            previous = state['route_identity']
            if reference is not None and (reference['goal_seq'] <= state['revoked_goal_seq']
                    or (previous is not None
                        and (reference['goal_seq'] < previous['goal_seq']
                             or (reference['goal_seq'] == previous['goal_seq']
                                 and (reference != previous or parsed['goal'] != state['goal']))))):
                return
            state['atomic_goal'] = True
            state['goal'] = parsed['goal']
            if parsed['start'] is not None:
                state['start'] = parsed['start']
                state['atomic_start'] = True
            state['identity'] = dict(parsed['meta'], reference_type='path')
            state['route_identity'] = reference
            state['request'] = ({'revision': max(1, parsed['meta']['path_revision'])}
                                if reference is not None else None)
        trigger()

    def on_cancel(_message):
        with lock:
            cancellation[0].set()
            pending[0] = False
            if state['route_identity'] is not None:
                state['revoked_goal_seq'] = state['route_identity']['goal_seq']
            state.update(goal=None, request=None, identity=None, route_identity=None,
                         atomic_start=False, atomic_goal=False)

    rospy.Subscriber(map_topic, String, on_map, queue_size=1)
    rospy.Subscriber(start_topic, PoseStamped, on_start, queue_size=1)
    rospy.Subscriber(goal_topic, PoseStamped, on_goal, queue_size=1)
    if not require_route:
        rospy.Subscriber(plan_request_topic, String, on_request, queue_size=1)
    rospy.Subscriber(goal_identity_topic, String, on_identity, queue_size=1)
    rospy.Subscriber(goal_task_topic, String, on_goal_task, queue_size=5)
    rospy.Subscriber(cancel_topic, String, on_cancel, queue_size=1)
    rospy.on_shutdown(lambda: cancellation[0].set())
    rospy.loginfo('global_pct ready (backend=pct, engine=%s, frame=%s)', engine, frame)
    rospy.spin()


if __name__ == '__main__':
    main()
