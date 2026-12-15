#!/usr/bin/env python3
"""Startup pose gate: wait until the local plan pose is near the spawn.

The M2 localization occasionally initializes at a displaced pose on its first
scan fix.  A mission started from such a frame reaches the goal without moving
(GT stays at spawn), which invalidates the case.  This gate refuses to hand the
mission over until the estimate is anchored near the start; a timeout is a
stated INVALID-condition, not a silent success.
"""
import argparse
import json
import math
import time

import rospy
from geometry_msgs.msg import PoseStamped


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pose-topic', default='/nav/local/pose_plan')
    ap.add_argument('--x', type=float, default=5.2)
    ap.add_argument('--y', type=float, default=2.45)
    ap.add_argument('--tol', type=float, default=0.3)
    ap.add_argument('--timeout', type=float, default=30.0)
    ap.add_argument('--settle', type=int, default=3,
                    help='consecutive samples inside the gate')
    args = ap.parse_args()

    rospy.init_node('m2_wait_pose', anonymous=True)
    box = {'p': None}

    def on_pose(msg):
        p = msg.pose.position
        box['p'] = (p.x, p.y, p.z)

    rospy.Subscriber(args.pose_topic, PoseStamped, on_pose, queue_size=10)
    stable = 0
    started = time.monotonic()
    while time.monotonic() - started < args.timeout and not rospy.is_shutdown():
        p = box['p']
        if p is not None and math.hypot(p[0] - args.x, p[1] - args.y) <= args.tol:
            stable += 1
            if stable >= args.settle:
                print(json.dumps({'ok': True, 'pose': list(p), 'tol': args.tol}))
                return 0
        else:
            stable = 0
        try:
            rospy.sleep(0.2)
        except rospy.exceptions.ROSInterruptException:
            break
    print(json.dumps({'ok': False, 'pose': box['p'], 'tol': args.tol,
                      'reason': 'E_START_POSE_GATE'}))
    return 1


if __name__ == '__main__':
    raise SystemExit(main())