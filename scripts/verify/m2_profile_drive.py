#!/usr/bin/env python3
"""Controlled straight-line velocity profile through the Safety chain.

Purpose: a diagnostic plant/LIO stimulus with a smooth start, constant cruise,
and smooth stop.  The profile is injected as a Twist into the candidate input
topic; /cmd_vel is still produced only by the Safety core.  A repeated keeper
goal keeps the permit window open; the BT/local are not part of this assembly.

Install-only.
"""
import argparse
import math
import time

import rospy
from geometry_msgs.msg import PoseStamped, Twist
from std_msgs.msg import String


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--goal-topic', default='/nav/bt/goal')
    ap.add_argument('--candidate-topic', default='/nav/mux/cmd_vel_arb')
    ap.add_argument('--safety-status-topic', default='/nav/safety/status')
    ap.add_argument('--cruise', type=float, default=0.4)
    ap.add_argument('--hold-s', type=float, default=2.0)
    ap.add_argument('--ramp-s', type=float, default=3.0)
    ap.add_argument('--cruise-s', type=float, default=3.0)
    ap.add_argument('--tail-s', type=float, default=4.0)
    ap.add_argument('--out', default='')
    args = ap.parse_args()
    rospy.init_node('m2_profile_drive', anonymous=True)
    goal_pub = rospy.Publisher(args.goal_topic, PoseStamped, queue_size=1, latch=True)
    cmd_pub = rospy.Publisher(args.candidate_topic, Twist, queue_size=5)
    state = {'status': '', 'active_at': None}

    def on_status(msg):
        text = msg.data or ''
        state['status'] = text
        if text.startswith('ACTIVE') and state['active_at'] is None:
            state['active_at'] = time.monotonic()

    rospy.Subscriber(args.safety_status_topic, String, on_status, queue_size=5)

    def publish_goal():
        goal = PoseStamped()
        goal.header.frame_id = 'map'
        goal.header.stamp = rospy.Time.now()
        goal.pose.position.x = 5.2
        goal.pose.position.y = 2.45
        goal.pose.orientation.w = 1.0
        goal_pub.publish(goal)

    rate = rospy.Rate(20.0)
    deadline = time.monotonic() + 30.0
    last_goal = 0.0
    while not rospy.is_shutdown() and state['active_at'] is None and time.monotonic() < deadline:
        now = time.monotonic()
        if now - last_goal >= 2.0:
            publish_goal()
            last_goal = now
        rate.sleep()
    if state['active_at'] is None:
        print('PROFILE_INACTIVE status=%r' % state['status'])
        return 2

    start = time.monotonic()
    publish_goal()
    samples = []
    while not rospy.is_shutdown():
        t = time.monotonic() - start
        total = args.hold_s + args.ramp_s + args.cruise_s + args.ramp_s + args.tail_s
        if t >= total:
            break
        if t < args.hold_s:
            v = 0.0
        elif t < args.hold_s + args.ramp_s:
            v = -args.cruise * (t - args.hold_s) / args.ramp_s
        elif t < args.hold_s + args.ramp_s + args.cruise_s:
            v = -args.cruise
        elif t < args.hold_s + 2 * args.ramp_s + args.cruise_s:
            v = -args.cruise * (1.0 - (t - args.hold_s - args.ramp_s - args.cruise_s) / args.ramp_s)
        else:
            v = 0.0
        msg = Twist()
        msg.linear.x = v
        cmd_pub.publish(msg)
        samples.append((round(t, 3), round(v, 4)))
        if time.monotonic() - last_goal >= 2.0:
            publish_goal()
            last_goal = time.monotonic()
        rate.sleep()
    # A short zero tail so the candidate goes stale and Safety sees the stop.
    for _ in range(20):
        cmd_pub.publish(Twist())
        rate.sleep()
    print('PROFILE_DONE samples=%d last=%s status=%r' % (len(samples), samples[-1] if samples else None,
                                                         state['status']))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())