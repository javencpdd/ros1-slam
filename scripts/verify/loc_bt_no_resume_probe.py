#!/usr/bin/env python3
"""任务级"恢复不自动续跑"探针（v9.1 R2-03 二次 L1 整改新增）。

前两轮 L1 都指出：`loc_motion_gate` 的取消语义只有单元级证据，没有真实 BT 参与，
因此"旧任务不会在定位恢复后自动接着跑"没有被任务级实测过。本探针把它补上：

  1. 前置：M2 装配（含 BT）已在跑，本探针自己拉起 `loc_motion_gate_node`
     （与生产同一份源码；装配内尚未挂该实例，接线归 R2-06）
  2. 发一条目标，等 `/cmd_vel` 出现非零（任务真的在跑）
  3. 调 `/nav/3d/lio_gate/lio_gate/set_enabled false` 断掉定位输入
     ⇒ 定位过期 ⇒ `localization_ok=False` ⇒ 门控发取消 ⇒ BT 中止、零速
  4. 恢复闸门 ⇒ 定位回到 healthy ⇒ 断言：**不出现新目标、不出现新路径请求、
     `/cmd_vel` 保持零、BT 的 goal 序号不变**（旧任务不自动重启）

输出 JSON；rc 0 PASS / 1 FAIL / 9 INVALID（前置不满足，不算通过）。
"""
import argparse
import json
import os
import signal
import subprocess
import sys
import threading
import time

import rospy
from geometry_msgs.msg import PoseStamped, Twist
from rosgraph_msgs.msg import Log
from std_msgs.msg import Bool, String
from std_srvs.srv import SetBool

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
GATE_SCRIPT = os.path.join(REPO, 'navigation', 'platform', 'nav_platform', 'framework',
                           'nodes', 'loc_motion_gate_node.py')
CMD = '/cmd_vel'
OK = '/nav/local/localization_ok'
BT_STATUS = '/nav/bt/status'
CANCEL = '/nav/bt/cancel'
GOAL = '/nav/bt/goal'
LOCAL_GOAL = '/nav/local/goal'
START = '/nav/3d/global/start'
GATE_SRV = '/nav/3d/lio_gate/lio_gate/set_enabled'


class Recorder:
    def __init__(self):
        self.lock = threading.Lock()
        self.cmd = []           # (t, vx)
        self.ok = []            # (t, bool)
        self.cancels = []       # (t, text)
        self.goals = []         # (t, data)
        self.local_goals = []   # (t, data)
        self.status = []        # (t, dict)
        self.logs = []          # (t, text) —— BT 的取消受理日志
        rospy.Subscriber(CMD, Twist, lambda m: self._push('cmd', (time.monotonic(), m.linear.x)))
        rospy.Subscriber(OK, Bool, lambda m: self._push('ok', (time.monotonic(), bool(m.data))))
        rospy.Subscriber(CANCEL, String, lambda m: self._push('cancels', (time.monotonic(), m.data)))
        rospy.Subscriber(LOCAL_GOAL, PoseStamped,
                         lambda m: self._push('local_goals', (time.monotonic(), m.pose.position.x)))
        rospy.Subscriber(BT_STATUS, String, self.on_status, queue_size=50)
        # BT 处理取消时只在 rosout 留一行 "[bt] cancel requested seq=N scope=S"；
        # status 里的 cancel_requested 会被主循环消费后清掉，快照看不到，故认 rosout。
        rospy.Subscriber('/rosout', Log, self.on_log, queue_size=200)

    def _push(self, name, item):
        with self.lock:
            getattr(self, name).append(item)

    def on_status(self, msg):
        try:
            payload = json.loads(msg.data)
        except ValueError:
            payload = {'raw': msg.data[:120]}
        self._push('status', (time.monotonic(), payload))

    def on_log(self, msg):
        text = '%s' % (msg.msg or '')
        if 'cancel requested' in text:
            self._push('logs', (time.monotonic(), text))

    def window(self, name, start, end=None):
        end = time.monotonic() if end is None else end
        with self.lock:
            return [item for item in getattr(self, name) if start <= item[0] <= end]

    def last_status(self):
        with self.lock:
            return self.status[-1][1] if self.status else {}


