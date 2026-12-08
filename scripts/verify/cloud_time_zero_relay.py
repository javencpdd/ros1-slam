#!/usr/bin/env python3
"""cloud_time_zero_relay.py — T-55 诊断 relay：把 PointCloud2 的逐点 `time` 字段清零后转发。

只改 data 中 time 字段的 4 字节（每点），header/width/fields/frame/点坐标全部原样；
不发布到原话题，仅供 /tmp mapping 副本以 lid_topic 消费。逐帧写 JSONL 供核验
（in/out 的 time 非零计数、header 相等）。
用法：python3 cloud_time_zero_relay.py --in /rslidar_points --out /rslidar_points_snap \
        --log /tmp/relay.jsonl
"""
import argparse
import copy
import json
import os
import time as _time

import numpy as np
import rospy
from sensor_msgs.msg import PointCloud2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--in', dest='inp', default='/rslidar_points')
    ap.add_argument('--out', dest='outp', default='/rslidar_points_snap')
    ap.add_argument('--log', required=True)
    a = ap.parse_args()
    os.makedirs(os.path.dirname(os.path.abspath(a.log)), exist_ok=True)
    rospy.init_node('cloud_time_zero_relay', anonymous=True)
    pub = rospy.Publisher(a.outp, PointCloud2, queue_size=10)
    fh = open(a.log, 'w', buffering=1)
    st = {'n': 0, 'has_time': 0, 'in_nonzero': 0, 'out_nonzero': 0, 'hdr_diff': 0,
          'last_wall': None, 'max_gap': 0.0}

    def cb(msg):
        off = None
        for f in msg.fields:
            if f.name == 'time':
                off = int(f.offset)
                break
        row = {'i': st['n'], 'hdr': msg.header.stamp.to_sec(), 'w': msg.width,
               'frame': msg.header.frame_id, 'has_time': off is not None}
        if off is not None and msg.point_step > 0 and msg.width * msg.height > 0:
            n = msg.width * msg.height
            arr = np.frombuffer(msg.data, dtype=np.uint8).reshape(n, msg.point_step).copy()
            vals = np.ascontiguousarray(arr[:, off:off + 4]).view(np.float32).reshape(-1)
            row['in_nonzero'] = int(np.count_nonzero(vals))
            arr[:, off:off + 4] = 0
            out = copy.deepcopy(msg)
            out.data = arr.tobytes()
            st['has_time'] += 1
            st['in_nonzero'] += row['in_nonzero']
            st['out_nonzero'] += int(np.count_nonzero(np.ascontiguousarray(arr[:, off:off + 4]).view(np.float32)))
            pub.publish(out)
        else:
            pub.publish(copy.deepcopy(msg))
        wall = _time.time()
        if st['last_wall'] is not None:
            st['max_gap'] = max(st['max_gap'], wall - st['last_wall'])
        st['last_wall'] = wall
        st['n'] += 1
        row['wall'] = wall
        fh.write(json.dumps(row, ensure_ascii=True) + '\n')

    rospy.Subscriber(a.inp, PointCloud2, cb, queue_size=20)
    rospy.spin()
    meta = {'counts': {'in': st['n'], 'has_time': st['has_time']},
            'in_nonzero_total': st['in_nonzero'], 'out_nonzero_total': st['out_nonzero'],
            'max_gap_s': round(st['max_gap'], 4), 'out_topic': a.outp}
    with open(os.path.join(os.path.dirname(os.path.abspath(a.log)), 'relay_meta.json'), 'w') as m:
        json.dump(meta, m, ensure_ascii=False, indent=1)
    print(json.dumps(meta, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())