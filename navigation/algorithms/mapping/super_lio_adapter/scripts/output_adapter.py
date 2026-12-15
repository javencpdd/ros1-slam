#!/usr/bin/env python3
"""super_lio 输出契约适配，对齐 faster_lio 的消费面。

super_lio 原生输出：/lio/odom（frame_id=world，IMU 系位姿，lidar 频率）、
/lio/cloud_world（frame_id=world，当前帧去畸变点云变换到 world）。
本节点输出平台契约：/Odometry（frame camera_init / child body）与 /cloud_registered
（frame camera_init），并广播 TF camera_init→body。
语义：super_lio 的 odom 即 IMU(body) 在 world 中的位姿，与 faster_lio 的
camera_init→body 同源，仅换帧名，不做额外外参变换；/lio/cloud_world 本就已按该位姿
变到 world，故只改 header.frame_id。若下游要 lidar 系点云，需另按 lidar_imu 外参变换
（本适配包不隐式做）。
"""
import rospy
import tf2_ros
from geometry_msgs.msg import TransformStamped
from nav_msgs.msg import Odometry
from sensor_msgs.msg import PointCloud2


class OutputAdapter(object):
    def __init__(self):
        self.frame = rospy.get_param('~frame_id', 'camera_init')
        self.child = rospy.get_param('~child_frame_id', 'body')
        self.odom_pub = rospy.Publisher(rospy.get_param('~output_odom', '/Odometry'),
                                        Odometry, queue_size=100)
        self.cloud_pub = rospy.Publisher(rospy.get_param('~output_cloud', '/cloud_registered'),
                                         PointCloud2, queue_size=20)
        self.broadcaster = tf2_ros.TransformBroadcaster()
        rospy.Subscriber(rospy.get_param('~input_odom', '/lio/odom'), Odometry,
                         self.on_odom, queue_size=100)
        rospy.Subscriber(rospy.get_param('~input_cloud', '/lio/cloud_world'), PointCloud2,
                         self.on_cloud, queue_size=20, buff_size=64 * 1024 * 1024)

    def on_odom(self, msg):
        msg.header.frame_id = self.frame
        msg.child_frame_id = self.child
        self.odom_pub.publish(msg)
        transform = TransformStamped()
        transform.header = msg.header
        transform.header.frame_id = self.frame
        transform.child_frame_id = self.child
        transform.transform.translation.x = msg.pose.pose.position.x
        transform.transform.translation.y = msg.pose.pose.position.y
        transform.transform.translation.z = msg.pose.pose.position.z
        transform.transform.rotation = msg.pose.pose.orientation
        self.broadcaster.sendTransform(transform)

    def on_cloud(self, msg):
        msg.header.frame_id = self.frame
        self.cloud_pub.publish(msg)


if __name__ == '__main__':
    rospy.init_node('super_lio_output_adapter')
    OutputAdapter()
    rospy.spin()
