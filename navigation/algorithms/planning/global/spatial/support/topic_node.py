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
    state = {'map': None, 'map_version': None, 'start': None, 'goal': None,
             # ★任务代次★：goal 的 header.seq 由 BT 盖章（每次出队新任务自增）。
             # 必须原样带到 path 上——下游 path_goal 用它区分"同一任务的滚动重发"与"新任务"，
             # 只看时间戳无法区分（旧任务刷新时间戳照样会来）。
             'goal_seq': 0,
             # ★任务身份快照★：由 /nav/bt/goal_meta 提供（mission_id/path_revision/waypoint_index/
             # execution_generation）。**在请求时快照**，异步结果回写时只用这份快照，
             # 绝不读"最新的"共享值给旧结果盖章。
             'goal_meta': None, 'goal_identity': {}, 'reference_identity': None,
             'revoked_goal_seq': -1}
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
            with lock:
                state[key] = (p.x, p.y, p.z)
                replan()
        return callback

    rospy.Subscriber(rospy.get_param('~map_topic', '/nav_support_map'), String,
                     on_map, queue_size=1)
    rospy.Subscriber(rospy.get_param('~start_topic', '/nav/global/start'), PoseStamped,
                     on_pose('start'), queue_size=1)
    def on_goal_task(message):
        """★原子任务★：身份与位姿同一条消息，直接设置 state（不依赖跨话题顺序）。"""
        try:
            value = json.loads(message.data)
            goal = (float(value['x']), float(value['y']), float(value.get('z', 0.0)))
            if not all(math.isfinite(component) for component in goal):
                raise ValueError('goal must be finite')
            meta = {k: int(value.get(k, 0)) for k in
                    ('mission_id', 'path_revision', 'waypoint_index', 'execution_generation')}
            # 公共 PlanRequest 身份（R3-01 L2-02）：原样留存，未给就留空，不猜。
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
                if (value.get('frame') != frame or reference['goal_seq'] != meta['mission_id']
                        or reference['execution_generation'] != meta['execution_generation']):
                    raise route_contract.RouteError('E_REFERENCE_IDENTITY', 'mismatched goal envelope')
        except (KeyError, TypeError, ValueError, AttributeError, route_contract.RouteError):
            publish({'ok': False, 'reason': 'E_REFERENCE_IDENTITY'})
            return
        with lock:
            if reference is not None:
                previous = state['reference_identity']
                if reference['goal_seq'] <= state['revoked_goal_seq'] or (
                        previous is not None and (
                            reference['execution_generation'] < previous['execution_generation']
                            or reference['goal_seq'] < previous['goal_seq']
                            or (reference['goal_seq'] == previous['goal_seq']
                                and (reference != previous or goal != state['goal'])))):
                    publish({'ok': False, 'reason': 'E_REFERENCE_IDENTITY'})
                    return
            state.update(atomic_goal=True, goal=goal, goal_meta=meta, goal_identity=identity,
                         goal_seq=meta['mission_id'], reference_identity=reference)
            replan()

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
