#!/usr/bin/env python3
"""scan_diag_probe.py — 一次性诊断 BT→SCAN 目标链（不判 PASS/FAIL，只留读数）。"""
import json
import subprocess
import time

import rospy
from geometry_msgs.msg import PoseStamped
from sensor_msgs.msg import PointCloud2

GOAL = (-0.474, 3.598)
seen = {'goal': None, 'occ': None, 'bspline': 0}


def run(cmd):
    p = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=20)
    return (p.stdout or '').strip().splitlines()[:12]


def main():
    rospy.init_node('scan_diag_probe', anonymous=True)

    def on_goal(m):
        seen['goal'] = time.monotonic()

    def on_occ(m):
        seen['occ'] = m.width

    def on_bs(m):
        seen['bspline'] += 1

    rospy.Subscriber('/scan_planner/goal', PoseStamped, on_goal, queue_size=5)
    rospy.Subscriber('/grid_map/occupancy', PointCloud2, on_occ, queue_size=2)
    from scan_planner.msg import Bspline
    rospy.Subscriber('/planning/bspline', Bspline, on_bs, queue_size=5)
    pub = rospy.Publisher('/nav/bt/goal', PoseStamped, queue_size=1)

    print(json.dumps({'warmup_s': 40, 'goal_info_before': run('rostopic info /scan_planner/goal')},
                     ensure_ascii=False))
    time.sleep(40)
    g = PoseStamped()
    g.header.frame_id = 'world'
    g.pose.position.x, g.pose.position.y = GOAL
    g.pose.orientation.w = 1.0
    pub.publish(g)
    t0 = time.monotonic()
    time.sleep(10)
    out = {
        'goal_seen_on_scan_topic': seen['goal'] is not None,
        'goal_info_after': run('rostopic info /scan_planner/goal'),
        'occ_width': seen['occ'],
        'bspline_msgs': seen['bspline'],
        'bt_status_once': run('timeout 5 rostopic echo -n1 /nav/bt/status'),
        'scan_fsm_param': run('rosparam get /scan_planner_node/manager 2>&1'),
        'planner_pub_bspline': run('rostopic info /planning/bspline'),
        'elapsed_s': round(time.monotonic() - t0, 1),
    }
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())