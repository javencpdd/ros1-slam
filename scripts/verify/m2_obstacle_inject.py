#!/usr/bin/env python3
"""Dynamic obstacle stimulus for the M2 dynamic-obstacle case.

Publishes an empty obstacle set until the local pose estimate crosses the
trigger line, then a box prediction on the route for a bounded window, then
clears it.  The box carries no map identity on purpose: the local planner
accepts it as an unverified dynamic prediction (obstacles_map_verified false),
which is exactly the producer contract for a moving object.
"""
import argparse
import json
import math
from pathlib import Path

import rospy
from geometry_msgs.msg import PoseStamped
from std_msgs.msg import String


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--topic', default='/nav/local/obstacles')
    ap.add_argument('--pose-topic', default='/nav/local/pose_plan')
    ap.add_argument('--trigger-x', type=float, default=4.95)
    ap.add_argument('--box-x', type=float, default=4.5)
    ap.add_argument('--box-y', type=float, default=2.45)
    ap.add_argument('--size', type=float, default=0.4)
    ap.add_argument('--height', type=float, default=1.0)
    ap.add_argument('--duration-s', type=float, default=8.0)
    ap.add_argument('--rate', type=float, default=10.0)
    ap.add_argument('--events', default='/out/m2_obstacle_events.jsonl')
    args = ap.parse_args()

    rospy.init_node('m2_obstacle_inject', anonymous=True)
    pub = rospy.Publisher(args.topic, String, queue_size=5, latch=True)
    state = {'pose': None, 'fired_at': None, 'id': 0}

    def on_pose(msg):
        p = msg.pose.position
        state['pose'] = (p.x, p.y)

    rospy.Subscriber(args.pose_topic, PoseStamped, on_pose, queue_size=10)
    rate = rospy.Rate(args.rate)
    empty = String(data='[]')
    while not rospy.is_shutdown():
        now = rospy.Time.now().to_sec()
        pose = state['pose']
        if (state['fired_at'] is None and pose is not None
                and pose[0] <= args.trigger_x):
            state['fired_at'] = now
            state['id'] += 1
            rospy.loginfo('[obstacle_inject] fired at pose=%r sim=%.3f', pose, now)
            with open(args.events, 'a') as fh:
                fh.write(json.dumps({'event': 'fire', 'sim': now, 'pose': list(pose)}) + '\n')
        active = (state['fired_at'] is not None
                  and now - state['fired_at'] <= args.duration_s)
        if state['fired_at'] is not None and not active and not state.get('cleared'):
            state['cleared'] = True
            with open(args.events, 'a') as fh:
                fh.write(json.dumps({'event': 'clear', 'sim': now}) + '\n')
        if active:
            half = args.size / 2.0
            box = {'id': 'm2_dyn_%d' % state['id'],
                   'min': [args.box_x - half, args.box_y - half, 0.0],
                   'max': [args.box_x + half, args.box_y + half, args.height],
                   'stamp': now, 'velocity': [0.0, 0.0, 0.0],
                   'active_from': state['fired_at'],
                   'active_until': state['fired_at'] + args.duration_s}
            pub.publish(String(data=json.dumps([box], ensure_ascii=False)))
        else:
            pub.publish(empty)
        rate.sleep()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())