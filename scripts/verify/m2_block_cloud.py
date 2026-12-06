#!/usr/bin/env python3
"""Adapt the standard gazebo_ros_block_laser PointCloud to the simulator cloud.

The block laser plugin publishes sensor_msgs/PointCloud (channels x/y/z/...),
while sim_adapter's sensor_cloud path expects a PointCloud2 with the 32-byte
PointXYZI-padded layout.  This relay preserves the header and republishes the
same points in that layout; it is an install-only test asset.
"""
import argparse
import struct

import rospy
from sensor_msgs.msg import PointCloud, PointCloud2, PointField
from std_msgs.msg import Header


FIELDS = [
    PointField('x', 0, PointField.FLOAT32, 1),
    PointField('y', 4, PointField.FLOAT32, 1),
    PointField('z', 8, PointField.FLOAT32, 1),
    PointField('intensity', 16, PointField.FLOAT32, 1),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--in-topic', default='/block/lidar')
    ap.add_argument('--out-topic', default='/pcl_render_node/sensor_cloud')
    args = ap.parse_args()
    rospy.init_node('m2_block_cloud', anonymous=True)
    pub = rospy.Publisher(args.out_topic, PointCloud2, queue_size=2)

    def on_cloud(msg):
        channels = {c.name.lower(): c.values for c in msg.channels}
        intensity = channels.get('intensity')
        n = len(msg.points)
        data = bytearray(n * 32)
        for i, point in enumerate(msg.points):
            base = i * 32
            struct.pack_into('<fff', data, base, point.x, point.y, point.z)
            value = float(intensity[i]) if intensity and i < len(intensity) else 100.0
            struct.pack_into('<f', data, base + 16, value)
        out = PointCloud2()
        out.header = Header(stamp=msg.header.stamp, frame_id=msg.header.frame_id or 'rslidar')
        out.height, out.width = 1, n
        out.fields = FIELDS
        out.is_bigendian, out.is_dense = False, True
        out.point_step, out.row_step = 32, 32 * n
        out.data = bytes(data)
        pub.publish(out)

    rospy.Subscriber(args.in_topic, PointCloud, on_cloud, queue_size=2)
    rospy.spin()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())