#!/usr/bin/env python3
"""Task-scoped live telemetry relay: isolated ROS master -> JSON snapshot for Console 3D/BT."""
import argparse
import atexit
import json
import math
import os
from pathlib import Path
import signal
import socket
import sys
import time
import urllib.parse

sys.dont_write_bytecode = True


def wait_master(url, timeout):
    parsed = urllib.parse.urlparse(url)
    host = parsed.hostname or '127.0.0.1'
    port = parsed.port or 11311
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection((host, port), timeout=0.5):
                return True
        except OSError:
            time.sleep(0.5)
    return False


def quat_yaw(q):
    x, y, z, w = q.x, q.y, q.z, q.w
    return math.atan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z))


def global_feedback(previous, data):
    """Retain short planning results that fall between two BT samples."""
    try:
        status = json.loads(data)
    except (TypeError, ValueError):
        return previous
    if not isinstance(status, dict) or type(status.get('ok')) is not bool:
        return previous
    reason = status.get('reason') or status.get('code')
    history = (previous or {}).get('results', [])
    if reason == 'E_PLAN_NOT_READY':
        return {'running_at': None, 'results': history}
    if reason == 'E_PLAN_RUNNING':
        return {'running_at': time.time(), 'results': history}
    points = status.get('points')
    if status['ok']:
        if type(points) is not int or points <= 0:
            return previous
        result = {'points': points}
    else:
        result = {'error': str(reason or 'unknown')[:80]}
    # Results are planner replies, not reached goals. A replan adds a reply.
    return {'running_at': None, 'results': history[-3:] + [result]}


def local_status_payload(data):
    try:
        payload = json.loads(data)
    except (TypeError, ValueError):
        return None
    if not isinstance(payload, dict):
        return None
    reference = payload.get('reference')
    identity = reference.get('identity') if isinstance(reference, dict) else None
    seq = identity.get('goal_seq') if isinstance(identity, dict) else None
    return {
        'reason': str(payload.get('reason') or ''),
        'stop': payload.get('stop') is True,
        'latched': payload.get('latched') is True,
        'goal_seq': seq if type(seq) is int and seq > 0 else None,
    }


