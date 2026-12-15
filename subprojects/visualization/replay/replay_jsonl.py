#!/usr/bin/env python3
"""Replay an R4-01C raw.jsonl recording into an isolated ROS1 graph (read-only).

Source: evidence raw.jsonl(.gz) written by scripts/verify/m2_loop_record.py.
Identity: every published header keeps the original source stamp; wall pacing uses
the recorded t_wall deltas scaled by --rate. Command/goal/cancel/obstacle inputs
are mirrored under /visualization/replay/... instead of their original names, and
/tf carries a display-only map->base_link derived from the recorded EST pose.
Production masters are refused: replay must not touch a production graph.
"""
import argparse
import gzip
import hashlib
import json
import math
import os
import signal
import sys
import threading
import time

from geometry_msgs.msg import PoseStamped, Twist
from nav_msgs.msg import Odometry, Path
from std_msgs.msg import Bool, String
from tf2_ros import TransformBroadcaster, TransformStamped
import rospy

TYPES = {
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
# Inputs/commands are mirrored to a display namespace; they never appear under
# their production names in the replay graph.
MIRROR = {
    '/nav/bt/goal': '/visualization/replay/goal',
    '/nav/local/goal': '/visualization/replay/local_goal',
    '/nav/local/obstacles': '/visualization/replay/obstacles',
    '/nav/local/cancel': '/visualization/replay/cancel',
    '/nav/local/cancel_ack': '/visualization/replay/cancel_ack',
    '/cmd_vel': '/visualization/replay/cmd_vel',
    '/nav/mux/cmd_vel_arb': '/visualization/replay/cmd_vel_arb',
}
FORBIDDEN_PORTS = {11311, 11312, 11313, 11345, 11537}


def yaw_quat(yaw):
    return (0.0, 0.0, math.sin(yaw / 2.0), math.cos(yaw / 2.0))


def build_message(topic, data):
    stamp = data.get('stamp')
    frame = data.get('frame') or ''
    cls = TYPES[topic]
    msg = cls()
    if cls is PoseStamped:
        msg.header.frame_id = frame
        if stamp is not None:
            msg.header.stamp = rospy.Time.from_sec(stamp)
        msg.pose.position.x, msg.pose.position.y, msg.pose.position.z = data.get('xyz', [0, 0, 0])
        msg.pose.orientation.x, msg.pose.orientation.y, \
            msg.pose.orientation.z, msg.pose.orientation.w = yaw_quat(data.get('yaw', 0.0))
    elif cls is Path:
        msg.header.frame_id = frame
        if stamp is not None:
            msg.header.stamp = rospy.Time.from_sec(stamp)
        for p in data.get('poses') or []:
            ps = PoseStamped()
            ps.header.frame_id = frame
            if stamp is not None:
                ps.header.stamp = rospy.Time.from_sec(stamp)
            ps.pose.position.x, ps.pose.position.y, ps.pose.position.z = p.get('xyz', [0, 0, 0])
            ps.pose.orientation.x, ps.pose.orientation.y, \
                ps.pose.orientation.z, ps.pose.orientation.w = yaw_quat(p.get('yaw', 0.0))
            msg.poses.append(ps)
    elif cls is Twist:
        msg.linear.x = data.get('vx', 0.0)
        msg.linear.y = data.get('vy', 0.0)
        msg.linear.z = data.get('vz', 0.0)
        msg.angular.z = data.get('wz', 0.0)
    elif cls is Odometry:
        msg.header.frame_id = frame
        if stamp is not None:
            msg.header.stamp = rospy.Time.from_sec(stamp)
        msg.child_frame_id = 'base_link'
        msg.pose.pose.position.x, msg.pose.pose.position.y, msg.pose.pose.position.z = data.get('xyz', [0, 0, 0])
        msg.pose.pose.orientation.x, msg.pose.pose.orientation.y, \
            msg.pose.pose.orientation.z, msg.pose.pose.orientation.w = yaw_quat(data.get('yaw', 0.0))
        msg.twist.twist.linear.x = data.get('v', 0.0)
        msg.twist.twist.angular.z = data.get('wz', 0.0)
    elif cls is Bool:
        msg.data = bool(data.get('data', False))
    else:
        msg.data = data.get('data', '')
    return msg


def load_records(path):
    opener = gzip.open if path.endswith('.gz') else open
    records = []
    with opener(path, 'rt', errors='replace') as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                item = json.loads(line)
            except ValueError:
                continue
            if item.get('topic') in TYPES:
                records.append(item)
    records.sort(key=lambda r: r.get('t_wall', 0.0))
    return records


def sha256_file(path, chunk=1 << 20):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        while True:
            block = handle.read(chunk)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def master_port():
    uri = os.environ.get('ROS_MASTER_URI', '')
    if ':' not in uri:
        return None
    try:
        return int(uri.rsplit(':', 1)[1].split('/')[0])
    except ValueError:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--input', required=True)
    ap.add_argument('--rate', type=float, default=1.0)
    ap.add_argument('--summary', default=None)
    ap.add_argument('--max-late-s', type=float, default=2.0)
    ap.add_argument('--expect-sha256', default=None,
                    help='源记录 sha256；不符立即拒绝，不启动 ROS')
    ap.add_argument('--command-topic', default='/visualization/replay/command')
    ap.add_argument('--status-topic', default='/visualization/replay/control_status')
    ap.add_argument('--dry-run', action='store_true',
                    help='只解析与校验记录，不初始化 ROS、不发布')
    args = ap.parse_args()

    digest = sha256_file(args.input)
    if args.expect_sha256 and digest.lower() != args.expect_sha256.lower():
        print('FAIL: sha256 不符（期望 %s，实际 %s），拒绝回放' %
              (args.expect_sha256, digest), file=sys.stderr)
        return 2

    if args.dry_run:
        records = load_records(args.input)
        topics = {}
        for r in records:
            topics[r['topic']] = topics.get(r['topic'], 0) + 1
        summary = {'mode': 'DRY_RUN', 'source': os.path.abspath(args.input),
                   'sha256': digest, 'sha_ok': True, 'records_total': len(records),
                   'topics': dict(sorted(topics.items())),
                   'stamps': [r['data'].get('stamp') for r in records
                              if r['data'].get('stamp') is not None][:3]}
        print(json.dumps(summary, ensure_ascii=False))
        return 0 if records else 2

    port = master_port()
    if port is None:
        print('FAIL: ROS_MASTER_URI 未设置；回放必须显式指向隔离 master', file=sys.stderr)
        return 2
    if port in FORBIDDEN_PORTS:
        print('FAIL: ROS_MASTER_URI 端口 %d 属于生产/开发图，拒绝回放写入' % port, file=sys.stderr)
        return 2

    records = load_records(args.input)
    if not records:
        print('FAIL: 记录为空或不含已知话题', file=sys.stderr)
        return 2

    rospy.init_node('visualization_replay', anonymous=False, disable_signals=True)
    publishers = {}
    for topic in set(r['topic'] for r in records):
        out = MIRROR.get(topic, topic)
        publishers[topic] = rospy.Publisher(out, TYPES[topic], queue_size=100)
    tf_broadcaster = TransformBroadcaster()
    status_pub = rospy.Publisher('/visualization/replay/status', String, queue_size=10, latch=True)
    status_pub.publish(String(data=json.dumps({
        'mode': 'REPLAY', 'source': os.path.abspath(args.input),
        'sha256': digest, 'rate': args.rate,
        'records': len(records), 'derived_tf': 'map->base_link(display-only)',
    }, ensure_ascii=False)))
    control_pub = rospy.Publisher(args.status_topic, String, queue_size=10, latch=True)

    stop = {'flag': False}

    def _stop(_sig, _frm):
        stop['flag'] = True

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)

    lock = threading.Lock()
    state = {'paused': False, 'rate': args.rate, 'seek': None, 'controls': [],
             'clears': []}

    def on_command(msg):
        try:
            cmd = json.loads(msg.data)
        except ValueError:
            return
        op = cmd.get('op')
        with lock:
            if op == 'pause':
                state['paused'] = True
            elif op == 'resume':
                state['paused'] = False
            elif op == 'rate' and cmd.get('rate'):
                state['rate'] = max(float(cmd['rate']), 1e-3)
            elif op == 'seek' and cmd.get('t') is not None:
                state['seek'] = float(cmd['t'])
            else:
                return
            state['controls'].append({'op': op, 't_wall': time.time(),
                                      'arg': cmd.get('t') or cmd.get('rate')})
        control_pub.publish(String(data=json.dumps(
            {'op': op, 'paused': state['paused'], 'rate': state['rate']},
            ensure_ascii=False)))

    rospy.Subscriber(args.command_topic, String, on_command, queue_size=10)

    rospy.sleep(1.0)
    counts = {}
    base_wall = records[0]['t_wall']
    import bisect
    flat_stamp = []
    last_stamp = 0.0
    for r in records:
        stamp = r['data'].get('stamp')
        if stamp is not None:
            last_stamp = stamp
        flat_stamp.append(last_stamp)
    idx = 0
    vpos = 0.0
    last = time.monotonic()
    last_pose = None
    last_status = 0.0

    while idx < len(records) and not stop['flag'] and not rospy.is_shutdown():
        now = time.monotonic()
        dt = now - last
        last = now
        with lock:
            if state['seek'] is not None:
                target = state['seek']
                state['seek'] = None
                idx = bisect.bisect_left(flat_stamp, target)
                if idx >= len(records):
                    idx = len(records) - 1
                vpos = max(records[idx]['t_wall'] - base_wall, 0.0)
                clear = Path()
                clear.header.frame_id = 'map'
                clear.header.stamp = rospy.Time.now()
                publishers['/nav/3d/global/path'].publish(clear)
                control_pub.publish(String(data=json.dumps(
                    {'op': 'seek_done', 'source_t': vpos, 'index': idx},
                    ensure_ascii=False)))
            paused = state['paused']
            rate = state['rate']
        if paused:
            if now - last_status > 1.0:
                control_pub.publish(String(data=json.dumps(
                    {'op': 'heartbeat', 'paused': True, 'source_t': round(vpos, 3)},
                    ensure_ascii=False)))
                last_status = now
            time.sleep(0.05)
            continue
        vpos += dt * rate
        while idx < len(records) and (records[idx]['t_wall'] - base_wall) <= vpos:
            record = records[idx]
            idx += 1
            topic = record['topic']
            data = record.get('data') or {}
            msg = build_message(topic, data)
            publishers[topic].publish(msg)
            counts[topic] = counts.get(topic, 0) + 1
            if topic == '/nav/local/cancel_ack':
                clear = Path()
                clear.header.frame_id = 'map'
                clear.header.stamp = rospy.Time.now()
                publishers['/nav/3d/global/path'].publish(clear)
                with lock:
                    state['clears'].append({'reason': 'cancel_ack',
                                            't_wall': time.time()})
                control_pub.publish(String(data=json.dumps(
                    {'op': 'identity_clear', 'reason': 'cancel_ack'},
                    ensure_ascii=False)))
            if topic == '/nav/local/pose' and data.get('xyz'):
                last_pose = msg
                tf = TransformStamped()
                tf.header.stamp = msg.header.stamp if data.get('stamp') is not None else rospy.Time.now()
                tf.header.frame_id = msg.header.frame_id or 'map'
                tf.child_frame_id = 'base_link'
                tf.transform.translation.x = msg.pose.position.x
                tf.transform.translation.y = msg.pose.position.y
                tf.transform.translation.z = msg.pose.position.z
                tf.transform.rotation = msg.pose.orientation
                tf_broadcaster.sendTransform(tf)
        if now - last_status > 1.0:
            control_pub.publish(String(data=json.dumps(
                {'op': 'heartbeat', 'paused': False, 'source_t': round(vpos, 3)},
                ensure_ascii=False)))
            last_status = now
        time.sleep(0.02)
    if last_pose is not None:
        rospy.sleep(0.5)
    summary = {
        'mode': 'REPLAY',
        'source': os.path.abspath(args.input),
        'sha256': digest,
        'rate': state['rate'],
        'records_total': len(records),
        'published': counts,
        'published_total': sum(counts.values()),
        'first_source_stamp': min((r['data'].get('stamp') for r in records if r['data'].get('stamp')), default=None),
        'last_source_stamp': max((r['data'].get('stamp') for r in records if r['data'].get('stamp')), default=None),
        'derived_tf': 'map->base_link(display-only)' if last_pose is not None else None,
        'mirror_prefix': '/visualization/replay',
        'controls': state['controls'],
        'identity_clears': state['clears'],
    }
    if args.summary:
        with open(args.summary, 'w', encoding='utf-8') as handle:
            json.dump(summary, handle, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
