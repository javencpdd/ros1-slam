#!/usr/bin/env python3
"""scan_cancel_probe.py — SCAN 链运动中取消：停稳按 SCAN/GT 自身读数判定。

链路由 v_scan_bt.sh 预起（m2_gazebo → m2_mapping → 60_safety → 70_scan →
scan_bt_nav）。本探针只发 /v8/bt/goal 与 /v8/bt/cancel，并只读 odom/cmd/GT。

判据（SCAN 自身读数）：
  - 取消前确有运动（/LIO/odom_vehicle 位移 > MOVE_MIN）
  - 取消后 5 s 内 /cmd_vel 线速度归零（|v| <= V_EPS）
  - 归零后持续 5 s 位移 <= 0.01 m（GT /sim/odom_gt）
  - 记录 cancel_ack（缺失即登记为行为缺口，不伪造）
Exit: 0 PASS, 1 FAIL, 9 INVALID。
"""
import json
import math
import os
import sys
import time

import rospy
from geometry_msgs.msg import PoseStamped
from nav_msgs.msg import Odometry
from geometry_msgs.msg import Twist
from std_msgs.msg import String

from scan_cancel_trace import attach as trace_attach, from_env as trace_from_env

GOAL = (-0.474, 3.598)
MOVE_MIN = 0.25
STOP_DEADLINE = 5.0
STILL_WINDOW = 5.0
STILL_TOL = 0.01
V_EPS = 1e-3


def main():
    rospy.init_node('scan_cancel_probe', anonymous=True)
    trace = trace_from_env(os.environ)
    if trace is not None:
        trace_attach(trace)
    s = {'bt': None, 'odom': None, 'gt': None, 'v': None, 'ack': None}

    def bt_cb(m):
        try:
            s['bt'] = json.loads(m.data)
        except ValueError:
            pass
        if trace is not None:
            trace.record('/v8/bt/status', rospy.Time.now().to_sec(), data=m.data)

    def odom_cb(m):
        p = m.pose.pose.position
        s['odom'] = (p.x, p.y)
        if trace is not None:
            trace.record('/LIO/odom_vehicle', rospy.Time.now().to_sec(),
                         stamp=m.header.stamp.to_sec(), x=p.x, y=p.y)

    def gt_cb(m):
        p = m.pose.pose.position
        s['gt'] = (p.x, p.y)
        if trace is not None:
            trace.record('/sim/odom_gt', rospy.Time.now().to_sec(),
                         stamp=m.header.stamp.to_sec(), x=p.x, y=p.y)

    def cmd_cb(m):
        s['v'] = float(m.linear.x)
        if trace is not None:
            trace.record('/cmd_vel', rospy.Time.now().to_sec(),
                         vx=float(m.linear.x), wz=float(m.angular.z))

    def ack_cb(m):
        s['ack'] = m.data
        if trace is not None:
            trace.record('/v8/local/cancel_ack', rospy.Time.now().to_sec(), data=m.data)

    rospy.Subscriber('/v8/bt/status', String, bt_cb, queue_size=5)
    rospy.Subscriber('/LIO/odom_vehicle', Odometry, odom_cb, queue_size=5)
    rospy.Subscriber('/sim/odom_gt', Odometry, gt_cb, queue_size=5)
    rospy.Subscriber('/cmd_vel', Twist, cmd_cb, queue_size=200)
    rospy.Subscriber('/v8/local/cancel_ack', String, ack_cb, queue_size=5)
    goal_pub = rospy.Publisher('/v8/bt/goal', PoseStamped, queue_size=1)
    cancel_pub = rospy.Publisher('/v8/bt/cancel', String, queue_size=1)

    deadline = time.monotonic() + 60.0
    while time.monotonic() < deadline and s['odom'] is None:
        time.sleep(0.2)
    if s['odom'] is None:
        if trace is not None:
            trace.record('verdict', rospy.Time.now().to_sec(), data='INVALID:no_odom')
            trace.close()
        print(json.dumps({'verdict': 'INVALID', 'reason': 'no odom'}))
        return 9
    origin = s['odom']

    time.sleep(float(os.environ.get('SCAN_GOAL_WARMUP', '0')))
    goal = PoseStamped()
    goal.header.frame_id = 'world'
    goal.pose.position.x, goal.pose.position.y = GOAL
    goal.pose.orientation.w = 1.0
    goal_pub.publish(goal)
    if trace is not None:
        trace.record('/v8/bt/goal', rospy.Time.now().to_sec(), x=GOAL[0], y=GOAL[1])

    t_goal = time.monotonic()
    moved = False
    while time.monotonic() - t_goal < 120.0 and not rospy.is_shutdown():
        if s['odom'] and math.hypot(s['odom'][0] - origin[0],
                                    s['odom'][1] - origin[1]) > MOVE_MIN:
            moved = True
            break
        time.sleep(0.2)
    if not moved:
        if trace is not None:
            trace.record('verdict', rospy.Time.now().to_sec(), data='INVALID:never_moved')
            trace.close()
        print(json.dumps({'verdict': 'INVALID', 'reason': 'SCAN never moved before cancel'}))
        return 9

    t_cancel = time.monotonic()
    cancel_pub.publish(String(data='1:current:operator'))
    if trace is not None:
        trace.record('/v8/bt/cancel', rospy.Time.now().to_sec(), data='1:current:operator')
    stop_at = None
    while time.monotonic() - t_cancel < STOP_DEADLINE + 2.0 and not rospy.is_shutdown():
        if s['v'] is not None and abs(s['v']) <= V_EPS:
            stop_at = time.monotonic()
            break
        time.sleep(0.1)

    if stop_at is None:
        if trace is not None:
            trace.record('verdict', rospy.Time.now().to_sec(), data='FAIL:cmd_never_zero')
            trace.close()
        print(json.dumps({'verdict': 'FAIL', 'reason': 'cmd never zero after cancel',
                          'cancel_ack': s['ack']}, ensure_ascii=False))
        return 1

    time.sleep(max(0.0, stop_at + 0.2 - time.monotonic()))
    gt0 = s['gt']
    t_still = time.monotonic()
    max_disp = 0.0
    while time.monotonic() - t_still < STILL_WINDOW:
        if s['gt'] and gt0:
            max_disp = max(max_disp, math.hypot(s['gt'][0] - gt0[0],
                                                s['gt'][1] - gt0[1]))
        time.sleep(0.1)

    ok = (stop_at - t_cancel <= STOP_DEADLINE) and max_disp <= STILL_TOL
    if trace is not None:
        trace.record('verdict', rospy.Time.now().to_sec(),
                     data='PASS' if ok else 'FAIL',
                     vx=round(stop_at - t_cancel, 3), x=round(max_disp, 4))
        trace.close()
    print(json.dumps({
        'verdict': 'PASS' if ok else 'FAIL',
        'cancel_to_zero_s': round(stop_at - t_cancel, 3),
        'still_disp_m': round(max_disp, 4),
        'cancel_ack': s['ack'],
        'ack_note': 'SCAN 链未有取消 ACK 消费者；缺失按行为缺口登记',
        'bt_outcome': (s['bt'] or {}).get('outcome'),
        'goal': list(GOAL),
    }, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())