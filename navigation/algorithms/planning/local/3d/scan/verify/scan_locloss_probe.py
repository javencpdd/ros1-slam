#!/usr/bin/env python3
"""scan_locloss_probe.py — SCAN 链运动中定位丢失：撤权与停车按 GT/命令读数判定。

运动中 kill 当前 LIO 节点（默认 /super_lio_online；兼容 /faster_lio_online），观察 Safety 是否撤权并归零：
  - 取消前确有运动（/LIO/odom_vehicle 位移 > MOVE_MIN）
  - kill 后 5 s 内 /cmd_vel 归零
  - 归零后 5 s 内 GT 位移 <= 0.01 m
Exit: 0 PASS, 1 FAIL, 9 INVALID。
"""
import json
import math
import os
import subprocess
import sys
import time

import rospy
from geometry_msgs.msg import PoseStamped
from nav_msgs.msg import Odometry
from geometry_msgs.msg import Twist

GOAL = (-0.474, 3.598)
MOVE_MIN = 0.25
STOP_DEADLINE = 5.0
STILL_WINDOW = 5.0
STILL_TOL = 0.01
V_EPS = 1e-3


def main():
    rospy.init_node('scan_locloss_probe', anonymous=True)
    s = {'odom': None, 'gt': None, 'v': None}

    def odom_cb(m):
        p = m.pose.pose.position
        s['odom'] = (p.x, p.y)

    def gt_cb(m):
        p = m.pose.pose.position
        s['gt'] = (p.x, p.y)

    def cmd_cb(m):
        s['v'] = float(m.linear.x)

    rospy.Subscriber('/LIO/odom_vehicle', Odometry, odom_cb, queue_size=5)
    rospy.Subscriber('/sim/odom_gt', Odometry, gt_cb, queue_size=5)
    rospy.Subscriber('/cmd_vel', Twist, cmd_cb, queue_size=200)
    goal_pub = rospy.Publisher('/nav/bt/goal', PoseStamped, queue_size=1)

    deadline = time.monotonic() + 60.0
    while time.monotonic() < deadline and s['odom'] is None:
        time.sleep(0.2)
    if s['odom'] is None:
        print(json.dumps({'verdict': 'INVALID', 'reason': 'no odom'}))
        return 9
    origin = s['odom']

    time.sleep(float(os.environ.get('SCAN_GOAL_WARMUP', '0')))
    goal = PoseStamped()
    goal.header.frame_id = 'world'
    goal.pose.position.x, goal.pose.position.y = GOAL
    goal.pose.orientation.w = 1.0
    goal_pub.publish(goal)

    t_goal = time.monotonic()
    moved = False
    while time.monotonic() - t_goal < 120.0 and not rospy.is_shutdown():
        if s['odom'] and math.hypot(s['odom'][0] - origin[0],
                                    s['odom'][1] - origin[1]) > MOVE_MIN:
            moved = True
            break
        time.sleep(0.2)
    if not moved:
        print(json.dumps({'verdict': 'INVALID', 'reason': 'SCAN never moved before kill'}))
        return 9

    t_kill = time.monotonic()
    for node in ('/super_lio_online', '/faster_lio_online'):
        subprocess.run(['rosnode', 'kill', node], capture_output=True, timeout=20)
    stop_at = None
    while time.monotonic() - t_kill < STOP_DEADLINE + 2.0 and not rospy.is_shutdown():
        if s['v'] is not None and abs(s['v']) <= V_EPS:
            stop_at = time.monotonic()
            break
        time.sleep(0.1)
    if stop_at is None:
        print(json.dumps({'verdict': 'FAIL', 'reason': 'cmd never zero after LIO loss'}))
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

    ok = (stop_at - t_kill <= STOP_DEADLINE) and max_disp <= STILL_TOL
    print(json.dumps({
        'verdict': 'PASS' if ok else 'FAIL',
        'kill_to_zero_s': round(stop_at - t_kill, 3),
        'still_disp_m': round(max_disp, 4),
        'goal': list(GOAL),
    }, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())