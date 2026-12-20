"""运行面包装：把零 ROS 的 support_planner 暴露为 ROS1 节点。

设计层（support_planner.plan）不 import ROS；本文件只做参数/消息适配，
核心转换放在纯函数里（to_request / to_path_points / refusal），便于离线测试。
"""
import json
import math
import time

import route_contract
import support_planner
from pathlib import Path


def to_request(map_path, start, goal, budget, hint, min_clearance_m=None,
               robot_radius_m=None, robot_height_m=None):
    """把节点参数折算成 plan() 的入参；缺项一律显式报错，不取缺省。"""
    with open(map_path, encoding='utf-8') as stream:
        value = json.load(stream)
    if not isinstance(start, (list, tuple)) or len(start) != 3:
        raise ValueError('start must be [x, y, z]')
    if not isinstance(goal, (list, tuple)) or len(goal) != 3:
        raise ValueError('goal must be [x, y, z]')
    if goal[2] is None:
        raise ValueError('support map goal requires z')
    if budget <= 0:
        raise ValueError('budget must be positive')
    request = {'map': value, 'start': tuple(start), 'goal': tuple(goal), 'budget': int(budget),
               'min_clearance_m': min_clearance_m, 'robot_radius_m': robot_radius_m,
               'robot_height_m': robot_height_m}
    if hint is not None:
        request['goal'] = (goal[0], goal[1], goal[2])
        request['hint'] = hint
    return request


def plan_route(request, cancel=None):
    """调用设计层；hint 只用于把目标消歧到指定面，不改变算法语义。"""
    value = request['map']
    if 'hint' in request:
        surfaces = {surface['surface_id']: surface for surface in value['surfaces']}
        if request['hint'] not in surfaces:
            raise support_planner.PlannerError('E_PLAN_GOAL_INVALID', 'unknown surface_hint %s' % request['hint'])
        surface = surfaces[request['hint']]
        z = request['goal'][2]
        if abs(surface['z_reference'] - z) > 0.5:
            raise support_planner.PlannerError('E_PLAN_GOAL_INVALID', 'hint z mismatch')
    return support_planner.plan(value, request['start'], request['goal'],
                                budget=request['budget'], cancel=cancel,
                                min_clearance_m=request.get('min_clearance_m'),
                                robot_radius_m=request.get('robot_radius_m'),
                                robot_height_m=request.get('robot_height_m'),
                                goal_surface_id=request.get('hint'),
                                traversability_map=request.get('traversability_map'))


def plan_reference(request, identity, revision=1, cancel=None, *, clock=None):
    """Independently compute a finite Support Route with the request's own identity."""
    identity = route_contract.reference_identity(identity, 'path')
    mapping = request['map']
    if mapping['schema_version'] not in (2, 3):
        raise route_contract.RouteError('E_REFERENCE_MAP', 'exact-endpoint SupportMap v2/v3 required')
    if (identity['map_id'], identity['map_version']) != (mapping['map_id'], mapping['map_version']):
        raise route_contract.RouteError('E_REFERENCE_MAP', 'request does not match the loaded map')
    deadline = None
    observed_at = identity['created_at']
    if 'deadline_s' in identity:
        deadline = observed_at + identity['deadline_s']
        if not callable(clock) or not math.isfinite(deadline):
            raise route_contract.RouteError('E_REFERENCE_CLOCK', 'finite source deadline needs a clock')

    def check_deadline():
        nonlocal observed_at
        moment = clock()
        if (isinstance(moment, bool) or not isinstance(moment, (int, float))
                or not math.isfinite(moment) or moment < observed_at):
            raise route_contract.RouteError('E_REFERENCE_CLOCK', 'invalid or backwards source clock')
        observed_at = moment
        if observed_at >= deadline:
            raise route_contract.RouteError('E_REFERENCE_EXPIRED', 'planning deadline elapsed')

    def cancelled():
        if cancel is not None and cancel():
            return True
        if deadline is not None:
            check_deadline()
        return False

    if deadline is not None:
        check_deadline()
    result = plan_route(request, cancelled if deadline is not None else cancel)
    out = route_contract.support_reference(result, mapping, identity, revision)
    if cancel is not None and cancel():
        raise support_planner.PlannerError('E_PLAN_CANCELLED', 'request cancelled before route publication')
    if deadline is not None:
        check_deadline()
        out['validity'] = {'valid_from': observed_at, 'valid_until': deadline}
    return out


def pose_xyz(pose, frame=None):
    """Read xyz in the advertised planning frame without inferring a transform."""
    if frame is not None and pose.header.frame_id != frame:
        raise support_planner.PlannerError('E_PLAN_FRAME', 'expected planning frame %s' % frame)
    point = (float(pose.pose.position.x), float(pose.pose.position.y), float(pose.pose.position.z))
    return point


