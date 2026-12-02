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
CLOUD_TOPIC = '/r3_planar/guarded'
RAW_TOPIC = '/r3_planar/raw'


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


def publish_scan(scan_pub, x, y, frame=BASE_FRAME, stamp=None, persist_s=0.0):
    """在 (x,y) 打一个动态障碍（PointCloud2 单点，z=0.1 落入高度带）。"""
    import struct

    from sensor_msgs.msg import PointCloud2, PointField

    def make(stamp_value):
        message = PointCloud2()
        message.header.frame_id = frame
        message.header.stamp = stamp_value
        message.height = 1
        message.width = 1
        message.fields = [PointField('x', 0, PointField.FLOAT32, 1),
                          PointField('y', 4, PointField.FLOAT32, 1),
                          PointField('z', 8, PointField.FLOAT32, 1)]
        message.is_bigendian = False
        message.point_step = 12
        message.row_step = 12
        message.is_dense = True
        # tf 里 r3_map_probe 位于 r3_map 的 (0.7,0.7)；base 系坐标必须扣掉该平移
        bx, by = (x - 0.7, y - 0.7) if frame == BASE_FRAME else (x, y)
        message.data = struct.pack('fff', bx, by, 0.1)
        return message

    message = make(stamp if stamp is not None else rospy.Time.now())
    scan_pub.publish(message)
    if persist_s:
        deadline = time.monotonic() + persist_s
        while time.monotonic() < deadline and not rospy.is_shutdown():
            scan_pub.publish(make(rospy.Time.now()))
            rospy.sleep(0.2)


def cost_at(topic, x, y, timeout=5.0):
    """直接读 Costmap 发布栅格里 (x,y) 的代价：区分"标记没生效"与"路径没变"。"""
    message = rospy.wait_for_message(topic, OccupancyGrid, timeout=timeout)
    info = message.info
    i = int((x - info.origin.position.x) / info.resolution)
    j = int((y - info.origin.position.y) / info.resolution)
    if not (0 <= i < info.width and 0 <= j < info.height):
        return None
    return message.data[j * info.width + i]


def max_delta(left, right):
    """逐点最大偏差；长度不等返回 None（判据不可比）。"""
    if len(left) != len(right):
        return None
    return round(max(math.dist(a, b) for a, b in zip(left, right)), 4)


def near(point, x, y, tol=0.45):
    return abs(point[0] - x) <= tol and abs(point[1] - y) <= tol


