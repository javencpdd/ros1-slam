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

import rospy
from std_msgs.msg import String

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main():
    rospy.init_node('v8_permit_keeper')
    permit_topic = rospy.get_param('~permit_topic', '/v8/safety/permit_request')
    status_topic = rospy.get_param('~bt_status_topic', '/v8/bt/status')
    sources = rospy.get_param('~sources', ['navigation'])
    capabilities = rospy.get_param('~capabilities', ['planar_twist'])
    period_s = float(rospy.get_param('~period_s', 0.3))

    state = {'active': False, 'blocked': None}
    pub = rospy.Publisher(permit_topic, String, queue_size=5)
    safety_status_topic = rospy.get_param('~safety_status_topic', '/v8/safety/status')

    def on_status(msg):
        try:
            payload = json.loads(msg.data)
        except ValueError:
            return
        state['active'] = bool(payload.get('leg_active')) and not payload.get('outcome')

    def on_safety(msg):
        # ★许可申请者不是授权者★：Safety 一旦锁存故障/急停，本节点只做一件事——停手。
        # 继续申请等于绕过 Safety 的显式授权与故障锁存。
        text = msg.data or ''
        head = text.split('|', 1)[0]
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
        if state['active']:
            seq += 1
            pub.publish(String(data=json.dumps({
                'type_id': 'v9.permit_request/1', 'schema_version': 1, 'seq': seq,
                'sources': list(sources), 'capabilities': list(capabilities)},
                sort_keys=True)))
        rate.sleep()


if __name__ == '__main__':
    main()
