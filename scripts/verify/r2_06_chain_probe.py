#!/usr/bin/env python3
"""R2-06 EST 生产控制链同步采样探针。

用途：在**同一次真实 ROS 运行**里对齐采样四跳
  local(/nav/local/cmd_vel_3d) -> mux(/nav/mux/cmd_vel_arb)
  -> candidate(/nav/safety/candidate) -> safety(/cmd_vel)
并同时记录 BT/Safety/Local 状态与接触位姿，用来判「哪一跳断」而不是靠状态自报。

判据边界（不得由本探针放宽）：
  - 本探针只观测与注入 goal/cancel/stop，**不改任何阈值、不写 /cmd_vel**；
  - 峰值速度、非零帧数只作观测量，是否 PASS 由验收口径另判；
  - 离开 ACTIVE / 无许可残留不等于物理停稳，必须另取位姿与命令读数。

输出 JSON 到 stdout（调用方重定向落盘）；--out 亦可直接写文件。
"""
import argparse
import hashlib
import json
import math
import os
import sys
import time

import rospy
sys.path.insert(0, '/opt/ros1-slam/navigation/platform/nav_platform/framework')
from safety_bridge import RosSafetyGate
from geometry_msgs.msg import PoseStamped, Twist, TwistStamped
from nav_msgs.msg import Path
from rosgraph_msgs.msg import Clock
from std_msgs.msg import String


def finite(value, default=0.0):
    try:
        number = float(value)
        return number if math.isfinite(number) else default
    except (TypeError, ValueError):
        return default


def twist_row(msg, at):
    return {
        't': round(at, 3),
        'x': round(finite(msg.linear.x), 6),
        'y': round(finite(msg.linear.y), 6),
        'wz': round(finite(msg.angular.z), 6),
    }


def json_or_none(text):
    try:
        return json.loads(text or '')
    except (TypeError, ValueError):
        return None


