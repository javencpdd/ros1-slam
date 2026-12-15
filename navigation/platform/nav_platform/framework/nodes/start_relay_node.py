#!/usr/bin/env python3
"""起点的生产侧中继：把估计位姿转成全局规划的 start。

为什么需要（2026-11-29 实测）：M2 图的边表把 `global.start` 声明成
`source: operator`，裸图夹具不提供它，于是 Support 全局永远停在
`E_PLAN_NOT_READY`（topic_node.py:112：map/start/goal 任一为 None），
下游 local 拿不到 goal、`/cmd_vel` 恒零。这不是容差问题，是接线缺一环。

语义：start 就是"当前估计位姿"，由本节点自动化，替代人工给点。
安全约束（与"生产 TF 与导航位姿同源同许可"一致）：
  · 只在 `localization_ok` 为真时发布；定位失效立即停发，
    让全局进入 NOT_READY，而不是拿旧点继续规划。
  · 位姿超过 `~max_pose_age_s` 视为过期，停发。
  · 只在位姿发生有效位移/转角时重发（避免每帧刷爆全局重规划）。
不修改 `/nav/local/pose` 本身，也不覆盖任何定位输出。
"""
import json
import math

import rospy
from geometry_msgs.msg import PoseStamped
from std_msgs.msg import Bool, String


def _yaw(q):
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y),
                      1.0 - 2.0 * (q.y * q.y + q.z * q.z))


def main():
    rospy.init_node('start_relay')
    pose_topic = rospy.get_param('~pose_topic', '/nav/local/pose')
    loc_topic = rospy.get_param('~localization_topic', '/nav/local/localization_ok')
    out_topic = rospy.get_param('~start_topic', '/nav/3d/global/start')
    max_age = float(rospy.get_param('~max_pose_age_s', 0.5))
    min_move = float(rospy.get_param('~min_move_m', 0.05))
    min_turn = float(rospy.get_param('~min_turn_rad', 0.05))
    # ★高度基准★：/nav/local/pose 是**机体**位姿（m2 实测 z≈0.1125），
    # 而支撑面是**地面**（z≈0）。Support 的 start 要地面接触点，不是机体中心。
    # 这里只做显式平移，不放宽任何关联/净空/到达判据。
    z_offset = float(rospy.get_param('~start_z_offset_m', 0.0))

    # ★必须 latch★（2026-11-29 实测）：起点是**状态**不是流。第一次实测 published=1 但
    # 全局仍 NOT_READY —— 因为那一条在全局订阅之前就发了，普通 publisher 之后订阅收不到。
    pub = rospy.Publisher(out_topic, PoseStamped, queue_size=5, latch=True)
    status_pub = rospy.Publisher('~status', String, queue_size=5, latch=True)
    state = {'published': 0, 'held': 0, 'loc_ok': False, 'last_error': None,
             'z_offset_m': z_offset}
    last = {'pose': None, 't': None, 'yaw': None}

    def publish_status():
        status_pub.publish(String(data=json.dumps(state)))

    def on_loc(message):
        state['loc_ok'] = bool(message.data)

    def on_pose(message):
        stamp = message.header.stamp.to_sec()
        if message.header.frame_id != 'map':
            state['last_error'] = 'frame=%s' % message.header.frame_id
            state['held'] += 1
            return
        age = rospy.get_time() - stamp
        if age > max_age:
            state['last_error'] = 'stale %.3fs' % age
            state['held'] += 1
            return
        if not state['loc_ok']:
            # 定位未通过：不发 start，让全局停在 NOT_READY（不许拿旧点续规划）
            state['last_error'] = 'localization_not_ok'
            state['held'] += 1
            return
        p = message.pose.position
        yaw = _yaw(message.pose.orientation)
        prev, prev_yaw = last['pose'], last['yaw']
        moved = (prev is None
                 or math.hypot(p.x - prev[0], p.y - prev[1]) >= min_move
                 or (prev_yaw is not None and abs(yaw - prev_yaw) >= min_turn))
        if not moved:
            state['held'] += 1
            return
        out = PoseStamped()
        out.header = message.header
        out.pose = message.pose
        out.pose.position.z = p.z + z_offset
        pub.publish(out)
        state.update(published=state['published'] + 1, last_error=None)
        last.update(pose=(p.x, p.y, p.z), t=stamp, yaw=yaw)

    rospy.Subscriber(loc_topic, Bool, on_loc, queue_size=5)
    rospy.Subscriber(pose_topic, PoseStamped, on_pose, queue_size=20)
    timer = rospy.Timer(rospy.Duration(1.0), lambda _e: publish_status())
    publish_status()
    rospy.loginfo('[start_relay] %s -> %s (loc gate=%s, max_age=%.2fs)',
                  pose_topic, out_topic, loc_topic, max_age)
    rospy.spin()
    timer.shutdown()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
