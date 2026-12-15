#!/usr/bin/env python3
"""运动请求适配节点：Twist → v9.motion_request/1（R2-06 控制链缺口）。

职责只有一条：把执行器（局部规划器）输出的 Twist 打包成 Safety 认可的候选运动请求。
不授权、不写 /cmd_vel、不判断该不该动 —— 那些是 Safety 的事。
"""
import json
import os
import sys

import rospy
from geometry_msgs.msg import Twist
from std_msgs.msg import String

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from nav_platform.adapters.motion_adapter import MotionAdapterPolicy  # noqa: E402


def main():
    rospy.init_node('nav_safety_candidate_adapter')
    in_topic = rospy.get_param('~in_topic', '/nav/local/cmd_vel_3d')
    out_topic = rospy.get_param('~out_topic', '/nav/safety/candidate')
    rate_hz = float(rospy.get_param('~rate_hz', 20.0))
    policy = MotionAdapterPolicy(
        robot_id=rospy.get_param('~robot_id', 'robot'),
        capability_version=rospy.get_param('~capability_version', 'cap-1'),
        frame=rospy.get_param('~frame', 'base_link'),
        source_id=rospy.get_param('~source_id', 'navigation'),
        sender=rospy.get_param('~sender', 'nav_safety_candidate_adapter'),
        ttl_s=float(rospy.get_param('~ttl_s', 0.3)),
        stale_s=float(rospy.get_param('~stale_s', 0.3)),
        generation=int(rospy.get_param('~execution_generation', 0)))

    pub = rospy.Publisher(out_topic, String, queue_size=5)

    # ★代次只能取自 Safety 自己发布的状态★（不能由本节点自增，也不能从任务状态猜）。
    # Safety 撤权换代后，候选必须重新声明当前代次；同时 policy 会丢弃旧源，
    # 防止撤权前的速度被贴上新代次复活。
    safety_status_topic = rospy.get_param('~safety_status_topic', '/nav/safety/status')

    def on_safety_status(msg):
        text = msg.data or ''
        marker = 'gen='
        if marker not in text:
            return
        try:
            value = int(text.split(marker, 1)[1].split('|', 1)[0])
        except (ValueError, IndexError):
            return
        if policy.set_generation(value):
            rospy.loginfo('[candidate] adopted safety generation=%s (old source dropped)', value)

    rospy.Subscriber(safety_status_topic, String, on_safety_status, queue_size=5)

    def on_twist(msg):
        policy.ingest((msg.linear.x, msg.linear.y, msg.linear.z, msg.angular.z),
                      rospy.get_time())

    rospy.Subscriber(in_topic, Twist, on_twist, queue_size=5)
    rospy.loginfo('[candidate] %s -> %s（%.0f Hz, stale=%.2fs）',
                  in_topic, out_topic, rate_hz, policy.stale_s)

    rate = rospy.Rate(rate_hz)
    while not rospy.is_shutdown():
        payload = policy.request(rospy.get_time())
        if payload is None:
            # 源失效且降级用尽：停发，让下游按"没有候选/失联"处理，而不是被零候选骗着。
            if policy.last_reason == 'invalidated' and not getattr(policy, '_warned', False):
                rospy.logwarn('[candidate] source invalidated (stale>=%.2fs): stop publishing',
                              policy.stale_s)
                policy._warned = True
            rate.sleep()
            continue
        if getattr(policy, '_warned', False) and policy.last_reason == 'fresh':
            rospy.loginfo('[candidate] source recovered')
            policy._warned = False
        pub.publish(String(data=json.dumps(payload, sort_keys=True, allow_nan=False)))
        rate.sleep()


if __name__ == '__main__':
    main()
