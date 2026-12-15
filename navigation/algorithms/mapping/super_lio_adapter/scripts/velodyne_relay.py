#!/usr/bin/env python3
"""Convert a generic PointCloud2 into super_lio VELO32 (velodyne_ros::Point) layout.

super_lio 的 VELO32 handler 用 pcl::fromROSMsg<velodyne_ros::Point> 按字段名读取
x/y/z/intensity/time/ring；Mid-360 真机云没有 time/ring（逐点时间在 offset_time 或缺失），
直接把原云灌进去会字段不匹配。本 relay 输出 32 字节/点的统一布局：
  x,y,z float32(0/4/8) intensity float32(16) time float32(20) ring uint16(24)
time 语义 = 帧内相对秒。输入已有 float seconds 的 time 则透传；有 offset_time(纳秒) 则 ×1e-9；
都没有则 0（该帧不去畸变）。输入本来就是该布局时原样重发（仿真链无额外开销）。
"""
import numpy as np
import rospy
import sensor_msgs.point_cloud2 as pc2
from sensor_msgs.msg import PointCloud2, PointField

OUT_DTYPE = np.dtype({'names': ['x', 'y', 'z', 'pad0', 'intensity', 'time', 'ring', 'pad1'],
                      'formats': ['<f4', '<f4', '<f4', '<f4', '<f4', '<f4', '<u2', '<u2'],
                      'offsets': [0, 4, 8, 12, 16, 20, 24, 26],
                      'itemsize': 32})
OUT_FIELDS = [PointField('x', 0, PointField.FLOAT32, 1),
              PointField('y', 4, PointField.FLOAT32, 1),
              PointField('z', 8, PointField.FLOAT32, 1),
              PointField('intensity', 16, PointField.FLOAT32, 1),
              PointField('time', 20, PointField.FLOAT32, 1),
              PointField('ring', 24, PointField.UINT16, 1)]


def _field_map(msg):
    return {field.name: field for field in msg.fields}


def already_velodyne(msg):
    names = [field.name for field in msg.fields]
    return msg.point_step == 32 and names[:3] == ['x', 'y', 'z'] and \
        'intensity' in names and 'time' in names and 'ring' in names


def convert(msg):
    names = _field_map(msg)
    keys = ['x', 'y', 'z']
    wanted = keys + [key for key in ('intensity', 'time', 'offset_time', 'ring', 'line') if key in names]
    points = list(pc2.read_points(msg, field_names=wanted, skip_nans=True))
    count = len(points)
    out = np.zeros(count, dtype=OUT_DTYPE)
    if count:
        arr = np.asarray(points, dtype=np.float64)
        index = {key: wanted.index(key) for key in wanted}
        out['x'], out['y'], out['z'] = arr[:, index['x']], arr[:, index['y']], arr[:, index['z']]
        out['intensity'] = arr[:, index['intensity']] if 'intensity' in index else 1.0
        if 'time' in index:
            out['time'] = arr[:, index['time']].astype(np.float32)
        elif 'offset_time' in index:
            out['time'] = (arr[:, index['offset_time']] * 1e-9).astype(np.float32)
        if 'ring' in index:
            out['ring'] = arr[:, index['ring']].astype(np.uint16)
        elif 'line' in index:
            out['ring'] = arr[:, index['line']].astype(np.uint16)
    cloud = PointCloud2()
    cloud.header = msg.header
    cloud.height, cloud.width = 1, count
    cloud.fields = OUT_FIELDS
    cloud.is_bigendian = False
    cloud.is_dense = True
    cloud.point_step, cloud.row_step = 32, 32 * count
    cloud.data = out.tobytes()
    return cloud


class Relay(object):
    def __init__(self):
        self.publisher = rospy.Publisher(rospy.get_param('~output_topic', '/rslidar_points_velo'),
                                         PointCloud2, queue_size=20)
        topic = rospy.get_param('~input_topic', '/rslidar_points')
        self.direct = 0
        self.converted = 0
        self.subscriber = rospy.Subscriber(topic, PointCloud2, self.on_cloud, queue_size=20,
                                           buff_size=64 * 1024 * 1024)
        rospy.loginfo('[velodyne_relay] %s -> %s', topic, rospy.get_param('~output_topic'))

    def on_cloud(self, msg):
        if already_velodyne(msg):
            self.direct += 1
            self.publisher.publish(msg)
            return
        self.converted += 1
        self.publisher.publish(convert(msg))
        if self.converted == 1:
            rospy.loginfo('[velodyne_relay] converted schema: %s',
                          ','.join(field.name for field in msg.fields))


if __name__ == '__main__':
    rospy.init_node('velodyne_relay')
    Relay()
    rospy.spin()
