#!/usr/bin/env python3
"""Reconstruct a 3D PointCloud2 from the standard Gazebo GPU ray LaserScan.

gpu_ray sensor spec: horizontal 720 (-pi..pi), vertical 32 (-0.1222..0.9076),
ranges flattened vertical-major (720 per ring, ring 0 = lowest elevation).
Publishes the PCL PointXYZI 32-byte layout expected by sim_adapter.
"""
import argparse
import math

import numpy as np
import rospy
from sensor_msgs.msg import LaserScan, PointCloud2, PointField


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--in-topic', default='/gpu/lidar')
    ap.add_argument('--out-topic', default='/pcl_render_node/sensor_cloud')
    ap.add_argument('--h', type=int, default=1440)
    ap.add_argument('--v', type=int, default=32)
    ap.add_argument('--hmin', type=float, default=-math.pi)
    ap.add_argument('--hmax', type=float, default=math.pi)
    ap.add_argument('--vmin', type=float, default=-0.1222)
    ap.add_argument('--vmax', type=float, default=0.9076)
    ap.add_argument('--range-min', type=float, default=0.2)
    ap.add_argument('--range-max', type=float, default=40.0)
    ap.add_argument('--mount-z', type=float, default=0.0,
                    help='sensor height above the cloud frame origin (m)')
    ap.add_argument('--mount-pitch', type=float, default=0.0,
                    help='lidar down-pitch relative to the cloud frame (rad)')
    args = ap.parse_args()

    rospy.init_node('m2_gpu3d_cloud', anonymous=True)
    pub = rospy.Publisher(args.out_topic, PointCloud2, queue_size=2)

    h_ang = np.linspace(args.hmin, args.hmax, args.h)
    v_ang = np.linspace(args.vmin, args.vmax, args.v)
    vv, hh = np.meshgrid(v_ang, h_ang, indexing='ij')
    cos_v = np.cos(vv).ravel()
    dirs = np.stack([cos_v * np.cos(hh.ravel()), cos_v * np.sin(hh.ravel()), np.sin(vv).ravel()], axis=1)
    n = args.h * args.v
    if len(dirs) != n:
        raise SystemExit('angle table size mismatch')

    def on_scan(msg):
        r = np.asarray(msg.ranges, dtype=np.float64)
        if r.size != n:
            rospy.logwarn_throttle(5.0, 'scan size %d != %d', r.size, n)
            return
        ok = np.isfinite(r) & (r >= args.range_min) & (r <= args.range_max)
        r = np.where(ok, r, 0.0)
        pts = dirs * r[:, None]
        pts = pts[ok]
        if args.mount_pitch or args.mount_z:
            cp, sp = math.cos(args.mount_pitch), math.sin(args.mount_pitch)
            ry = np.array([[cp, 0.0, sp], [0.0, 1.0, 0.0], [-sp, 0.0, cp]])
            pts = (pts - np.array([0.0, 0.0, args.mount_z])) @ ry.T
        m = len(pts)
        pc = PointCloud2()
        pc.header.stamp = msg.header.stamp
        pc.header.frame_id = 'rslidar'
        pc.height, pc.width, pc.point_step, pc.row_step = 1, m, 32, 32 * m
        pc.fields = [
            PointField('x', 0, PointField.FLOAT32, 1), PointField('y', 4, PointField.FLOAT32, 1),
            PointField('z', 8, PointField.FLOAT32, 1), PointField('intensity', 16, PointField.FLOAT32, 1)]
        pc.is_bigendian = False
        pc.is_dense = True
        raw = np.zeros((m, 32), dtype=np.uint8)
        f = raw.view(np.float32)
        f[:, 0] = pts[:, 0]
        f[:, 1] = pts[:, 1]
        f[:, 2] = pts[:, 2]
        f[:, 4] = 100.0
        pc.data = raw.tobytes()
        pub.publish(pc)

    rospy.Subscriber(args.in_topic, LaserScan, on_scan, queue_size=2)
    rospy.loginfo('m2_gpu3d_cloud up: %s -> %s (%dx%d)', args.in_topic, args.out_topic, args.h, args.v)
    rospy.spin()


if __name__ == '__main__':
    main()