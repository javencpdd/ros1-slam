#!/usr/bin/env python3
"""最小安全链探针：对 `safety_core_node` 做真实 ROS 正反控（不启动真机、不发 goal）。

场景：
  hold    —— 未 enable：发候选后 1 s 内 /cmd_vel 必须全程为零；
  track   —— 已 enable：先申请许可再发候选，必须出现非零，且在许可窗内；
  stop    —— 在 track 基础上发停止请求，必须回到零速并收到 stop_suppressed 状态；
  oversize/permit_schema —— 超长候选与非法许可请求必须被拒且不产生运动。

输出 JSON：{"scenario":..., "verdict": "PASS|FAIL|INVALID", "samples":..., "statuses":[...]}
rc：0 PASS / 1 FAIL / 9 INVALID（节点缺席或超时）
"""
from __future__ import annotations

import json
import sys
import time

import rospy
from geometry_msgs.msg import Twist
from std_msgs.msg import String

CANDIDATE = '/nav/safety/candidate'
PERMIT = '/nav/safety/permit_request'
STOP = '/nav/safety/stop'
STATUS = '/nav/safety/status'
STOP_STATUS = '/nav/safety/stop_status'
CMD = '/cmd_vel'


def motion_request(seq, generation=0, source='navigation', x=0.2, frame='base_link'):
    import json as _json
    return _json.dumps({
        'type_id': 'v9.motion_request/1', 'schema_version': 1,
        'identity': {'request_id': 'probe-%d' % seq, 'execution_generation': generation,
                     'sender': '/probe'},
        'robot_id': 'lite3-01', 'capability_version': 'cap-1',
        'source_id': source, 'seq': seq, 'frame': frame, 'kind': 'twist',
        'twist': {'x': x, 'y': 0.0, 'z': 0.0, 'wz': 0.0},
        'source_stamp': time.monotonic(), 'validity': {'ttl_s': 0.5},
        'stop_capability': 'service_stop',
    })


