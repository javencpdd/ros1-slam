#!/usr/bin/env python3
"""scan_bt_bridge.py — SCAN ↔ v8/BT contract adapter (translate only, never plan).

SCAN owns planning/tracking; the v8 behavior tree owns goal sequencing.  The
BT's planner contract is `/global_path` + `/global_path/status` and its arrival
contract can be an external Bool.  This node maps SCAN onto those:

  /planning/bspline (scan_planner/Bspline) → /global_path (nav_msgs/Path)
                                           → /global_path/status (JSON ok/points)
  /scan_planner/goal (PoseStamped)         → status E_PLAN_RUNNING + arrival False
  /robot/scan/arrived (Bool)               → /nav/bt/arrived (Bool)
  /LIO/odom_vehicle (Odometry)             → /nav/local/pose (PoseStamped, optional)

The B-spline is sampled with the same de Boor rule as
`verify/p2_goal_plan.py` (degree inferred from the knot vector, never trusted
from `order`).  Arrival is SCAN's own monitor signal (`scan_arrival_monitor`),
not the B-spline end point: the planner adjusts its end point away from the
requested goal, so the trajectory end cannot prove arrival.
"""
import json

import rospy
from geometry_msgs.msg import PoseStamped, Twist
from nav_msgs.msg import Odometry, Path
from std_msgs.msg import Bool, String

from scan_planner.msg import Bspline


def de_boor(t, ctrl, knots):
    """De Boor evaluation of a 2D B-spline; degree inferred from the knots."""
    n = len(ctrl)
    if n == 0 or len(knots) < 3:
        return None
    p = len(knots) - n - 1
    if p < 1 or n < p + 1 or len(knots) < n + p + 1:
        return None
    lo, hi = knots[p], knots[n]
    if hi <= lo or not (lo - 1e-9 <= t <= hi + 1e-9):
        return None
    if t >= hi - 1e-12:
        i = n - 1
    else:
        i = p
        while i < n - 1 and not (knots[i] <= t < knots[i + 1]):
            i += 1
    d = [[float(ctrl[i - p + j][0]), float(ctrl[i - p + j][1])] for j in range(p + 1)]
    for r in range(1, p + 1):
        for j in range(p, r - 1, -1):
            left, right = knots[i - p + j], knots[i + 1 + j - r]
            den = right - left
            a = 0.0 if abs(den) < 1e-12 else (t - left) / den
            a = min(max(a, 0.0), 1.0)
            d[j] = [(1 - a) * d[j - 1][0] + a * d[j][0],
                    (1 - a) * d[j - 1][1] + a * d[j][1]]
    return d[p]


def sample_bspline(bs, samples=120):
    """Sample a scan_planner/Bspline into [(x, y), ...]; [] when malformed."""
    ctrl = [(q.x, q.y) for q in bs.pos_pts]
    knots = list(bs.knots)
    n = len(ctrl)
    if n == 0 or len(knots) < 3:
        return []
    p = len(knots) - n - 1
    if p < 1 or n < p + 1 or len(knots) < n + p + 1:
        return []
    lo, hi = knots[p], knots[n]
    if hi <= lo:
        return []
    count = max(2, int(samples))
    step = (hi - lo) / (count - 1)
    points = []
    for k in range(count):
        q = de_boor(lo + step * k, ctrl, knots)
        if q is not None:
            points.append(q)
    return points


def path_message(points, frame, stamp):
    message = Path()
    message.header.frame_id = frame
    message.header.stamp = stamp
    for x, y in points:
        pose = PoseStamped()
        pose.header = message.header
        pose.pose.position.x = x
        pose.pose.position.y = y
        pose.pose.orientation.w = 1.0
        message.poses.append(pose)
    return message


def is_hover_goal(goal_xy, hover_xy, tol=1e-3):
    """桥自发的悬停目标（取消时当前位姿）与真正的新任务区分。"""
    if not goal_xy or not hover_xy:
        return False
    return abs(goal_xy[0] - hover_xy[0]) <= tol and abs(goal_xy[1] - hover_xy[1]) <= tol


