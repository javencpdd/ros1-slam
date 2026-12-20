#!/usr/bin/env python3
"""Adapter: SCAN local planner <-> nav_platform local role contract.

Consumes the platform's map pose/cloud/goal topics and exposes SCAN's
reference-path + closed-loop controller through /nav/local/* topics. It only
translates messages; planning and tracking remain in scan_planner.
"""
import json
import math
import threading
import time


def quat_matrix(x, y, z, w):
    n = math.sqrt(x * x + y * y + z * z + w * w) or 1.0
    x, y, z, w = x / n, y / n, z / n, w / n
    return (
        (1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)),
        (2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)),
        (2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)),
    )


def transform_points(points, translation, rotation):
    tx, ty, tz = translation
    r = quat_matrix(*rotation)
    out = []
    for x, y, z in points:
        out.append((r[0][0] * x + r[0][1] * y + r[0][2] * z + tx,
                    r[1][0] * x + r[1][1] * y + r[1][2] * z + ty,
                    r[2][0] * x + r[2][1] * y + r[2][2] * z + tz))
    return out


def yaw_from_quat(x, y, z, w):
    return math.atan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z))


def rotate_xy(vx, vy, yaw):
    c, s = math.cos(yaw), math.sin(yaw)
    return c * vx - s * vy, s * vx + c * vy


def command_velocity(vx, vy, yaw, arrived, localization_ok, cancelled=False,
                     route_ok=True):
    if arrived or cancelled or not localization_ok or not route_ok:
        return 0.0, 0.0
    return rotate_xy(vx, vy, yaw)


def straight_reference(start, goal, step=0.25):
    dx, dy, dz = goal[0] - start[0], goal[1] - start[1], goal[2] - start[2]
    distance = math.sqrt(dx * dx + dy * dy + dz * dz)
    count = max(2, int(distance / max(0.05, step)) + 1)
    return [(start[0] + dx * k / (count - 1),
             start[1] + dy * k / (count - 1),
             start[2] + dz * k / (count - 1)) for k in range(count)]