class ChainProbe(object):
    def __init__(self, seconds, sample_hz):
        self.seconds = float(seconds)
        self.sample_dt = 1.0 / max(1.0, float(sample_hz))
        self.started = time.monotonic()
        self.last = {}
        self.counts = {}
        self.peak = {}
        self.nonzero = {}
        self.status_runs = []
        self.events = []
        self.timeline = []

    def record(self, name, payload, at=None):
        at = self.started if at is None else at
        self.last[name] = (at, payload)
        self.counts[name] = self.counts.get(name, 0) + 1
        if isinstance(payload, dict) and 'x' in payload:
            magnitude = max(abs(payload.get('x', 0.0)), abs(payload.get('y', 0.0)),
                            abs(payload.get('wz', 0.0)))
            self.peak[name] = max(self.peak.get(name, 0.0), magnitude)
            if magnitude > 1e-4:
                self.nonzero[name] = self.nonzero.get(name, 0) + 1

    def sample(self):
        abs_now = time.monotonic()
        now = abs_now - self.started
        row = {'t': round(now, 3)}
        for name in ('local', 'mux', 'candidate', 'cmd', 'safety', 'bt', 'local_status', 'pose'):
            item = self.last.get(name)
            if item is None:
                row[name] = None
                continue
            age, payload = abs_now - item[0], item[1]
            if isinstance(payload, dict):
                row[name] = dict(payload)
                row[name]['age_s'] = round(age, 3)
            else:
                row[name] = {'text': str(payload), 'age_s': round(age, 3)}
        self.timeline.append(row)

    def finish(self, label, goal, cancel_at, stop_at, args):
        def status_row(name):
            payload = (self.last.get(name) or (0, None))[1]
            # 状态类订阅在 handler 里已解析成 dict；只有裸消息才是字符串。
            return payload if isinstance(payload, dict) else json_or_none(payload or '')

        bt = status_row('bt')
        local = status_row('local_status')
        pose = (self.last.get('pose') or (0, None))[1]
        states = []
        for row in self.timeline:
            state = (row.get('safety') or {}).get('text', '')
            head = state.split('|', 1)[0] if state else ''
            if not states or states[-1][0] != head:
                states.append([head, row['t']])
        return {
            'label': label,
            'command': vars(args),
            'goal': goal,
            'cancel_at': cancel_at,
            'stop_at': stop_at,
            'elapsed_s': round(time.monotonic() - self.started, 3),
            'counts': self.counts,
            'peak': {k: round(v, 6) for k, v in self.peak.items()},
            'nonzero_frames': self.nonzero,
            'safety_state_runs': states,
            'bt_outcome': (bt or {}).get('outcome'),
            'bt_leg_active': (bt or {}).get('leg_active'),
            'bt_goal_seq': (bt or {}).get('goal_seq'),
            'bt_current_seq': (bt or {}).get('current_seq'),
            'local_reason': (local or {}).get('reason'),
            'local_latched': (local or {}).get('latched'),
            'last_pose': pose,
            'final_cmd': status_row('cmd'),
            'final_safety': status_row('safety'),
            'events': self.events,
            'timeline': self.timeline,
        }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seconds', type=float, default=30.0)
    parser.add_argument('--sample-hz', type=float, default=10.0)
    parser.add_argument('--goal', default='', help='x,y,z；空则只观测')
    parser.add_argument('--goal-seq', type=int, default=1,
                        help='直发局部目标时的身份序号（local require_goal_seq）')
    parser.add_argument('--local-goal', action='store_true',
                        help='把 goal 直接发到 /nav/local/goal（旧通道，require_task_meta 下会被忽略）')
    parser.add_argument('--local-task', action='store_true',
                        help='把 goal 作为原子任务发到 /nav/local/goal_task（局部任务公共入口）')
    parser.add_argument('--path', default='',
                        help='x,y,z;x,y,z;... 直接发 nav_msgs/Path 给 path_goal（不经全局规划）')
    parser.add_argument('--cancel-at', type=float, default=0.0)
    parser.add_argument('--stop-at', type=float, default=0.0)
    parser.add_argument('--await-outcome-s', type=float, default=0.0,
                        help='采样窗口结束后继续等待 BT 终态的秒数（0=不等待）')
    parser.add_argument('--wait-ready', action='store_true',
                        help='先等局部 map_version 就绪且非 NOT_READY 再发任务')
    parser.add_argument('--ready-timeout', type=float, default=40.0,
                        help='--wait-ready 的独立超时；失败明确落盘并 exit 2，不进入采样')
    parser.add_argument('--renew-permit', action='store_true',
                        help='采样期间持续向 Safety 申请许可（独立局部任务验收用）')
    parser.add_argument('--label', default='r2_06_chain')
    parser.add_argument('--out', default='')
    args = parser.parse_args()

    rospy.init_node('r2_06_chain_probe', anonymous=True)
    probe = ChainProbe(args.seconds, args.sample_hz)
    started = probe.started

    goal_pub = rospy.Publisher('/nav/bt/goal', PoseStamped, queue_size=1)
    local_goal_pub = rospy.Publisher('/nav/local/goal', PoseStamped, queue_size=1)
    local_task_pub = rospy.Publisher('/nav/local/goal_task', String, queue_size=1)
    path_pub = rospy.Publisher('/nav/3d/global/path', Path, queue_size=1)
    cancel_pub = rospy.Publisher('/nav/bt/cancel', String, queue_size=1)
    stop_pub = rospy.Publisher('/nav/safety/stop', String, queue_size=1)

    def bind(name, topic, cls, transform=None):
        def handler(msg):
            # record 的 at 必须是绝对 monotonic（与 probe.started 同域），否则 age_s 失真。
            abs_at = time.monotonic()
            payload = transform(msg) if transform else msg
            probe.record(name, payload, abs_at)
        # queue 必须够大：20~50 Hz 的四个话题共用单线程回调，queue=10 时实测丢掉
        # 一半以上的候选帧，会把"适配器没转发"误读成"探针没收到"。
        rospy.Subscriber(topic, cls, handler, queue_size=100)

    # ★局部规划器输出是 TwistStamped；用裸 Twist 订阅会静默收不到（首轮探针踩过）★
    bind('local', '/nav/local/cmd_vel_3d', TwistStamped,
         lambda m: twist_row(m.twist, time.monotonic() - started))
    bind('mux', '/nav/mux/cmd_vel_arb', Twist,
         lambda m: twist_row(m, time.monotonic() - started))
    bind('cmd', '/cmd_vel', Twist,
         lambda m: twist_row(m, time.monotonic() - started))

    def candidate_row(msg):
        payload = json_or_none(msg.data) or {}
        twist = payload.get('twist') or {}
        return {
            't': round(time.monotonic() - started, 3),
            'x': round(finite(twist.get('x')), 6),
            'y': round(finite(twist.get('y')), 6),
            'wz': round(finite(twist.get('wz')), 6),
            'seq': payload.get('seq'),
            'source_stamp': payload.get('source_stamp'),
            'sender': (payload.get('identity') or {}).get('sender'),
            'source_id': payload.get('source_id'),
            'execution_generation': (payload.get('identity') or {}).get('execution_generation'),
            'request_id': (payload.get('identity') or {}).get('request_id'),
        }

    bind('candidate', '/nav/safety/candidate', String, candidate_row)

    def text_row(msg):
        return {'text': msg.data, 't': round(time.monotonic() - started, 3)}
    bind('safety', '/nav/safety/status', String, text_row)
    bind('safety_stop', '/nav/safety/stop_status', String, text_row)

    def status_row(msg):
        payload = json_or_none(msg.data) or {}
        return {
            'outcome': payload.get('outcome'),
            'leg_active': payload.get('leg_active'),
            'current_seq': payload.get('current_seq'),
            'goal_seq': payload.get('goal_seq'),
            'cancel_requested': payload.get('cancel_requested'),
            'localization_ok': payload.get('localization_ok'),
        }
    bind('bt', '/nav/bt/status', String, status_row)

    def local_status_row(msg):
        payload = json_or_none(msg.data) or {}
        return {
            'reason': payload.get('reason'),
            'latched': payload.get('latched'),
            'stop': payload.get('stop'),
            'complete': payload.get('complete'),
            'velocity': payload.get('velocity'),
            'reference_type': payload.get('reference_type'),
            'mission_id': payload.get('mission_id'),
            'plan_ref_source': payload.get('plan_ref_source'),
            'task_complete': payload.get('task_complete'),
            # 任务受理/执行身份的证据面：mission/goal/result 来自 local 的 contract 快照。
            'contract': payload.get('contract'),
        }
    bind('local_status', '/nav/local/status', String, local_status_row)

    def pose_row(msg):
        p = msg.pose.position
        return {'x': round(finite(p.x), 5), 'y': round(finite(p.y), 5),
                'z': round(finite(p.z), 5),
                't': round(time.monotonic() - started, 3)}
    # ★位移读数必须用生产输入通道★：局部规划器消费 loc.pose_plan（规划接触参考），
    # 探针改看 pose_plan 才与运行期接线一致；连续 pose 单独留作对照观测。
    bind('pose', '/nav/local/pose_plan', PoseStamped, pose_row)
    bind('pose_raw', '/nav/local/pose', PoseStamped, pose_row)

    goal = None
    if args.goal:
        parts = [finite(v) for v in args.goal.split(',')]
        if len(parts) != 3:
            parser.error('--goal must be x,y,z')
        goal = {'x': parts[0], 'y': parts[1], 'z': parts[2]}

    ready = {'requested': bool(args.wait_ready), 'ok': None, 'timeout': False,
             'waited_s': 0.0, 'checks': 0, 'last': None}
    if args.wait_ready:
        wait_t0 = time.monotonic()
        deadline = wait_t0 + float(args.ready_timeout)
        while time.monotonic() < deadline and not rospy.is_shutdown():
            try:
                state = json.loads(rospy.wait_for_message('/nav/local/status', String, timeout=2).data)
            except rospy.ROSException:
                ready['checks'] += 1
                continue
            # 就绪＝地图已装载、未锁存、无失败码、时钟前进、位姿时钟正常。
            clock_ok = False
            try:
                t1 = rospy.wait_for_message('/clock', Clock, timeout=1).clock.to_sec()
                time.sleep(0.5)
                t2 = rospy.wait_for_message('/clock', Clock, timeout=1).clock.to_sec()
                clock_ok = 0.0 < t1 < t2
            except rospy.ROSException:
                clock_ok = False
            reason = str(state.get('reason') or '')
            pose_clock_ok = bool((state.get('pose_clock') or {}).get('ok'))
            contract = state.get('contract') or {}
            # 无任务时 `E_LOCAL_NOT_READY` 是正常待命；只有输入/时钟类失败码才算未就绪。
            bad = reason in ('E_LOCAL_POSE_STALE', 'E_LOCAL_LOCALIZATION', 'E_LOCAL_CLOCK',
                             'E_LOCAL_OBSTACLES_STALE', 'E_LOCAL_LOCALIZATION_LOST',
                             'E_LOCAL_POSE_INVALID', 'E_LOCAL_ORIENTATION', 'E_LOCAL_FRAME')
            ready['checks'] += 1
            ready['last'] = {'reason': reason, 'map_version': state.get('map_version'),
                             'latched': state.get('latched'), 'clock_ok': clock_ok,
                             'pose_clock_ok': pose_clock_ok,
                             'pose': contract.get('pose'), 'goal': contract.get('goal')}
            # 就绪判据是"能否接收新任务"，不是"当前没有锁存"：成功/段失败/取消
            # 都可被合法新 mission 解除；只有输入/时钟不健康才不算就绪。
            latched = bool(state.get('latched'))
            healthy = (not bad and clock_ok and pose_clock_ok
                       and contract.get('pose') is not None
                       and not contract.get('pose_error'))
            if state.get('map_version') and healthy:
                ready['ok'] = True
                ready['latched_reason'] = reason if latched else None
                break
        ready['waited_s'] = round(time.monotonic() - wait_t0, 3)
        if not ready['ok']:
            ready['timeout'] = True
            probe.events.append({'t': round(time.monotonic() - started, 3),
                                 'event': 'ready_timeout', 'value': ready})
            result = probe.finish(args.label, goal, args.cancel_at, args.stop_at, args)
            result['ready'] = ready
            text = json.dumps(result, ensure_ascii=False, sort_keys=True)
            if args.out:
                with open(args.out, 'w', encoding='utf-8') as handle:
                    handle.write(text + '\n')
            sys.stdout.write(text + '\n')
            sys.exit(2)
    else:
        ready['ok'] = True

    gate = RosSafetyGate(timeout_s=4.0) if args.renew_permit else None
    if gate is not None:
        # 身份只能取 Safety 权威状态：等首个带 gen 的状态帧，拿不到就不发任务。
        got_status = gate.wait_for(
            lambda _state, generation, _text: generation is not None, timeout_s=5.0)
        probe.events.append({'t': round(time.monotonic() - started, 3),
                             'event': 'safety_status', 'ok': bool(got_status),
                             'state': gate.state()[0], 'generation': gate.state()[1]})
    rate = rospy.Rate(max(2.0, args.sample_hz))
    sent_goal = sent_cancel = sent_stop = False
    first_pose = None
    last_pose = None
    accepted_at = None
    task_mission = None
    task_done_at = None
    permit_granted_at = None
    permit_stopped_at = None
    not_accepted_logged = False
    post_stop_seq = None
    post_stop_at = None
    last_enable_at = -1e9
    accepted_pose = None
    complete_pose = None
    window_t0 = time.monotonic()
    # ★采样窗口与就绪等待分离★：seconds 只计正式采样，就绪耗时单列 ready.waited_s。
    while not rospy.is_shutdown() and (time.monotonic() - window_t0) < args.seconds:
        elapsed = time.monotonic() - window_t0
        now = time.monotonic() - started
        if (goal or args.path) and not sent_goal and elapsed >= 1.0:
            if args.path:
                path = Path()
                path.header.frame_id = 'map'
                path.header.stamp = rospy.Time.now()
                for raw in args.path.split(';'):
                    if not raw.strip():
                        continue
                    values = [finite(v) for v in raw.split(',')]
                    if len(values) != 3:
                        parser.error('--path must be x,y,z;x,y,z')
                    pose = PoseStamped()
                    pose.header = path.header
                    pose.pose.position.x, pose.pose.position.y, pose.pose.position.z = values
                    pose.pose.orientation.w = 1.0
                    path.poses.append(pose)
                path_pub.publish(path)
                probe.events.append({'t': round(now, 3), 'event': 'path',
                                     'points': len(path.poses)})
            elif args.local_task:
                # ★局部任务公共入口★：身份与位姿同一条消息，mission_id 为任务身份。
                # legacy /nav/local/goal 在 require_task_meta 下会被静默忽略（实测 E_LOCAL_NOT_READY）。
                generation = None
                if gate is not None:
                    generation = gate.state()[1]
                if generation is None:
                    safety_status = (probe.last.get('safety') or (0, {}))[1]
                    if isinstance(safety_status, dict):
                        text = safety_status.get('text', '')
                        if 'gen=' in text:
                            try:
                                generation = int(text.split('gen=', 1)[1].split('|', 1)[0])
                            except ValueError:
                                generation = None
                if generation is None:
                    # ★不拿 0 冒充真实代次★：拿不到权威代次就不发任务，明确失败退出。
                    probe.events.append({'t': round(now, 3), 'event': 'identity_missing',
                                         'detail': 'Safety 未提供 execution_generation；拒绝以 0 冒充'})
                    result = probe.finish(args.label, goal, args.cancel_at, args.stop_at, args)
                    result['ready'] = ready
                    text = json.dumps(result, ensure_ascii=False, sort_keys=True)
                    if args.out:
                        with open(args.out, 'w', encoding='utf-8') as handle:
                            handle.write(text + '\n')
                    sys.stdout.write(text + '\n')
                    sys.exit(4)
                task_mission = max(1, int(args.goal_seq))
                task = {
                    'mission_id': task_mission,
                    'path_revision': 0,
                    'waypoint_index': 0,
                    'execution_generation': int(generation),
                    'reference_type': 'none',
                    'x': goal['x'], 'y': goal['y'], 'z': goal['z'], 'yaw': 0.0,
                }
                local_task_pub.publish(String(data=json.dumps(task, sort_keys=True)))
                probe.events.append({'t': round(now, 3), 'event': 'local_task',
                                     'value': task})
            else:
                msg = PoseStamped()
                msg.header.frame_id = 'map'
                msg.header.stamp = rospy.Time.now()
                msg.pose.position.x = goal['x']
                msg.pose.position.y = goal['y']
                msg.pose.position.z = goal['z']
                msg.pose.orientation.w = 1.0
                if args.local_goal:
                    msg.header.seq = max(1, int(args.goal_seq))
                (local_goal_pub if args.local_goal else goal_pub).publish(msg)
                probe.events.append({'t': round(now, 3), 'event':
                                     'local_goal' if args.local_goal else 'goal',
                                     'value': goal})
            sent_goal = True
        if args.cancel_at > 0 and not sent_cancel and now >= args.cancel_at:
            cancel_pub.publish(String(data='%d:current:r2_06_probe' % int(now)))
            probe.events.append({'t': round(now, 3), 'event': 'cancel'})
            sent_cancel = True
        if args.stop_at > 0 and not sent_stop and now >= args.stop_at:
            generation = None
            status_text = (probe.last.get('safety') or (0, {}))[1]
            if isinstance(status_text, dict):
                marker = 'gen='
                if marker in status_text.get('text', ''):
                    try:
                        generation = int(status_text['text'].split(marker, 1)[1]
                                         .split('|', 1)[0])
                    except ValueError:
                        generation = None
            stop = {
                'type_id': 'v9.stop_request/1',
                'schema_version': 1,
                'stop_seq': int(now * 1000),
                'scope': 'task',
                'reason': 'r2_06_probe',
                'origin': 'operator',
                'execution_generation': generation,
            }
            stop_pub.publish(String(data=json.dumps(stop, sort_keys=True)))
            probe.events.append({'t': round(now, 3), 'event': 'stop', 'value': stop})
            sent_stop = True
        # ★任务受理与成功终态的证据面★：只认 local 自己发布的 contract/终态，不猜。
        local_payload = (probe.last.get('local_status') or (0, {}))[1]
        if isinstance(local_payload, dict):
            contract = local_payload.get('contract') or {}
            if (sent_goal and task_mission is not None and accepted_at is None
                    and int(contract.get('mission') or 0) == task_mission
                    and contract.get('goal') is not None):
                accepted_at = round(elapsed, 3)
                accepted_pose = contract.get('pose')
                probe.events.append({'t': round(now, 3), 'event': 'task_accepted',
                                     'mission': task_mission,
                                     'pose': contract.get('pose'),
                                     'goal': contract.get('goal')})
            elif (sent_goal and task_mission is not None and accepted_at is None
                    and not not_accepted_logged and elapsed >= 8.0):
                not_accepted_logged = True
                probe.events.append({'t': round(now, 3), 'event': 'task_not_accepted',
                                     'mission': task_mission,
                                     'last_reason': local_payload.get('reason')})
            if (task_mission is not None and task_done_at is None
                    and (local_payload.get('task_complete')
                         or local_payload.get('reason') == 'E_LOCAL_TASK_COMPLETE')):
                task_done_at = round(elapsed, 3)
                complete_pose = contract.get('pose')
                probe.events.append({'t': round(now, 3), 'event': 'task_complete',
                                     'mission': task_mission,
                                     'pose': contract.get('pose'),
                                     'reason': local_payload.get('reason'),
                                     'underlying_reason': local_payload.get('underlying_reason')})
                # ★编排者收口★：收到任务完成反馈后发一次公共停止请求，让 Safety 走
                # 既有停止流程并产出独立 stopped 证据；这是验收编排，不是替代生产生命周期。
                generation_now = gate.state()[1] if gate is not None else None
                if generation_now is None:
                    safety_status = (probe.last.get('safety') or (0, {}))[1]
                    if isinstance(safety_status, dict):
                        text = safety_status.get('text', '')
                        if 'gen=' in text:
                            try:
                                generation_now = int(text.split('gen=', 1)[1].split('|', 1)[0])
                            except ValueError:
                                generation_now = None
                post_stop_seq = int(time.time() * 1000)
                post_stop_at = round(elapsed, 3)
                stop_pub.publish(String(data=json.dumps({
                    'type_id': 'v9.stop_request/1', 'schema_version': 1,
                    'stop_seq': post_stop_seq, 'scope': 'task',
                    'reason': 'task_complete', 'origin': 'operator',
                    'execution_generation': generation_now}, sort_keys=True)))
                probe.events.append({'t': round(now, 3), 'event': 'post_complete_stop',
                                     'stop_seq': post_stop_seq,
                                     'generation': generation_now})
        pose = (probe.last.get('pose') or (None, None))[1]
        if isinstance(pose, dict):
            if first_pose is None:
                first_pose = pose
            last_pose = pose
        # ★任务完成后停止续期★：否则探针自己会把 Safety 一直续在 ACTIVE，
        # 成功终态的"撤权→HOLD→/cmd_vel=0"就永远测不出来。
        if gate is not None:
            if task_done_at is None:
                state_now, generation_now, _text = gate.state()
                if generation_now is not None:
                    # HOLD 只能被显式 enable 解除（既有 Safety 契约），探针作为编排者发起。
                    if state_now == 'HOLD' and (elapsed - last_enable_at) > 2.0:
                        last_enable_at = elapsed
                        probe.events.append({'t': round(now, 3), 'event': 'safety_enable',
                                             'result': gate.enable()})
                    gate.request_permit_async()
                    if permit_granted_at is None:
                        state_now, gen_now, _text = gate.state()
                        if state_now == 'ACTIVE' and gen_now == generation_now:
                            permit_granted_at = round(elapsed, 3)
                            probe.events.append({'t': round(now, 3), 'event': 'permit_granted',
                                                 'generation': gen_now})
            elif permit_stopped_at is None:
                permit_stopped_at = round(elapsed, 3)
                probe.events.append({'t': round(now, 3), 'event': 'permit_renewal_stopped'})
        probe.sample()
        rate.sleep()

    # ★把 BT 终态绑进同一份运行记录★：采样窗口常短于 WaitArrival/取消收敛，
    # 窗口一停就落盘会得到 bt_outcome=null，事后再读状态无法证明是同一任务。
    if args.await_outcome_s > 0:
        deadline = time.monotonic() + args.await_outcome_s
        while not rospy.is_shutdown() and time.monotonic() < deadline:
            payload = (probe.last.get('bt') or (0, None))[1]
            if isinstance(payload, dict) and payload.get('outcome'):
                break
            rate.sleep()
        final = (probe.last.get('bt') or (0, None))[1]
        probe.events.append({'t': round(time.monotonic() - started, 3),
                             'event': 'await_outcome',
                             'outcome': (final or {}).get('outcome') if isinstance(final, dict) else None})

    result = probe.finish(args.label, goal, args.cancel_at, args.stop_at, args)
    result['ready'] = ready
    result['task_accepted_at_s'] = accepted_at
    result['task_complete_at_s'] = task_done_at
    result['permit_granted_at_s'] = permit_granted_at
    result['permit_stopped_at_s'] = permit_stopped_at
    result['post_complete_stop_seq'] = post_stop_seq
    result['post_complete_stop_at_s'] = post_stop_at
    stop_row = (probe.last.get('safety_stop') or (0, None))[1]
    result['final_stop_status'] = stop_row if isinstance(stop_row, dict) else None

    def _dist(a, b):
        def _xy(p):
            if isinstance(p, dict):
                return p.get('x'), p.get('y')
            if isinstance(p, (list, tuple)) and len(p) >= 2:
                return p[0], p[1]
            return None, None
        ax, ay = _xy(a)
        bx, by = _xy(b)
        if None in (ax, ay, bx, by):
            return None
        return round(math.hypot(float(ax) - float(bx), float(ay) - float(by)), 5)

    # ★位移口径分开★：窗口首尾差会被停车后的 LIO 漂移污染（实测 0.5 m 反向漂移）；
    # 任务位移只算"受理位姿→完成位姿"，停后漂移单列，不混成一个数。
    result['task_accepted_pose'] = accepted_pose
    result['task_complete_pose'] = complete_pose
    result['moved_during_task_m'] = _dist(accepted_pose, complete_pose)
    result['drift_after_complete_m'] = _dist(complete_pose, last_pose)
    # 完成位姿到目标的直线距离：验收判 0.25 m 时直接引用本字段，避免复核方各自复算。
    result['err_to_goal_m'] = _dist(complete_pose, goal)
    if first_pose and last_pose:
        result['moved_m'] = round(math.sqrt(
            (last_pose['x'] - first_pose['x']) ** 2 +
            (last_pose['y'] - first_pose['y']) ** 2), 5)
        result['start_pose'] = first_pose
        result['end_pose'] = last_pose
    else:
        result['moved_m'] = None
    text = json.dumps(result, ensure_ascii=False, sort_keys=True)
    if args.out:
        # ★哈希必须对"落盘字节"算★：写文件是 text+\n，早先只对 text 算，
        # 导致 sha256sum run.json 与 summary.source_run_sha256 永远对不上（L1R-1）。
        payload = text + '\n'
        with open(args.out, 'w', encoding='utf-8') as handle:
            handle.write(payload)
        # ★短小派生件★：run.json 含完整 timeline（数百 KB 单行），独立复核工具
        # 往往读不动；summary.json 只留判决所需读数并绑定 run.json 的文件字节 sha256。
        summary = {k: result.get(k) for k in
                   ('label', 'goal', 'ready', 'moved_m', 'moved_during_task_m',
                    'drift_after_complete_m', 'err_to_goal_m', 'start_pose', 'end_pose',
                    'task_accepted_pose', 'task_complete_pose',
                    'task_accepted_at_s', 'task_complete_at_s', 'permit_granted_at_s',
                    'permit_stopped_at_s', 'post_complete_stop_seq', 'post_complete_stop_at_s',
                    'local_reason', 'local_latched', 'final_cmd', 'final_safety',
                    'final_stop_status', 'peak', 'nonzero_frames', 'events')}
        summary['source_run_json'] = os.path.basename(args.out)
        summary['source_run_sha256'] = hashlib.sha256(payload.encode('utf-8')).hexdigest()
        summary['source_run_sha256_scope'] = 'file_bytes'
        summary['counts'] = result.get('counts')
        summary['bt_outcome'] = result.get('bt_outcome')
        summary_path = os.path.join(os.path.dirname(args.out) or '.', 'summary.json')
        with open(summary_path, 'w', encoding='utf-8') as handle:
            json.dump(summary, handle, ensure_ascii=False, sort_keys=True, indent=1)
        # 自检：回读落盘文件重算，口径再漂移就明确失败而不是写一份对不上的清单。
        with open(args.out, 'rb') as handle:
            actual = hashlib.sha256(handle.read()).hexdigest()
        if actual != summary['source_run_sha256']:
            sys.stderr.write('E_PROBE_HASH_SELFCHECK: summary=%s actual=%s\n'
                             % (summary['source_run_sha256'], actual))
            sys.exit(5)
    sys.stdout.write(text + '\n')


if __name__ == '__main__':
    main()
