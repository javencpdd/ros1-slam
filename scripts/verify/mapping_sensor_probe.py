#!/usr/bin/env python3
"""建图链传感器与里程计读数探针（R3-03）。

只读订阅，不发布、不改参数：
  /rslidar_points  —— 点数、width/height、字段名与 offset、point_step、frame_id
  /livox/imu       —— 频率、时间戳来源（sim/墙钟）、线加速度与角速度量级
  /Odometry        —— z 的均值/极值（判断外参口径造成的固定偏置）

用法：python3 -m ... 或直接跑；输出 JSON 到 --out。
"""
import argparse
import json
import math
import sys
import time
from collections import deque

import rospy
from nav_msgs.msg import Odometry
from sensor_msgs.msg import Imu, PointCloud2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seconds', type=float, default=20.)
    parser.add_argument('--out', required=True)
    parser.add_argument('--label', default='')
    parser.add_argument('--gt-topic', default='',
                       help='可选：GT 里程计话题，给出 EST 与 GT 的位置差统计（EST/GT 隔离用）')
    args = parser.parse_args()

    rospy.init_node('mapping_sensor_probe', anonymous=True)
    clouds, imus, odoms = [], deque(maxlen=4000), deque(maxlen=4000)
    rospy.Subscriber('/rslidar_points', PointCloud2, lambda m: clouds.append(m), queue_size=8)
    rospy.Subscriber('/livox/imu', Imu, lambda m: imus.append((m.header.stamp.to_sec(), m)), queue_size=64)
    rospy.Subscriber('/Odometry', Odometry, lambda m: odoms.append((m.header.stamp.to_sec(), m)), queue_size=64)
    gts = deque(maxlen=4000)
    if args.gt_topic:
        rospy.Subscriber(args.gt_topic, Odometry,
                         lambda m: gts.append((m.header.stamp.to_sec(), m)), queue_size=64)
    deadline = time.time() + args.seconds
    while time.time() < deadline and not rospy.is_shutdown():
        time.sleep(.2)

    # 回调仍在跑：先取快照再统计，避免 deque 迭代期被回调修改。
    clouds, imu_snap, odom_snap = list(clouds), list(imus), list(odoms)
    result = {'label': args.label, 'seconds': args.seconds,
              'sim_time': bool(rospy.get_param('/use_sim_time', False))}
    if clouds:
        msg = clouds[-1]
        result['cloud'] = {
            'count': len(clouds),
            'width': msg.width, 'height': msg.height, 'point_step': msg.point_step,
            'fields': [{'name': f.name, 'offset': f.offset, 'datatype': f.datatype}
                       for f in msg.fields],
            'frame_id': msg.header.frame_id,
            'stamp_first': clouds[0].header.stamp.to_sec(),
            'stamp_last': msg.header.stamp.to_sec(),
        }
        span = result['cloud']['stamp_last'] - result['cloud']['stamp_first']
        if span > 0:
            result['cloud']['hz'] = round((len(clouds) - 1) / span, 3)
    else:
        result['cloud'] = None

    def rate(samples):
        if len(samples) < 2:
            return None
        span = samples[-1][0] - samples[0][0]
        return round((len(samples) - 1) / span, 3) if span > 0 else None

    result['imu'] = {
        'count': len(imu_snap), 'hz': rate(imu_snap),
        'acc_norm_mean': (round(sum(math.sqrt(m.linear_acceleration.x ** 2
                                              + m.linear_acceleration.y ** 2
                                              + m.linear_acceleration.z ** 2)
                                   for _s, m in imu_snap) / len(imu_snap), 4) if imu_snap else None),
        'frame_id': imu_snap[-1][1].header.frame_id if imu_snap else None,
    }
    zs = [m.pose.pose.position.z for _s, m in odom_snap]
    if args.gt_topic:
        gt_snap = list(gts)
        errors = []
        stamps = [stamp for stamp, _m in odom_snap]
        for stamp, message in odom_snap:
            # 同一 sim 时钟下按最近戳配对；超过 20 ms 视为不可比，不进统计。
            if not gt_snap:
                break
            near = min(gt_snap, key=lambda item: abs(item[0] - stamp))
            if abs(near[0] - stamp) > .02:
                continue
            a = message.pose.pose.position
            b = near[1].pose.pose.position
            errors.append(math.sqrt((a.x - b.x) ** 2 + (a.y - b.y) ** 2 + (a.z - b.z) ** 2))
        result['gt'] = {
            'topic': args.gt_topic, 'count': len(gt_snap),
            'paired': len(errors),
            'err_m_mean': round(sum(errors) / len(errors), 4) if errors else None,
            'err_m_max': round(max(errors), 4) if errors else None,
            'est_stamps': len(stamps),
        }
    result['odometry'] = {
        'count': len(odom_snap), 'hz': rate(odom_snap),
        'z_first': round(zs[0], 6) if zs else None,
        'z_last': round(zs[-1], 6) if zs else None,
        'z_mean': round(sum(zs) / len(zs), 6) if zs else None,
        'z_min': round(min(zs), 6) if zs else None,
        'z_max': round(max(zs), 6) if zs else None,
        'frame_id': odom_snap[-1][1].child_frame_id if odom_snap else None,
    }
    with open(args.out, 'w', encoding='utf-8') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=1)
    print(json.dumps({k: result[k] for k in ('label', 'sim_time', 'cloud', 'imu', 'odometry')},
                     ensure_ascii=False)[:1200])
    return 0


if __name__ == '__main__':
    sys.exit(main())
