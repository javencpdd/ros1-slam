#!/usr/bin/env python3
"""Consume task files from the console queue and publish them to ROS (R4-03B).

The agent never talks ROS. This executor runs where ROS is reachable, watches
$ROS1_SLAM_CONSOLE_RUN/tasks.dir for task JSON files, publishes 3D goal/start exactly
once per task_id, and appends a JSONL result record. Cancel markers suppress
tasks that have not been published yet; local ACK / physical stop stay with the
navigation stack and are recorded by their own evidence.

usage: task_executor.py [--run-dir DIR] [--dry-run] [--once]
"""
import argparse
import glob
import json
import os
import time
from pathlib import Path


def result_path(run_dir):
    return Path(run_dir) / 'tasks_result.jsonl'


def append_result(run_dir, record):
    path = result_path(run_dir)
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(fd, 'a', encoding='utf-8') as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + '\n')
    try:
        os.chmod(str(path), 0o600)
    except OSError:
        pass


def load_pending(queue):
    pending = []
    for name in sorted(glob.glob(str(Path(queue) / '*.json'))):
        try:
            with open(name, encoding='utf-8') as handle:
                pending.append((name, json.load(handle)))
        except (OSError, ValueError):
            continue
    return pending


def publish(goal, start, task_pub, task, dry, mission_id):
    if dry:
        return True, 'dry-run publish goal_task(mission=%s)' % mission_id
    import rospy
    from geometry_msgs.msg import PoseStamped
    from std_msgs.msg import String
    from tf.transformations import quaternion_from_euler
    if not rospy.core.is_initialized():
        rospy.init_node('console_task_executor', anonymous=False, disable_signals=True)

    def pose(point):
        msg = PoseStamped()
        msg.header.frame_id = 'map'
        msg.header.stamp = rospy.Time.now()
        msg.pose.position.x = float(point['x'])
        msg.pose.position.y = float(point['y'])
        msg.pose.position.z = float(point.get('z', 0.0))
        qx, qy, qz, qw = quaternion_from_euler(0.0, 0.0, float(point.get('yaw', 0.0)))
        msg.pose.orientation.x, msg.pose.orientation.y = qx, qy
        msg.pose.orientation.z, msg.pose.orientation.w = qz, qw
        return msg
    request = task['request']
    sent = []
    if request.get('start'):
        start.publish(pose(request['start']))
        sent.append('start')
    if request.get('goal'):
        goal_msg = pose(request['goal'])
        goal_msg.header.seq = mission_id
        goal.publish(goal_msg)
        sent.append('goal')
        identity = {
            'x': request['goal']['x'], 'y': request['goal']['y'],
            'z': request['goal'].get('z', 0.0),
            'mission_id': mission_id, 'path_revision': 0, 'waypoint_index': 0,
            'execution_generation': request.get('generation', 1),
            'session_id': 'console', 'robot_id': request.get('robot_id', 'generic_sim'),
            'map_id': request['map']['id'], 'map_version': request['map']['version'],
            'reference_type': 'path', 'frame': 'map',
            'task_id': task['task_id'],
        }
        task_pub.publish(String(data=json.dumps(identity, ensure_ascii=False)))
        sent.append('goal_task')
    return True, 'published ' + '+'.join(sent)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run-dir', default=os.environ.get('ROS1_SLAM_CONSOLE_RUN', '/tmp/ros1-slam-console'))
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--once', action='store_true')
    ap.add_argument('--idle-timeout', type=float, default=0.0)
    args = ap.parse_args()
    queue = Path(args.run_dir) / 'tasks.dir'
    done = queue / 'done'
    queue.mkdir(parents=True, exist_ok=True)
    done.mkdir(exist_ok=True)

    goal = start = task_pub = None
    cancel_state = {'task_id': None, 'ack_at': None, 'ack_seen': False}
    if not args.dry_run:
        import rospy
        from geometry_msgs.msg import PoseStamped, Twist
        from std_msgs.msg import String
        rospy.init_node('console_task_executor', anonymous=False, disable_signals=True)
        goal = rospy.Publisher('/nav/bt/goal', PoseStamped, queue_size=10)
        start = rospy.Publisher('/nav/3d/global/start', PoseStamped, queue_size=10)
        task_pub = rospy.Publisher('/nav/bt/goal_task', String, queue_size=5, latch=True)

        def on_ack(message):
            if not cancel_state['task_id'] or cancel_state['ack_seen']:
                return
            try:
                payload = json.loads(message.data or '{}')
            except ValueError:
                payload = {'raw': message.data}
            cancel_state['ack_seen'] = True
            cancel_state['ack_at'] = time.time()
            append_result(args.run_dir, {'ts': time.time(),
                                         'task_id': cancel_state['task_id'],
                                         'action': 'cancel_ack', 'ok': True,
                                         'detail': str(payload.get('reason', ''))[:200]})

        def on_cmd(message):
            if cancel_state['ack_seen'] and cancel_state['ack_at'] is not None:
                speed = abs(message.linear.x) + abs(message.linear.y) + abs(message.angular.z)
                if speed <= 1e-6:
                    append_result(args.run_dir, {'ts': time.time(),
                                                 'task_id': cancel_state['task_id'],
                                                 'action': 'cmd_zero', 'ok': True,
                                                 'detail': 'first zero /cmd_vel after ACK (physical stop judged separately)'})
                    cancel_state['ack_seen'] = False
                    cancel_state['ack_at'] = None

        rospy.Subscriber('/nav/local/cancel_ack', String, on_ack, queue_size=10)
        rospy.Subscriber('/cmd_vel', Twist, on_cmd, queue_size=50)
        time.sleep(1.0)

    started = time.monotonic()
    while True:
        progressed = False
        for marker in sorted(glob.glob(str(queue / '*.cancel'))):
            task_id = Path(marker).stem
            pending = queue / (task_id + '.json')
            finished = done / (task_id + '.json')
            if pending.exists():
                append_result(args.run_dir, {'ts': time.time(), 'task_id': task_id,
                                             'action': 'suppressed', 'ok': True,
                                             'detail': 'cancel before publish'})
                os.replace(str(pending), done / (task_id + '.json'))
                Path(marker).unlink(missing_ok=True)
                progressed = True
            elif finished.exists():
                cancel_state['task_id'] = task_id
                append_result(args.run_dir, {'ts': time.time(), 'task_id': task_id,
                                             'action': 'cancelled_after_publish', 'ok': True,
                                             'detail': 'cancel requested; waiting for local ACK'})
                Path(marker).unlink(missing_ok=True)
                progressed = True
        for name, task in load_pending(queue):
            task_id = task.get('task_id') or Path(name).stem
            try:
                mission_id = task.get('mission_id') or 1
                ok, detail = publish(goal, start, task_pub, task, args.dry_run, mission_id)
            except Exception as error:  # noqa: BLE001
                append_result(args.run_dir, {'ts': time.time(), 'task_id': task_id,
                                             'action': 'publish', 'ok': False,
                                             'detail': str(error)[:300]})
                progressed = True
                continue
            append_result(args.run_dir, {'ts': time.time(), 'task_id': task_id,
                                         'action': 'publish', 'ok': ok, 'detail': detail})
            os.replace(name, done / Path(name).name)
            progressed = True
        if args.once and progressed:
            return 0
        if args.idle_timeout and time.monotonic() - started > args.idle_timeout:
            return 0
        time.sleep(0.2)


if __name__ == '__main__':
    raise SystemExit(main())
