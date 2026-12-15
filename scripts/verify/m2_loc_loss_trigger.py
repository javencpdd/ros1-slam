#!/usr/bin/env python3
"""Localization-loss stimulus for the M2 localization-loss case.

On the local pose estimate crossing the trigger line, kill the configured LIO
odometry producer (default super_lio; faster_lio for explicit contrast), wait
for the Safety to withdraw and the carrier to stop, then restart the producer.  The old mission must not resume by itself after
recovery; a fresh operator goal is required.  Events are written to JSONL so
the raw loop record can be aligned without using GT in any decision.
"""
import argparse
import json
import os
import subprocess
import time

import rospy
from geometry_msgs.msg import PoseStamped


def write_event(path, kind, **extra):
    row = {'event': kind, 'sim': rospy.Time.now().to_sec()}
    row.update(extra)
    with open(path, 'a') as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + '\n')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pose-topic', default='/nav/local/pose_plan')
    ap.add_argument('--trigger-x', type=float, default=4.9)
    ap.add_argument('--lio-node', default='/super_lio_online')
    ap.add_argument('--restart-delay-s', type=float, default=6.0)
    ap.add_argument('--restart-log', default='/out/locloss_lio_restart.log')
    ap.add_argument('--events', default='/out/m2_locloss_events.jsonl')
    args = ap.parse_args()

    rospy.init_node('m2_loc_loss_trigger', anonymous=True)
    state = {'x': None, 'fired': False, 'restarted': False, 'fired_at': None}

    def on_pose(msg):
        state['x'] = msg.pose.position.x

    rospy.Subscriber(args.pose_topic, PoseStamped, on_pose, queue_size=10)
    rate = rospy.Rate(20)
    while not rospy.is_shutdown():
        if (not state['fired'] and state['x'] is not None
                and state['x'] <= args.trigger_x):
            state['fired'] = True
            state['fired_at'] = time.monotonic()
            subprocess.run(['rosnode', 'kill', args.lio_node],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            write_event(args.events, 'lio_killed', x=state['x'], node=args.lio_node)
        if state['fired'] and not state['restarted'] and \
                time.monotonic() - state['fired_at'] >= args.restart_delay_s:
            state['restarted'] = True
            log = open(args.restart_log, 'ab')
            node_name = args.lio_node.lstrip('/')
            if 'super_lio' in node_name:
                command = ['rosrun', 'super_lio', 'super_lio_node',
                           '__name:=' + node_name]
            else:
                command = ['rosrun', 'faster_lio', 'run_mapping_online',
                           '__name:=' + node_name]
            subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT,
                             env=dict(os.environ))
            write_event(args.events, 'lio_restarted', x=state['x'])
        rate.sleep()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())