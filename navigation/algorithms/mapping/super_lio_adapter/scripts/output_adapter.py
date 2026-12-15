#!/usr/bin/env python3
"""super_lio 输出契约适配：把 super_lio 的 world 系重基到首帧 body 系（camera_init）。

super_lio 的 world 是重力对齐水平系（kf_align_gravity=true 默认），body(IMU) 相对它
带安装俯仰；faster_lio 的 camera_init 是**首帧 body 系（raw）**。两者不能只换帧名：
那样 map→camera_init 锚点（15° 下倾）会把安装倾角算两次。

本节点在收到第一条 /lio/odom 时锁定 T0=(R0,p0)，此后：
  - /Odometry：pose = T0^-1 * T(t)（camera_init→body，起点单位位姿）
  - TF camera_init→body：同上
  - /cloud_registered：把 world 系点云按 T0^-1 变换到 camera_init；
    首条 odom 之前的点云丢弃（帧未定义）。
参数 rebase_first_frame=false 可退回"只换帧名"的旧行为（仅调试用）。
"""
import numpy as np
import rospy
import tf2_ros
from geometry_msgs.msg import TransformStamped
from nav_msgs.msg import Odometry
from sensor_msgs.msg import PointCloud2


def quat_matrix(q):
    x, y, z, w = q.x, q.y, q.z, q.w
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ])


def matrix_quat(m):
    w = np.sqrt(max(0.0, 1.0 + m[0, 0] + m[1, 1] + m[2, 2])) / 2.0
    if w < 1e-8:
        return (0.0, 0.0, 0.0, 1.0)
    x = (m[2, 1] - m[1, 2]) / (4 * w)
    y = (m[0, 2] - m[2, 0]) / (4 * w)
    z = (m[1, 0] - m[0, 1]) / (4 * w)
    return (x, y, z, w)


class OutputAdapter(object):
    def __init__(self):
        self.frame = rospy.get_param('~frame_id', 'camera_init')
        self.child = rospy.get_param('~child_frame_id', 'body')
        self.rebase = bool(rospy.get_param('~rebase_first_frame', True))
        self.odom_pub = rospy.Publisher(rospy.get_param('~output_odom', '/Odometry'),
                                        Odometry, queue_size=100)
        self.cloud_pub = rospy.Publisher(rospy.get_param('~output_cloud', '/cloud_registered'),
                                         PointCloud2, queue_size=20)
        self.broadcaster = tf2_ros.TransformBroadcaster()
        self.origin = None
        rospy.Subscriber(rospy.get_param('~input_odom', '/lio/odom'), Odometry,
                         self.on_odom, queue_size=100)
        rospy.Subscriber(rospy.get_param('~input_cloud', '/lio/cloud_world'), PointCloud2,
                         self.on_cloud, queue_size=20, buff_size=64 * 1024 * 1024)

    def _rebase(self, position, orientation):
        rotation = quat_matrix(orientation)
        point = np.array([position.x, position.y, position.z])
        if self.origin is None:
            if self.rebase:
                self.origin = (rotation.copy(), point.copy())
        if self.origin is None:
            return point, rotation
        r0, p0 = self.origin
        return r0.T @ (point - p0), r0.T @ rotation

    def on_odom(self, msg):
        point, rotation = self._rebase(msg.pose.pose.position, msg.pose.pose.orientation)
        qx, qy, qz, qw = matrix_quat(rotation)
        msg.header.frame_id = self.frame
        msg.child_frame_id = self.child
        msg.pose.pose.position.x, msg.pose.pose.position.y, msg.pose.pose.position.z = point
        msg.pose.pose.orientation.x, msg.pose.pose.orientation.y = qx, qy
        msg.pose.pose.orientation.z, msg.pose.pose.orientation.w = qz, qw
        if self.origin is not None:
            r0 = self.origin[0]
            for field in ('linear', 'angular'):
                twist = getattr(msg.twist.twist, field)
                vec = r0.T @ np.array([twist.x, twist.y, twist.z])
                twist.x, twist.y, twist.z = vec
        self.odom_pub.publish(msg)
        transform = TransformStamped()
        transform.header = msg.header
        transform.header.frame_id = self.frame
        transform.child_frame_id = self.child
        transform.transform.translation.x, transform.transform.translation.y = point[0], point[1]
        transform.transform.translation.z = point[2]
        transform.transform.rotation = msg.pose.pose.orientation
        self.broadcaster.sendTransform(transform)

    def on_cloud(self, msg):
        if self.rebase and self.origin is None:
            return
        r0, p0 = (None, None) if not self.rebase else self.origin
        cloud = PointCloud2()
        cloud.header = msg.header
        cloud.header.frame_id = self.frame
        cloud.height, cloud.width = msg.height, msg.width
        cloud.fields, cloud.is_bigendian, cloud.is_dense = msg.fields, msg.is_bigendian, msg.is_dense
        cloud.point_step, cloud.row_step = msg.point_step, msg.row_step
        data = np.frombuffer(msg.data, dtype=np.uint8).copy()
        if r0 is not None and msg.point_step >= 12 and data.size:
            points = data.reshape(-1, msg.point_step)
            xyz = points[:, :12].copy().view('<f4').reshape(-1, 3).astype(np.float64)
            xyz = (xyz - p0) @ r0
            points[:, :12] = np.asarray(xyz, dtype='<f4').view(np.uint8).reshape(-1, 12)
        cloud.data = data.tobytes()
        self.cloud_pub.publish(cloud)


if __name__ == '__main__':
    rospy.init_node('super_lio_output_adapter')
    OutputAdapter()
    rospy.spin()
