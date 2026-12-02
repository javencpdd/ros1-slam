#!/usr/bin/env python3
"""订阅一帧 PointCloud2 并写成 ASCII PCD（传感器采集原始数据，供离线建图复现）。

只写指定输出文件，不改地图/registry。用于真实斜坡等场景的"采集→地图"链路。
"""
import argparse
import sys

import rospy
from sensor_msgs import point_cloud2
from sensor_msgs.msg import PointCloud2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--topic', default='/rslidar_points')
    parser.add_argument('--out', required=True)
    parser.add_argument('--timeout', type=float, default=15.0)
    args = parser.parse_args()
    rospy.init_node('cloud_to_pcd', anonymous=True)
    message = rospy.wait_for_message(args.topic, PointCloud2, timeout=args.timeout)
    points = [point for point in point_cloud2.read_points(
        message, field_names=('x', 'y', 'z'), skip_nans=True)]
    with open(args.out, 'w', encoding='utf-8') as handle:
        handle.write('# .PCD v0.7 - Point Cloud Data file format\n')
        handle.write('VERSION 0.7\nFIELDS x y z\nSIZE 4 4 4\nTYPE F F F\n'
                     'COUNT 1 1 1\n')
        handle.write('WIDTH %d\nHEIGHT 1\nVIEWPOINT 0 0 0 1 0 0 0\n' % len(points))
        handle.write('POINTS %d\nDATA ascii\n' % len(points))
        for x, y, z in points:
            handle.write('%.6f %.6f %.6f\n' % (x, y, z))
    print('points %d frame %s -> %s' % (len(points), message.header.frame_id, args.out))
    return 0


if __name__ == '__main__':
    sys.exit(main())
