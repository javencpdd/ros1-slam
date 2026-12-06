#!/usr/bin/env python3
"""Inject a second parent for a child frame (negative control for tf_tree_check).

Only for isolated replay/test graphs; publishing a duplicate parent in a
production graph would be a real TF violation. Stop the process to remove.

usage: tf_inject.py --child base_link --parent map_bad [--rate 2]
"""
import argparse
import sys

import rospy
from geometry_msgs.msg import TransformStamped
from tf2_msgs.msg import TFMessage


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--child', default='base_link')
    ap.add_argument('--parent', default='map_bad')
    ap.add_argument('--rate', type=float, default=2.0)
    ap.add_argument('--mode', choices=['dup_parent', 'loop'], default='dup_parent')
    args = ap.parse_args()
    rospy.init_node('tf_inject_negative_control', anonymous=False)
    pub = rospy.Publisher('/tf_static', TFMessage, queue_size=10)

    def make(parent, child, x):
        tf = TransformStamped()
        tf.header.frame_id = parent
        tf.child_frame_id = child
        tf.transform.rotation.w = 1.0
        tf.transform.translation.x = x
        return tf

    transforms = [make(args.parent, args.child, 9.0)]
    if args.mode == 'loop':
        transforms.append(make(args.child, args.parent, 0.0))
    rate = rospy.Rate(args.rate)
    while not rospy.is_shutdown():
        now = rospy.Time.now()
        for tf in transforms:
            tf.header.stamp = now
        pub.publish(TFMessage(transforms=transforms))
        rate.sleep()
    return 0


if __name__ == '__main__':
    sys.exit(main())