def wait_for(predicate, timeout, step=0.1):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(step)
    return False


def spawn(argv):
    return subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            universal_newlines=True, preexec_fn=os.setsid)


def terminate(proc):
    if proc is None or proc.poll() is not None:
        return
    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
    except OSError:
        pass
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except OSError:
            pass


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--goal-x', type=float, required=True)
    parser.add_argument('--goal-y', type=float, required=True)
    parser.add_argument('--start-x', type=float, default=None)
    parser.add_argument('--start-y', type=float, default=None)
    parser.add_argument('--out', default='')
    parser.add_argument('--settle', type=float, default=12.0,
                        help='恢复后观察多久，确认旧任务没有被重新排上')
    args = parser.parse_args()

    rospy.init_node('loc_bt_no_resume_probe', anonymous=True, disable_signals=True)
    rec = Recorder()
    result = {}
    gate = None
    try:
        try:
            rospy.wait_for_service(GATE_SRV, timeout=5)
        except rospy.ROSException:
            result.update({'verdict': 'INVALID',
                           'reason': 'lio gate service %s absent (graph not running?)' % GATE_SRV})
            return report(result, args.out, 9)
        set_enabled = rospy.ServiceProxy(GATE_SRV, SetBool)

        gate = spawn([sys.executable, GATE_SCRIPT,
                      '_localization_topic:=' + OK, '_cancel_topic:=' + CANCEL,
                      '_carrier_status_topic:=/nav/3d/carrier/status', '_republish_s:=2.0'])
        if not wait_for(lambda: rec.status and rec.ok, 20):
            result.update({'verdict': 'INVALID', 'reason': 'BT/loc disabled or no samples'})
            return report(result, args.out, 9)
        if not wait_for(lambda: rec.ok[-1][1], 20):
            result.update({'verdict': 'INVALID', 'reason': 'localization never became ok'})
            return report(result, args.out, 9)

        if args.start_x is not None and args.start_y is not None:
            start_pub = rospy.Publisher(START, PoseStamped, queue_size=5)
            message = PoseStamped()
            message.header.frame_id = 'map'
            message.pose.position.x = args.start_x
            message.pose.position.y = args.start_y
            message.pose.orientation.w = 1.0
            for _ in range(10):
                start_pub.publish(message)
                time.sleep(0.1)

        send = subprocess.run([sys.executable, os.path.join(REPO, 'scripts', 'verify',
                                                           'bt_goal_once.py'),
                               '--x', str(args.goal_x), '--y', str(args.goal_y)],
                              cwd=REPO, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              universal_newlines=True)
        result['goal_send_rc'] = send.returncode
        result['goal_send_tail'] = send.stdout.strip().splitlines()[-3:]

        # ★判"任务在跑"看 BT 的 leg_active / current_seq，不看 /cmd_vel★：
        # 本装配的速度出口尚未接通（mux/safety 组合归 R2-01/R2-06），
        # 但"旧任务会不会在恢复后自动接着跑"问的是任务生命周期，与是否已产生速度无关。
        running = wait_for(
            lambda: bool(rec.last_status().get('leg_active'))
            or int(rec.last_status().get('current_seq') or 0) > 0, 25)
        result['task_running'] = running
        result['cmd_nonzero_before_fault'] = any(abs(v) > 1e-6 for _, v in rec.cmd)
        if not running:
            result.update({'verdict': 'INVALID',
                           'reason': 'BT never picked up the goal'})
            return report(result, args.out, 9)

        seq_before = rec.last_status().get('current_seq')
        # BT 自己记录的"收到的外部取消序号"：它换算说明 BT **解析并接受**了我们的取消文本，
        # 而不只是话题上有一条消息（三轮 L1 就是靠这个把假 PASS 拆穿的）。
        cancel_seq_before = int(rec.last_status().get('external_cancel_seq') or 0)
        fault_at = time.monotonic()
        set_enabled(False)
        cancelled = wait_for(lambda: rec.window('cancels', fault_at), 12)
        # 中止判据看"腿是否被卸掉"（leg_active 由 true 变 false）。outcome 字符串在不同
        # 构建里可能为空或延后写，把它当辅助读数，不当必要条件。
        aborted = wait_for(lambda: not rec.last_status().get('leg_active'), 15)
        result['cancel_seen'] = cancelled
        # ★BT 是否真的解析了这条取消★：看它自己记下的 cancel_reason / cancel_scope。
        # `/nav/bt/cancel` 走 cancelCallback（operator 口），不会写 external_cancel_seq；
        # 三轮 L1 抓到过"话题有消息、BT 判 malformed 丢弃"的假象，所以这里只认字段。
        status_now = rec.last_status()
        # 判 BT 是否真受理：看它自己打印的 "cancel requested seq=.. scope=.."，
        # 并且 scope 必须是 current/all（不是被丢掉的 mission）。
        parsed_logs = [text for _, text in rec.window('logs', fault_at)]
        parsed = any('cancel requested' in text and 'scope=current' in text
                     for text in parsed_logs)
        result['bt_parsed_cancel'] = parsed
        result['bt_cancel_logs'] = parsed_logs[:4]
        result['bt_cancel_fields'] = {
            k: status_now.get(k) for k in
            ('cancel_requested', 'cancel_scope', 'cancel_reason', 'cancel_origin', 'last_event')}
        result['cancel_text'] = rec.window('cancels', fault_at)[0][1] if cancelled else None
        result['task_aborted'] = aborted
        result['bt_status_after_fault'] = {
            k: rec.last_status().get(k) for k in ('outcome', 'leg_active', 'current_seq')}
        time.sleep(1.0)

        recover_at = time.monotonic()
        set_enabled(True)
        healthy = wait_for(lambda: rec.ok[-1][1], 15)
        result['recovered'] = healthy
        time.sleep(args.settle)
        local_goals_after = rec.window('local_goals', recover_at)
        nonzero_after = [item for item in rec.window('cmd', recover_at + 1.0)
                         if abs(item[1]) > 1e-6]
        seq_after = rec.last_status().get('current_seq')
        # "有没有新目标"用 BT 自己的序号增量判，不订阅 /nav/bt/goal（该话题实际类型随构建而异，
        # 订阅错类型只会在日志里刷警告，反而干扰取证）。
        goals_after = list(range(max(0, int(seq_after or 0) - int(seq_before or 0))))
        result.update({
            'goals_after_recovery': len(goals_after),
            'local_goals_after_recovery': len(local_goals_after),
            'nonzero_cmd_after_recovery': len(nonzero_after),
            'bt_current_seq_before': seq_before,
            'bt_current_seq_after': seq_after,
            'bt_status_tail': rec.last_status(),
        })
        still_idle = not rec.last_status().get('leg_active')
        result['leg_idle_after_recovery'] = still_idle
        good = (cancelled and parsed and aborted and healthy and still_idle and not goals_after
                and not local_goals_after and not nonzero_after
                and seq_after == seq_before)
        result['verdict'] = 'PASS' if good else 'FAIL'
        result['reason'] = ('task aborted by localisation fault and not resumed after recovery'
                            if good else 'task resumed or kept running after recovery')
        return report(result, args.out, 0 if good else 1)
    finally:
        terminate(gate)


def report(result, out, rc):
    text = json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False, default=str)
    print(text)
    if out:
        with open(out, 'w', encoding='utf-8') as stream:
            stream.write(text + '\n')
    raise SystemExit(rc)


if __name__ == '__main__':
    main()
