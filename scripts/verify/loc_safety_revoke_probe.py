#!/usr/bin/env python3
"""定位异常的独立撤权探针（v9.1 R2-03）。

它验证的不是"Safety 会停"，而是定位契约与 Safety 公共核心之间的那条线：

  A 正控：定位健康 + 有许可 + 有候选 ⇒ /cmd_vel 出现非零（证明链路本来就是通的）
  B 反控：源断流（loc 仍在跑，只是没有样本）⇒ 状态面 E_LOC_STALE ⇒ Safety 撤权 ⇒ 零速，
          且整轮 **/v8/bt/cancel 上没有任何消息**（不是靠 BT 取消才停的）
  C 恢复：源恢复 + 重新申请许可 ⇒ 仍为零速（HOLD 下许可不自动生效，旧代次候选也不被采纳）

  D（--mode ttl）：直接杀掉定位节点 ⇒ 健康事实过期 ⇒ 同样零速（节点猝死也不漏）

依赖：roscore 在本机；本脚本自己拉起 localization_source 与 safety_core_node，
不启动 Gazebo、不发目标、不写 /cmd_vel 以外的任何生产话题。

用法：
  python3 loc_safety_revoke_probe.py --out /path/result.json [--mode revoke|ttl]
rc：0 PASS / 1 FAIL / 9 INVALID（节点没起来）
"""
import argparse
import json
import os
import re
import signal
import subprocess
import sys
import threading
import time

import rospy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from std_msgs.msg import String

CANDIDATE = '/v8/safety/candidate'
PERMIT = '/v8/safety/permit_request'
STATUS = '/v8/safety/status'
CMD = '/cmd_vel'
CANCEL = '/v8/bt/cancel'
LOC_STATUS = '/v8/local/localization_status'
HEALTH = '/v8/safety/health'
ODOM = '/probe/odom'

GEN = re.compile(r'gen=(\d+)')


def motion_request(seq, generation, x=0.2):
    return json.dumps({
        'type_id': 'v9.motion_request/1', 'schema_version': 1,
        'identity': {'request_id': 'loc-probe-%d' % seq, 'execution_generation': generation,
                     'sender': '/loc_probe'},
        'robot_id': 'lite3-01', 'capability_version': 'cap-1',
        'source_id': 'navigation', 'seq': seq, 'frame': 'base_link', 'kind': 'twist',
        'twist': {'x': x, 'y': 0.0, 'z': 0.0, 'wz': 0.0},
        'source_stamp': time.monotonic(), 'validity': {'ttl_s': 0.5},
        'stop_capability': 'service_stop',
    })


class Probe:
    def __init__(self):
        self.samples = []      # (t, linear.x, angular.z)
        self.statuses = []     # (t, text)
        self.loc_status = []   # dicts
        self.health = []       # dicts
        self.cancels = []      # (t, text)
        self.generation = 0
        self.lock = threading.Lock()
        rospy.Subscriber(CMD, Twist, self.on_cmd, queue_size=100)
        rospy.Subscriber(STATUS, String, self.on_status, queue_size=50)
        rospy.Subscriber(LOC_STATUS, String, self.on_loc_status, queue_size=50)
        rospy.Subscriber(HEALTH, String, self.on_health, queue_size=50)
        rospy.Subscriber(CANCEL, String, self.on_cancel, queue_size=50)
        self.cand_pub = rospy.Publisher(CANDIDATE, String, queue_size=20)
        self.permit_pub = rospy.Publisher(PERMIT, String, queue_size=5)
        self.odom_pub = rospy.Publisher(ODOM, Odometry, queue_size=20)
        self.odom_on = threading.Event()
        self.odom_on.set()
        self.seq = int(time.monotonic() * 1000) % 100000
        self._stop = threading.Event()

    # ---- 回调 ----
    def on_cmd(self, msg):
        with self.lock:
            self.samples.append((time.monotonic(), msg.linear.x, msg.angular.z))

    def on_status(self, msg):
        with self.lock:
            self.statuses.append((time.monotonic(), msg.data))
            found = GEN.search(msg.data or '')
            if found:
                self.generation = int(found.group(1))

    def on_loc_status(self, msg):
        try:
            payload = json.loads(msg.data)
        except ValueError:
            return
        with self.lock:
            self.loc_status.append(payload)

    def on_health(self, msg):
        try:
            payload = json.loads(msg.data)
        except ValueError:
            return
        if payload.get('source_id') == 'localization':
            with self.lock:
                self.health.append(payload)

    def on_cancel(self, msg):
        with self.lock:
            self.cancels.append((time.monotonic(), msg.data))

    # ---- 驱动线程 ----
    def spin(self):
        rate = rospy.Rate(20.0)
        x = 0.0
        while not self._stop.is_set() and not rospy.is_shutdown():
            if self.odom_on.is_set():
                stamp = rospy.Time.now()
                x += 0.01
                message = Odometry()
                message.header.stamp = stamp
                message.header.frame_id = 'camera_init'
                message.child_frame_id = 'body'
                message.pose.pose.position.x = x
                message.pose.pose.position.y = 2.45
                message.pose.pose.position.z = 0.45
                message.pose.pose.orientation.w = 1.0
                self.odom_pub.publish(message)
            self.cand_pub.publish(String(data=motion_request(self.seq, self.generation)))
            self.seq += 1
            rate.sleep()

    def stop(self):
        self._stop.set()

    def grant(self):
        self.permit_pub.publish(String(data=json.dumps({
            'type_id': 'v9.permit_request/1', 'schema_version': 1,
            'seq': int(time.monotonic() * 1000) % 100000,
            'sources': ['navigation'], 'capabilities': ['planar_twist']})))

    # ---- 判定辅助 ----
    def window(self, start, end):
        with self.lock:
            return [s for s in self.samples if start <= s[0] <= end]

    def nonzero(self, start, end):
        return [s for s in self.window(start, end) if abs(s[1]) > 1e-9 or abs(s[2]) > 1e-9]


REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
SAFETY_SCRIPT = os.path.join(REPO, 'ws', 'src', 'navigation', 'safety', 'scripts',
                             'safety_core_node.py')
LOC_SCRIPT = os.path.join(REPO, 'ws', 'src', '90_platform', 'v8_platform', 'framework',
                          'nodes', 'localization_node.py')
EXTRINSICS = os.path.join(REPO, 'ws', 'src', '90_platform', 'v8_platform', 'configs', 'lite3',
                          'robot_extrinsics.json')


def detect_stale_nodes(names=('/safety_core', '/v8/3d/loc/loc')):
    """master 上是否已有同名节点（xmlrpc 返回 [code, msg, (pubs, subs, srvs)]）。"""
    try:
        raw = rospy.get_master().getSystemState()
    except Exception:
        return []
    payload = raw[2] if isinstance(raw, (list, tuple)) and len(raw) == 3 else raw
    if not isinstance(payload, (list, tuple)) or not payload:
        return []
    present = set()
    for item in payload[0]:
        if isinstance(item, (list, tuple)) and len(item) == 2 and isinstance(item[1], (list, tuple)):
            present.update(item[1])
    return sorted(node for node in names if node in present)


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


def drain(proc, limit=12):
    """节点没起来时带出它的输出，否则 INVALID 无法归因。"""
    if proc is None:
        return []
    terminate(proc)
    try:
        text = proc.stdout.read() or ''
    except Exception:
        return []
    lines = [line for line in text.splitlines() if line.strip()]
    return lines[-limit:]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', default='')
    parser.add_argument('--mode', choices=('revoke', 'ttl', 'stop'), default='revoke')
    parser.add_argument('--safety', choices=('launch', 'script'), default='launch',
                        help='launch＝按交付 launch 起安全链（默认，证明生产装配路径）；'
                             'script＝直接起节点（调试用）')
    parser.add_argument('--settle', type=float, default=1.5)
    args = parser.parse_args()

    rospy.init_node('loc_safety_revoke_probe', anonymous=True, disable_signals=True)
    # 固定节点名（/safety_core、/v8/3d/loc/loc）意味着同一 master 上不能连跑两轮：
    # 上一轮的注册残留会让新一轮的节点直接退出，表现为"链路明明健康却动不了"的假 FAIL。
    # 这里显式检查并要求调用方每次用干净的 master。
    stale = detect_stale_nodes()
    if stale:
        result = {'verdict': 'INVALID', 'mode': args.mode,
                  'reason': 'master already hosts %s; start a fresh roscore per run' % stale}
        return report(result, args.out, 9)
    probe = Probe()
    safety = loc_node = None
    result = {'mode': args.mode, 'safety_start': args.safety}
    try:
        if args.safety == 'launch':
            # 交付路径：安全链的 require_health 默认 [localization]，
            # 本探针不覆盖它 —— 要证明的是"按交付装配启动就能独立撤权"。
            safety = spawn(['roslaunch', 'navigation_safety', 'safety_core_sim.launch',
                            'enable:=true'])
        else:
            safety = spawn([sys.executable, SAFETY_SCRIPT,
                            '_enable:=true', '_require_health:=[localization]',
                            '_permit_sources:=[navigation]', '_permit_ttl_s:=0.9'])
        loc_node = spawn([sys.executable, LOC_SCRIPT,
                          '_source:=faster_lio', '_lio_topic:=' + ODOM,
                          # faster_lio 的位姿是 body(IMU) 系，必须走外参派生 T2；
                          # 本探针不关心位姿数值，但也不许用 identity_base 绕过配对校验。
                          '_t2_source:=extrinsics', '_extrinsics_file:=' + EXTRINSICS,
                          '_frame:=map', '_lio_to_map:=false',
                          # 本探针不测质量维度，显式声明已收敛（默认 unknown 会降级）
                          '_quality:=converged',
                          '_max_age_s:=0.5', '_health_ttl_s:=0.3',
                          '_pose_topic:=/v8/local/pose',
                          '_localization_topic:=/v8/local/localization_ok',
                          '_status_topic:=' + LOC_STATUS,
                          '_error_topic:=/v8/local/localization_error',
                          '_health_topic:=' + HEALTH])
        threading.Thread(target=probe.spin, name='probe-driver', daemon=True).start()

        deadline = time.monotonic() + 20.0
        while time.monotonic() < deadline:
            with probe.lock:
                if probe.statuses and probe.loc_status and probe.health:
                    break
            rospy.sleep(0.2)
        else:
            result.update({'verdict': 'INVALID', 'reason': 'nodes did not come up',
                           'safety_log': drain(safety), 'loc_log': drain(loc_node)})
            safety = loc_node = None
            return report(result, args.out, 9)

        # ---- A 正控 ----
        # 等定位健康事实真正成立再申请许可：启动期 loc 还没发首包时许可会被
        # 健康前置拒掉（这正是本轮新增的门），不等就会把"链路正常"误判成"不能动"。
        deadline = time.monotonic() + 20.0
        while time.monotonic() < deadline:
            with probe.lock:
                latest = probe.health[-1] if probe.health else None
            if latest and latest.get('state') == 'healthy':
                break
            rospy.sleep(0.1)
        start = time.monotonic()
        moved = []
        while time.monotonic() - start < 6.0 and not moved:
            probe.grant()      # 许可 TTL 0.9 s，窗口内按秒续申请
            rospy.sleep(0.5)
            moved = probe.nonzero(start, time.monotonic())
        with probe.lock:
            result['a_health_seen'] = probe.health[-1].get('state') if probe.health else None
            result['a_status_tail'] = [s[1] for s in probe.statuses[-6:]]
        result['a_moved'] = bool(moved)
        result['a_nonzero_samples'] = len(moved)
        if not moved:
            result.update({'verdict': 'FAIL', 'reason': 'no motion while healthy and permitted',
                           'statuses_tail': [s[1] for s in probe.statuses[-5:]]})
            return report(result, args.out, 1)

        # ---- A2 代次隔离：ACTIVE 下用错代次发候选，必须被拒并留码 ----
        # 注意必须在 ACTIVE 里做：撤权后状态是 HOLD，候选会先被 NOT_ACTIVE 拦下，
        # 走不到代次判据（首版就踩了这个，读数里一条 GEN_MISMATCH 都没有）。
        foreign_gen = probe.generation + 1
        for offset in range(6):
            probe.cand_pub.publish(String(data=motion_request(90000 + offset, foreign_gen)))
            rospy.sleep(0.05)
        rospy.sleep(0.6)
        with probe.lock:
            gen_rejects = [text for _, text in probe.statuses
                           if 'E_SAFETY_GEN_MISMATCH' in (text or '')]
        result['a2_foreign_generation_rejected'] = len(gen_rejects)
        result['a2_foreign_generation_status'] = gen_rejects[-1] if gen_rejects else None
        if not gen_rejects:
            result.update({'verdict': 'FAIL',
                           'reason': 'candidate with foreign execution generation was not rejected'})
            return report(result, args.out, 1)

        if args.mode == 'stop':
            # ---- S 停止请求即撤权、定位继续出数据（R2-04 F）----
            # 这是 BT 取消路径真正发出的那条请求：v9.stop_request/1, origin=bt。
            with probe.lock:
                samples_before = int((probe.loc_status[-1] or {}).get('samples') or 0) \
                    if probe.loc_status else 0
            stop_pub = rospy.Publisher('/v8/safety/stop', String, queue_size=5)
            rospy.sleep(0.5)
            stop_at = time.monotonic()
            stop_pub.publish(String(data=json.dumps({
                'type_id': 'v9.stop_request/1', 'schema_version': 1, 'stop_seq': 1,
                'scope': 'task', 'reason': 'bt_cancel', 'origin': 'bt',
                'execution_generation': 0})))
            deadline = time.monotonic() + 6.0
            hold_seen = False
            while time.monotonic() < deadline and not hold_seen:
                with probe.lock:
                    hold_seen = any(text.startswith('HOLD') for _, text in probe.statuses)
                rospy.sleep(0.1)
            rospy.sleep(1.0)
            moved_after = probe.nonzero(stop_at + 0.5, time.monotonic())
            with probe.lock:
                samples_after = int((probe.loc_status[-1] or {}).get('samples') or 0) \
                    if probe.loc_status else 0
                status_tail = [s[1] for s in probe.statuses[-4:]]
                loc_state = (probe.loc_status[-1] or {}).get('state') if probe.loc_status else None
            result.update({'s_hold_seen': hold_seen, 's_status_tail': status_tail,
                           's_moved_after_stop': len(moved_after),
                           's_samples_before': samples_before,
                           's_samples_after': samples_after,
                           's_loc_state': loc_state})
            good = (hold_seen and not moved_after and samples_after > samples_before
                    and loc_state == 'healthy')
            result['verdict'] = 'PASS' if good else 'FAIL'
            result['reason'] = ('stop request revoked motion, localisation kept running'
                                if good else 'stop did not revoke, or localisation stalled')
            return report(result, args.out, 0 if good else 1)

        # ---- B 反控：断流 ----
        cut = time.monotonic()
        probe.odom_on.clear()
        rospy.sleep(1.2)
        tail = probe.window(cut + 0.6, time.monotonic())
        still = [s for s in tail if abs(s[1]) > 1e-9]
        with probe.lock:
            stale = [p for p in probe.loc_status
                     if 'E_LOC_STALE' in (p.get('reasons') or [])]
            cancels = len(probe.cancels)
        result['b_zero_after_cut'] = not still
        result['b_tail_samples'] = len(tail)
        result['b_loc_stale_seen'] = bool(stale)
        result['b_cancel_messages'] = cancels
        with probe.lock:
            result['b_loc_state_tail'] = probe.loc_status[-1].get('state') if probe.loc_status else None
        if still or not stale or cancels:
            result.update({'verdict': 'FAIL',
                           'reason': 'stop path is not localisation-health driven',
                           'statuses_tail': [s[1] for s in probe.statuses[-5:]]})
            return report(result, args.out, 1)

        if args.mode == 'ttl':
            # ---- D 猝死：直接杀定位节点，只靠健康事实过期撤权 ----
            kill_at = time.monotonic()
            terminate(loc_node)
            loc_node = None
            rospy.sleep(1.2)
            killed_tail = probe.window(kill_at + 0.6, time.monotonic())
            result['d_zero_after_kill'] = not [s for s in killed_tail
                                               if abs(s[1]) > 1e-9]
            result['d_samples'] = len(killed_tail)
            verdict = 'PASS' if result['d_zero_after_kill'] and result['d_samples'] else 'FAIL'
            result.update({'verdict': verdict,
                           'reason': 'ttl expiry revokes after localisation node death'
                                     if verdict == 'PASS' else 'motion survived node death'})
            return report(result, args.out, 0 if verdict == 'PASS' else 1)

        # ---- C 恢复不自动恢复 ----
        resume = time.monotonic()
        probe.odom_on.set()
        rospy.sleep(0.8)
        probe.grant()          # 恢复后重新申请许可：HOLD 下不得生效
        rospy.sleep(1.5)
        after = probe.window(resume + 0.5, time.monotonic())
        moved_again = [s for s in after if abs(s[1]) > 1e-9]
        with probe.lock:
            hold = [s for s in probe.statuses if 'hold' in (s[1] or '')
                    or 'HOLD' in (s[1] or '')]
            last_status = probe.statuses[-1][1] if probe.statuses else ''
        result['c_moved_after_recovery'] = len(moved_again)
        result['c_hold_status_seen'] = bool(hold)
        result['c_last_status'] = last_status
        result['c_generation'] = probe.generation
        ok = not moved_again and bool(hold)
        result.update({'verdict': 'PASS' if ok else 'FAIL',
                       'reason': 'recovery needs enable + new permit (no auto-resume)'
                                 if ok else 'motion resumed without explicit re-authorisation'})
        return report(result, args.out, 0 if ok else 1)
    finally:
        probe.stop()
        terminate(loc_node)
        terminate(safety)


def report(result, out, rc):
    text = json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False)
    print(text)
    if out:
        with open(out, 'w', encoding='utf-8') as stream:
            stream.write(text + '\n')
    raise SystemExit(rc)


if __name__ == '__main__':
    main()
