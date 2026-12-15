#!/usr/bin/env python3
"""Drive the installed FAR and its real ROS adapter with a captured mapping cloud."""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import time

from geometry_msgs.msg import PoseStamped
from nav_msgs.msg import Path as RosPath
import rospy
from sensor_msgs.msg import PointCloud2, PointField
from std_msgs.msg import String


def read_cloud(file):
    body = file.read_bytes()
    header, sep, payload = body.partition(b'\nDATA binary\n')
    entries = dict(line.split(maxsplit=1) for line in header.decode('ascii').splitlines()
                   if line and not line.startswith('#'))
    count = int(entries['POINTS'])
    assert sep and entries['FIELDS'] == 'x y z intensity' and entries['SIZE'] == '4 4 4 4'
    assert entries['TYPE'] == 'F F F F' and entries['COUNT'] == '1 1 1 1'
    assert len(payload) == 16 * count
    cloud = PointCloud2()
    cloud.header.frame_id = 'map'
    cloud.height, cloud.width = 1, count
    cloud.fields = [PointField(name, index * 4, PointField.FLOAT32, 1)
                    for index, name in enumerate(('x', 'y', 'z', 'intensity'))]
    cloud.point_step, cloud.row_step = 16, len(payload)
    cloud.data = payload
    return cloud, hashlib.sha256(body).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cloud', type=Path)
    parser.add_argument('--start', nargs=3, type=float, required=True)
    parser.add_argument('--goal', nargs=3, type=float, required=True)
    parser.add_argument('--expect-sha', required=True)
    args = parser.parse_args()
    if os.environ.get('ROS_MASTER_URI') != 'http://127.0.0.1:11382':
        parser.error('use the isolated FAR replay ROS master on port 11382')
    cloud, digest = read_cloud(args.cloud)
    assert digest == args.expect_sha
    rospy.init_node('r3_far_replay_probe')
    seen = {'tagged': [], 'atomic': [], 'path': [], 'status': []}

    def add_json(key):
        def callback(message):
            seen[key].append(json.loads(message.data))
        return callback

    def add_path(path):
        seen['path'].append({'frame': path.header.frame_id,
                             'xyz': [[item.pose.position.x, item.pose.position.y,
                                      item.pose.position.z] for item in path.poses]})

    subscribers = [
        rospy.Subscriber('/far/waypoint_tagged', String, add_json('tagged'), queue_size=20),
        rospy.Subscriber('/nav/3d/global/path_task', String, add_json('atomic'), queue_size=20),
        rospy.Subscriber('/r3_far/path', RosPath, add_path, queue_size=20),
        rospy.Subscriber('/r3_far/status', String, add_json('status'), queue_size=20),
    ]
    cloud_pub = rospy.Publisher('/rslidar_points', PointCloud2, queue_size=1)
    pose_pub = rospy.Publisher('/r3_far/pose', PoseStamped, queue_size=1)
    task_pub = rospy.Publisher('/nav/bt/goal_task', String, queue_size=1, latch=True)
    pose = PoseStamped()
    pose.header.frame_id = 'map'
    pose.pose.position.x, pose.pose.position.y, pose.pose.position.z = args.start
    pose.pose.orientation.w = 1.0

    def feed_for(seconds):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline and not rospy.is_shutdown():
            pose.header.stamp = cloud.header.stamp = rospy.Time.now()
            pose_pub.publish(pose)
            cloud_pub.publish(cloud)
            time.sleep(.25)

    deadline = time.monotonic() + 12
    while (not all(pub.get_num_connections() for pub in (cloud_pub, pose_pub, task_pub))
           and time.monotonic() < deadline):
        time.sleep(.1)
    assert all(pub.get_num_connections() for pub in (cloud_pub, pose_pub, task_pub))
    feed_for(5)
    task_pub.publish(String(data=json.dumps({'mission_id': 7001, 'execution_generation': 1,
                                            'x': args.goal[0], 'y': args.goal[1], 'z': args.goal[2]})))
    feed_for(15)
    assert len(subscribers) == 4
    tagged = [item for item in seen['tagged'] if 'z' in item]
    paths = [item for item in seen['path'] if item['frame'] == 'map' and len(item['xyz']) == 2]
    atomic = [item for item in seen['atomic']
              if item.get('mission_id') == 7001 and item.get('execution_generation') == 1
              and len(item.get('poses', [])) == 2]
    joined = next(({'tagged': event, 'path': path, 'atomic': task}
                   for event in tagged for path in paths for task in atomic
                   if math.dist(path['xyz'][-1], [event['x'], event['y'], event['z']]) < 1e-6
                   and math.dist(task['poses'][-1], path['xyz'][-1]) < 1e-6), None)
    report = {'cloud': str(args.cloud), 'sha256': digest, 'start': args.start, 'requested_goal': args.goal,
              'counts': {key: len(items) for key, items in seen.items()}, 'matched': joined,
              'last_tagged': tagged[-2:], 'last_status': seen['status'][-3:]}
    print('RESULT ' + json.dumps(report, sort_keys=True), flush=True)
    return 0 if joined is not None else 5


if __name__ == '__main__':
    raise SystemExit(main())
