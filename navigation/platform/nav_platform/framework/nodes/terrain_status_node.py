#!/usr/bin/env python3
"""地形感知的正式输出：`v9.terrain_status/1`（只报事实，不授运动权）。

为什么单独成节点（R3-03 二.4）：地形、台阶、坡度、净空过去只以**纯函数**形式存在
（`stair_ahead.py`、`terrain_observer.py`），谁要用谁自己算，没有对外话题、没有时效、
也没法被独立评价。这里把它们收敛成一个可核对的事实源：

* 输入：支撑地图（`std_msgs/String` JSON，latched）+ 估计位姿（`PoseStamped`，frame map）
* 输出：`~status_topic`（默认 `/nav/perception/terrain_status`，`std_msgs/String` JSON）
* 不输出速度、许可、步态，也不猜接触状态；未观测一律用哨兵值 + `state` 标注
* 纯构造逻辑在 `terrain_status.py`，本文件只做取输入、计时与发布
"""
import json
import math
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(_HERE))

import rospy
from geometry_msgs.msg import PoseStamped
from std_msgs.msg import String

import terrain_status as terrain


def main():
    rospy.init_node('terrain_status')
    map_topic = rospy.get_param('~map_topic', '/nav_support_map')
    pose_topic = rospy.get_param('~pose_topic', '/nav/local/pose')
    status_topic = rospy.get_param('~status_topic', '/nav/perception/terrain_status')
    ttl_s = float(rospy.get_param('~ttl_s', 0.5))
    max_age_s = float(rospy.get_param('~input_max_age_s', 1.0))
    lookahead_m = float(rospy.get_param('~lookahead_m', 1.5))
    rate_hz = float(rospy.get_param('~rate_hz', 5.0))
    if not (0.001 <= ttl_s <= 60.0) or not (0.001 <= max_age_s <= 60.0) or lookahead_m <= 0.:
        rospy.logfatal('terrain_status: ttl_s/input_max_age_s must be in [0.001,60], lookahead_m > 0')
        return 1
    if not 0.1 <= rate_hz <= 50.:
        rospy.logfatal('terrain_status: rate_hz must be in [0.1, 50]')
        return 1

    state = {'map': None, 'map_at': -1e100, 'pose': None, 'pose_at': -1e100,
             'heading': None}
    publisher = rospy.Publisher(status_topic, String, queue_size=1)

    def on_map(message):
        try:
            value = json.loads(message.data)
        except ValueError:
            rospy.logwarn_throttle(5., 'terrain_status: map is not JSON')
            return
        if not isinstance(value, dict) or 'surfaces' not in value:
            rospy.logwarn_throttle(5., 'terrain_status: map has no surfaces')
            return
        state['map'], state['map_at'] = value, rospy.get_time()

    def on_pose(message):
        if message.header.frame_id != 'map':
            return
        point = message.pose.position
        orientation = message.pose.orientation
        # yaw 只用于"往哪边看台阶"，不是位姿契约的一部分（见 定位语义契约）。
        yaw = math.atan2(2.0 * (orientation.w * orientation.z + orientation.x * orientation.y),
                         1.0 - 2.0 * (orientation.y ** 2 + orientation.z ** 2))
        state['pose'] = (point.x, point.y, point.z)
        state['heading'] = yaw
        state['pose_at'] = rospy.get_time()

    rospy.Subscriber(map_topic, String, on_map, queue_size=1)
    rospy.Subscriber(pose_topic, PoseStamped, on_pose, queue_size=4)

    rate = rospy.Rate(rate_hz)
    while not rospy.is_shutdown():
        now = rospy.get_time()
        if state['map'] is None or state['pose'] is None:
            payload = terrain.not_ready(now, ttl_s)
        else:
            payload = terrain.build(state['map'], state['pose'], now, ttl_s, lookahead_m,
                                    now - state['pose_at'], now - state['map_at'], max_age_s,
                                    heading_rad=state['heading'])
        publisher.publish(String(data=json.dumps(payload, allow_nan=False)))
        rate.sleep()
    return 0


if __name__ == '__main__':
    sys.exit(main())
