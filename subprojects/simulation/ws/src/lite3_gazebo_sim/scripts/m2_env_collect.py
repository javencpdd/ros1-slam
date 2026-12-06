#!/usr/bin/env python3
"""Collect M2 simulation-environment evidence from ROS topics (headless only)."""
import argparse
import json
import time

import rospy
import rosgraph_msgs.msg as clock_msg
import sensor_msgs.msg as sensor
import nav_msgs.msg as nav
import tf2_ros
from sensor_msgs.msg import PointCloud2

try:
    from livox_laser_simulation.msg import CustomMsg
except ImportError:  # installed package missing -> probe reports, does not crash
    CustomMsg = None


def stamp_seconds(stamp):
    return stamp.secs + stamp.nsecs * 1e-9


class Collector:
    def __init__(self):
        self.samples = {}
        self.frames = {}

    def _record(self, key, stamp, frame):
        entry = self.samples.setdefault(key, {'count': 0, 'first': None, 'last': None})
        value = stamp_seconds(stamp)
        entry['count'] += 1
        if entry['first'] is None:
            entry['first'] = value
        entry['last'] = value
        if frame is not None:
            self.frames.setdefault(key, set()).add(frame)

    def clock(self, msg):
        self._record('clock', msg.clock, None)

    def livox(self, msg):
        self._record('livox_lidar', msg.header.stamp, msg.header.frame_id)

    def points(self, msg):
        self._record('rslidar_points', msg.header.stamp, msg.header.frame_id)

    def imu(self, msg):
        self._record('livox_imu', msg.header.stamp, msg.header.frame_id)

    def odom(self, msg):
        self._record('sim_odom_gt', msg.header.stamp, msg.header.frame_id)
        self.frames.setdefault('sim_odom_gt_child', set()).add(msg.child_frame_id)

    def summary(self, duration_wall):
        result = {}
        for key, entry in self.samples.items():
            first, last = entry['first'], entry['last']
            source_rate = None
            if entry['count'] > 1 and last is not None and first is not None and last > first:
                source_rate = (entry['count'] - 1) / (last - first)
            result[key] = {
                'count': entry['count'],
                'first_stamp': first,
                'last_stamp': last,
                'rate_by_source_stamp_hz': source_rate,
                'rate_by_wall_hz': entry['count'] / duration_wall if duration_wall > 0 else None,
                'frames': sorted(self.frames.get(key, [])),
            }
        if 'sim_odom_gt_child' in self.frames:
            result['sim_odom_gt'] = dict(result.get('sim_odom_gt', {}))
            result['sim_odom_gt']['child_frames'] = sorted(self.frames['sim_odom_gt_child'])
        return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--duration', type=float, default=12.0)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()

    rospy.init_node('m2_env_collector', anonymous=True)
    collector = Collector()
    tf_buffer = tf2_ros.Buffer()
    tf_listener = tf2_ros.TransformListener(tf_buffer)

    rospy.Subscriber('/clock', clock_msg.Clock, collector.clock, queue_size=200)
    if CustomMsg is not None:
        rospy.Subscriber('/livox/lidar', CustomMsg, collector.livox, queue_size=50)
    rospy.Subscriber('/rslidar_points', PointCloud2, collector.points, queue_size=20)
    rospy.Subscriber('/livox/imu', sensor.Imu, collector.imu, queue_size=400)
    rospy.Subscriber('/sim/odom_gt', nav.Odometry, collector.odom, queue_size=100)

    start = time.monotonic()
    time.sleep(args.duration)
    wall = time.monotonic() - start
    summary = collector.summary(wall)

    tf_ok = False
    tf_lookup_error = None
    try:
        transform = tf_buffer.lookup_transform('gt_odom', 'gt_base', rospy.Time(0), rospy.Duration(2.0))
        tf_ok = transform.header.frame_id == 'gt_odom' and transform.child_frame_id == 'gt_base'
    except Exception as error:  # noqa: BLE001 - evidence must record the exact failure
        tf_lookup_error = repr(error)

    result = {
        'duration_wall_s': wall,
        'topics': summary,
        'tf_gt_odom_to_gt_base': tf_ok,
        'tf_lookup_error': tf_lookup_error,
        'livox_custom_msg_available': CustomMsg is not None,
    }
    with open(args.out, 'w', encoding='utf-8') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if not tf_ok:
        raise SystemExit(2)


if __name__ == '__main__':
    main()