#!/usr/bin/env python3
"""lio_t52_cloud_probe.py — T-52 点云/时间契约补录探针（只读）。

记录 Faster-LIO 实际消费的 /rslidar_points 每帧：
  header.stamp（仿真时）、回调到达时 rospy.Time.now()、width/point_step/fields、
  逐点 time 字段（秒）的 min/max/mean/非零计数、按 Faster-LIO 公式的
  end_calc = header + max(time)；以及 /livox/imu 与 /Odometry 的 stamp/到达时
  （用于覆盖区间与落帧判断）。不改任何参数/配置，不发布。
用法（容器内）：python3 lio_t52_cloud_probe.py --out <dir> --duration 320
"""
import argparse
import json
import os
import signal
import sys
import time

import numpy as np
import rospy
from nav_msgs.msg import Odometry
from sensor_msgs.msg import Imu, PointCloud2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--duration', type=float, default=320.0)
    ap.add_argument('--topic', default='/rslidar_points')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    rospy.init_node('lio_t52_cloud_probe', anonymous=True)
    fh_c = open(os.path.join(a.out, 'cloud.jsonl'), 'w', buffering=1)
    fh_i = open(os.path.join(a.out, 'imu_index.jsonl'), 'w', buffering=1)
    fh_o = open(os.path.join(a.out, 'odom_index.jsonl'), 'w', buffering=1)
    st = {'cloud': 0, 'imu': 0, 'odom': 0, 'time_field': 0, 'time_nonzero': 0,
          'last_hdr': None, 'max_gap': 0.0, 'gaps': [], 't0': time.time()}

    def w(fh, row):
        fh.write(json.dumps(row, ensure_ascii=True) + '\n')

    def on_cloud(msg):
        now = rospy.Time.now().to_sec()
        hdr = msg.header.stamp.to_sec()
        row = {'i': st['cloud'], 'hdr': hdr, 'now': now, 'wall': time.time(),
               'w': msg.width, 'h': msg.height, 'step': msg.point_step,
               'frame': msg.header.frame_id,
               'fields': [[f.name, int(f.offset), int(f.datatype)] for f in msg.fields]}
        if st['last_hdr'] is not None:
            gap = hdr - st['last_hdr']
            if gap > 0.15:
                st['gaps'].append(round(gap, 3))
            st['max_gap'] = max(st['max_gap'], gap)
        st['last_hdr'] = hdr
        off = None
        for f in msg.fields:
            if f.name == 'time':
                off = int(f.offset)
                break
        row['has_time'] = off is not None
        if off is not None and msg.point_step > 0 and msg.width * msg.height > 0:
            try:
                vals = np.ndarray(shape=(msg.width * msg.height,), dtype=np.float32,
                                  buffer=msg.data, offset=off, strides=(msg.point_step,))
                row['t_min'] = float(vals.min())
                row['t_max'] = float(vals.max())
                row['t_mean'] = float(vals.mean())
                row['t_nonzero'] = int(np.count_nonzero(vals))
                row['end_calc'] = hdr + row['t_max']
                st['time_field'] += 1
                if row['t_nonzero']:
                    st['time_nonzero'] += 1
            except Exception as e:  # noqa: BLE001
                row['time_err'] = str(e)
        st['cloud'] += 1
        w(fh_c, row)

    def on_imu(msg):
        st['imu'] += 1
        w(fh_i, {'i': st['imu'], 'stamp': msg.header.stamp.to_sec(),
                 'now': rospy.Time.now().to_sec(), 'wall': time.time()})

    def on_odom(msg):
        st['odom'] += 1
        w(fh_o, {'i': st['odom'], 'stamp': msg.header.stamp.to_sec(),
                 'now': rospy.Time.now().to_sec(), 'wall': time.time()})

    rospy.Subscriber(a.topic, PointCloud2, on_cloud, queue_size=20)
    rospy.Subscriber('/livox/imu', Imu, on_imu, queue_size=200)
    rospy.Subscriber('/Odometry', Odometry, on_odom, queue_size=50)

    stop = {'flag': False}

    def sig(_s, _f):
        stop['flag'] = True
    signal.signal(signal.SIGINT, sig)
    signal.signal(signal.SIGTERM, sig)
    t0 = time.time()
    while not rospy.is_shutdown() and not stop['flag'] and time.time() - t0 < a.duration:
        time.sleep(0.2)
    meta = {'counts': {'cloud': st['cloud'], 'imu': st['imu'], 'odom': st['odom']},
            'has_time_frames': st['time_field'], 'nonzero_time_frames': st['time_nonzero'],
            'max_header_gap_s': round(st['max_gap'], 4), 'gaps_gt_0p15_s': st['gaps'][:50],
            'duration_s': round(time.time() - t0, 1), 'out': os.path.abspath(a.out)}
    with open(os.path.join(a.out, 'meta.json'), 'w', encoding='utf-8') as fh:
        json.dump(meta, fh, ensure_ascii=False, indent=1)
    print(json.dumps(meta, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())