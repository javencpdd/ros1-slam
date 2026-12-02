#!/usr/bin/env python3
"""R2-06 EST 生产控制链同步采样探针。

用途：在**同一次真实 ROS 运行**里对齐采样四跳
  local(/v8/local/cmd_vel_3d) -> mux(/v8/mux/cmd_vel_arb)
  -> candidate(/v8/safety/candidate) -> safety(/cmd_vel)
并同时记录 BT/Safety/Local 状态与接触位姿，用来判「哪一跳断」而不是靠状态自报。

判据边界（不得由本探针放宽）：
  - 本探针只观测与注入 goal/cancel/stop，**不改任何阈值、不写 /cmd_vel**；
  - 峰值速度、非零帧数只作观测量，是否 PASS 由验收口径另判；
  - 离开 ACTIVE / 无许可残留不等于物理停稳，必须另取位姿与命令读数。

输出 JSON 到 stdout（调用方重定向落盘）；--out 亦可直接写文件。
"""
import argparse
import json
import math
import sys
import time

import rospy
sys.path.insert(0, '/opt/ros1-slam/ws/src/90_platform/v8_platform/framework')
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
                        help='把 goal 直接发到 /v8/local/goal（旧通道，require_task_meta 下会被忽略）')
    parser.add_argument('--local-task', action='store_true',
                        help='把 goal 作为原子任务发到 /v8/local/goal_task（局部任务公共入口）')
    parser.add_argument('--path', default='',
                        help='x,y,z;x,y,z;... 直接发 nav_msgs/Path 给 path_goal（不经全局规划）')
    parser.add_argument('--cancel-at', type=float, default=0.0)
    parser.add_argument('--stop-at', type=float, default=0.0)
    parser.add_argument('--await-outcome-s', type=float, default=0.0,
                        help='采样窗口结束后继续等待 BT 终态的秒数（0=不等待）')
    parser.add_argument('--wait-ready', action='store_true',
                        help='先等局部 map_version 就绪且非 NOT_READY 再发任务')
    parser.add_argument('--renew-permit', action='store_true',
                        help='采样期间持续向 Safety 申请许可（独立局部任务验收用）')
    parser.add_argument('--label', default='r2_06_chain')
    parser.add_argument('--out', default='')
    args = parser.parse_args()

    rospy.init_node('r2_06_chain_probe', anonymous=True)
    probe = ChainProbe(args.seconds, args.sample_hz)
    started = probe.started

    goal_pub = rospy.Publisher('/v8/bt/goal', PoseStamped, queue_size=1)
    local_goal_pub = rospy.Publisher('/v8/local/goal', PoseStamped, queue_size=1)
    local_task_pub = rospy.Publisher('/v8/local/goal_task', String, queue_size=1)
    path_pub = rospy.Publisher('/v8/3d/global/path', Path, queue_size=1)
    cancel_pub = rospy.Publisher('/v8/bt/cancel', String, queue_size=1)
    stop_pub = rospy.Publisher('/v8/safety/stop', String, queue_size=1)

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
    bind('local', '/v8/local/cmd_vel_3d', TwistStamped,
         lambda m: twist_row(m.twist, time.monotonic() - started))
    bind('mux', '/v8/mux/cmd_vel_arb', Twist,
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

    bind('candidate', '/v8/safety/candidate', String, candidate_row)

    def text_row(msg):
        return {'text': msg.data, 't': round(time.monotonic() - started, 3)}
    bind('safety', '/v8/safety/status', String, text_row)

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
    bind('bt', '/v8/bt/status', String, status_row)

    def local_status_row(msg):
        payload = json_or_none(msg.data) or {}
        return {
            'reason': payload.get('reason'),
            'latched': payload.get('latched'),
            'stop': payload.get('stop'),
            'velocity': payload.get('velocity'),
        }
    bind('local_status', '/v8/local/status', String, local_status_row)

    def pose_row(msg):
        p = msg.pose.position
        return {'x': round(finite(p.x), 5), 'y': round(finite(p.y), 5),
                'z': round(finite(p.z), 5),
                't': round(time.monotonic() - started, 3)}
    bind('pose', '/v8/local/pose_plan', PoseStamped, pose_row)

    goal = None
    if args.goal:
        parts = [finite(v) for v in args.goal.split(',')]
        if len(parts) != 3:
            parser.error('--goal must be x,y,z')
        goal = {'x': parts[0], 'y': parts[1], 'z': parts[2]}

    if args.wait_ready:
        deadline = time.monotonic() + 40.0
        while time.monotonic() < deadline and not rospy.is_shutdown():
            try:
                state = json.loads(rospy.wait_for_message('/v8/local/status', String, timeout=2).data)
            except rospy.ROSException:
                continue
            # 就绪＝地图已装载且不是“未就绪”态；latch 的定位丢失不算就绪。
            clock_ok = False
            try:
                t1 = rospy.wait_for_message('/clock', Clock, timeout=1).clock.to_sec()
                time.sleep(0.5)
                t2 = rospy.wait_for_message('/clock', Clock, timeout=1).clock.to_sec()
                # 时钟必须单调前进且已越过 0，避免 task 在首帧时钟跳变时发出。
                clock_ok = 0.0 < t1 < t2
            except rospy.ROSException:
                clock_ok = False
            pose_clock_ok = bool((state.get('pose_clock') or {}).get('ok'))
            if state.get('map_version') and not state.get('latched') and \
                    state.get('reason') != 'E_LOCAL_NOT_READY' and clock_ok and pose_clock_ok:
                break
    gate = RosSafetyGate(timeout_s=4.0) if args.renew_permit else None
    rate = rospy.Rate(max(2.0, args.sample_hz))
    sent_goal = sent_cancel = sent_stop = False
    first_pose = None
    last_pose = None
    while not rospy.is_shutdown() and (time.monotonic() - started) < args.seconds:
        now = time.monotonic() - started
        if (goal or args.path) and not sent_goal and now >= 1.0:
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
                # legacy /v8/local/goal 在 require_task_meta 下会被静默忽略（实测 E_LOCAL_NOT_READY）。
                task = {
                    'mission_id': max(1, int(args.goal_seq)),
                    'path_revision': 0,
                    'waypoint_index': 0,
                    'execution_generation': 0,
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
        pose = (probe.last.get('pose') or (None, None))[1]
        if isinstance(pose, dict):
            if first_pose is None:
                first_pose = pose
            last_pose = pose
        if gate is not None:
            gate.request_permit(gate.state()[1])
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
        with open(args.out, 'w', encoding='utf-8') as handle:
            handle.write(text + '\n')
    sys.stdout.write(text + '\n')


if __name__ == '__main__':
    main()
