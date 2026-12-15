#!/usr/bin/env python3
"""Wait for a navigation case to reach its terminal condition.

Modes
  loc     : wait until localization_status.navigation_allowed is true and fresh.
  arrival : wait until BT reports outcome=reached (or arrival_signal), then keep
            sampling GT for --settle-s and report terminal speed / distance.

Install-only; emits one JSON line and a --out file when requested.
"""
import argparse
import json
import math
import time

import rospy
from nav_msgs.msg import Odometry
from std_msgs.msg import String

GT = '/sim/odom_gt'


def jload(text):
    try:
        return json.loads(text)
    except Exception:  # noqa: BLE001
        return {}


def wait_loc(args):
    rospy.init_node('m2_wait_loc', anonymous=True)
    deadline = time.monotonic() + args.timeout
    last = {}
    while time.monotonic() < deadline and not rospy.is_shutdown():
        msg = rospy.wait_for_message('/nav/local/localization_status', String, timeout=5)
        last = jload(msg.data)
        if last.get('navigation_allowed') and last.get('fresh'):
            print(json.dumps({'ok': True, 'state': last.get('state'),
                              'quality': last.get('quality'),
                              'age_s': last.get('age_s')}, ensure_ascii=False))
            return 0
        time.sleep(.2)
    print(json.dumps({'ok': False, 'last': last}, ensure_ascii=False))
    return 1


def arrival(args):
    rospy.init_node('m2_wait_arrival', anonymous=True)
    state = {'outcome': '', 'arrival_signal': False, 'gt': None, 'gt_time': 0.0,
             'reached_at': None, 'samples': 0, 'last': None}
    gt_hist = []

    def on_bt(msg):
        payload = jload(msg.data)
        state['last'] = payload
        state['outcome'] = payload.get('outcome') or state['outcome']
        state['arrival_signal'] = bool(payload.get('arrival_signal'))
        if state['reached_at'] is None and (state['outcome'] == 'reached'
                                            or state['arrival_signal']):
            state['reached_at'] = time.monotonic()

    def on_gt(msg):
        p = msg.pose.pose.position
        t = time.monotonic()
        v = msg.twist.twist
        speed = math.hypot(v.linear.x, v.linear.y)
        state.update(gt=(p.x, p.y, p.z), gt_time=t, samples=state['samples'] + 1)
        gt_hist.append((t, p.x, p.y, speed))

    rospy.Subscriber('/nav/bt/status', String, on_bt, queue_size=20)
    rospy.Subscriber(GT, Odometry, on_gt, queue_size=50)
    deadline = time.monotonic() + args.timeout
    result = {'ok': False, 'mode': 'arrival'}
    while time.monotonic() < deadline and not rospy.is_shutdown():
        if state['reached_at'] is not None:
            if time.monotonic() - state['reached_at'] >= args.settle_s:
                break
        time.sleep(.2)
    if state['gt'] is None:
        result['error'] = 'no_gt'
    else:
        x, y, z = state['gt']
        dist = math.hypot(x - args.x, y - args.y)
        window = [h for h in gt_hist if h[0] >= (state['reached_at'] or 0.0)]
        if not window:
            window = gt_hist[-10:]
        max_speed = max(h[3] for h in window)
        # Distance travelled after 'reached' (must stay parked).
        travel = 0.0
        for i in range(1, len(window)):
            travel += math.hypot(window[i][1] - window[i - 1][1],
                                 window[i][2] - window[i - 1][2])
        result.update({'ok': bool(state['reached_at'] is not None and dist <= args.tol),
                       'outcome': state['outcome'],
                       'arrival_signal': state['arrival_signal'],
                       'gt_final': [round(v, 4) for v in state['gt']],
                       'gt_distance_m': round(dist, 4),
                       'tolerance_m': args.tol,
                       'terminal_max_speed_mps': round(max_speed, 4),
                       'terminal_travel_m': round(travel, 4),
                       'gt_samples': state['samples']})
        if args.out:
            with open(args.out, 'w', encoding='utf-8') as handle:
                json.dump(result, handle, ensure_ascii=False, indent=1)
                handle.write('\n')
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result.get('ok') else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('mode', choices=('loc', 'arrival'))
    ap.add_argument('--timeout', type=float, default=150.0)
    ap.add_argument('--settle-s', type=float, default=6.0)
    ap.add_argument('--tol', type=float, default=0.15)
    ap.add_argument('--x', type=float, default=0.0)
    ap.add_argument('--y', type=float, default=0.0)
    ap.add_argument('--out', default='')
    args = ap.parse_args()
    if args.mode == 'loc':
        return wait_loc(args)
    return arrival(args)


if __name__ == '__main__':
    raise SystemExit(main())