def cancel_sequence(text):
    try:
        return int((text or '').split(':', 1)[0])
    except ValueError:
        return 0


def status_message(ok, points=0):
    if ok:
        return String(data=json.dumps({'ok': True, 'points': int(points)}))
    return String(data=json.dumps({'ok': False, 'reason': 'E_PLAN_RUNNING'}))


def main():
    rospy.init_node('scan_bt_bridge')
    bspline_topic = rospy.get_param('~bspline_topic', '/planning/bspline')
    goal_topic = rospy.get_param('~goal_topic', '/scan_planner/goal')
    arrived_topic = rospy.get_param('~arrived_topic', '/robot/scan/arrived')
    bt_arrived_topic = rospy.get_param('~bt_arrived_topic', '/nav/bt/arrived')
    path_topic = rospy.get_param('~path_topic', '/global_path')
    # REFERENCE_PATH 模式（navi_mode=3）：FSM 订阅 /initial_path、不走 A*。
    # 斜坡上 A* 的起点格不可用（2026-11-12 实测），参考路径模式仍走 SCAN 的
    # 局部优化/重规划；由本桥按 BT 的 goal 生成一条直线参考路径。
    reference_path_topic = rospy.get_param('~reference_path_topic', '/initial_path')
    publish_reference = bool(rospy.get_param('~publish_reference_path', False))
    reference_step = float(rospy.get_param('~reference_step', 0.25))
    status_topic = rospy.get_param('~path_status_topic', '/global_path/status')
    pose_in_topic = rospy.get_param('~pose_in_topic', '/LIO/odom_vehicle')
    pose_out_topic = rospy.get_param('~pose_out_topic', '/nav/local/pose')
    cancel_topic = rospy.get_param('~cancel_topic', '/nav/bt/cancel')
    cancel_ack_topic = rospy.get_param('~cancel_ack_topic', '/nav/local/cancel_ack')
    cancel_cmd_topic = rospy.get_param('~cancel_cmd_topic', '/robot/safety/cancel_cmd_vel')
    cancel_cmd_rate = float(rospy.get_param('~cancel_cmd_rate', 20.0))
    frame = rospy.get_param('~frame', 'camera_init')
    samples = int(rospy.get_param('~samples', 120))

    path_pub = rospy.Publisher(path_topic, Path, queue_size=1, latch=True)
    ref_pub = rospy.Publisher(reference_path_topic, Path, queue_size=1, latch=True) if publish_reference else None
    status_pub = rospy.Publisher(status_topic, String, queue_size=1, latch=True)
    arrived_pub = rospy.Publisher(bt_arrived_topic, Bool, queue_size=1, latch=True)
    cancel_ack_pub = rospy.Publisher(cancel_ack_topic, String, queue_size=1)
    cancel_cmd_pub = rospy.Publisher(cancel_cmd_topic, Twist, queue_size=10)

    def publish_reference(message):
        if ref_pub is None or state.get('odom') is None:
            return
        gx, gy = message.pose.position.x, message.pose.position.y
        ox, oy = state['odom']
        dx, dy = gx - ox, gy - oy
        dist = (dx * dx + dy * dy) ** 0.5
        count = max(2, int(dist / max(0.05, reference_step)) + 1)
        path = Path()
        path.header.frame_id = message.header.frame_id or 'camera_init'
        path.header.stamp = rospy.Time.now()
        for k in range(count):
            frac = float(k) / (count - 1)
            pose = PoseStamped()
            pose.header = path.header
            pose.pose.position.x = ox + dx * frac
            pose.pose.position.y = oy + dy * frac
            pose.pose.orientation.w = 1.0
            path.poses.append(pose)
        ref_pub.publish(path)
        rospy.loginfo('reference path -> %s: %d pts, %.2fm', reference_path_topic, count, dist)

    def on_goal(message):
        gx, gy = message.pose.position.x, message.pose.position.y
        if state.get('cancelled') and is_hover_goal((gx, gy), state.get('hover_goal')):
            rospy.loginfo('hover goal observed at (%.3f, %.3f): cancel latch kept', gx, gy)
            return
        # A new request resets plan readiness and the previous arrival latch.
        state['cancelled'] = False
        state['hover_goal'] = None
        status_pub.publish(status_message(False))
        arrived_pub.publish(Bool(data=False))
        rospy.loginfo('SCAN goal observed: path status reset to E_PLAN_RUNNING')
        if publish_reference:
            publish_reference(message)

    def on_bspline(message):
        if state.get('cancelled'):
            return
        points = sample_bspline(message, samples)
        if len(points) < 2:
            rospy.logwarn_throttle(5.0, 'bspline with %d sampled points ignored', len(points))
            return
        path_pub.publish(path_message(points, frame, rospy.Time.now()))
        status_pub.publish(status_message(True, len(points)))
        rospy.loginfo_throttle(5.0, 'bspline -> %s: %d points', path_topic, len(points))

    def on_arrived(message):
        if state.get('cancelled'):
            return
        arrived_pub.publish(Bool(data=message.data))
        rospy.loginfo('SCAN arrival=%s', message.data)

    def publish_cancel_zero(_event):
        if state.get('cancelled'):
            cancel_cmd_pub.publish(Twist())

    def on_cancel(message):
        seq = cancel_sequence(message.data)
        state['cancelled'] = True
        arrived_pub.publish(Bool(data=False))
        status_pub.publish(status_message(False))
        if state.get('odom') is not None:
            state['hover_goal'] = (state['odom'][0], state['odom'][1])
            goal = PoseStamped()
            goal.header.frame_id = frame
            goal.header.stamp = rospy.Time.now()
            goal.pose.position.x = state['odom'][0]
            goal.pose.position.y = state['odom'][1]
            goal.pose.orientation.w = 1.0
            goal_pub.publish(goal)
        cancel_cmd_pub.publish(Twist())
        cancel_ack_pub.publish(String(data='%d:cancelled' % seq))
        rospy.loginfo('SCAN cancel observed: seq=%d, hover goal published, cancel zero on %s',
                      seq, cancel_cmd_topic)

    def on_pose(message):
        p = message.pose.pose.position
        state['odom'] = (p.x, p.y)
        if not pose_out_topic:
            return
        pose = PoseStamped()
        pose.header = message.header
        pose.pose = message.pose.pose
        pose_pub.publish(pose)

    pose_pub = rospy.Publisher(pose_out_topic, PoseStamped, queue_size=1) if pose_out_topic else None
    goal_pub = rospy.Publisher(goal_topic, PoseStamped, queue_size=1)
    rospy.Subscriber(bspline_topic, Bspline, on_bspline, queue_size=5)
    rospy.Subscriber(goal_topic, PoseStamped, on_goal, queue_size=5)
    rospy.Subscriber(arrived_topic, Bool, on_arrived, queue_size=5)
    rospy.Subscriber(cancel_topic, String, on_cancel, queue_size=5)
    if pose_pub is not None:
        rospy.Subscriber(pose_in_topic, Odometry, on_pose, queue_size=5)

    state = {'odom': None, 'cancelled': False, 'hover_goal': None}
    cancel_timer = rospy.Timer(rospy.Duration(1.0 / max(1.0, cancel_cmd_rate)),
                               publish_cancel_zero)
    status_pub.publish(status_message(False))
    rospy.loginfo('scan_bt_bridge up: bspline=%s path=%s status=%s arrived=%s->%s pose=%s->%s cancel=%s->%s cancel_cmd=%s@%.0fHz',
                  bspline_topic, path_topic, status_topic, arrived_topic,
                  bt_arrived_topic, pose_in_topic, pose_out_topic, cancel_topic, cancel_ack_topic,
                  cancel_cmd_topic, cancel_cmd_rate)
    rospy.spin()


if __name__ == '__main__':
    main()
