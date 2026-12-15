#!/usr/bin/env python3
"""Publish a fresh empty obstacle set for the local planner.

Used by the normal/arrival cases when the dynamic-obstacle producer is not
assembled: the local requires a fresh obstacle input, and an empty list is the
correct statement for a scene with no injected dynamic objects.
"""
import argparse
import rospy
from std_msgs.msg import String


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--topic', default='/nav/local/obstacles')
    ap.add_argument('--rate', type=float, default=10.0)
    args = ap.parse_args()
    rospy.init_node('m2_idle_obstacles', anonymous=True)
    pub = rospy.Publisher(args.topic, String, queue_size=5, latch=True)
    rate = rospy.Rate(args.rate)
    text = String(data='[]')
    while not rospy.is_shutdown():
        pub.publish(text)
        rate.sleep()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())