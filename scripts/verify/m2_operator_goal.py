#!/usr/bin/env python3
"""Operator goal injection for the 3D loop: BT goal + atomic task identity.

Install-only.  Mirrors the production operator channel used by the main runner:
PoseStamped on /nav/bt/goal and the same target on /nav/bt/goal_task, latched so a
restarted BT still sees the goal.  Prints one JSON line with the exact identity.
"""
import argparse
import json
import math
import time

import rospy
from geometry_msgs.msg import PoseStamped
from std_msgs.msg import String


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--x', type=float, required=True)
    ap.add_argument('--y', type=float, required=True)
    ap.add_argument('--z', type=float, default=0.0)
    ap.add_argument('--yaw', type=float, default=0.0)
    ap.add_argument('--mission', type=int, default=1)
    ap.add_argument('--session', default='run-11537')
    ap.add_argument('--robot', default='generic_sim')
    ap.add_argument('--map-id', default='v8_m1_hdl')
    ap.add_argument('--map-version', type=int, default=2)
    args = ap.parse_args()

    rospy.init_node('m2_operator_goal', anonymous=True)
    goal_pub = rospy.Publisher('/nav/bt/goal', PoseStamped, queue_size=1, latch=True)
    task_pub = rospy.Publisher('/nav/bt/goal_task', String, queue_size=5, latch=True)
    time.sleep(1.0)
    goal = PoseStamped()
    goal.header.frame_id = 'map'
    goal.header.stamp = rospy.Time.now()
    goal.header.seq = args.mission
    goal.pose.position.x = args.x
    goal.pose.position.y = args.y
    goal.pose.position.z = args.z
    goal.pose.orientation.z = math.sin(args.yaw / 2.0)
    goal.pose.orientation.w = math.cos(args.yaw / 2.0)
    identity = {
        'x': args.x, 'y': args.y, 'z': args.z,
        'mission_id': args.mission, 'path_revision': 0, 'waypoint_index': 0,
        'execution_generation': 1, 'session_id': args.session,
        'robot_id': args.robot, 'map_id': args.map_id, 'map_version': args.map_version,
        'reference_type': 'path', 'frame': 'map',
    }
    goal_pub.publish(goal)
    task_pub.publish(String(data=json.dumps(identity, ensure_ascii=False)))
    print(json.dumps({'goal': [args.x, args.y, args.z], 'mission': args.mission,
                      'session': args.session, 'map': [args.map_id, args.map_version]},
                     ensure_ascii=False))
    time.sleep(0.5)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())