def to_path_message(result, frame, stamp):
    from geometry_msgs.msg import PoseStamped
    from nav_msgs.msg import Path
    message = Path()
    message.header.frame_id = frame
    message.header.stamp = stamp
    for x, y, z, _ in to_path_points(result):
        pose = PoseStamped()
        pose.header = message.header
        pose.pose.position.x, pose.pose.position.y, pose.pose.position.z = x, y, z
        pose.pose.orientation.w = 1.0
        message.poses.append(pose)
    return message


def to_path_points(result):
    """把设计层结果折成 (x, y, z, surface_id) 列表；供 nav_msgs/Path 与检查器共用。"""
    points = []
    for point in result['path']:
        if isinstance(point, dict):
            points.append((float(point['x']), float(point['y']), float(point['z']), point['surface_id']))
        else:
            points.append((float(point[0]), float(point[1]), float(point[2]), point[3]))
    return points


def refusal(error):
    """拒绝理由统一成可上报字段；PLANNER 之外不伪造成无路。"""
    return {'ok': False, 'reason': getattr(error, 'code', 'E_PLAN_INTERNAL'),
            'detail': str(getattr(error, 'detail', error))}


def main(argv=None):
    import rospy
    from geometry_msgs.msg import PoseStamped
    from nav_msgs.msg import Path
    import sys

    rospy.init_node('nav_support_planner')
    map_path = rospy.get_param('~map_json')
    start = rospy.get_param('~start')
    goal = rospy.get_param('~goal')
    budget = rospy.get_param('~budget', 20000)
    hint = rospy.get_param('~surface_hint', None)
    frame = rospy.get_param('~frame', 'map')
    min_clearance_m = rospy.get_param('~min_clearance_m', None)
    robot_radius_m = rospy.get_param('~robot_radius_m', None)
    robot_height_m = rospy.get_param('~robot_height_m', None)
    policy_args = {'min_clearance_m': min_clearance_m, 'robot_radius_m': robot_radius_m,
                   'robot_height_m': robot_height_m}

    def policy(value):
        result = {key: number for key, number in policy_args.items() if number is not None}
        if value.get('schema_version') in (2, 3):
            result.update(obstacle_schema='map/v%d' % value['schema_version'],
                          obstacle_count=len(value.get('obstacles', [])))
        return result

    publisher = rospy.Publisher(rospy.get_param('~path_topic', 'support_route'), Path, queue_size=1, latch=True)
    status = rospy.get_param('~status_topic', 'support_route_status')
    view_path = str(rospy.get_param('~traversability_view_json', '') or '')
    require_view = bool(rospy.get_param('~require_traversability_view', False))
    traversability_view = None
    if view_path or require_view:
        if not view_path:
            raise ValueError('require_traversability_view requires traversability_view_json')
        try:
            from navigation_traversability.map_v1 import load_preflight_view
        except ModuleNotFoundError:
            import sys
            for _p in Path(__file__).resolve().parents:
                _c = _p / 'navigation/algorithms/common/traversability'
                if _c.is_dir():
                    sys.path.insert(0, str(_c))
                    break
            from navigation_traversability.map_v1 import load_preflight_view
        if str(rospy.get_param('~execution_domain', 'simulation')) != 'simulation':
            raise ValueError('traversability view is simulation-only')
        traversability_view = load_preflight_view(
            view_path,
            profile_path=str(rospy.get_param('~traversability_profile_json', '') or '') or None,
            policy_path=str(rospy.get_param('~traversability_policy_json', '') or '') or None,
            scenario=str(rospy.get_param('~traversability_scenario', '') or '') or None,
            target=str(rospy.get_param('~traversability_target', 'x86_sim')))
    request = to_request(map_path, start, goal, budget, hint, **policy_args)
    if traversability_view is not None:
        request['traversability_map'] = traversability_view
    start_xyz = tuple(start)
    try:
        result = plan_route(request)
    except (ValueError, support_planner.PlannerError) as error:
        info = refusal(error) if hasattr(error, 'code') else {'ok': False, 'reason': 'E_PLAN_INPUT', 'detail': str(error)}
        rospy.set_param(status, dict(info, map_id=request['map'].get('map_id'),
                                    map_version=request['map'].get('map_version'),
                                    policy=policy(request['map'])))
        rospy.logerr('support_planner refused: %s', info)
        return 5
    def sim_stamp():
        # 用仿真时钟盖戳；仿真未起时不要拿 0 冒充时间，最多等 10 s 墙钟。
        deadline = time.monotonic() + 10.0
        while rospy.Time.now().to_sec() == 0 and time.monotonic() < deadline and not rospy.is_shutdown():
            time.sleep(0.1)
        return rospy.Time.now()

    def map_meta():
        """A3：运行面暴露地图 id/version，供版本追踪与消费者核对（直接读文件，避开定义顺序）。"""
        try:
            with open(map_path, encoding='utf-8') as stream:
                value = json.load(stream)
        except Exception:
            return {}
        return {'map_id': value.get('map_id'), 'map_version': value.get('map_version'),
                'policy': policy(value)}

    message = to_path_message(result, frame, sim_stamp())
    publisher.publish(message)
    rospy.set_param(status, dict({'ok': True, 'segments': result['segments'],
                                  'transitions': result['transitions'],
                                  'expansions': result['expansions'], 'length': result['length']},
                                 **map_meta()))
    # A4 取消通道：Trigger 服务把「下一次规划前取消」置位；规划入口消费一次后复位。
    # 说明：rospy 默认串行回调，规划本身毫秒级，故运行期取消是「预取消」语义（等价于任务在
    # 开算前被撤销）；这与 A4「取消可区分」的证据口径一致，不代表支持规划中途抢占。
    from std_srvs.srv import Trigger, TriggerResponse
    cancel_flag = {'requested': False}

    def request_cancel(_request):
        cancel_flag['requested'] = True
        rospy.logwarn('cancel requested: next plan will be cancelled')
        return TriggerResponse(success=True, message='cancel requested')

    cancel_srv = rospy.get_param('~cancel_service', rospy.get_name() + '/cancel')
    rospy.Service(cancel_srv, Trigger, request_cancel)

    def make_plan(request):
        from nav_msgs.srv import GetPlanResponse
        take_cancel = cancel_flag['requested']
        cancel_flag['requested'] = False
        try:
            keys = {'map': request_map(), 'start': pose_xyz(request.start, frame),
                    'goal': pose_xyz(request.goal, frame), 'budget': budget, **policy_args}
            if hint:
                keys['hint'] = hint
            planned = plan_route(keys, cancel=(lambda: True) if take_cancel else None)
        except (ValueError, support_planner.PlannerError) as error:
            info = refusal(error) if hasattr(error, 'code') \
                else {'ok': False, 'reason': 'E_PLAN_INPUT', 'detail': str(error)}
            rospy.set_param(status, dict(info, **map_meta()))
            rospy.logerr('make_plan refused: %s', error)
            return GetPlanResponse()
        answer = to_path_message(planned, frame, rospy.Time.now())
        rospy.set_param(status, dict({'ok': True, 'segments': planned['segments'],
                                      'transitions': planned['transitions'],
                                      'expansions': planned['expansions'], 'length': planned['length']},
                                     **map_meta()))
        return GetPlanResponse(plan=answer)

    def request_map():
        with open(map_path, encoding='utf-8') as stream:
            return json.load(stream)

    from nav_msgs.srv import GetPlan
    service_enabled = rospy.get_param('~make_plan_service', '/make_plan')
    if service_enabled:
        rospy.Service(service_enabled, GetPlan, make_plan)
    if rospy.get_param('~enable_getpath', False):
        import actionlib
        from mbf_msgs.msg import GetPathAction, GetPathResult
        def getpath(goal):
            # SimpleActionServer 的 execute_cb 收到的是 goal 消息本身，不是 handle。
            target = getattr(goal, 'target_pose', None) or goal.goal   # 字段名为 target_pose
            result = GetPathResult()
            try:
                start = pose_xyz(goal.start_pose, frame) if goal.use_start_pose else start_xyz
                keys = {'map': request_map(), 'start': start,
                        'goal': pose_xyz(target, frame), 'budget': budget, **policy_args}
                if hint:
                    keys['hint'] = hint
                rospy.loginfo('getpath: start=%s target=%s hint=%s', start, keys['goal'], hint)
                planned = plan_route(keys)
                rospy.loginfo('getpath: planned %s points', len(planned['path']))
            except (ValueError, support_planner.PlannerError) as error:
                result.outcome = 53 if 'GOAL_INVALID' in str(getattr(error, 'code', '')) else 50
                result.message = (refusal(error) if hasattr(error, 'code')
                                  else {'reason': 'E_PLAN_INPUT', 'detail': str(error)})['reason'] + ': ' + str(error)
                rospy.set_param(status, dict({'ok': False, 'reason': result.message.split(':')[0]},
                                            **map_meta()))
                server.set_aborted(result, result.message)
                return
            result.path = to_path_message(planned, frame, sim_stamp())
            result.message = 'route found'
            rospy.set_param(status, dict({'ok': True, 'segments': planned['segments'],
                                     'transitions': planned['transitions'],
                                     'expansions': planned['expansions'], 'length': planned['length']},
                                        **map_meta()))
            server.set_succeeded(result)
        server = actionlib.SimpleActionServer(rospy.get_param('~getpath_action', '/move_base_flex/get_path'),
                                              GetPathAction, execute_cb=getpath, auto_start=False)
        server.start()
    rospy.loginfo('support_route published: %s points on %s', len(message.poses), publisher.name)
    if not rospy.get_param('~exit_after_publish', False):
        # 生命周期一律用单调墙钟：仿真时钟未推进或停钟时，不能用它算超时。
        deadline = time.monotonic() + float(rospy.get_param('~keep_alive_s', 10.0))
        while not rospy.is_shutdown() and time.monotonic() < deadline:
            time.sleep(0.1)
    return 0


if __name__ == '__main__':
    import sys
    sys.exit(main())
