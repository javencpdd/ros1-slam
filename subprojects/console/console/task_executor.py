#!/usr/bin/env python3
"""Consume task files from the console queue and publish them to ROS (R4-03B).

The agent never talks ROS. This executor runs where ROS is reachable, watches
$V8_CONSOLE_RUN/tasks.dir for task JSON files, publishes 3D goal/start exactly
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


def publish(goal, start, task, dry):
    if dry:
        return True, 'dry-run publish'
    import rospy
    from geometry_msgs.msg import PoseStamped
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
    if request.get('goal'):
        goal.publish(pose(request['goal']))
        sent.append('goal')
    if request.get('start'):
        start.publish(pose(request['start']))
        sent.append('start')
    return True, 'published ' + '+'.join(sent)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run-dir', default=os.environ.get('V8_CONSOLE_RUN', '/tmp/v8-console'))
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--once', action='store_true')
    ap.add_argument('--idle-timeout', type=float, default=0.0)
    args = ap.parse_args()
    queue = Path(args.run_dir) / 'tasks.dir'
    done = queue / 'done'
    queue.mkdir(parents=True, exist_ok=True)
    done.mkdir(exist_ok=True)

    goal = start = None
    if not args.dry_run:
        import rospy
        from geometry_msgs.msg import PoseStamped
        rospy.init_node('console_task_executor', anonymous=False, disable_signals=True)
        goal = rospy.Publisher('/v8/bt/goal', PoseStamped, queue_size=10)
        start = rospy.Publisher('/v8/3d/global/start', PoseStamped, queue_size=10)
        time.sleep(1.0)

    started = time.monotonic()
    while True:
        progressed = False
        for name, task in load_pending(queue):
            task_id = task.get('task_id') or Path(name).stem
            cancel = Path(name).with_suffix('.cancel')
            if cancel.exists():
                append_result(args.run_dir, {'ts': time.time(), 'task_id': task_id,
                                             'action': 'suppressed', 'ok': True,
                                             'detail': 'cancel before publish'})
                os.replace(name, done / Path(name).name)
                cancel.unlink(missing_ok=True)
                progressed = True
                continue
            try:
                ok, detail = publish(goal, start, task, args.dry_run)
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
