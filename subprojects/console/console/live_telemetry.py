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


def local_status_payload(data):
    try:
        payload = json.loads(data)
    except (TypeError, ValueError):
        return None
    if not isinstance(payload, dict):
        return None
    return {
        'reason': str(payload.get('reason') or ''),
        'stop': payload.get('stop') is True,
        'latched': payload.get('latched') is True,
    }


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
        'pose': None, 'global_path': None, 'local_trajectory': None, 'bt_status': '',
        'local_status': None,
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
        state['bt_status'] = str(message.data)
        state['received']['bt_status'] = True

    def on_local_status(message):
        payload = local_status_payload(message.data)
        if payload is not None:
            state['local_status'] = payload

    rospy.Subscriber('/nav/local/pose', PoseStamped, on_pose, queue_size=20)
    rospy.Subscriber('/nav/3d/global/path', RosPath, on_global, queue_size=5)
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
        payload = {
            'schema': 'console_live/v1', 'tag': args.tag, 'master': args.master,
            'updated_at': time.time(), 'pose': state['pose'],
            'global_path': state['global_path'], 'local_trajectory': state['local_trajectory'],
            'bt_status': state['bt_status'], 'local_status': state['local_status'],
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