def probe(binary, name, plugin, map_pub):
    namespace = '/' + name
    rospy.set_param(namespace + '/plugin', plugin)
    # 宿主观测入口守卫：未来/过期观测在入口丢弃，costmap 只订阅 filtered 话题
    rospy.set_param(namespace + '/observation_guard', True)
    rospy.set_param(namespace + '/raw_observation_topic', RAW_TOPIC)
    rospy.set_param(namespace + '/filtered_observation_topic', CLOUD_TOPIC)
    rospy.set_param(namespace + '/observation_max_future_s', 0.5)
    rospy.set_param(namespace + '/observation_max_age_s', 2.0)
    rospy.set_param(namespace + '/global_costmap', {
        'global_frame': FRAME, 'robot_base_frame': BASE_FRAME,
        'update_frequency': 8.0, 'publish_frequency': 2.0,
        'transform_tolerance': 1.0, 'track_unknown_space': True,
        'rolling_window': False, 'robot_radius': 0.08,
        'plugins': [{'name': 'static', 'type': 'costmap_2d::StaticLayer'},
                    {'name': 'obstacle', 'type': 'costmap_2d::ObstacleLayer'},
                    {'name': 'inflation', 'type': 'costmap_2d::InflationLayer'}],
        'static': {'map_topic': MAP_TOPIC, 'first_map_only': False},
        'obstacle': {'observation_sources': 'cloud',
                     'cloud': {'topic': CLOUD_TOPIC, 'data_type': 'PointCloud2',
                               'marking': True, 'clearing': True,
                               'obstacle_range': 3.0, 'raytrace_range': 3.0,
                               'max_obstacle_height': 2.0, 'min_obstacle_height': -1.0,
                               'expected_update_rate': 0.0,
                               'observation_persistence': 0.0}},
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
        # ---- 动态观测时效（2.4 / D 项）----
        dynamic = {}
        try:
            from sensor_msgs.msg import PointCloud2 as _Cloud
            from std_msgs.msg import String as _Str
            scan_pub = rospy.Publisher(RAW_TOPIC, _Cloud, queue_size=1)
            guard_stats = {}
            rospy.Subscriber(namespace + '/guard_stats', _Str,
                             lambda m: guard_stats.update(json.loads(m.data)), queue_size=5)
            rospy.sleep(0.5)
            # 1) 合法动态障碍被 Costmap 消费：注入点取**基线路径上**的真实点，
            #    判据是"路径相对基线改变"——否则 (2.3,0.7) 这类静态已占点恒真、无鉴别力。
            # 取基线路径前段（可绕行）而非最窄处：既具鉴别力，又不必然无解
            marker = points[min(10, len(points) - 2)]
            publish_scan(scan_pub, marker[0], marker[1], persist_s=1.5)
            rospy.sleep(0.8)
            blocked = coordinates(make_plan(start, goal, 0.0).plan)
            dynamic['marker'] = [round(marker[0], 3), round(marker[1], 3)]
            dynamic['obstacle_changes_path'] = not (
                len(blocked) == len(points)
                and all(math.dist(a, b) < 0.05 for a, b in zip(blocked, points)))
            dynamic['obstacle_params'] = {
                key: value for key, value in (rospy.get_param(
                    namespace + '/global_costmap/obstacle', {}) or {}).items()
                if key in ('observation_sources', 'combination_method')}
            dynamic['cloud_params'] = rospy.get_param(
                namespace + '/global_costmap/obstacle/cloud', {})
            try:
                dynamic['marker_cost'] = cost_at(
                    namespace + '/global_costmap/costmap', marker[0], marker[1])
            except Exception as error:
                dynamic['marker_cost'] = 'err:' + str(error)[:40]
            # 2) 断流不清空：停发后标记必须保留 → 路径仍与基线不同
            rospy.sleep(1.5)
            after = coordinates(make_plan(start, goal, 0.0).plan)
            dynamic['stream_loss_keeps_marking'] = not (
                len(after) == len(points)
                and all(math.dist(a, b) < 0.05 for a, b in zip(after, points)))
            # 3) 错 frame 观测被丢弃：不得把障碍标进去
            publish_scan(scan_pub, 1.6, 2.6, frame='foreign_frame', persist_s=1.0)
            rospy.sleep(0.6)
            foreign = coordinates(wait_for_reply(make_plan, start, goal, process,
                                                 lambda item: bool(item.poses)))
            # 判据用"与基线路径一致"：错 frame 观测若被接受，路径会被推离基线，
            # 而不是看某个点是否被经过（正常绕行路径本就经过地图中部）。
            dynamic['wrong_frame_scan_ignored'] = (
                len(foreign) == len(blocked)
                and all(math.dist(a, b) < 0.05 for a, b in zip(foreign, blocked)))
            # 4) 未来戳：先做同判据的**合法戳正控**（同一点必须改路），再判未来戳
            legit_point = points[min(6, len(points) - 2)]
            publish_scan(scan_pub, legit_point[0], legit_point[1], persist_s=1.2)
            rospy.sleep(0.8)
            legit = coordinates(make_plan(start, goal, 0.0).plan)
            dynamic['legit_point'] = [round(legit_point[0], 3), round(legit_point[1], 3)]
            dynamic['legit_stamp_changes_path'] = not (
                len(legit) == len(blocked)
                and all(math.dist(a, b) < 0.05 for a, b in zip(legit, blocked)))
            dynamic.setdefault('positive_controls', [])
            if dynamic['legit_stamp_changes_path']:
                dynamic['positive_controls'].append('legit_stamp_changes_path')
            # 未来戳点离 legit_point >1.0 m，避开其膨胀区
            # 必须同时满足：离 legit >1.0 m（避开其膨胀区）且离传感器原点 <2.5 m
            # （远小于 obstacle_range=3.0，否则该点本就不会被标记 → 负控恒真）。
            origin = (0.7, 0.7)
            future_point = None
            for candidate in legit[2:-1]:
                far_from_legit = math.dist(candidate[:2], legit_point[:2]) > 1.0
                near_enough = math.dist(candidate[:2], origin) < 2.5
                if far_from_legit and near_enough:
                    future_point = candidate
                    break
            dynamic['future_point'] = ([round(future_point[0], 3), round(future_point[1], 3)]
                                       if future_point else None)
            dynamic['future_point_precondition'] = (
                None if not future_point else {
                    'dist_to_legit': round(math.dist(future_point[:2], legit_point[:2]), 3),
                    'dist_to_origin': round(math.dist(future_point[:2], origin), 3),
                    'obstacle_range': 3.0})
            if future_point and dynamic['legit_stamp_changes_path']:
                publish_scan(scan_pub, future_point[0], future_point[1],
                             stamp=rospy.Time.now() + rospy.Duration(10.0))
                rospy.sleep(0.8)
                future = coordinates(make_plan(start, goal, 0.0).plan)
                dynamic['future_stamp_rejected'] = (
                    len(future) == len(legit)
                    and all(math.dist(a, b) < 0.05 for a, b in zip(future, legit)))
                if dynamic['future_stamp_rejected']:
                    negatives.append('future_stamp_rejected')
            else:
                dynamic['future_stamp_rejected'] = None
            current_future = future if 'future' in dir() else None
            dynamic['guard_stats'] = dict(guard_stats)
            dynamic['path_lengths'] = {'baseline': len(points), 'blocked': len(blocked),
                                       'legit': len(legit),
                                       'future': len(future) if current_future else None}
            dynamic['max_delta'] = {
                'blocked_vs_baseline': max_delta(blocked, points),
                'legit_vs_blocked': max_delta(legit, blocked),
                'future_vs_legit': max_delta(current_future, legit)}
            dynamic['stream_loss_max_delta_vs_baseline'] = max_delta(after, points)
            if dynamic.get('obstacle_changes_path'):
                negatives.append('dynamic_obstacle_changes_path')
            if dynamic['stream_loss_keeps_marking']:
                negatives.append('stream_loss_keeps_marking')
            if dynamic['wrong_frame_scan_ignored']:
                negatives.append('wrong_frame_scan_ignored')
        except Exception as error:  # 记录而非崩溃：动态层不可用时如实标红
            dynamic['error'] = str(error)[:120]

        result = {'plugin': plugin, 'service': service, 'frame': plan.header.frame_id,
                  'path': points, 'reopened_path': coordinates(restored),
                  'negatives': negatives, 'dynamic': dynamic}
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
