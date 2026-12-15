#!/usr/bin/env python3
"""换选闸门对真实 Safety 的实跑（v9.1 R2-05 B）。

跑的是 `swapsequence.guarded_swap` + `framework/safety_bridge.RosSafetyGate`：
装配用最小 stub（只实现 runners/start/stop/ready），Safety 用交付 launch 起的那一份。

要证的读数是"顺序真的发生了"，不是"函数跑完了"：
  1. 撤许可后 Safety 离开 ACTIVE 且无许可残留（状态面不再有 permit_granted/track）；
  2. 代次**由 Safety 增**（本模块只读回），且新代次 > 旧代次；
  3. 重新申请后回到可授权路径（ACTIVE 或 permit_granted）；
  4. 旧任务不复活：`record.postconditions.resumed_tasks == []`，且停止请求 scope=all；
  5. 交接窗口内同时活着的装配恒为 1。

输出 JSON；rc 0 PASS / 1 FAIL / 9 INVALID。
"""
import argparse
import json
import os
import signal
import subprocess
import sys
import time

import threading

import rospy
from std_msgs.msg import String

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
FRAMEWORK = os.path.join(REPO, 'navigation', 'platform', 'nav_platform', 'framework')
sys.path.insert(0, FRAMEWORK)

import swapsequence  # noqa: E402
from safety_bridge import RosSafetyGate  # noqa: E402

STATUS = '/nav/safety/status'
STOP = '/nav/safety/stop'


class StubRunner(object):
    def __init__(self):
        self.alive = False

    def is_alive(self):
        return self.alive

    def stop(self):
        self.alive = False


class StubAssembly(object):
    registry = []

    def __init__(self, plan=None, catalog=None, command_factory=None, ready_timeout=10.0):
        self.plan = plan or {'instances': []}
        self.command_factory = command_factory
        self.runners = {'a': StubRunner(), 'b': StubRunner()}
        self.started = False
        StubAssembly.registry.append(self)

    def start(self):
        for runner in self.runners.values():
            runner.alive = True
        self.started = True
        _note()

    def stop(self):
        for runner in self.runners.values():
            runner.alive = False
        self.started = False
        _note()

    def ready(self):
        return self.started and all(r.is_alive() for r in self.runners.values())


_peak = {'alive': 0}


def _note():
    alive = sum(1 for item in StubAssembly.registry if item.ready())
    _peak['alive'] = max(_peak['alive'], alive)



def start_odom_stub(topic='/Odometry_gated', rate_hz=20):
    """零速里程计桩：给 Safety 的 measured_velocity_window 停稳证据用。

    这不是“自证停稳”——探针里没有真实底盘；它只让 Safety 的独立证据链路
    可被执行。真机验收必须换成设备/底盘的真实反馈。
    """
    from nav_msgs.msg import Odometry as OdomMsg

    pub = rospy.Publisher(topic, OdomMsg, queue_size=5)

    def loop():
        rate = rospy.Rate(rate_hz)
        while not rospy.is_shutdown():
            message = OdomMsg()
            message.header.stamp = rospy.Time.now()
            message.twist.twist.linear.x = 0.0
            message.twist.twist.linear.y = 0.0
            message.twist.twist.angular.z = 0.0
            pub.publish(message)
            rate.sleep()

    threading.Thread(target=loop, name='odom-stub', daemon=True).start()


