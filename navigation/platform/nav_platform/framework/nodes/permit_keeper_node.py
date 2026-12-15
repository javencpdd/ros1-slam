#!/usr/bin/env python3
"""许可申请者：任务在跑时持续申请运动许可（R2-06 运行期 enable/授权链路）。

为什么需要它：Safety 只在收到 `v9.permit_request/1` 且前置满足时开窗；没有申请者，
整条 EST 链会一直停在 HOLD（"节点都 ready、就是不动"）。

策略：只在**任务确实在跑**（BT 的 leg_active 为真）时申请；任务结束立即停手，
让许可按 TTL 自然过期回 HOLD。不申请"常驻许可"。
"""
import json
import os
import sys
import time

import rospy
from geometry_msgs.msg import PoseStamped
from std_msgs.msg import String
from std_srvs.srv import Trigger

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main():
    rospy.init_node('nav_permit_keeper')
    permit_topic = rospy.get_param('~permit_topic', '/nav/safety/permit_request')
    status_topic = rospy.get_param('~bt_status_topic', '/nav/bt/status')
    def _as_list(value, default):
        """列表参数防呆：roslaunch 的 `<param value="[a]">` 会落成字符串，逐字符迭代
        会把 "[" 当成 source 发出去（实测：safety 判 E_SAFETY_SOURCE_UNKNOWN，
        表面现象是"申请一直没被批准"）。这里同时接受 list 与 JSON 字符串。"""
        if isinstance(value, (list, tuple)):
            return list(value)
        if isinstance(value, str):
            text = value.strip()
            try:
                parsed = json.loads(text.replace("'", '"'))
                if isinstance(parsed, list):
                    return [str(item) for item in parsed]
            except ValueError:
                pass
            if text.startswith('[') and text.endswith(']'):
                text = text[1:-1]
            return [item.strip().strip("'\"") for item in text.split(',') if item.strip()]
        return list(default)

    def json_or_none(text):
        try:
            return json.loads(text or '')
        except (TypeError, ValueError):
            return None

    sources = _as_list(rospy.get_param('~sources', ['navigation']), ['navigation'])
    capabilities = _as_list(rospy.get_param('~capabilities', ['planar_twist']), ['planar_twist'])
    period_s = float(rospy.get_param('~period_s', 0.3))

    # ★申请窗口提前到"目标已提交"★（R2-06 实跑根因之二）：BT 的 leg_active 要等
    # 全局规划→path_goal 逐点下发之后才置位，而局部规划器在收到第一个 waypoint 时
    # 就已经出速度；实测 local 首帧非零在 t=1.59s，许可到 t=1.73s 才批，整段速度
    # 被 E_SAFETY_NOT_ACTIVE 丢掉，后续轨迹结束 → /cmd_vel 恒零。
    # 边界：这里只**申请**（goal 不是运动许可），Safety 仍独立判健康/代次/锁存；
    # 任务一有 outcome 或超过 goal_hold_s 立即停手，不留常驻许可。
    goal_topic = rospy.get_param('~goal_topic', '/nav/bt/goal')
    goal_hold_s = float(rospy.get_param('~goal_hold_s', 5.0))
    stop_status_topic = rospy.get_param('~stop_status_topic', '/nav/safety/stop_status')
    state = {'active': False, 'blocked': None, 'head': '',
             'goal_seen_at': None, 'stopped': True, 'stopped_seq': 0,
             'goal_pending': False, 'last_seq': 0}
    pub = rospy.Publisher(permit_topic, String, queue_size=5)
    safety_status_topic = rospy.get_param('~safety_status_topic', '/nav/safety/status')
    enable_service = rospy.get_param('~enable_service', '/safety_core/enable')

    def on_goal(_msg):
        # 新目标才能解除停止锁：否则停止/取消后 keeper 会在 goal_hold 窗口内自动
        # 重新申请许可，Safety 被 enable 回 ACTIVE —— 停止语义被悄悄撤销。
        state['goal_seen_at'] = time.monotonic()
        state['goal_pending'] = True
        state['stopped'] = False

    rospy.Subscriber(goal_topic, PoseStamped, on_goal, queue_size=5)

    def on_stop_status(msg):
        payload = json_or_none(msg.data) or {}
        if payload.get('stage') in ('accepted', 'revoked', 'suppressed'):
            state['stopped'] = True
            state['goal_pending'] = False
            state['goal_seen_at'] = None

    rospy.Subscriber(stop_status_topic, String, on_stop_status, queue_size=5)

    def wants_permit():
        if state['stopped']:
            return False
        if state['active']:
            return True
        seen = state['goal_seen_at']
        return seen is not None and (time.monotonic() - seen) <= goal_hold_s

    def on_status(msg):
        try:
            payload = json.loads(msg.data)
        except ValueError:
            return
        outcome = payload.get('outcome')
        seq = payload.get('current_seq')
        state['active'] = bool(payload.get('leg_active')) and not outcome
        # 任务序号前进＝BT 真的接了新目标：此时才允许解除停止锁。
        if seq is not None and seq > state['last_seq']:
            state['last_seq'] = seq
            state['goal_pending'] = False
            if not outcome:
                state['stopped'] = False
        if outcome and not state['goal_pending']:
            # 终态锁停止；新目标在 BT 接受前会持续收到上一条 outcome，
            # 用 goal_pending 挡住，避免把新任务误判成终态（实测恢复轮卡死）。
            state['stopped'] = True
            state['goal_seen_at'] = None
            state['stopped_seq'] = payload.get('outcome_seq') or seq or 0

    def on_safety(msg):
        # ★许可申请者不是授权者★：Safety 一旦锁存故障/急停，本节点只做一件事——停手。
        # 继续申请等于绕过 Safety 的显式授权与故障锁存。
        text = msg.data or ''
        head = text.split('|', 1)[0]
        state['head'] = head
        state['blocked'] = head if head in ('FAULT', 'ESTOP') else None
        if 'latched' in text:
            state['blocked'] = 'latched'

    rospy.Subscriber(safety_status_topic, String, on_safety, queue_size=5)

    rospy.Subscriber(status_topic, String, on_status, queue_size=5)
    seq = 0
    rate = rospy.Rate(1.0 / max(0.05, period_s))
    while not rospy.is_shutdown():
        if state['blocked']:
            rate.sleep()
            continue
        if wants_permit() and state['head'] == 'HOLD':
            # HOLD 只能被显式使能解除；这里只**申请**使能，能否成功由 Safety 判
            # （FAULT/ESTOP 锁存时它会拒绝，本节点不做任何绕过）。
            try:
                rospy.wait_for_service(enable_service, timeout=0.5)
                rospy.ServiceProxy(enable_service, Trigger)()
            except Exception as error:                   # noqa: BLE001 - 服务缺失只记录
                rospy.logwarn_throttle(10, '[permit] enable unavailable: %s', error)
        if wants_permit():
            seq += 1
            pub.publish(String(data=json.dumps({
                'type_id': 'v9.permit_request/1', 'schema_version': 1, 'seq': seq,
                'sources': list(sources), 'capabilities': list(capabilities)},
                sort_keys=True)))
        rate.sleep()


if __name__ == '__main__':
    main()
