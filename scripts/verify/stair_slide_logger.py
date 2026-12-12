#!/usr/bin/env python3
"""只读诊断记录器：把 /hdl_odom 与 /sim/odom_gt 原始消息（含戳与位姿）落 JSON。

用法：stair_logger.py <out.json>；收到 SIGINT 时写盘退出。
"""
import json
import sys

import rospy
from nav_msgs.msg import Odometry

OUT = sys.argv[1]
DATA = {'est': [], 'gt': []}


def _row(msg):
    p = msg.pose.pose.position
    q = msg.pose.pose.orientation
    return [round(msg.header.stamp.to_sec(), 6), p.x, p.y, p.z, q.x, q.y, q.z, q.w,
            msg.header.frame_id, msg.child_frame_id]


def on_est(msg):
    DATA['est'].append(_row(msg))


def on_gt(msg):
    DATA['gt'].append(_row(msg))


def dump(*_args):
    with open(OUT, 'w', encoding='utf-8') as fh:
        json.dump(DATA, fh)
    print('[logger] wrote %s est=%d gt=%d' % (OUT, len(DATA['est']), len(DATA['gt'])), flush=True)


def main():
    rospy.init_node('stair_logger', anonymous=True, disable_signals=True)
    rospy.Subscriber('/hdl_odom', Odometry, on_est, queue_size=400)
    rospy.Subscriber('/sim/odom_gt', Odometry, on_gt, queue_size=400)
    rospy.on_shutdown(dump)
    import signal
    signal.signal(signal.SIGINT, lambda *_a: (dump(), sys.exit(0)))
    rospy.spin()


if __name__ == '__main__':
    main()