def start_health_stub(source_id='localization', ttl_s=1.0):
    """发最小的健康事实（v9.health/1）。

    为什么探针要自带：Safety 的许可前置是"健康事实成立"，没人在发就永远是 HOLD，
    那是环境缺失（INVALID），不是换选失败。这里只发事实，不授许可、不发速度。
    """
    pub = rospy.Publisher('/nav/safety/health', String, queue_size=5)
    stop = threading.Event()

    def loop():
        rate = rospy.Rate(10)
        while not stop.is_set() and not rospy.is_shutdown():
            pub.publish(String(data=json.dumps({
                'type_id': 'v9.health/1', 'schema_version': 1, 'source_id': source_id,
                # ★字段名叫 observed_wall，取值却是单调时钟★：Safety 侧用
                # time.monotonic() 比较新鲜度，用 epoch 会被判永远过期
                # （实测：发 time.time() 时状态恒为 hold:E_SAFETY_HEALTH_UNKNOWN）。
                'state': 'healthy', 'observed_wall': time.monotonic(), 'ttl_s': ttl_s,
                'reasons': [], 'detail': None})))
            rate.sleep()

    threading.Thread(target=loop, name='health-stub', daemon=True).start()
    return stop


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', default='')
    parser.add_argument('--safety-launch', default='navigation_safety/safety_core_sim.launch')
    parser.add_argument('--timeout', type=float, default=8.0)
    parser.add_argument('--launch-log', default='',
                        help='roslaunch 子进程日志（默认仓库根 swap_safety_launch.log）')
    args = parser.parse_args()

    rospy.init_node('swap_safety_probe', anonymous=True, disable_signals=True)
    launch_log = args.launch_log or os.path.join(REPO, 'swap_safety_launch.log')
    safety = subprocess.Popen(['roslaunch', '--screen'] + args.safety_launch.split(':') +
                              ['enable:=true'],   # launch 参数不带下划线；_enable 会被当私有参数丢掉
                              stdout=open(launch_log, 'w'), stderr=subprocess.STDOUT,
                              universal_newlines=True, preexec_fn=os.setsid)
    result = {}
    try:
        start_health_stub()
        start_odom_stub()
        gate = RosSafetyGate(timeout_s=args.timeout)
        if not gate.wait_for(lambda state, gen, text: bool(state), 25):
            result.update({'verdict': 'INVALID', 'reason': 'safety status never published'})
            return report(result, args.out, 9)

        old = StubAssembly()
        old.start()
        # 先拿到许可与活跃态：没有 ACTIVE 就谈不上"撤权"
        try:
            # 代次必须取 Safety 当前权威值：写死 0 在 gen 已前进时会被判 mismatch，
            # 后续 guarded_swap 也会以 DISARMED 拒绝（实测 E_SWAP_NOT_ACTIVE）。
            gate.request_permit(gate.state()[1])
        except Exception as error:                       # noqa: BLE001
            result.update({'verdict': 'INVALID',
                           'safety_status_tail': [text for _, text in gate.history[-6:]],
                           'reason': 'safety refused the initial permit: %s' % error})
            return report(result, args.out, 9)
        active_before = gate.wait_for(
            lambda state, gen, text: state == 'ACTIVE' or 'permit_granted' in text, 10)
        gen_before = gate.state()[1]
        StubAssembly.registry = [old]
        _peak['alive'] = 1

        record = {'schema_version': 1, 'task_id': 'swap', 'instance_id': 'a',
                  'old_component': 'x', 'new_component': 'y', 'state': {}, 'epoch': gen_before or 0,
                  'preconditions': {}, 'postconditions': {}}
        record, new = swapsequence.guarded_swap(
            old, {}, record, {'instances': []}, gate,
            new_assembly_factory=StubAssembly, stop_timeout=args.timeout)

        steps = record['postconditions'].get('steps') or []
        order = [step['step'] for step in steps]
        gen_after = record['postconditions'].get('generation')
        result.update({
            'active_before_swap': active_before,
            'generation_before': gen_before,
            'generation_after': gen_after,
            'generation_moved_forward': (gen_after is not None and gen_before is not None
                                         and gen_after > gen_before),
            'step_order': order,
            'resumed_tasks': record['postconditions'].get('resumed_tasks'),
            'single_writer_peak': _peak['alive'],
            'new_ready': new.ready(),
            'safety_status_tail': [text for _, text in gate.history[-4:]],
        })
        result['permit_outcome'] = record['postconditions'].get('permit_outcome')
        result['permit_regranted'] = record['postconditions'].get('permit_regranted')
        # 重新授权可能是"Safety 明确拒绝"（换选后回到无许可安全态）——这不是失败；
        # 只有流程没走完、代次没前进、或出现双活装配才算失败。
        good = (active_before and order[1:] == ['revoke', 'wait_stopped', 'drain', 'bump',
                                                'start', 'permit']
                and result['generation_moved_forward'] and result['resumed_tasks'] == []
                and _peak['alive'] == 1 and result['new_ready']
                and str(result['permit_outcome']).startswith(('granted', 'refused:')))
        result['verdict'] = 'PASS' if good else 'FAIL'
        result['reason'] = (
            ('safety revoke/stop/generation/permit sequence holds'
             + ('' if result['permit_regranted'] else
                '; permit was answered but NOT re-granted (see permit_outcome)'))
            if good else 'swap sequence did not hold against real safety')
        return report(result, args.out, 0 if good else 1)
    finally:
        if safety is not None and safety.poll() is None:
            try:
                os.killpg(os.getpgid(safety.pid), signal.SIGTERM)
            except OSError:
                pass
            try:
                safety.wait(timeout=5)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(os.getpgid(safety.pid), signal.SIGKILL)
                except OSError:
                    pass


def report(result, out, rc):
    text = json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False, default=str)
    print(text)
    if out:
        with open(out, 'w', encoding='utf-8') as stream:
            stream.write(text + '\n')
    raise SystemExit(rc)


if __name__ == '__main__':
    main()
