#!/usr/bin/env python3
"""订阅一帧 PointCloud2 并写成 ASCII PCD（传感器采集原始数据，供离线建图复现）。

只写指定输出文件，不改地图/registry。用于真实斜坡等场景的"采集→地图"链路。
"""
import argparse
import sys
import time

import rospy
from sensor_msgs import point_cloud2
from sensor_msgs.msg import PointCloud2


def transform_points(points, params):
    """把 rslidar 系点批量变到 map 系：p_map = Rz(y)Ry(p)Rx(r) p + t。

    参数按 "roll,pitch,yaw,tx,ty,tz"（角度制）。显式声明，不做"原点等价"假设。
    """
    import math
    import numpy as np
    roll, pitch, yaw, tx, ty, tz = params
    rr, pp, yy = [math.radians(value) for value in (roll, pitch, yaw)]
    rx = np.array([[1, 0, 0], [0, math.cos(rr), -math.sin(rr)],
                   [0, math.sin(rr), math.cos(rr)]])
    ry = np.array([[math.cos(pp), 0, math.sin(pp)], [0, 1, 0],
                   [-math.sin(pp), 0, math.cos(pp)]])
    rz = np.array([[math.cos(yy), -math.sin(yy), 0],
                   [math.sin(yy), math.cos(yy), 0], [0, 0, 1]])
    rotation = rz @ ry @ rx
    array = np.asarray(points, dtype=float).reshape(-1, 3) @ rotation.T
    array += np.array([tx, ty, tz])
    return [tuple(row) for row in array]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--topic', default='/rslidar_points')
    parser.add_argument('--out', required=True)
    parser.add_argument('--timeout', type=float, default=15.0)
    parser.add_argument('--frames', type=int, default=1,
                        help='累积帧数；>1 用于连续支撑源的多帧采集')
    parser.add_argument('--stride-s', type=float, default=0.12,
                        help='帧间最小间隔（秒）')
    parser.add_argument('--transform', default='',
                        help='rslidar->map "roll,pitch,yaw,tx,ty,tz"（角度/米）；空=不变换')
    args = parser.parse_args()
    rospy.init_node('cloud_to_pcd', anonymous=True)
    points = []
    frame_id = ''
    for index in range(max(1, args.frames)):
        message = rospy.wait_for_message(args.topic, PointCloud2, timeout=args.timeout)
        frame_id = message.header.frame_id
        points.extend(point for point in point_cloud2.read_points(
            message, field_names=('x', 'y', 'z'), skip_nans=True))
        if index + 1 < max(1, args.frames):
            time.sleep(max(0.0, args.stride_s))
    if args.transform:
        params = [float(value) for value in args.transform.split(',')]
        if len(params) != 6:
            raise SystemExit('--transform 需要 "roll,pitch,yaw,tx,ty,tz"')
        points = transform_points(points, params)
    with open(args.out, 'w', encoding='utf-8') as handle:
        handle.write('# .PCD v0.7 - Point Cloud Data file format\n')
        handle.write('VERSION 0.7\nFIELDS x y z\nSIZE 4 4 4\nTYPE F F F\n'
                     'COUNT 1 1 1\n')
        handle.write('WIDTH %d\nHEIGHT 1\nVIEWPOINT 0 0 0 1 0 0 0\n' % len(points))
        handle.write('POINTS %d\nDATA ascii\n' % len(points))
        for x, y, z in points:
            handle.write('%.6f %.6f %.6f\n' % (x, y, z))
    print('points %d frames %d frame %s -> %s'
          % (len(points), max(1, args.frames), frame_id, args.out))
    return 0


if __name__ == '__main__':
    sys.exit(main())