def mission_progress(previous, data):
    """Accumulate BT-confirmed indices even between browser polls."""
    try:
        bt = json.loads(data)
    except (TypeError, ValueError):
        return previous
    if not isinstance(bt, dict):
        return previous
    total, index = bt.get('goals_total'), bt.get('goal_index')
    if type(total) is not int or type(index) is not int or not 1 <= index <= total:
        return previous
    session = bt.get('task_session')
    if not previous or previous['total'] != total or previous['session'] != session:
        previous = {'total': total, 'session': session, 'reached_indices': []}
    seq = bt.get('current_seq')
    if (bt.get('outcome') == 'reached' and type(seq) is int and seq > 0
            and seq == bt.get('outcome_seq') and index not in previous['reached_indices']):
        return dict(previous, reached_indices=previous['reached_indices'] + [index])
    return previous


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--master', required=True)
    parser.add_argument('--out', required=True)
    parser.add_argument('--tag', default='')
    parser.add_argument('--max-seconds', type=float, default=1800.0)
    parser.add_argument('--pid-file', default='')
    args = parser.parse_args()
    pid_path = Path(args.pid_file) if args.pid_file else None
    if pid_path is not None:
        try:
            pid_path.parent.mkdir(parents=True, exist_ok=True)
            pid_path.write_text(str(os.getpid()), encoding='utf-8')
            atexit.register(lambda path=pid_path: path.unlink(missing_ok=True))
        except OSError:
            pid_path = None
    if not wait_master(args.master, 60.0):
        print('master not reachable: ' + args.master, file=sys.stderr)
        return 1
    os.environ['ROS_MASTER_URI'] = args.master
    os.environ.setdefault('ROS_IP', '127.0.0.1')
    os.environ.pop('ROS_HOSTNAME', None)
    import rospy
    from geometry_msgs.msg import PoseStamped
    from nav_msgs.msg import Path as RosPath
    from std_msgs.msg import String
    try:
        rospy.init_node('console_live_telemetry', anonymous=True, disable_signals=True)
    except Exception as error:  # noqa: BLE001
        print('rospy init failed: %s' % error, file=sys.stderr)
        return 1
    state = {
        'pose': None, 'global_path': None, 'local_trajectory': None,
        'bt_sample': ('', None, None), 'local_sample': (None, None), 'global_status': None,
        'received': {'pose': False, 'global_path': False, 'local_trajectory': False,
                     'bt_status': False},
    }
    stop = {'flag': False}

    def on_pose(message):
        p = message.pose.position
        state['pose'] = {'x': float(p.x), 'y': float(p.y), 'z': float(p.z),
                         'yaw': float(quat_yaw(message.pose.orientation))}
        state['received']['pose'] = True

    def path_points(message):
        return [[float(item.pose.position.x), float(item.pose.position.y),
                 float(item.pose.position.z)] for item in list(message.poses)[:5000]]

    def on_global(message):
        state['global_path'] = {'points': path_points(message)}
        state['received']['global_path'] = True

    def on_global_status(message):
        state['global_status'] = global_feedback(state['global_status'], message.data)

    def on_local(message):
        try:
            payload = json.loads(message.data)
        except (TypeError, ValueError):
            return
        points = []
        for item in payload.get('trajectory') or []:
            if isinstance(item, (list, tuple)) and len(item) >= 3:
                points.append([float(item[0]), float(item[1]), float(item[2])])
            elif isinstance(item, dict):
                xyz = (item.get('x'), item.get('y'), item.get('z', 0.0))
                if all(isinstance(v, (int, float)) for v in xyz):
                    points.append([float(xyz[0]), float(xyz[1]), float(xyz[2])])
        if points:
            state['local_trajectory'] = {'points': points[:5000]}
            state['received']['local_trajectory'] = True

    def on_bt(message):
        text = str(message.data)
        state['bt_sample'] = (text, time.time(), mission_progress(state['bt_sample'][2], text))
        state['received']['bt_status'] = True

    def on_local_status(message):
        payload = local_status_payload(message.data)
        if payload is not None:
            state['local_sample'] = (payload, time.time())

    rospy.Subscriber('/nav/local/pose', PoseStamped, on_pose, queue_size=20)
    rospy.Subscriber('/nav/3d/global/path', RosPath, on_global, queue_size=5)
    rospy.Subscriber('/nav/3d/global/status', String, on_global_status, queue_size=50)
    rospy.Subscriber('/nav/local/trajectory', String, on_local, queue_size=5)
    rospy.Subscriber('/nav/bt/status', String, on_bt, queue_size=20)
    rospy.Subscriber('/nav/local/status', String, on_local_status, queue_size=5)

    out_path = Path(args.out)
    tmp_path = out_path.with_name(out_path.name + '.tmp')

    def handle_signal(_signum, _frame):
        stop['flag'] = True

    signal.signal(signal.SIGTERM, handle_signal)
    signal.signal(signal.SIGINT, handle_signal)
    deadline = time.time() + args.max_seconds
    while not stop['flag'] and time.time() < deadline and not rospy.is_shutdown():
        # The snapshot writer can outlive a publisher. Keep each message and its
        # receive time together, independently of the snapshot heartbeat.
        bt_status, bt_at, progress = state['bt_sample']
        local_status, local_at = state['local_sample']
        payload = {
            'schema': 'console_live/v1', 'tag': args.tag, 'master': args.master,
            'updated_at': time.time(), 'pose': state['pose'],
            'global_path': state['global_path'], 'local_trajectory': state['local_trajectory'],
            'global_status': state['global_status'],
            'bt_status': bt_status, 'bt_received_at': bt_at,
            'mission_progress': progress,
            'local_status': local_status, 'local_received_at': local_at,
            'received': dict(state['received']),
        }
        try:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            tmp_path.write_text(json.dumps(payload, ensure_ascii=False), encoding='utf-8')
            os.replace(str(tmp_path), str(out_path))
        except OSError as error:
            print('write failed: %s' % error, file=sys.stderr)
            break
        try:
            rospy.sleep(0.2)
        except Exception:  # noqa: BLE001
            break
    try:
        rospy.signal_shutdown('done')
    except Exception:  # noqa: BLE001
        pass
    try:
        tmp_path.unlink()
    except OSError:
        pass
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