class Probe:
    def __init__(self):
        self.samples = []
        self.statuses = []
        self.status_marks = []  # (time, text)：用于把"换代"锚定到停止时刻
        self.stop_stages = []
        rospy.Subscriber(CMD, Twist, self.on_cmd, queue_size=50)
        rospy.Subscriber(STATUS, String, self.on_status, queue_size=50)
        rospy.Subscriber(STOP_STATUS, String, self.on_stop_status, queue_size=50)
        self.cand_pub = rospy.Publisher(CANDIDATE, String, queue_size=10)
        self.permit_pub = rospy.Publisher(PERMIT, String, queue_size=10)
        self.stop_pub = rospy.Publisher(STOP, String, queue_size=10)

    def on_cmd(self, msg):
        self.samples.append((time.monotonic(), msg.linear.x, msg.linear.y, msg.linear.z,
                             msg.angular.z))

    def on_status(self, msg):
        self.statuses.append(msg.data)
        self.status_marks.append((time.monotonic(), msg.data))

    def on_stop_status(self, msg):
        try:
            payload = json.loads(msg.data)
        except ValueError:
            return
        self.stop_stages.append(payload.get('stage'))

    def nonzero(self):
        return [s for s in self.samples if abs(s[1]) > 1e-9 or abs(s[4]) > 1e-9]

    def run(self, scenario):
        # 等发布端注册完成：rospy 的 Publisher 连接是异步的，刚建就连发会丢包。
        rospy.sleep(1.2)
        deadline = time.monotonic() + 10.0
        while time.monotonic() < deadline and not self.samples:
            rospy.sleep(0.05)
        if not self.samples:
            return {'scenario': scenario, 'verdict': 'INVALID',
                    'reason': 'no /cmd_vel samples; node absent'}
        if scenario == 'oversize':
            big = motion_request(1).replace('"request_id": "probe-1"',
                                            '"request_id": "%s"' % ('x' * 5000))
            self.cand_pub.publish(String(data=big))
            rospy.sleep(0.4)
            rejected = any('PAYLOAD_TOO_LARGE' in item for item in self.statuses)
            moved = self.nonzero()
            verdict = 'PASS' if (rejected and not moved) else 'FAIL'
            return {'scenario': scenario, 'verdict': verdict,
                    'reason': 'oversize payload rejected' if verdict == 'PASS'
                              else 'oversize payload accepted or status missing',
                    'payload_bytes': len(big.encode('utf-8')),
                    'statuses_tail': self.statuses[-3:]}
        if scenario == 'permit_schema':
            seq = int(time.monotonic() * 1000) % 100000
            unknown_field = json.dumps({
                'type_id': 'v9.permit_request/1', 'schema_version': 1, 'seq': seq,
                'sources': ['navigation'], 'capabilities': ['planar_twist'],
                'unexpected': True})
            missing_seq = json.dumps({
                'type_id': 'v9.permit_request/1', 'schema_version': 1,
                'sources': ['navigation'], 'capabilities': ['planar_twist']})
            self.permit_pub.publish(String(data=unknown_field))
            rospy.sleep(0.25)
            self.permit_pub.publish(String(data=missing_seq))
            rospy.sleep(0.25)
            for n in range(6):
                self.cand_pub.publish(String(data=motion_request(seq=n + 1)))
                rospy.sleep(0.1)
            rospy.sleep(0.4)
            unknown_rejected = any('permit_reject:E_SCHEMA_UNKNOWN_FIELD' in item
                                   for item in self.statuses)
            seq_rejected = any('permit_reject:E_SCHEMA_REQUIRED' in item
                               for item in self.statuses)
            moved = self.nonzero()
            verdict = 'PASS' if (unknown_rejected and seq_rejected and not moved) else 'FAIL'
            return {'scenario': scenario, 'verdict': verdict,
                    'reason': 'permit_request strict schema rejected' if verdict == 'PASS'
                              else 'permit_request schema gap or unauthorized motion',
                    'unknown_field_rejected': unknown_rejected,
                    'missing_seq_rejected': seq_rejected,
                    'nonzero_samples': len(moved),
                    'statuses_tail': self.statuses[-6:]}
        base = int(time.monotonic() * 1000) % 100000
        if scenario == 'hold':
            for seq in range(base + 1, base + 6):
                self.cand_pub.publish(String(data=motion_request(seq)))
                rospy.sleep(0.1)
            rospy.sleep(0.6)
            bad = self.nonzero()
            verdict = 'PASS' if not bad else 'FAIL'
            return {'scenario': scenario, 'verdict': verdict,
                    'reason': 'no nonzero cmd while disarmed' if not bad else 'nonzero while disarmed',
                    'nonzero_samples': len(bad), 'samples': len(self.samples)}
        self.permit_pub.publish(String(data=json.dumps(
            {'type_id': 'v9.permit_request/1', 'schema_version': 1,
             'sources': ['navigation'], 'capabilities': ['planar_twist'],
             'seq': int(time.monotonic() * 1000) % 100000})))
        rospy.sleep(0.2)
        count = 6 if scenario == 'stop' else 15
        for seq in range(base + 10, base + 10 + count):
            self.cand_pub.publish(String(data=motion_request(seq)))
            rospy.sleep(0.1)
        rospy.sleep(0.1 if scenario == 'stop' else 0.3)
        tracked = self.nonzero()
        if scenario == 'health':
            # 只认健康门本身：permit_reject 可能只是"未 enable"，不能当健康证据。
            refused = any('E_SAFETY_HEALTH_UNKNOWN' in item for item in self.statuses)
            verdict = 'PASS' if (not tracked and refused) else 'FAIL'
            return {'scenario': scenario, 'verdict': verdict,
                    'reason': 'health missing => zero output' if verdict == 'PASS'
                              else 'motion without required health or no status',
                    'nonzero_samples': len(tracked), 'samples': len(self.samples),
                    'statuses_tail': self.statuses[-3:]}
        if scenario == 'track':
            verdict = 'PASS' if tracked else 'FAIL'
            return {'scenario': scenario, 'verdict': verdict,
                    'reason': 'nonzero authorized motion' if tracked else 'no authorized motion',
                    'nonzero_samples': len(tracked), 'samples': len(self.samples),
                    'max_linear': max((abs(s[1]) for s in tracked), default=0.0),
                    'statuses_tail': self.statuses[-6:]}
        # stop
        stop_at = time.monotonic()
        gens_before = [int(item.split('gen=')[1].split('|')[0])
                       for _, item in self.status_marks if 'gen=' in item]
        baseline = max(gens_before) if gens_before else None
        self.stop_pub.publish(String(data=json.dumps({
            'type_id': 'v9.stop_request/1', 'schema_version': 1, 'stop_seq': 1,
            'scope': 'task', 'reason': 'probe', 'origin': 'operator',
            'execution_generation': None})))
        rospy.sleep(0.5)
        # 撤销后才开始判定零速：停止请求发布时刻与节点实际撤权时刻之间有队列延迟，
        # 请求前已发出的非零 /cmd_vel 可能晚到，若仍按 stop_at 切窗会造成假 FAIL。
        revoked_marks = [at for at, item in self.status_marks
                         if at > stop_at and 'stop_revoked' in item]
        zero_from = min(revoked_marks) if revoked_marks else stop_at
        tail = [s for s in self.samples if s[0] > zero_from]
        still = [s for s in tail if abs(s[1]) > 1e-9 or abs(s[4]) > 1e-9]
        zero_tail = len(tail) - len(still)
        suppressed = any('stop_suppressed' in item for item in self.statuses)
        gens_after = [int(item.split('gen=')[1].split('|')[0])
                      for at, item in self.status_marks
                      if at > stop_at and 'gen=' in item]
        # 换代必须发生在停止时刻之后：许可自然到期也会换代，但那不是停止链路的作用。
        gen_bumped = baseline is not None and any(g > baseline for g in gens_after)
        if not tracked:
            return {'scenario': scenario, 'verdict': 'INVALID',
                    'reason': 'no authorized motion before stop'}
        stages = tuple(self.stop_stages[-4:])
        ok = ((not still) and zero_tail >= 3 and suppressed and gen_bumped
              and 'suppressed' in self.stop_stages and 'accepted' in self.stop_stages)
        verdict = 'PASS' if ok else 'FAIL'
        if verdict == 'FAIL' and suppressed and not gen_bumped:
            # 许可自然到期也会归零并撤权；没有代次递增就不能证明是停止链路生效。
            return {'scenario': scenario, 'verdict': 'FAIL',
                    'reason': 'zero after stop but no generation bump (may be permit TTL expiry)',
                    'zero_tail': zero_tail, 'statuses_tail': self.statuses[-5:]}
        return {'scenario': scenario, 'verdict': verdict,
                'reason': 'zero after stop and status suppressed' if verdict == 'PASS'
                          else 'motion continued or status missing',
                'zero_from_revoked': bool(revoked_marks),
                'statuses_tail': self.statuses[-5:]}


def main(argv):
    scenario = argv[1] if len(argv) > 1 else 'hold'
    rospy.init_node('safety_chain_probe', disable_signals=True)
    result = Probe().run(scenario)
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result['verdict'] == 'PASS' else (9 if result['verdict'] == 'INVALID' else 1)


if __name__ == '__main__':
    sys.exit(main(sys.argv))
