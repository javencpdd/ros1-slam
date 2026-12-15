#!/usr/bin/env python3
"""Record raw navigation loop evidence as JSONL plus a compact summary.

Install-only: only rospy/std_msgs message types are used, so this runs against a
built installation without the repository on PYTHONPATH.  Every message is
stored verbatim-enough for later reconstruction: topic, ROS time, wall time and
the fields needed by the acceptance criteria (goal identity, path, local goal,
Safety state, command stream, estimated pose, GT pose).
"""
import argparse
import json
import math
import signal
import threading
import time

import rospy
from geometry_msgs.msg import PoseStamped, Twist
from nav_msgs.msg import Odometry, Path
from std_msgs.msg import Bool, String

DEFAULT_TOPICS = {
    '/nav/bt/goal': PoseStamped,
    '/nav/bt/goal_task': String,
    '/nav/bt/goal_mission': String,
    '/nav/bt/status': String,
    '/nav/bt/arrived': Bool,
    '/nav/3d/global/path': Path,
    '/nav/3d/global/status': String,
    '/nav/local/waypoint_stream': String,
    '/nav/local/goal': PoseStamped,
    '/nav/local/status': String,
    '/nav/local/obstacles': String,
    '/nav/local/localization_status': String,
    '/nav/local/localization_ok': Bool,
    '/nav/local/cancel': String,
    '/nav/local/cancel_ack': String,
    '/nav/3d/path_goal/status': String,
    '/nav/3d/mux/status': String,
    '/nav/mux/cmd_vel_arb': Twist,
    '/nav/safety/status': String,
    '/nav/safety/stop_status': String,
    '/nav/safety/health': String,
    '/cmd_vel': Twist,
    '/nav/local/pose': PoseStamped,
    '/sim/odom_gt': Odometry,
    '/Odometry': Odometry,
}


def yaw_of(q):
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y),
                      1.0 - 2.0 * (q.y * q.y + q.z * q.z))


