#!/usr/bin/env python3
"""scan_cancel_probe.py — SCAN 链运动中取消：停稳按 SCAN/GT 自身读数判定（双口径）。

链路由 v_scan_bt.sh 预起（m2_gazebo → m2_mapping → 60_safety → 70_scan →
scan_bt_nav）。本探针只发 /nav/bt/goal 与 /nav/bt/cancel，并只读 odom/cmd/GT。

同一次运行按两套**测量口径**各出一份读数（阈值 5 s / 0.01 m 一字未改）：
  旧口径（历史可比）：运动前置＝/LIO/odom_vehicle 位移；归零＝|linear.x|；
  新口径（主理人 2026-12-08 授权修正测量，T-20261208-45）：
      运动前置＝/sim/odom_gt 位移；归零＝hypot(linear.x, linear.y) 且 |angular.z|；
      停稳窗位移均取 GT 独立读数。
JSON 同时带 legacy_* 与 new_* 字段；退出码按新口径（INVALID 优先）。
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
W_EPS = 1e-3


def main():
    rospy.init_node('scan_cancel_probe', anonymous=True)
    trace = trace_from_env(os.environ)
    if trace is not None:
        trace_attach(trace)
    s = {'bt': None, 'odom': None, 'gt': None, 'v': None, 'vf': None,
         'w': None, 'ack': None, 'gt0': None}

    def bt_cb(m):
        try:
            s['bt'] = json.loads(m.data)
        except ValueError:
            pass
        if trace is not None:
            trace.record('/nav/bt/status', rospy.Time.now().to_sec(), data=m.data)

    def odom_cb(m):
        p = m.pose.pose.position
        s['odom'] = (p.x, p.y)
        if trace is not None:
            trace.record('/LIO/odom_vehicle', rospy.Time.now().to_sec(),
                         stamp=m.header.stamp.to_sec(), x=p.x, y=p.y)

    def gt_cb(m):
        p = m.pose.pose.position
        s['gt'] = (p.x, p.y)
        if s['gt0'] is None:
            s['gt0'] = (p.x, p.y)
        if trace is not None:
            trace.record('/sim/odom_gt', rospy.Time.now().to_sec(),
                         stamp=m.header.stamp.to_sec(), x=p.x, y=p.y)

    def cmd_cb(m):
        vx, vy = float(m.linear.x), float(m.linear.y)
        s['v'] = vx
        s['vf'] = math.hypot(vx, vy)
        s['w'] = float(m.angular.z)
        if trace is not None:
            trace.record('/cmd_vel', rospy.Time.now().to_sec(),
                         vx=vx, wz=float(m.angular.z))

    def ack_cb(m):
        s['ack'] = m.data
        if trace is not None:
            trace.record('/nav/local/cancel_ack', rospy.Time.now().to_sec(), data=m.data)

    rospy.Subscriber('/nav/bt/status', String, bt_cb, queue_size=5)
    rospy.Subscriber('/LIO/odom_vehicle', Odometry, odom_cb, queue_size=5)
    rospy.Subscriber('/sim/odom_gt', Odometry, gt_cb, queue_size=5)
    rospy.Subscriber('/cmd_vel', Twist, cmd_cb, queue_size=200)
    rospy.Subscriber('/nav/local/cancel_ack', String, ack_cb, queue_size=5)
    goal_pub = rospy.Publisher('/nav/bt/goal', PoseStamped, queue_size=1)
    cancel_pub = rospy.Publisher('/nav/bt/cancel', String, queue_size=1)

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
        trace.record('/nav/bt/goal', rospy.Time.now().to_sec(), x=GOAL[0], y=GOAL[1])

    t_goal = time.monotonic()
    gt_moved = False
    while time.monotonic() - t_goal < 120.0 and not rospy.is_shutdown():
        if (s['gt'] and s['gt0']
                and math.hypot(s['gt'][0] - s['gt0'][0],
                               s['gt'][1] - s['gt0'][1]) > MOVE_MIN):
            gt_moved = True
            break
        time.sleep(0.2)
    if not gt_moved:
        if trace is not None:
            trace.record('verdict', rospy.Time.now().to_sec(), data='INVALID:gt_never_moved')
            trace.close()
        print(json.dumps({'verdict': 'INVALID',
                          'reason': 'GT never moved before cancel (运动前置按新口径)'}))
        return 9

    lio_disp_cancel = 0.0
    if s['odom']:
        lio_disp_cancel = math.hypot(s['odom'][0] - origin[0], s['odom'][1] - origin[1])
    gt_disp_cancel = 0.0
    if s['gt'] and s['gt0']:
        gt_disp_cancel = math.hypot(s['gt'][0] - s['gt0'][0], s['gt'][1] - s['gt0'][1])

    t_cancel = time.monotonic()
    cancel_pub.publish(String(data='1:current:operator'))
    if trace is not None:
        trace.record('/nav/bt/cancel', rospy.Time.now().to_sec(), data='1:current:operator')

    stop_old = None
    stop_new = None
    while time.monotonic() - t_cancel < STOP_DEADLINE + 2.0 and not rospy.is_shutdown():
        if (stop_old is None and s['v'] is not None and abs(s['v']) <= V_EPS):
            stop_old = time.monotonic()
        if (stop_new is None and s['vf'] is not None and s['vf'] <= V_EPS
                and s['w'] is not None and abs(s['w']) <= W_EPS):
            stop_new = time.monotonic()
        if stop_old is not None and stop_new is not None:
            break
        time.sleep(0.1)

    def measure_still(stop_t):
        time.sleep(max(0.0, stop_t + 0.2 - time.monotonic()))
        gt0 = s['gt']
        t_still = time.monotonic()
        max_disp = 0.0
        while time.monotonic() - t_still < STILL_WINDOW:
            if s['gt'] and gt0:
                max_disp = max(max_disp, math.hypot(s['gt'][0] - gt0[0],
                                                    s['gt'][1] - gt0[1]))
            time.sleep(0.1)
        return max_disp

    res = {
        'cancel_ack': s['ack'],
        'ack_note': 'SCAN 链未有取消 ACK 消费者；缺失按行为缺口登记',
        'bt_outcome': (s['bt'] or {}).get('outcome'),
        'goal': list(GOAL),
        'move_precondition': {'lio_moved': lio_disp_cancel > MOVE_MIN,
                              'lio_disp_at_cancel_m': round(lio_disp_cancel, 4),
                              'gt_moved': gt_moved,
                              'gt_disp_at_cancel_m': round(gt_disp_cancel, 4)},
    }

    if stop_old is None:
        legacy_ok = False
        legacy = {'verdict': 'FAIL', 'reason': 'cmd never zero after cancel'}
    else:
        legacy_disp = measure_still(stop_old)
        legacy_ok = (lio_disp_cancel > MOVE_MIN
                     and (stop_old - t_cancel <= STOP_DEADLINE)
                     and legacy_disp <= STILL_TOL)
        legacy = {'verdict': ('INVALID' if lio_disp_cancel <= MOVE_MIN
                              else ('PASS' if legacy_ok else 'FAIL')),
                  'cancel_to_zero_s': round(stop_old - t_cancel, 3),
                  'still_disp_m': round(legacy_disp, 4)}

    if stop_new is None:
        new_ok = False
        new = {'verdict': 'FAIL', 'reason': 'full speed never zero after cancel'}
    else:
        new_disp = measure_still(stop_new)
        new_ok = (gt_moved and (stop_new - t_cancel <= STOP_DEADLINE)
                  and new_disp <= STILL_TOL)
        new = {'verdict': 'PASS' if new_ok else 'FAIL',
               'cancel_to_zero_s': round(stop_new - t_cancel, 3),
               'still_disp_m': round(new_disp, 4)}

    if not gt_moved:
        verdict = 'INVALID'
    else:
        verdict = 'PASS' if (legacy_ok and new_ok) else 'FAIL'
    res.update(legacy)
    res.update({'verdict_legacy': legacy.get('verdict'),
                        'cancel_to_zero_legacy_s': legacy.get('cancel_to_zero_s'),
                        'still_disp_legacy_m': legacy.get('still_disp_m'),
                        'verdict_new': new.get('verdict'),
                        'cancel_to_zero_new_s': new.get('cancel_to_zero_s'),
                        'still_disp_new_m': new.get('still_disp_m'),
                        'verdict': verdict})
    if trace is not None:
        trace.record('verdict', rospy.Time.now().to_sec(), data=verdict,
                     vx=res.get('cancel_to_zero_new_s'), x=res.get('still_disp_new_m'))
        trace.close()
    print(json.dumps(res, ensure_ascii=False))
    if verdict == 'INVALID':
        return 9
    return 0 if verdict == 'PASS' else 1


if __name__ == '__main__':
    sys.exit(main())