def _distance_xy(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _distance_xyz(a, b):
    return math.sqrt(sum((a[i] - b[i]) ** 2 for i in range(3)))


def reference_points(path_points, pose_xyz, goal_xyz):
    """Clip the stored global path to the active local goal.

    A missing or degenerate global path is an explicit routing error: never
    synthesize a straight-line reference.  The caller latches the miss and
    publishes zero command until a real global path arrives.
    """
    if pose_xyz is None or goal_xyz is None:
        return []
    points = [tuple(point[:3]) for point in (path_points or []) if len(point) >= 3]
    if len(points) < 2:
        return []
    start = min(range(len(points)), key=lambda i: _distance_xyz(points[i], pose_xyz))
    goal_index = min(range(start, len(points)),
                     key=lambda i: _distance_xyz(points[i], goal_xyz))
    out = [tuple(pose_xyz)]
    for point in points[start:goal_index + 1]:
        if _distance_xyz(point, out[-1]) > 1e-6:
            out.append(point)
    if _distance_xyz(tuple(goal_xyz), out[-1]) > 1e-6:
        out.append(tuple(goal_xyz))
    if len(out) < 2:
        return []
    return out

def _bool_param(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in ('1', 'true', 'yes', 'on')
    return bool(value)


def _load_view_module():
    try:
        from navigation_traversability import map_v1, live
        return map_v1, live
    except ModuleNotFoundError:
        pass
    import sys
    from pathlib import Path
    for parent in Path(__file__).resolve().parents:
        cand = parent / 'navigation/algorithms/common/traversability'
        if cand.is_dir():
            sys.path.insert(0, str(cand))
            break
    from navigation_traversability import map_v1, live
    return map_v1, live


def runtime_speed_error(view, speed):
    try:
        map_v1, _ = _load_view_module()
        map_v1.check_runtime_speed(view, speed)
        return None
    except Exception as error:  # noqa: BLE001
        return getattr(error, 'code', 'E_TRAV_BRAKE_BOUNDARY')


def view_path_error(view, points, resolution, view_index=None):
    """Return a stable error code when any reference/pose/goal point is not passable."""
    try:
        map_v1, _ = _load_view_module()
        map_v1.verify_path_points(view, points, resolution, view_index=view_index)
        return None
    except Exception as error:  # noqa: BLE001
        return getattr(error, 'code', 'E_TRAV_VIEW_BLOCKED')


def _point_cells(view, points, resolution, evaluation=None, view_index=None):
    map_v1, _ = _load_view_module()
    index = view_index if view_index is not None else map_v1.ViewIndex(view)
    cells = []
    for point in points or []:
        if not isinstance(point, (list, tuple)) or len(point) < 3:
            return None
        candidates = map_v1.point_candidates(view, point, resolution, view_index=index)
        if not candidates:
            return None
        chosen = candidates[0]
        for key in candidates:
            if evaluation is not None:
                row = (evaluation.get('cells') or {}).get(key)
                if row and row.get('passable'):
                    chosen = key
                    break
            elif index.cell_passable(*key):
                chosen = key
                break
        cells.append(chosen)
    return cells


def live_path_error(view, evaluation, points, resolution, view_index=None):
    """Re-evaluate the local reference slice against a live terrain observation."""
    try:
        _, live = _load_view_module()
        cells = _point_cells(view, points, resolution, evaluation=evaluation,
                             view_index=view_index)
        if cells is None:
            return 'E_TRAV_VIEW_INVALID'
        check = live.live_route_check(view, evaluation, cells)
        if check.get('ok'):
            return None
        return str(check.get('reason') or 'E_TRAV_LIVE_HOLD').split(':', 1)[0]
    except Exception as error:  # noqa: BLE001
        return getattr(error, 'code', 'E_TRAV_LIVE_HOLD')


def main():
    import rospy
    from geometry_msgs.msg import PoseStamped, Twist, TwistStamped
    from nav_msgs.msg import Odometry, Path
    from sensor_msgs.msg import PointCloud2
    from sensor_msgs import point_cloud2
    from std_msgs.msg import Bool, String
    from tf2_ros import Buffer, TransformListener
    try:
        from tf2_ros import TransformException
    except ImportError:
        from tf2_py import TransformException

    rospy.init_node('scan_local_bridge')
    frame = str(rospy.get_param('~frame', 'map'))
    pose_topic = rospy.get_param('~pose_in_topic', '/nav/local/pose')
    cloud_topic = rospy.get_param('~cloud_in_topic', '/cloud_registered')
    goal_topic = rospy.get_param('~goal_in_topic', '/nav/local/goal')
    localization_topic = rospy.get_param('~localization_topic', '/nav/local/localization_ok')
    global_path_topic = rospy.get_param('~global_path_topic', '/nav/3d/global/path')
    odom_topic = rospy.get_param('~odom_topic', '/scan_local/odom')
    cloud_out_topic = rospy.get_param('~cloud_out_topic', '/scan_local/cloud_world')
    scan_goal_topic = rospy.get_param('~scan_goal_topic', '/scan_planner/goal')
    initial_path_topic = rospy.get_param('~initial_path_topic', '/initial_path')
    scan_cmd_topic = rospy.get_param('~scan_cmd_topic', '/scan_local/cmd_vel')
    local_cmd_topic = str(rospy.get_param('~local_cmd_topic', '/nav/local/cmd_vel_3d') or '/nav/local/cmd_vel_3d')
    local_twist_topic = str(rospy.get_param('~local_twist_topic', '/cmd_vel_raw') or '')
    local_trajectory_topic = rospy.get_param('~local_trajectory_topic', '/nav/local/trajectory')
    local_status_topic = rospy.get_param('~local_status_topic', '/nav/local/status')
    arrived_topic = rospy.get_param('~arrived_topic', '/robot/scan/arrived')
    cancel_topic = rospy.get_param('~cancel_topic', '/nav/local/cancel')
    cancel_ack_topic = rospy.get_param('~cancel_ack_topic', '/nav/local/cancel_ack')
    cloud_stride = max(1, int(rospy.get_param('~cloud_stride', 2)))
    cloud_period = float(rospy.get_param('~cloud_period_s', 0.1))
    map_topic = str(rospy.get_param('~map_topic', '/nav_support_map') or '/nav_support_map')
    traversability_view = None
    view_index = None
    view_path = str(rospy.get_param('~traversability_view_json', '') or '')
    require_view = _bool_param(rospy.get_param('~require_traversability_view', False))
    require_live = _bool_param(rospy.get_param('~require_live_terrain', False))
    if view_path or require_view:
        if not view_path:
            raise ValueError('require_traversability_view requires traversability_view_json')
        if str(rospy.get_param('~execution_domain', 'simulation')) != 'simulation':
            raise ValueError('traversability view is simulation-only')
        map_v1, _live = _load_view_module()
        traversability_view = map_v1.load_preflight_view(
            view_path,
            profile_path=str(rospy.get_param('~traversability_profile_json', '') or '') or None,
            policy_path=str(rospy.get_param('~traversability_policy_json', '') or '') or None,
            scenario=str(rospy.get_param('~traversability_scenario', '') or '') or None,
            execution_domain='simulation',
            target=str(rospy.get_param('~traversability_target', 'x86_sim')))
        max_vel = rospy.get_param('~max_vel', 0.4)
        try:
            max_vel = float(max_vel)
        except (TypeError, ValueError):
            raise ValueError('E_TRAV_BRAKE_BOUNDARY: invalid max_vel')
        speed_error = runtime_speed_error(traversability_view, max_vel)
        if speed_error:
            raise ValueError(speed_error + ': runtime speed %.3f exceeds view brake margin' % max_vel)
        view_index = map_v1.ViewIndex(traversability_view)

    odom_pub = rospy.Publisher(odom_topic, Odometry, queue_size=20)
    cloud_pub = rospy.Publisher(cloud_out_topic, PointCloud2, queue_size=2)
    scan_goal_pub = rospy.Publisher(scan_goal_topic, PoseStamped, queue_size=5)
    initial_path_pub = rospy.Publisher(initial_path_topic, Path, queue_size=2, latch=True)
    cmd_pub = rospy.Publisher(local_cmd_topic, TwistStamped, queue_size=20)
    twist_pub = (rospy.Publisher(local_twist_topic, Twist, queue_size=20)
                 if local_twist_topic else None)
    trajectory_pub = rospy.Publisher(local_trajectory_topic, String, queue_size=5)
    status_pub = rospy.Publisher(local_status_topic, String, queue_size=20)
    cancel_ack_pub = rospy.Publisher(cancel_ack_topic, String, queue_size=5)

    lock = threading.Lock()
    state = {
        'pose': None,
        'goal': None,
        'path': None,
        'arrived': False,
        'cancelled': False,
        'localization_ok': False,
        'last_cloud': 0.0,
        'route_error': None,
        'view_map_ok': traversability_view is None,
        'view_index': view_index,
        'resolution': None,
        'live_evaluation': None,
    }
    if traversability_view is not None:
        state['resolution'] = float(((traversability_view.get('source') or {})
                                    .get('support_map') or {}).get('resolution') or 0.0) or None
    tf_buffer = Buffer()
    TransformListener(tf_buffer)

    def pose_xyz():
        pose = state['pose']
        if pose is None:
            return None
        p = pose.pose.position
        return (p.x, p.y, p.z)

    def _publish_zero():
        zero = TwistStamped()
        zero.header.frame_id = frame
        zero.header.stamp = rospy.Time.now()
        cmd_pub.publish(zero)
        if twist_pub is not None:
            twist_pub.publish(Twist())

    def _latch_route_error(code):
        with lock:
            state['route_error'] = code
        _publish_zero()
        status_pub.publish(String(data=json.dumps({
            'stop': True, 'reason': code, 'map_version': 1}, ensure_ascii=False)))

    def _stored_points():
        stored = state['path']
        points = []
        if stored is not None and len(stored.poses) >= 2:
            for item in stored.poses:
                sp = item.pose.position
                points.append((sp.x, sp.y, sp.z))
        return points

    def _dynamic_error(pose_msg, goal_msg, points):
        if traversability_view is None:
            return None
        if not state.get('view_map_ok') or not state.get('resolution'):
            return 'E_TRAV_MAP_MISMATCH'
        slices = []
        if pose_msg is not None:
            p = pose_msg.pose.position
            slices.append((p.x, p.y, p.z))
        if goal_msg is not None:
            g = goal_msg.pose.position
            slices.append((g.x, g.y, g.z))
        slices.extend(points)
        error = view_path_error(traversability_view, slices, state['resolution'],
                                view_index=state.get('view_index'))
        if error:
            return error
        if require_live:
            evaluation = state.get('live_evaluation')
            if not isinstance(evaluation, dict):
                return 'E_TRAV_LIVE_HOLD'
            error = live_path_error(traversability_view, evaluation, slices,
                                    state['resolution'],
                                    view_index=state.get('view_index'))
            if error:
                return error
        return None

    def publish_reference():
        with lock:
            goal = state['goal']
            pose = state['pose']
            stored = state['path']
        if goal is None or pose is None:
            return
        g = goal.pose.position
        goal_xyz = (g.x, g.y, g.z)
        p = pose.pose.position
        pose_xyz = (p.x, p.y, p.z)
        stored_points = []
        if stored is not None:
            if stored.header.frame_id and stored.header.frame_id != frame:
                _latch_route_error('E_TRAV_ROUTE_FRAME')
                return
            if len(stored.poses) >= 2:
                for item in stored.poses:
                    sp = item.pose.position
                    stored_points.append((sp.x, sp.y, sp.z))
        points = reference_points(stored_points, pose_xyz, goal_xyz)
        if not points:
            _latch_route_error('E_TRAV_ROUTE_MISSING')
            return
        if traversability_view is not None:
            gate = _dynamic_error(pose, goal, stored_points)
            if gate:
                _latch_route_error(gate)
                return
        with lock:
            state['route_error'] = None
        stamp = rospy.Time.now()
        path = Path()
        path.header.frame_id = frame
        path.header.stamp = stamp
        for x, y, z in points:
            item = PoseStamped()
            item.header = path.header
            item.pose.position.x, item.pose.position.y, item.pose.position.z = x, y, z
            item.pose.orientation.w = 1.0
            path.poses.append(item)
        initial_path_pub.publish(path)

    def publish_trajectory(reason):
        with lock:
            pose = state['pose']
            goal = state['goal']
            stored = state['path']
        if pose is None:
            return
        now = rospy.Time.now().to_sec()
        points = []
        if stored is not None and len(stored.poses) >= 2:
            for item in stored.poses:
                p = item.pose.position
                points.append([p.x, p.y, p.z, now])
        else:
            return
        trajectory_pub.publish(String(data=json.dumps({
            'map_version': 1, 'reason': reason, 'trajectory': points}, ensure_ascii=False)))

    def on_pose(msg):
        with lock:
            state['pose'] = msg
        odom = Odometry()
        odom.header.frame_id = frame
        odom.header.stamp = msg.header.stamp or rospy.Time.now()
        odom.child_frame_id = 'base_link'
        odom.pose.pose = msg.pose
        odom_pub.publish(odom)

    def on_localization(msg):
        with lock:
            state['localization_ok'] = bool(msg.data)

    def on_cloud(msg):
        now = time.monotonic()
        with lock:
            if now - state['last_cloud'] < cloud_period:
                return
            state['last_cloud'] = now
        target = frame
        src = msg.header.frame_id or target
        if src == target:
            cloud_pub.publish(msg)
            return
        try:
            tf = tf_buffer.lookup_transform(target, src, rospy.Time(0), rospy.Duration(0.05))
        except TransformException as error:
            rospy.logwarn_throttle(5.0, 'scan_local_bridge cloud TF unavailable: %s', error)
            return
        t = tf.transform.translation
        q = tf.transform.rotation
        raw = list(point_cloud2.read_points(msg, skip_nans=True, field_names=('x', 'y', 'z')))
        raw = raw[::cloud_stride]
        pts = transform_points(raw, (t.x, t.y, t.z), (q.x, q.y, q.z, q.w))
        header = msg.header
        header.frame_id = target
        cloud_pub.publish(point_cloud2.create_cloud_xyz32(header, pts))

    def on_map(msg):
        if traversability_view is None:
            return
        try:
            raw = json.loads(msg.data)
            value = raw.get('map', raw) if isinstance(raw, dict) else raw
            map_v1, _live = _load_view_module()
            map_v1.verify_view_for_map(traversability_view, value)
        except Exception as error:  # noqa: BLE001
            with lock:
                state['view_map_ok'] = False
            _latch_route_error(getattr(error, 'code', 'E_TRAV_MAP_MISMATCH'))
            return
        with lock:
            state['view_map_ok'] = True
        if state['goal'] is not None:
            publish_reference()

    def on_live_observation(msg):
        if traversability_view is None:
            return
        try:
            _, live = _load_view_module()
            raw = json.loads(msg.data)
            evaluation = live.evaluate_live(traversability_view, raw, now=rospy.get_time())
        except Exception as error:  # noqa: BLE001
            with lock:
                state['live_evaluation'] = {
                    'status': 'hold',
                    'reason': getattr(error, 'code', 'E_TRAV_LIVE_INVALID')}
            return
        with lock:
            state['live_evaluation'] = evaluation

    def on_global_path(msg):
        with lock:
            state['path'] = msg
            state['route_error'] = None
            has_goal = state['goal'] is not None
        if has_goal:
            publish_reference()

    def on_goal(msg):
        with lock:
            state['goal'] = msg
            state['arrived'] = False
            state['cancelled'] = False
        if traversability_view is not None:
            gate = _dynamic_error(None, msg, [])
            if gate:
                _latch_route_error(gate)
                return
        scan_goal = PoseStamped()
        scan_goal.header.frame_id = frame
        scan_goal.header.stamp = msg.header.stamp or rospy.Time.now()
        scan_goal.pose = msg.pose
        scan_goal_pub.publish(scan_goal)
        publish_reference()
        with lock:
            route_ok = state['route_error'] is None
        if not route_ok:
            return
        publish_trajectory('tracking')
        status_pub.publish(String(data=json.dumps({
            'stop': False, 'reason': 'track', 'map_version': 1}, ensure_ascii=False)))

    def on_arrived(msg):
        if not msg.data:
            return
        with lock:
            state['arrived'] = True
        zero = TwistStamped()
        zero.header.frame_id = frame
        zero.header.stamp = rospy.Time.now()
        cmd_pub.publish(zero)
        if twist_pub is not None:
            twist_pub.publish(Twist())
        publish_trajectory('arrived')
        status_pub.publish(String(data=json.dumps({
            'stop': True, 'reason': 'arrived', 'map_version': 1}, ensure_ascii=False)))

    def on_scan_cmd(msg):
        with lock:
            pose = state['pose']
            goal = state['goal']
            arrived = state['arrived']
            cancelled = state['cancelled']
            localization_ok = state['localization_ok']
            route_error = state['route_error']
            route_ok = route_error is None and state['path'] is not None \
                and len(state['path'].poses) >= 2
            stored_points = _stored_points()
            dynamic_error = _dynamic_error(pose, goal, stored_points) \
                if route_ok else None
        if dynamic_error:
            route_ok = False
        elif not route_ok and route_error:
            dynamic_error = route_error
        yaw = 0.0
        if pose is not None:
            q = pose.pose.orientation
            yaw = yaw_from_quat(q.x, q.y, q.z, q.w)
        vx, vy = command_velocity(msg.linear.x, msg.linear.y, yaw, arrived, localization_ok,
                                  cancelled, route_ok=route_ok)
        stop = bool(arrived or cancelled or not route_ok)
        reason = ('cancel' if cancelled else ('arrived' if arrived else
                  (dynamic_error or 'E_TRAV_ROUTE_MISSING' if not route_ok else 'track')))
        out = TwistStamped()
        out.header.frame_id = frame
        out.header.stamp = rospy.Time.now()
        out.twist.linear.x, out.twist.linear.y, out.twist.linear.z = vx, vy, 0.0
        out.twist.angular.z = 0.0
        cmd_pub.publish(out)
        if twist_pub is not None:
            tw = Twist()
            tw.linear.x, tw.linear.y, tw.linear.z = vx, vy, 0.0
            twist_pub.publish(tw)
        status_pub.publish(String(data=json.dumps({
            'stop': stop, 'reason': reason,
            'map_version': 1, 'velocity': [vx, vy, 0.0]}, ensure_ascii=False)))

    def on_cancel(msg):
        with lock:
            state['cancelled'] = True
        out = TwistStamped()
        out.header.frame_id = frame
        out.header.stamp = rospy.Time.now()
        cmd_pub.publish(out)
        if twist_pub is not None:
            twist_pub.publish(Twist())
        cancel_ack_pub.publish(msg)
        status_pub.publish(String(data=json.dumps({
            'stop': True, 'reason': 'cancel', 'map_version': 1}, ensure_ascii=False)))

    rospy.Subscriber(pose_topic, PoseStamped, on_pose, queue_size=20)
    rospy.Subscriber(localization_topic, Bool, on_localization, queue_size=5)
    rospy.Subscriber(cloud_topic, PointCloud2, on_cloud, queue_size=2)
    rospy.Subscriber(global_path_topic, Path, on_global_path, queue_size=2)
    rospy.Subscriber(goal_topic, PoseStamped, on_goal, queue_size=5)
    rospy.Subscriber(scan_cmd_topic, Twist, on_scan_cmd, queue_size=20)
    rospy.Subscriber(arrived_topic, Bool, on_arrived, queue_size=5)
    rospy.Subscriber(cancel_topic, String, on_cancel, queue_size=5)
    if traversability_view is not None:
        rospy.Subscriber(map_topic, String, on_map, queue_size=1)
    if require_live:
        rospy.Subscriber(str(rospy.get_param('~live_observation_topic',
                                             '/nav/local/terrain_observation')),
                         String, on_live_observation, queue_size=1)
    rospy.loginfo('scan_local_bridge up: frame=%s pose=%s cloud=%s', frame, pose_topic, cloud_topic)
    rospy.spin()


if __name__ == '__main__':
    main()