def serialize(topic, msg):
    stamp = None
    frame = None
    if hasattr(msg, 'header'):
        stamp = msg.header.stamp.to_sec()
        frame = msg.header.frame_id
    out = {'frame': frame, 'stamp': stamp}
    if isinstance(msg, PoseStamped):
        p = msg.pose.position
        out.update({'xyz': [p.x, p.y, p.z], 'yaw': yaw_of(msg.pose.orientation)})
    elif isinstance(msg, Odometry):
        p = msg.pose.pose.position
        v = msg.twist.twist
        out.update({'xyz': [p.x, p.y, p.z], 'yaw': yaw_of(msg.pose.pose.orientation),
                    'v': math.hypot(v.linear.x, v.linear.y),
                    'wz': v.angular.z})
    elif isinstance(msg, Path):
        poses = [{'xyz': [q.pose.position.x, q.pose.position.y, q.pose.position.z],
                  'yaw': yaw_of(q.pose.orientation)} for q in msg.poses]
        out.update({'n': len(poses), 'poses': poses})
    elif isinstance(msg, Twist):
        out.update({'vx': msg.linear.x, 'vy': msg.linear.y, 'vz': msg.linear.z,
                    'v': math.hypot(msg.linear.x, msg.linear.y),
                    'wz': msg.angular.z})
    elif isinstance(msg, Bool):
        out.update({'data': bool(msg.data)})
    elif isinstance(msg, String):
        out.update({'data': (msg.data or '')[:8000]})
    else:
        out.update({'data': repr(msg)[:2000]})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seconds', type=float, default=180.0)
    ap.add_argument('--out-jsonl', required=True)
    ap.add_argument('--out-summary', required=True)
    ap.add_argument('--goal-x', type=float, default=None)
    ap.add_argument('--goal-y', type=float, default=None)
    ap.add_argument('--startup-grace-s', type=float, default=60.0,
                    help='keep waiting this long for the first message per topic')
    args = ap.parse_args()

    rospy.init_node('m2_loop_record', anonymous=True)
    lock = threading.Lock()
    records = []
    counts = {}
    stop = {'flag': False}

    def on_message(topic, message):
        value = serialize(topic, message)
        with lock:
            records.append({'t_wall': time.time(), 't_mono': time.monotonic(),
                            'topic': topic, 'data': value})
            counts[topic] = counts.get(topic, 0) + 1

    subscribers = []
    for topic, msg_type in DEFAULT_TOPICS.items():
        try:
            subscribers.append(rospy.Subscriber(
                topic, msg_type, lambda m, t=topic: on_message(t, m), queue_size=200))
        except Exception as error:  # noqa: BLE001
            rospy.logwarn('subscribe %s failed: %r', topic, error)

    def request_stop(_sig, _frame):
        stop['flag'] = True
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, request_stop)

    started = time.monotonic()
    wait_until = started + args.startup_grace_s
    while not rospy.is_shutdown() and not stop['flag']:
        now = time.monotonic()
        if now >= started + args.seconds:
            break
        if now < wait_until and not counts:
            time.sleep(.1)
            continue
        time.sleep(.05)

    with lock:
        snapshot = list(records)
    with open(args.out_jsonl, 'w', encoding='utf-8') as handle:
        for item in snapshot:
            handle.write(json.dumps(item, ensure_ascii=False) + '\n')

    summary = {'schema': 'm2_loop_record_summary/v1',
               'started_wall': time.time() - (time.monotonic() - started),
               'duration_s': round(time.monotonic() - started, 3),
               'counts': dict(sorted(counts.items())),
               'topics_requested': sorted(DEFAULT_TOPICS)}

    def values(topic):
        return [r['data'] for r in snapshot if r['topic'] == topic]

    gt = [v for v in values('/sim/odom_gt') if 'xyz' in v]
    if gt:
        pts = [v['xyz'] for v in gt]
        length = sum(math.dist(pts[i - 1][:2], pts[i][:2]) for i in range(1, len(pts)))
        vmax = max(v.get('v', 0.0) for v in gt)
        summary['gt'] = {'n': len(gt), 'first': pts[0], 'last': pts[-1],
                         'path_length_m': round(length, 4),
                         'max_speed_mps': round(vmax, 4)}
        if args.goal_x is not None and args.goal_y is not None:
            ds = [math.hypot(p[0] - args.goal_x, p[1] - args.goal_y) for p in pts]
            summary['goal_xy'] = [args.goal_x, args.goal_y]
            summary['gt_final_distance_m'] = round(ds[-1], 4)
            summary['gt_min_distance_m'] = round(min(ds), 4)
    est = [v for v in values('/nav/local/pose') if 'xyz' in v]
    if est:
        summary['pose_est'] = {'n': len(est), 'first': est[0]['xyz'], 'last': est[-1]['xyz']}
    cmd = [v for v in values('/cmd_vel') if 'v' in v]
    if cmd:
        nonzero = [v for v in cmd if v['v'] > 1e-3 or abs(v.get('wz', 0.0)) > 1e-3]
        summary['cmd_vel'] = {'n': len(cmd), 'nonzero_n': len(nonzero),
                              'max_v': round(max(v['v'] for v in cmd), 4),
                              'max_wz': round(max(abs(v.get('wz', 0.0)) for v in cmd), 4),
                              'last': cmd[-1]}
    arb = [v for v in values('/nav/mux/cmd_vel_arb') if 'v' in v]
    if arb:
        summary['cmd_vel_arb'] = {'n': len(arb),
                                  'nonzero_n': sum(1 for v in arb
                                                   if v['v'] > 1e-3 or abs(v.get('wz', 0.0)) > 1e-3)}
    paths = [v for v in values('/nav/3d/global/path') if 'n' in v]
    if paths:
        summary['global_path'] = {'n': len(paths), 'last_n': paths[-1]['n'],
                                  'last': paths[-1]['poses'][-1] if paths[-1]['poses'] else None}
    tasks = values('/nav/bt/goal_task')
    if tasks:
        parsed = []
        for item in tasks:
            try:
                parsed.append(json.loads(item['data']))
            except Exception:  # noqa: BLE001
                parsed.append({'raw': item['data'][:200]})
        summary['goal_task'] = parsed[-1]
        summary['goal_task_n'] = len(tasks)
    goals = values('/nav/bt/goal')
    if goals:
        summary['goal_first'] = goals[0]
        summary['goal_last'] = goals[-1]
    local_goals = [v for v in values('/nav/local/goal') if 'xyz' in v]
    if local_goals:
        summary['local_goal'] = {'n': len(local_goals),
                                 'first': local_goals[0]['xyz'],
                                 'last': local_goals[-1]['xyz']}
    streams = values('/nav/local/waypoint_stream')
    if streams:
        seqs = []
        for item in streams:
            try:
                payload = json.loads(item['data'])
                seqs.append(payload.get('seq'))
                summary['waypoint_stream_last'] = payload
            except Exception:  # noqa: BLE001
                pass
        summary['waypoint_stream_n'] = len(streams)
        summary['waypoint_stream_seqs'] = [s for s in seqs if s is not None]
    bt = values('/nav/bt/status')
    if bt:
        summary['bt_status_n'] = len(bt)
        try:
            summary['bt_status_last'] = json.loads(bt[-1]['data'])
        except Exception:  # noqa: BLE001
            summary['bt_status_last'] = {'raw': bt[-1]['data'][:500]}
    safety = values('/nav/safety/status')
    if safety:
        summary['safety_status_n'] = len(safety)
        summary['safety_status_last'] = safety[-1]['data'][:800]
    ack = values('/nav/local/cancel_ack')
    if ack:
        summary['cancel_ack'] = ack[-1]['data'][:800]
    local_status = values('/nav/local/status')
    if local_status:
        summary['local_status_n'] = len(local_status)
        summary['local_status_last'] = local_status[-1]['data'][:2000]

    with open(args.out_summary, 'w', encoding='utf-8') as handle:
        json.dump(summary, handle, ensure_ascii=False, indent=1)
        handle.write('\n')
    print(json.dumps({'summary': args.out_summary, 'jsonl': args.out_jsonl,
                      'counts': summary['counts']}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())