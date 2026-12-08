#!/usr/bin/env python3
"""lio_stagea_imu_probe.py — Stage A 同窗 IMU 输入探针（只读）。

记录：
  - /livox/imu（活动发布端）：源时间戳、frame、三轴 acc/gyro、姿态、协方差首元；
  - /tf_static：base_link→rslidar 等静态变换（运行时方向复核）；
  - /sim/odom_gt、/Odometry、/cmd_vel：相位与发散对照；
  - meta.json：计数、相位、/mapping/imu_topic（LIO 消费端配置）、extrinsic_* 参数。

用法（容器内，Stage A 钩子自动调用）：
  python3 lio_stagea_imu_probe.py --out <dir> --duration 120
退出：时长到或 rospy 关闭时写 meta 并退出；不改任何参数/配置。
"""
import argparse
import json
import math
import os
import signal
import time

import rospy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from sensor_msgs.msg import Imu
from tf2_msgs.msg import TFMessage


def quat_rpy(q):
    x, y, z, w = q
    roll = math.atan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y))
    pitch = math.asin(max(-1.0, min(1.0, 2 * (w * y - z * x))))
    yaw = math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))
    return [round(math.degrees(v), 4) for v in (roll, pitch, yaw)]


class Probe(object):
    def __init__(self, out, duration):
        self.out = out
        os.makedirs(out, exist_ok=True)
        self.duration = duration
        self.started = time.time()
        self.phase = 'pre'
        self.phase_log = []
        self.count = {'imu': 0, 'gt': 0, 'odom': 0, 'cmd': 0, 'tf_static': 0}
        self._fh = {}
        for name in ('imu', 'gt', 'odom', 'cmd', 'tf_static'):
            self._fh[name] = open(os.path.join(out, name + '.jsonl'), 'w', buffering=1)
        self._done = False

    def _w(self, name, row):
        self._fh[name].write(json.dumps(row, ensure_ascii=True) + '\n')

    def on_cmd(self, msg):
        vx, wz = msg.linear.x, msg.angular.z
        old = self.phase
        if self.phase == 'pre' and vx > 0.1:
            self.phase = 'out'
        elif self.phase == 'out' and abs(wz) > 0.2:
            self.phase = 'turn'
        elif self.phase == 'turn' and abs(wz) < 0.05 and vx > 0.1:
            self.phase = 'back'
        elif self.phase == 'back' and abs(vx) < 0.05 and abs(wz) < 0.05:
            self.phase = 'post'
        if self.phase != old:
            self.phase_log.append({'wall': time.time(), 'from': old, 'to': self.phase,
                                   'vx': vx, 'wz': wz})
        self.count['cmd'] += 1
        self._w('cmd', {'wall': time.time(), 'vx': vx, 'wz': wz, 'phase': self.phase})

    def on_imu(self, msg):
        a, w = msg.linear_acceleration, msg.angular_velocity
        q = msg.orientation
        self.count['imu'] += 1
        self._w('imu', {
            'wall': time.time(), 'stamp': msg.header.stamp.to_sec(),
            'frame': msg.header.frame_id,
            'acc': [a.x, a.y, a.z], 'gyro': [w.x, w.y, w.z],
            'q': [q.x, q.y, q.z, q.w], 'rpy_deg': quat_rpy([q.x, q.y, q.z, q.w]),
            'cov': [msg.orientation_covariance[0], msg.angular_velocity_covariance[0],
                    msg.linear_acceleration_covariance[0]],
        })

    def on_gt(self, msg):
        p, q = msg.pose.pose.position, msg.pose.pose.orientation
        self.count['gt'] += 1
        self._w('gt', {'stamp': msg.header.stamp.to_sec(), 'frame': msg.header.frame_id,
                       'p': [p.x, p.y, p.z], 'q': [q.x, q.y, q.z, q.w],
                       'rpy_deg': quat_rpy([q.x, q.y, q.z, q.w])})

    def on_odom(self, msg):
        p, q = msg.pose.pose.position, msg.pose.pose.orientation
        self.count['odom'] += 1
        self._w('odom', {'stamp': msg.header.stamp.to_sec(), 'frame': msg.header.frame_id,
                         'p': [p.x, p.y, p.z], 'q': [q.x, q.y, q.z, q.w]})

    def on_tf_static(self, msg):
        for tr in msg.transforms:
            self.count['tf_static'] += 1
            self._w('tf_static', {
                'parent': tr.header.frame_id, 'child': tr.child_frame_id,
                't': [tr.transform.translation.x, tr.transform.translation.y,
                      tr.transform.translation.z],
                'q': [tr.transform.rotation.x, tr.transform.rotation.y,
                      tr.transform.rotation.z, tr.transform.rotation.w]})

    def finish(self, reason):
        if self._done:
            return
        self._done = True
        meta = {'duration_s': round(time.time() - self.started, 1), 'reason': reason,
                'phase_end': self.phase, 'phase_log': self.phase_log, 'counts': self.count,
                'pub_topic': '/livox/imu'}
        for key in ('/mapping/imu_topic', '/mapping/extrinsic_T', '/mapping/extrinsic_R',
                    '/mapping/extrinsic_est_en',
                    '/lite3_planar_drive/lin_accel_limit',
                    '/lite3_planar_drive/ang_accel_limit'):
            try:
                meta[key] = rospy.get_param(key)
            except Exception:
                meta[key] = None
        for fh in self._fh.values():
            fh.close()
        with open(os.path.join(self.out, 'meta.json'), 'w') as fh:
            json.dump(meta, fh, ensure_ascii=False, indent=1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--duration', type=float, default=120.0)
    a = ap.parse_args()
    rospy.init_node('lio_stagea_imu_probe', anonymous=True)
    probe = Probe(a.out, a.duration)
    rospy.Subscriber('/livox/imu', Imu, probe.on_imu, queue_size=400)
    rospy.Subscriber('/sim/odom_gt', Odometry, probe.on_gt, queue_size=100)
    rospy.Subscriber('/Odometry', Odometry, probe.on_odom, queue_size=100)
    rospy.Subscriber('/cmd_vel', Twist, probe.on_cmd, queue_size=200)
    rospy.Subscriber('/tf_static', TFMessage, probe.on_tf_static, queue_size=20)
    rospy.on_shutdown(lambda: probe.finish('shutdown'))

    def on_term(_signum, _frame):
        probe.finish('signal')
        rospy.signal_shutdown('signal')

    signal.signal(signal.SIGTERM, on_term)
    signal.signal(signal.SIGINT, on_term)
    deadline = time.time() + a.duration
    while time.time() < deadline and not rospy.is_shutdown():
        time.sleep(0.2)
    probe.finish('duration')
    print('probe done:', probe.out)


if __name__ == '__main__':
    main()