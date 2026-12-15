#!/usr/bin/env python3
"""任务生命周期探针（v9.1 R2-04 S4）。

验的是"BT 的任务入口与停止语义"，不需要规划器真的出路径：`WaitForGoal` 一拿到
队列条目就把 `has_current` 置真，准入台账与停止请求这两件事因此都能在无规划器
的环境里逐条读到读数。

七个用例：
  duplicate     同一 request 再投递 ⇒ accepted 不增、duplicates+1（幂等）
  replay        同 seq 不同 request ⇒ E_TASK_SEQUENCE_REPLAY
  behind        更小 seq ⇒ E_TASK_SEQUENCE_BEHIND
  stale_rev     更小 revision ⇒ E_TASK_REVISION_STALE
  expired       ttl 已过 ⇒ E_TASK_WINDOW_EXPIRED
  mission       任务在跑时换 mission ⇒ E_TASK_MISSION_MISMATCH
  robot         身份不符 ⇒ E_TASK_ROBOT_MISMATCH
停止语义：
  stop_order    发 operator 取消 ⇒ 先见 stop_request（origin=bt），后见 /nav/bt/cancel
  no_velocity   全程 BT 不得在 /robot/teleop/app_cmd_vel 上有发布者

前置：roscore 已起、bt_console 由本探针自己拉起（tree=navigate_with_planner）。
输出 JSON；rc 0 PASS / 1 FAIL / 9 INVALID。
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
from std_msgs.msg import String

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
INSTALL = os.environ.get('NAV_INSTALL_PREFIX')
if INSTALL:
    BT_BIN = os.path.join(INSTALL, 'lib', 'nav_bt', 'bt_console')
    TREE = os.path.join(INSTALL, 'share', 'nav_bt', 'trees', 'navigate_with_planner.xml')
else:
    BT_BIN = os.path.join(REPO, 'ws', 'devel', 'lib', 'nav_bt', 'bt_console')
    TREE = os.path.join(REPO, 'navigation', 'platform', 'nav_bt', 'trees',
                        'navigate_with_planner.xml')

MISSION = '/nav/bt/goal_mission'
CANCEL = '/nav/bt/cancel'
STOP = '/nav/safety/stop'
STATUS = '/nav/bt/status'
TELEOP = '/robot/teleop/app_cmd_vel'
LOCAL_CANCEL = '/nav/local/cancel'   # BT 自己对执行器发的取消帧（不是操作者发的那条）


class Recorder:
    def __init__(self):
        self.lock = threading.Lock()
        self.status = []
        self.stops = []      # (t, dict)
        self.cancels = []    # (t, str) 操作者发的那条（自回显）
        self.local_cancels = []   # (t, str) BT 发给执行器的那条
        rospy.Subscriber(STATUS, String, self.on_status, queue_size=100)
        rospy.Subscriber(STOP, String, self.on_stop, queue_size=100)
        rospy.Subscriber(CANCEL, String, self.on_cancel, queue_size=100)
        rospy.Subscriber(LOCAL_CANCEL, String, self.on_local_cancel, queue_size=100)

    def on_status(self, msg):
        try:
            payload = json.loads(msg.data)
        except ValueError:
            return
        with self.lock:
            self.status.append((time.monotonic(), payload))

    def on_stop(self, msg):
        try:
            payload = json.loads(msg.data)
        except ValueError:
            payload = {'raw': msg.data}
        with self.lock:
            self.stops.append((time.monotonic(), payload))

    def on_cancel(self, msg):
        with self.lock:
            self.cancels.append((time.monotonic(), msg.data))

    def on_local_cancel(self, msg):
        with self.lock:
            self.local_cancels.append((time.monotonic(), msg.data))

    def latest(self):
        with self.lock:
            return self.status[-1][1] if self.status else {}

    def wait_status(self, predicate, timeout=6.0):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            payload = self.latest()
            if payload and predicate(payload):
                return payload
            time.sleep(0.1)
        return None


def envelope(req, mission='m1', session='s1', seq=1, rev=1, robot='probe', ttl=None,
             extra=''):
    text = ('req={r};mission={m};session={s};robot={b};gen=0;kind=pose;rev={v};seq={q};'
            'x=0.05;y=0.45;z=0;yaw=0').format(r=req, m=mission, s=session, v=rev, q=seq, b=robot)
    if ttl is not None:
        text += ';ttl=%.3f' % ttl
    return text + extra


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', default='')
    args = parser.parse_args()

    if not os.access(BT_BIN, os.X_OK) or not os.path.isfile(TREE):
        return report({'verdict': 'INVALID', 'reason': 'BT binary/tree unavailable',
                       'bt': BT_BIN, 'tree': TREE,
                       'install_prefix': INSTALL}, args.out, 9)

    rospy.init_node('task_lifecycle_probe', anonymous=True, disable_signals=True)
    rec = Recorder()
    mission_pub = rospy.Publisher(MISSION, String, queue_size=20)
    cancel_pub = rospy.Publisher(CANCEL, String, queue_size=5)
    time.sleep(0.5)

    bt = subprocess.Popen(
        [BT_BIN, '__name:=bt_probe',
         '_tree_file:=' + TREE,
         '_robot_id:=probe',
         '_task_enforce:=true',
         '_stop_request_topic:=' + STOP,
         '_cancel_input_topic:=' + CANCEL,
         '_cancel_topic:=/nav/local/cancel',
         '_cancel_ack_topic:=/nav/local/cancel_ack',
         '_request_topic:=/nav/bt/goal_request',
         '_planner_goal_topic:=/nav/global/goal',
         '_path_status_topic:=/global_path/status',
         '_path_topic:=/global_path',
         '_zmq_pub_port:=15561', '_zmq_sub_port:=15562'],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True,
        preexec_fn=os.setsid)

    result = {'bt': BT_BIN, 'tree': TREE, 'install_prefix': INSTALL}
    try:
        if not rec.wait_status(lambda payload: payload.get('root') is not None, 20):
            result.update({'verdict': 'INVALID', 'reason': 'bt_console did not publish status'})
            return report(result, args.out, 9)

        def send(text, wait=1.2):
            mission_pub.publish(String(data=text))
            time.sleep(wait)
            return rec.latest()

        # 首帧可能落在订阅发现之前（发布者已建、订阅端还没连上）：重发到台账真的记下为止。
        base = {}
        for _ in range(6):
            base = send(envelope('r1'))
            if int(base.get('task_accepted') or 0) >= 1:
                break
        result['baseline_raw'] = {'accepted': base.get('task_accepted'),
                                  'event': base.get('event'),
                                  'code': base.get('task_code')}
        result['baseline'] = {'accepted': base.get('task_accepted'),
                              'duplicates': base.get('task_duplicates'),
                              'rejected': base.get('task_rejected'),
                              'mission': base.get('task_mission')}
        accepted0 = int(base.get('task_accepted') or 0)

        # 1 幂等
        dup = send(envelope('r1'))
        result['duplicate'] = {'accepted': dup.get('task_accepted'),
                              'duplicates': dup.get('task_duplicates'),
                              'event': dup.get('event')}

        # 2 重放（同 seq 不同 req）
        replay = send(envelope('r2', seq=1))
        result['replay'] = {'code': replay.get('task_code'), 'event': replay.get('event')}

        # 3 落后
        behind = send(envelope('r3', seq=0, rev=2))
        result['behind'] = {'code': behind.get('task_code'), 'event': behind.get('event')}

        # 4 版本回退
        stale = send(envelope('r4', seq=2, rev=0))
        result['stale_rev'] = {'code': stale.get('task_code'), 'event': stale.get('event')}

        # 5 有效窗过期
        expired = send(envelope('r5', seq=3, rev=2, ttl=time.time() - 5.0))
        result['expired'] = {'code': expired.get('task_code'), 'event': expired.get('event')}

        # 6 跨 mission（前一个任务仍在跑）
        other = send(envelope('r6', mission='m2', seq=4, rev=2))
        result['mission'] = {'code': other.get('task_code'), 'event': other.get('event'),
                             'leg_active': other.get('leg_active')}

        # 7 机器人身份
        wrong = send(envelope('r7', robot='other_robot', seq=5, rev=2))
        result['robot'] = {'code': wrong.get('task_code'), 'event': wrong.get('event')}

        # 7b 引用类任务：无解引用器时必须拒（fail-closed），不得按 (0,0,0) 下发
        ref_wire = ('req=r8;mission=m1;session=s1;robot=probe;gen=0;kind=path_ref;rev=2;seq=6;'
                    'points=5;ref=mapv1')
        ref_status = send(ref_wire)
        result['reference'] = {'code': ref_status.get('task_code'),
                               'event': ref_status.get('event')}

        # 8 停止语义：operator 取消 ⇒ 先 stop_request 后 cancel
        with rec.lock:
            stops_before = len(rec.stops)
            local_before = len(rec.local_cancels)
        cancel_pub.publish(String(data='77:current:lifecycle_probe'))
        time.sleep(2.5)
        with rec.lock:
            new_stops = rec.stops[stops_before:]
            new_local = rec.local_cancels[local_before:]
        stop_t = new_stops[0][0] if new_stops else None
        local_t = new_local[0][0] if new_local else None
        # ★比的是 BT 发出去的停止请求 vs BT 发给执行器的取消帧★（同一线程先后两次 publish）。
        # 操作者自己发的那条 /nav/bt/cancel 会被本探针自己订阅到，用它比顺序等于拿自回显当证据。
        # 两个话题各自独立连接，收包时刻可能有毫秒级抖动，故允许 50 ms 容差。
        ordered = (stop_t is not None and local_t is not None and stop_t <= local_t + 0.05)
        result['stop_order'] = {
            'stops': [payload for _, payload in new_stops][:3],
            'local_cancels': [text for _, text in new_local][:3],
            'stop_t': stop_t, 'local_cancel_t': local_t,
            'delta_s': (None if (stop_t is None or local_t is None) else round(local_t - stop_t, 3)),
            'stop_before_cancel': ordered,
        }

        # 8b 生产者产物：mission.goal_wire 生成的那串必须被 BT 接受（防"生产者没迁移"）
        wire = ''
        try:
            if not INSTALL:
                sys.path.insert(0, os.path.join(REPO, 'navigation', 'platform', 'nav_platform', 'src'))
            from nav_platform.orchestration import mission as mission_mod

            wire = mission_mod.goal_wire(
                {'xyz': [0.05, 0.45, 0.0], 'yaw': 0.0}, 1, 1,
                {'mission': 'producer', 'session': 'psess', 'robot': 'probe'})
        except Exception as error:      # noqa: BLE001 - 生产者不可导入时如实记 INVALID 依据
            result['producer_error'] = repr(error)
        if wire:
            before = int(rec.latest().get('task_accepted') or 0)
            after = send(wire)
            result['producer_wire'] = {'wire': wire,
                                       'accepted_before': before,
                                       'accepted_after': after.get('task_accepted'),
                                       'code': after.get('task_code')}
        else:
            result['producer_wire'] = {'wire': None}

        # 8c BT 发出的停止帧必须过公共 schema（一轮 L1 抓到 property_tree 把数字写成字符串，
        #     Safety 判 E_VERSION 整条拒收 —— 撤权根本没发生，而"有 stop 帧"看起来是通的）
        frame_ok, frame_err = None, None
        first_stop = (result['stop_order']['stops'] or [None])[0]
        if first_stop:
            try:
                if not INSTALL:
                    sys.path.insert(0, os.path.join(REPO, 'navigation', 'interfaces'))
                import navigation_interfaces as nav
                nav.validate('stop_request', first_stop)
                frame_ok = True
            except Exception as error:      # noqa: BLE001
                frame_ok, frame_err = False, repr(error)
        result['stop_frame'] = {'frame': first_stop, 'schema_ok': frame_ok, 'error': frame_err}

        # 9 BT 不得在遥测速度口上有发布者
        info = subprocess.run(['rostopic', 'info', TELEOP], stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, universal_newlines=True)
        publishers = [line for line in info.stdout.splitlines() if line.strip().startswith('*')]
        bt_vel = [line for line in publishers if '/bt_probe' in line]
        result['no_velocity'] = {'publishers': publishers, 'bt_publishers': bt_vel}

        # 10 存活：状态面每 0.5 s 一条；数 3 s 内的条数，0/1 说明树被卡死
        #    （一轮 L1 抓到 recovery 路径持锁重入导致 futex 自锁，表现就是"进程在、状态停"）
        with rec.lock:
            alive_start = len(rec.status)
        time.sleep(3.0)
        with rec.lock:
            alive_count = len(rec.status) - alive_start
        result['alive_status_in_3s'] = alive_count

        checks = {
            'idempotent': (int(result['duplicate']['accepted'] or 0) == accepted0
                           and int(result['duplicate']['duplicates'] or 0) >= 1),
            'replay_code': result['replay']['code'] in ('E_TASK_SEQUENCE_REPLAY',),
            'behind_code': result['behind']['code'] in ('E_TASK_SEQUENCE_BEHIND',
                                                        'E_TASK_SEQUENCE_REPLAY'),
            'stale_rev_code': result['stale_rev']['code'] in ('E_TASK_REVISION_STALE',
                                                              'E_TASK_SEQUENCE_BEHIND',
                                                              'E_TASK_SEQUENCE_REPLAY'),
            'expired_code': result['expired']['code'] == 'E_TASK_WINDOW_EXPIRED',
            'mission_code': result['mission']['code'] == 'E_TASK_MISSION_MISMATCH',
            'robot_code': result['robot']['code'] == 'E_TASK_ROBOT_MISMATCH',
            'reference_fail_closed': result['reference']['code'] ==
                                     'E_TASK_REFERENCE_UNSUPPORTED',
            'stop_first': result['stop_order']['stop_before_cancel'],
            'producer_accepted': bool(result.get('producer_wire', {}).get('wire'))
                                 and int(result['producer_wire'].get('accepted_after') or 0)
                                 > int(result['producer_wire'].get('accepted_before') or 0),
            'stop_frame_schema': bool(result.get('stop_frame', {}).get('schema_ok')),
            'bt_alive': alive_count >= 2,
            'bt_silent_on_cmd': not bt_vel,
        }
        result['checks'] = checks
        verdict = 'PASS' if all(checks.values()) else 'FAIL'
        result['verdict'] = verdict
        result['reason'] = ('task identity + stop request behave as specified' if verdict == 'PASS'
                            else 'failed: ' + ','.join(k for k, v in checks.items() if not v))
        return report(result, args.out, 0 if verdict == 'PASS' else 1)
    finally:
        terminate(bt)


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


def report(result, out, rc):
    text = json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False, default=str)
    print(text)
    if out:
        with open(out, 'w', encoding='utf-8') as stream:
            stream.write(text + '\n')
    raise SystemExit(rc)


if __name__ == '__main__':
    main()
