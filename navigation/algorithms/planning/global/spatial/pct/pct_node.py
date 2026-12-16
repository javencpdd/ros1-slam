"""ROS adapter for the project-native PCT tomography planner (CPU, clean-room)."""
import json
import math
import threading
import time

import rospy
from geometry_msgs.msg import PoseStamped
from nav_msgs.msg import Path
from std_msgs.msg import String

import pct_planner


def map_from_message(message):
    value = json.loads(message.data)
    if not isinstance(value, dict):
        raise pct_planner.PlannerError('E_PLAN_MAP_INVALID', 'map payload must be an object')
    return value


def yaw_of(quaternion):
    return math.atan2(2.0 * (quaternion.w * quaternion.z + quaternion.x * quaternion.y),
                      1.0 - 2.0 * (quaternion.y * quaternion.y + quaternion.z * quaternion.z))


def path_message(result, frame_id):
    path = Path()
    path.header.stamp = rospy.Time.now()
    path.header.frame_id = frame_id
    for point in result['path']:
        pose = PoseStamped()
        pose.header = path.header
        pose.pose.position.x, pose.pose.position.y, pose.pose.position.z = point[:3]
        yaw = 0.0
        path.poses.append(pose)
    return path


def status_payload(ok, **fields):
    payload = {'ok': ok, 'backend': 'pct'}
    payload.update(fields)
    return json.dumps(payload, sort_keys=True, separators=(',', ':'))


def main():
    rospy.init_node('pct_node')
    frame = rospy.get_param('~map_frame', rospy.get_param('~frame', 'map'))
    budget = int(rospy.get_param('~budget', 20000))
    min_clearance = rospy.get_param('~min_clearance_m', None)
    robot_radius = rospy.get_param('~robot_radius_m', None)
    robot_height = rospy.get_param('~robot_height_m', None)
    plan_period = float(rospy.get_param('~plan_period_s', 0.5))
    map_topic = rospy.get_param('~map_topic', '/nav_support_map')
    start_topic = rospy.get_param('~start_topic', '/nav/global/start')
    goal_topic = rospy.get_param('~goal_topic', '/nav/global/goal')
    plan_request_topic = rospy.get_param('~plan_request_topic', '/nav/global/plan_request')
    goal_identity_topic = rospy.get_param('~goal_identity_topic', '/nav/bt/goal_meta')
    cancel_topic = rospy.get_param('~cancel_topic', '/nav/local/cancel')
    path_topic = rospy.get_param('~path_topic', '/global_path')
    route_topic = rospy.get_param('~route_topic', '/nav/local/route')
    status_topic = rospy.get_param('~status_topic', '/global_path/status')
    path_pub = rospy.Publisher(path_topic, Path, queue_size=1)
    status_pub = rospy.Publisher(status_topic, String, queue_size=1, latch=True)
    route_pub = rospy.Publisher(route_topic, String, queue_size=1)
    lock = threading.Lock()
    state = {'map': None, 'frame': frame, 'start': None, 'goal': None,
             'identity': None, 'request': None, 'revision': 0}
    cancellation = [threading.Event()]
    in_flight = [False]
    last_published = [0.0]

    def trigger():
        with lock:
            if state['map'] is None or state['start'] is None or state['goal'] is None:
                return
            if in_flight[0]:
                cancellation[0].set()
                return
            snapshot = {k: state[k] for k in ('map', 'frame', 'start', 'goal',
                                              'identity', 'request')}
            cancellation[0] = threading.Event()
            cancel_event = cancellation[0]
            in_flight[0] = True
        now = time.monotonic()
        if now - last_published[0] < plan_period:
            with lock:
                in_flight[0] = False
            return
        last_published[0] = now

        def work():
            try:
                result = pct_planner.plan(
                    snapshot['map'], snapshot['start'], snapshot['goal'], budget=budget,
                    cancel=cancel_event.is_set, min_clearance_m=min_clearance,
                    robot_radius_m=robot_radius, robot_height_m=robot_height,
                    goal_surface_id=(snapshot.get('request') or {}).get('goal_surface_id'),
                    start_surface_id=(snapshot.get('request') or {}).get('start_surface_id'))
                path_pub.publish(path_message(result, snapshot['frame']))
                if snapshot['identity'] and snapshot['request']:
                    route = pct_planner.plan_reference(
                        snapshot['request'], snapshot['identity'],
                        revision=snapshot['request'].get('revision', 1),
                        cancel=cancel_event.is_set, clock=time.monotonic)
                    route_pub.publish(String(json.dumps(route, sort_keys=True)))
                status_pub.publish(String(status_payload(
                    True, length=result['length'], expansions=result['expansions'],
                    map_version=result['map_version'], transitions=result['transitions'],
                    tomogram=result['tomogram'])))
            except pct_planner.PlannerError as error:
                status_pub.publish(String(status_payload(False, code=error.code,
                                                         detail=error.detail)))
            except Exception as error:  # noqa: BLE001
                status_pub.publish(String(status_payload(False, code='E_PLAN_INTERNAL',
                                                         detail=str(error))))
            finally:
                with lock:
                    in_flight[0] = False

        threading.Thread(target=work, daemon=True).start()

    def on_map(message):
        with lock:
            try:
                state['map'] = map_from_message(message)
            except Exception as error:  # noqa: BLE001
                status_pub.publish(String(status_payload(False, code='E_PLAN_MAP_INVALID',
                                                         detail=str(error))))
                return
        trigger()

    def on_start(message):
        with lock:
            state['start'] = (message.pose.position.x, message.pose.position.y,
                              message.pose.position.z)
        trigger()

    def on_goal(message):
        with lock:
            state['goal'] = (message.pose.position.x, message.pose.position.y,
                             message.pose.position.z)
        trigger()

    def on_request(message):
        try:
            request = json.loads(message.data)
        except Exception as error:  # noqa: BLE001
            status_pub.publish(String(status_payload(False, code='E_PLAN_INPUT',
                                                     detail=str(error))))
            return
        with lock:
            if isinstance(request, dict) and 'map' in request:
                state['map'] = request['map']
            if isinstance(request, dict) and 'start' in request:
                state['start'] = tuple(request['start'])
            if isinstance(request, dict) and 'goal' in request:
                state['goal'] = tuple(request['goal'])
            if isinstance(request, dict):
                state['request'] = request
                if 'reference_identity' in request:
                    state['identity'] = request['reference_identity']
                state['revision'] = int(request.get('revision', 1))
        trigger()

    def on_identity(message):
        try:
            payload = json.loads(message.data)
        except Exception as error:  # noqa: BLE001
            status_pub.publish(String(status_payload(False, code='E_PLAN_INPUT',
                                                     detail=str(error))))
            return
        with lock:
            if isinstance(payload, dict) and 'reference_identity' in payload:
                state['identity'] = payload['reference_identity']
            elif isinstance(payload, dict):
                state['identity'] = payload
        trigger()

    def on_cancel(_message):
        with lock:
            cancellation[0].set()

    rospy.Subscriber(map_topic, String, on_map, queue_size=1)
    rospy.Subscriber(start_topic, PoseStamped, on_start, queue_size=1)
    rospy.Subscriber(goal_topic, PoseStamped, on_goal, queue_size=1)
    rospy.Subscriber(plan_request_topic, String, on_request, queue_size=1)
    rospy.Subscriber(goal_identity_topic, String, on_identity, queue_size=1)
    rospy.Subscriber(cancel_topic, String, on_cancel, queue_size=1)
    rospy.loginfo('global_pct ready (backend=pct, frame=%s)', frame)
    rospy.spin()


if __name__ == '__main__':
    main()
