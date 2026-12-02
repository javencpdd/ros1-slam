#!/usr/bin/env python3
"""Use both installed ROS1 plugins with a real Costmap and GetPlan consumer."""

import argparse
import json
import math
import os
import signal
import subprocess
import time

from dynamic_reconfigure.client import Client
from geometry_msgs.msg import PoseStamped, TransformStamped
from nav_msgs.msg import OccupancyGrid
from nav_msgs.srv import GetPlan
import rospy
import rosservice
import tf2_ros

FRAME = 'r3_map'
BASE_FRAME = 'r3_map_probe'
MAP_TOPIC = '/r3_planar/map'
RESOLUTION = 0.2


def grid(closed=False):
    message = OccupancyGrid()
    message.header.frame_id = FRAME
    message.header.stamp = rospy.Time.now()
    message.info.resolution = RESOLUTION
    message.info.width, message.info.height = 24, 20
    message.info.origin.orientation.w = 1.0
    message.data = [0] * (message.info.width * message.info.height)
    for y in range(message.info.height):
        if closed or not 11 <= y <= 15:
            message.data[y * message.info.width + 11] = 100
    message.data[18 * message.info.width + 3] = -1
    return message


def pose(x, y, z=0.0, frame=FRAME):
    message = PoseStamped()
    message.header.frame_id = frame
    message.header.stamp = rospy.Time.now()
    message.pose.position.x, message.pose.position.y, message.pose.position.z = x, y, z
    message.pose.orientation.w = 1.0
    return message


def wait_for_reply(make_plan, start, goal, process, predicate):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline and process.poll() is None:
        try:
            plan = make_plan(start, goal, 0.0).plan
        except rospy.ServiceException:
            plan = None
        if plan is not None and predicate(plan):
            return plan
        time.sleep(0.15)
    raise RuntimeError('plugin did not reach the expected state (exit=%r)' % process.poll())


def coordinates(path):
    return [[item.pose.position.x, item.pose.position.y, item.pose.position.z]
            for item in path.poses]


def probe(binary, name, plugin, map_pub):
    namespace = '/' + name
    rospy.set_param(namespace + '/plugin', plugin)
    rospy.set_param(namespace + '/global_costmap', {
        'global_frame': FRAME, 'robot_base_frame': BASE_FRAME,
        'update_frequency': 8.0, 'publish_frequency': 0.0,
        'transform_tolerance': 1.0, 'track_unknown_space': True,
        'rolling_window': False, 'robot_radius': 0.08,
        'plugins': [{'name': 'static', 'type': 'costmap_2d::StaticLayer'},
                    {'name': 'inflation', 'type': 'costmap_2d::InflationLayer'}],
        'static': {'map_topic': MAP_TOPIC, 'first_map_only': False},
        'inflation': {'inflation_radius': 0.30, 'cost_scaling_factor': 5.0},
    })
    map_pub.publish(grid())
    start, goal = pose(0.7, 0.7), pose(3.9, 0.7)
    process = subprocess.Popen([binary, '__name:=' + name])
    try:
        service = namespace + '/make_plan'
        rospy.wait_for_service(service, timeout=10)
        make_plan = rospy.ServiceProxy(service, GetPlan)
        services = rosservice.get_service_list()
        assert namespace + '/planner/make_plan' not in services
        assert namespace + '/global_costmap/set_parameters' not in services
        assert namespace + '/global_costmap/static/set_parameters' not in services
        plan = wait_for_reply(make_plan, start, goal, process, lambda item: bool(item.poses))
        points = coordinates(plan)
        assert plan.header.frame_id == FRAME
        assert len(points) > 2 and max(p[1] for p in points) > 2.1
        assert math.dist(points[0], [0.7, 0.7, 0.0]) < 1e-6
        assert math.dist(points[-1], [3.9, 0.7, 0.0]) < 1e-6
        for invalid in (pose(3.9, 0.7, 0.4), pose(3.9, 0.7, frame='foreign'),
                        pose(2.3, 0.7), pose(0.7, 3.7)):
            assert not make_plan(start, invalid, 0.0).plan.poses
        assert not make_plan(start, goal, 0.1).plan.poses
        negatives = ['nonplanar', 'wrong_frame', 'occupied_goal', 'unknown_goal',
                     'unsupported_tolerance', 'static_map_replaced_closed']
        if plugin == 'navfn/NavfnROS':
            inflation = Client(namespace + '/global_costmap/inflation', timeout=3)
            try:
                inflation.update_configuration({'inflation_radius': 0.10, 'cost_scaling_factor': 10.0})
                wait_for_reply(make_plan, start, goal, process, lambda item: not item.poses)
                inflation.update_configuration({'inflation_radius': 0.30, 'cost_scaling_factor': 5.0})
                wait_for_reply(make_plan, start, goal, process, lambda item: bool(item.poses))
                negatives.append('underinflated_navfn_footprint_blocked')
            finally:
                inflation.close()
        map_pub.publish(grid(closed=True))
        wait_for_reply(make_plan, start, goal, process, lambda item: not item.poses)
        map_pub.publish(grid())
        restored = wait_for_reply(make_plan, start, goal, process, lambda item: bool(item.poses))
        result = {'plugin': plugin, 'service': service, 'frame': plan.header.frame_id,
                  'path': points, 'reopened_path': coordinates(restored), 'negatives': negatives}
    finally:
        if process.poll() is None:
            process.send_signal(signal.SIGINT)
        try:
            rc = process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
            raise
    assert rc == 0 and service not in rosservice.get_service_list(), (rc, service)
    result['exit_code'] = rc
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binary', help='installed navigation_global_planar/planar_planner_node')
    args = parser.parse_args()
    if not os.environ.get('ROS_MASTER_URI', '').startswith('http://127.0.0.1:'):
        parser.error('use the empty isolated verification ROS master on loopback')
    rospy.init_node('r3_planar_probe')
    map_pub = rospy.Publisher(MAP_TOPIC, OccupancyGrid, queue_size=1, latch=True)
    tf = tf2_ros.StaticTransformBroadcaster()
    transform = TransformStamped()
    transform.header.frame_id, transform.child_frame_id = FRAME, BASE_FRAME
    transform.transform.translation.x = transform.transform.translation.y = 0.7
    transform.transform.rotation.w = 1.0
    tf.sendTransform(transform)
    results = [probe(args.binary, name, plugin, map_pub) for name, plugin in (
        ('r3_planar_gp', 'global_planner/GlobalPlanner'), ('r3_planar_navfn', 'navfn/NavfnROS'))]
    print('RESULT ' + json.dumps({'master_uri': os.environ['ROS_MASTER_URI'], 'results': results}))


if __name__ == '__main__':
    main()
