#!/usr/bin/env python3
"""Operator cancel stimulus for the M2 cancel case.

On the local pose estimate crossing the trigger line, emit the BT operator
cancel ("seq:scope:reason"), wait, then replay the same revoked mission through
the operator channel.  The BT must show the cancel ack, suppress commands, stop
the carrier, and reject the old-mission replay.  Events go to a JSONL file so a
reviewer can align them with the raw loop record.
"""
import argparse
import json
import time

def last_sent_mission(path):
    try:
        for line in reversed(open(path).read().strip().splitlines()):
            try:
                row = json.loads(line)
            except Exception:
                continue
            if row.get('event') == 'goal_sent' and row.get('mission') is not None:
                return int(row['mission'])
    except Exception:
        return None
    return None

import rospy
from geometry_msgs.msg import PoseStamped
from std_msgs.msg import String


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pose-topic', default='/nav/local/pose_plan')
    ap.add_argument('--cancel-topic', default='/nav/bt/cancel')
    ap.add_argument('--goal-topic', default='/nav/bt/goal')
    ap.add_argument('--goal-task-topic', default='/nav/bt/goal_task')
    ap.add_argument('--trigger-x', type=float, default=4.9)
    ap.add_argument('--cancel-seq', type=int, default=5)
    ap.add_argument('--scope', default='all')
    ap.add_argument('--reason', default='operator')
    ap.add_argument('--replay-mission', type=int, default=2)
    ap.add_argument('--replay-delay-s', type=float, default=3.0)
    ap.add_argument('--x', type=float, default=3.9)
    ap.add_argument('--y', type=float, default=2.45)
    ap.add_argument('--events', default='/out/m2_cancel_events.jsonl')
    args = ap.parse_args()

    rospy.init_node('m2_cancel_trigger', anonymous=True)
    cancel_pub = rospy.Publisher(args.cancel_topic, String, queue_size=1, latch=True)
    goal_pub = rospy.Publisher(args.goal_topic, PoseStamped, queue_size=1, latch=True)
    task_pub = rospy.Publisher(args.goal_task_topic, String, queue_size=5, latch=True)
    state = {'x': None, 'fired': False, 'replayed': False, 'fired_at': None}

    def on_pose(msg):
        state['x'] = msg.pose.position.x

    def event(kind, **extra):
        row = {'event': kind, 'sim': rospy.Time.now().to_sec(), 'x': state['x']}
        row.update(extra)
        with open(args.events, 'a') as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + '\n')

    rospy.Subscriber(args.pose_topic, PoseStamped, on_pose, queue_size=10)
    rate = rospy.Rate(20)
    while not rospy.is_shutdown():
        if (not state['fired'] and state['x'] is not None
                and state['x'] <= args.trigger_x):
            state['fired'] = True
            state['fired_at'] = time.monotonic()
            text = '%d:%s:%s' % (args.cancel_seq, args.scope, args.reason)
            cancel_pub.publish(String(data=text))
            event('cancel_sent', data=text)
        if state['fired'] and not state['replayed'] and \
                time.monotonic() - state['fired_at'] >= args.replay_delay_s:
            state['replayed'] = True
            mission = last_sent_mission('/out/m2_goal_retry.jsonl') or args.replay_mission
            goal = PoseStamped()
            goal.header.frame_id = 'map'
            goal.header.stamp = rospy.Time.now()
            goal.pose.position.x = args.x
            goal.pose.position.y = args.y
            goal.pose.position.z = 0.0
            goal.pose.orientation.w = 1.0
            goal_pub.publish(goal)
            task_pub.publish(String(data=json.dumps({
                'x': args.x, 'y': args.y, 'z': 0.0,
                'mission_id': mission, 'session_id': 'run-11537',
                'robot_id': 'generic_sim', 'map_id': 'v8_m1_hdl', 'map_version': 2,
                'path_revision': 0, 'waypoint_index': 0, 'execution_generation': 1,
                'reference_type': 'path', 'frame': 'map'}, ensure_ascii=False)))
            event('old_goal_replayed', mission=mission, stamp=goal.header.stamp.to_sec())
        rate.sleep()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())