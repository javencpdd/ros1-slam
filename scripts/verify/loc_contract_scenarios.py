#!/usr/bin/env python3
"""定位契约的端到端场景（v9.1 R2-03 正式 L1 整改新增）。

补的是 L1 指出的缺口：跳变、质量未知/重定位、以及"恢复后旧任务不自动续跑"
此前只有单元级或离线证据，没有真实的 ROS 端到端读数。

四个场景，各自独立 master（固定节点名不能同 master 连跑）：

  jump        正常运行中注入 1.0 m 跳变 ⇒ 状态面 E_LOC_JUMP、跳变样本不出位姿、
              健康面转 unhealthy；随后的连续样本恢复 healthy 并继续出位姿
  quality_unknown  不声明质量（默认 unknown）⇒ 状态面 degraded + E_LOC_QUALITY_UNKNOWN，
              localization_ok 为 False（不许把"没说收敛"当已收敛）
  quality_relocalizing  经 ~quality_topic 上报 relocalizing ⇒ degraded；
              改报 converged ⇒ 恢复 healthy
  gate_no_resume  loc + loc_motion_gate：异常时发一条取消并锁存；恢复后**不再发取消、
              也不发任何目标**，gate 状态留"旧任务不自动重启"

输出 JSON：{"case":..., "verdict": "PASS|FAIL|INVALID", ...}
rc：0 PASS / 1 FAIL / 9 INVALID（节点没起来或前置不满足）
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
from geometry_msgs.msg import PoseStamped
from nav_msgs.msg import Odometry
from std_msgs.msg import Bool, String

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
LOC_SCRIPT = os.path.join(REPO, 'ws', 'src', '90_platform', 'v8_platform', 'framework',
                          'nodes', 'localization_node.py')
GATE_SCRIPT = os.path.join(REPO, 'ws', 'src', '90_platform', 'v8_platform', 'framework',
                           'nodes', 'loc_motion_gate_node.py')
EXTRINSICS = os.path.join(REPO, 'ws', 'src', '90_platform', 'v8_platform', 'configs', 'lite3',
                          'robot_extrinsics.json')

ODOM = '/probe/odom'
POSE = '/v8/local/pose'
OK = '/v8/local/localization_ok'
LOC_STATUS = '/v8/local/localization_status'
HEALTH = '/v8/safety/health'
CANCEL = '/v8/bt/cancel'
GATE_STATUS = '/v8/safety/loc_gate/status'
GOAL_TOPICS = ('/v8/bt/goal', '/v8/bt/goal_mission', '/v8/local/goal')


class Recorder:
    def __init__(self):
        self.lock = threading.Lock()
        self.poses = []          # (t, x)
        self.status = []         # dict
        self.health = []         # dict
        self.ok = []             # (t, bool)
        self.cancels = []        # (t, text)
        self.gates = []          # (t, text)
        self.goals = []          # (t, topic)
        self._stop = threading.Event()
        self.publish_odom = threading.Event()
        self.jump_m = None
        self.late_seconds = None
        self.x = 0.0
        rospy.Subscriber(POSE, PoseStamped, self.on_pose, queue_size=100)
        rospy.Subscriber(LOC_STATUS, String, self.on_status, queue_size=100)
        rospy.Subscriber(HEALTH, String, self.on_health, queue_size=100)
        rospy.Subscriber(OK, Bool, self.on_ok, queue_size=20)
        rospy.Subscriber(CANCEL, String, self.on_cancel, queue_size=20)
        rospy.Subscriber(GATE_STATUS, String, self.on_gate, queue_size=20)
        for topic in GOAL_TOPICS:
            rospy.Subscriber(topic, String, self.on_goal, callback_args=topic, queue_size=10)
        self.odom_pub = rospy.Publisher(ODOM, Odometry, queue_size=20)

    def on_pose(self, msg):
        with self.lock:
            self.poses.append((time.monotonic(), msg.pose.position.x,
                               msg.header.stamp.to_sec()))

    def on_status(self, msg):
        try:
            payload = json.loads(msg.data)
        except ValueError:
            return
        with self.lock:
            self.status.append(payload)

    def on_health(self, msg):
        try:
            payload = json.loads(msg.data)
        except ValueError:
            return
        if payload.get('source_id') == 'localization':
            with self.lock:
                self.health.append(payload)

    def on_ok(self, msg):
        with self.lock:
            self.ok.append((time.monotonic(), bool(msg.data)))

    def on_cancel(self, msg):
        with self.lock:
            self.cancels.append((time.monotonic(), msg.data))

    def on_gate(self, msg):
        with self.lock:
            self.gates.append((time.monotonic(), msg.data))

    def on_goal(self, msg, topic):
        with self.lock:
            self.goals.append((time.monotonic(), topic))

    def spin(self, rate_hz=20.0):
        rate = rospy.Rate(rate_hz)
        while not self._stop.is_set() and not rospy.is_shutdown():
            if self.publish_odom.is_set():
                self.x += 0.01
                value = self.x + (self.jump_m or 0.0)
                message = Odometry()
                # late_seconds 非空 ⇒ 故意发旧戳（迟到/重放），用于验证源戳拒绝
                shift = float(self.late_seconds or 0.0)
                message.header.stamp = rospy.Time.now() - rospy.Duration(shift)
                message.header.frame_id = 'camera_init'
                message.child_frame_id = 'body'
                message.pose.pose.position.x = value
                message.pose.pose.position.z = 0.45
                message.pose.pose.orientation.w = 1.0
                self.odom_pub.publish(message)
            rate.sleep()

    def stop(self):
        self._stop.set()

    def latest_status(self):
        with self.lock:
            return self.status[-1] if self.status else None

    def latest_health(self):
        with self.lock:
            return self.health[-1] if self.health else None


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


def wait_for(predicate, timeout, step=0.1):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(step)
    return False


def loc_argv(extra=()):
    return [sys.executable, LOC_SCRIPT,
            '_source:=faster_lio', '_lio_topic:=' + ODOM,
            '_t2_source:=extrinsics', '_extrinsics_file:=' + EXTRINSICS,
            '_frame:=map', '_lio_to_map:=false', '_max_age_s:=0.5',
            '_health_ttl_s:=0.3', '_pose_topic:=' + POSE,
            '_localization_topic:=' + OK, '_status_topic:=' + LOC_STATUS,
            '_error_topic:=/v8/local/localization_error', '_health_topic:=' + HEALTH,
            '_verify_model:=false'] + list(extra)


def case_jump(rec, result):
    rec.publish_odom.set()
    if not wait_for(lambda: (rec.latest_status() or {}).get('state') == 'healthy', 15):
        result.update({'reason': 'never reached healthy before jump'})
        return 'FAIL'
    with rec.lock:
        x_before = rec.poses[-1][1] if rec.poses else 0.0
    rec.jump_m = 1.0                      # 单步 1.0 m，超过 jump_m=0.5
    time.sleep(0.6)
    jumped = rec.latest_status() or {}
    health = rec.latest_health() or {}
    with rec.lock:
        jumped_poses = [item[1] for item in rec.poses if item[1] > x_before + 0.5]
    after_poses = len(jumped_poses)
    rec.jump_m = None                      # 源回到正常轨迹附近
    time.sleep(1.5)
    recovered = rec.latest_status() or {}
    result.update({
        'jump_status': {'state': jumped.get('state'), 'reasons': jumped.get('reasons'),
                        'jump_gap_m': jumped.get('jump_gap_m')},
        'poses_during_jump': after_poses,
        'status_after': {'state': recovered.get('state'), 'reasons': recovered.get('reasons')},
        'health_during_jump_state': health.get('state'),
    })
    ok = ('E_LOC_JUMP' in (jumped.get('reasons') or [])
          and jumped.get('state') == 'unhealthy'
          and after_poses == 0
          and recovered.get('state') == 'healthy')
    result['reason'] = ('jump rejected, announced and recovered' if ok
                        else 'jump not rejected/announced as expected')
    return 'PASS' if ok else 'FAIL'


def case_quality_unknown(rec, result):
    rec.publish_odom.set()
    if not wait_for(lambda: rec.latest_status() is not None, 15):
        result.update({'reason': 'no status published'})
        return 'FAIL'
    time.sleep(1.0)
    status = rec.latest_status() or {}
    with rec.lock:
        ok_values = [v for _, v in rec.ok]
    result.update({'status': {'state': status.get('state'), 'quality': status.get('quality'),
                              'reasons': status.get('reasons')},
                   'ok_values': ok_values[-3:]})
    good = (status.get('state') == 'degraded'
            and status.get('quality') == 'unknown'
            and 'E_LOC_QUALITY_UNKNOWN' in (status.get('reasons') or [])
            and ok_values and not any(ok_values))
    result['reason'] = ('unreported quality degrades and blocks motion' if good
                        else 'unreported quality accepted as converged')
    return 'PASS' if good else 'FAIL'


def case_quality_relocalizing(rec, result, quality_pub, topic):
    rec.publish_odom.set()
    if not wait_for(lambda: (rec.latest_status() or {}).get('state') == 'healthy', 15):
        result.update({'reason': 'never healthy with declared converged'})
        return 'FAIL'
    for value in ('relocalizing', 'lost', 'converged'):
        quality_pub.publish(String(data=value))
        time.sleep(1.0)
        status = rec.latest_status() or {}
        result.setdefault('seen', []).append(
            {'reported': value, 'state': status.get('state'),
             'quality': status.get('quality'), 'reasons': status.get('reasons')})
        if value == 'relocalizing' and status.get('state') != 'degraded':
            result['reason'] = 'relocalizing not degraded'
            return 'FAIL'
        if value == 'lost' and status.get('state') != 'unhealthy':
            result['reason'] = 'lost not unhealthy'
            return 'FAIL'
        if value == 'converged' and status.get('state') != 'healthy':
            result['reason'] = 'converged did not restore healthy'
            return 'FAIL'
    result['reason'] = 'quality transitions tracked end to end'
    return 'PASS'


def case_late_msg(rec, result):
    """迟到/回退戳：源把旧戳再发一遍时必须被拒，且状态面给出 E_LOC_STAMP_INVALID。"""
    rec.publish_odom.set()
    if not wait_for(lambda: (rec.latest_status() or {}).get('state') == 'healthy', 15):
        result.update({'reason': 'never healthy before late message'})
        return 'FAIL'
    cutoff_ros = rospy.Time.now().to_sec()
    rec.late_seconds = 5.0                 # 之后每条都带 5 s 前的旧戳
    time.sleep(1.2)
    late = dict(rec.latest_status() or {})
    with rec.lock:
        # 只数"戳明显早于切换时刻"的位姿：切换瞬间在途的那一帧仍是新戳，不算放行。
        poses_during = len([item for item in rec.poses
                            if item[2] < cutoff_ros - 1.0])
    rec.late_seconds = None
    time.sleep(1.5)
    recovered = rec.latest_status() or {}
    result.update({
        'late_status': {'state': late.get('state'), 'reasons': late.get('reasons'),
                        'rejected': late.get('rejected')},
        'poses_published_during_late': poses_during,
        'status_after': {'state': recovered.get('state'), 'reasons': recovered.get('reasons')},
    })
    good = ('E_LOC_STAMP_INVALID' in (late.get('reasons') or [])
            and late.get('state') == 'unhealthy'
            and poses_during == 0
            and recovered.get('state') == 'healthy')
    result['reason'] = ('late/replayed stamps rejected and announced' if good
                        else 'late stamps accepted or not announced')
    return 'PASS' if good else 'FAIL'


def case_gate_no_resume(rec, result):
    rec.publish_odom.set()
    # 启动期 loc 还没样本 ⇒ ok=False ⇒ 门控发取消是正确行为，不能算"误停"；
    # 等真健康后再取基线，只看"健康期间有没有乱停"。
    if not wait_for(lambda: rec.ok and rec.ok[-1][1], 15):
        result.update({'reason': 'localization never became ok'})
        return 'FAIL'
    time.sleep(1.0)
    with rec.lock:
        cancels_before = len(rec.cancels)
    time.sleep(0.5)
    with rec.lock:
        cancels_idle = len(rec.cancels)
    if cancels_idle != cancels_before:
        result.update({'reason': 'gate cancelled while localization was ok',
                       'cancels_before': cancels_before, 'cancels_idle': cancels_idle})
        return 'FAIL'
    rec.publish_odom.clear()               # 断流
    fired = wait_for(lambda: len(rec.cancels) >= cancels_before + 1, 8)
    with rec.lock:
        cut_text = rec.cancels[-1][1] if len(rec.cancels) > cancels_before else None
    rec.publish_odom.set()                 # 恢复
    time.sleep(2.5)
    with rec.lock:
        cancels_after = len(rec.cancels)
        goals = list(rec.goals)
        gates = [text for _, text in rec.gates][-3:]
    result.update({'cancel_fired': fired, 'cancel_text': cut_text,
                   'startup_cancels': cancels_before,
                   'cancels_after_cut': cancels_after - cancels_before,
                   'cancels_total': cancels_after,
                   'goals_after_recovery': goals,
                   'gate_status_tail': gates,
                   'note': '启动期 loc 无样本时 ok=False，门控先发一次取消属设计行为；'
                           '本用例只看"健康期间不乱停"与"恢复后不再取消、不发目标"'})
    good = (fired and (cancels_after - cancels_before) == 1 and not goals)
    result['reason'] = ('gate cancels once, recovery issues no new goal' if good
                        else 'gate kept cancelling or issued a goal after recovery')
    return 'PASS' if good else 'FAIL'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--case', required=True,
                        choices=('jump', 'quality_unknown', 'quality_relocalizing',
                                 'gate_no_resume', 'late_msg'))
    parser.add_argument('--out', default='')
    args = parser.parse_args()

    rospy.init_node('loc_contract_scenario', anonymous=True, disable_signals=True)
    rec = Recorder()
    result = {'case': args.case}
    loc = gate = None
    try:
        if args.case == 'quality_unknown':
            loc = spawn(loc_argv())          # 故意不声明 quality
        elif args.case == 'quality_relocalizing':
            loc = spawn(loc_argv(('_quality:=converged',
                                  '_quality_topic:=/probe/quality')))
        else:
            loc = spawn(loc_argv(('_quality:=converged',)))
        if args.case == 'gate_no_resume':
            gate = spawn([sys.executable, GATE_SCRIPT,
                          '_localization_topic:=' + OK, '_cancel_topic:=' + CANCEL,
                          '_gate_status_topic:=' + GATE_STATUS, '_republish_s:=2.0'])
        threading.Thread(target=rec.spin, name='scenario-driver', daemon=True).start()
        if args.case == 'quality_relocalizing':
            quality_pub = rospy.Publisher('/probe/quality', String, queue_size=5)
            time.sleep(0.5)
            verdict = case_quality_relocalizing(rec, result, quality_pub, '/probe/quality')
        elif args.case == 'jump':
            verdict = case_jump(rec, result)
        elif args.case == 'quality_unknown':
            verdict = case_quality_unknown(rec, result)
        elif args.case == 'late_msg':
            verdict = case_late_msg(rec, result)
        else:
            if not wait_for(lambda: rec.gates, 10):
                result.update({'reason': 'gate node did not publish status'})
                verdict = 'INVALID'
            else:
                verdict = case_gate_no_resume(rec, result)
        result['verdict'] = verdict
        rec.stop()
        return report(result, args.out, 0 if verdict == 'PASS' else (9 if verdict == 'INVALID' else 1))
    finally:
        rec.stop()
        terminate(gate)
        terminate(loc)


def report(result, out, rc):
    text = json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False)
    print(text)
    if out:
        with open(out, 'w', encoding='utf-8') as stream:
            stream.write(text + '\n')
    raise SystemExit(rc)


if __name__ == '__main__':
    main()
