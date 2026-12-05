#!/usr/bin/env python3
"""Exercise BT -> Support -> Route v1 -> Local Native on a private Noetic master."""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import xmlrpc.client

ROOT = Path(__file__).resolve().parents[2]
GLOBAL = ROOT / 'navigation/algorithms/planning/global/lite3_global_planning'
LOCAL = ROOT / 'navigation/algorithms/planning/local/lite3_local_planning'
BT = ROOT / 'navigation/platform/nav_bt'
PREFIX = '/r302_route_v1'
MAP = ROOT / 'data/maps/generated/nist_mapped_v1.json'
PROFILE = ROOT / 'navigation/platform/nav_platform/framework/fixtures/robot_test_b.json'


def until(condition, label, tick=lambda: None, seconds=12):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        tick()
        result = condition()
        if result:
            return result
        time.sleep(.04)
    raise RuntimeError('timeout waiting for ' + label)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bt', type=Path, required=True, help='fresh Noetic bt_console binary')
    parser.add_argument('--port', type=int, default=11392)
    args = parser.parse_args()

    robot_bytes = PROFILE.read_bytes()
    robot = json.loads(robot_bytes)
    robot_id = robot['robot_id']
    profile_version = 'sha256:' + hashlib.sha256(robot_bytes).hexdigest()
    mapping = json.loads(MAP.read_bytes())
    start = (-.85, -.35, .116308)
    goal = (-.85, -.35, .513317)
    map_topic = PREFIX + '/map'
    start_topic = PREFIX + '/start'
    pose_topic = PREFIX + '/pose'
    route_topic = PREFIX + '/route'
    goal_task_topic = PREFIX + '/goal_task'
    planner_goal_topic = PREFIX + '/planner_goal'
    plan_topic = PREFIX + '/path'
    plan_status_topic = PREFIX + '/plan_status'
    status_topic = PREFIX + '/status'
    operator_topic = PREFIX + '/operator_goal'
    loc_topic = PREFIX + '/localized'
    obs_topic = PREFIX + '/obstacles'
    command_topic = PREFIX + '/candidate'
    cancel_topic = PREFIX + '/cancel'

    master = 'http://127.0.0.1:%d' % args.port
    os.environ.update(ROS_MASTER_URI=master, ROS_HOSTNAME='127.0.0.1', ROS_IP='127.0.0.1')
    scripts = GLOBAL / 'scripts'
    processes = []
    with tempfile.TemporaryDirectory(prefix='route-v1-wire-') as temporary:
        out = Path(temporary)
        os.environ.update(ROS_HOME=str(out / 'ros'), ROS_LOG_DIR=str(out / 'log'))

        def spawn(name, argv):
            with (out / (name + '.txt')).open('wb') as log:
                process = subprocess.Popen([str(item) for item in argv], stdout=log,
                                           stderr=subprocess.STDOUT, start_new_session=True)
            processes.append((name, process))

        def ready():
            try:
                return xmlrpc.client.ServerProxy(master).getPid('/route_v1_probe')[0] == 1
            except OSError:
                return False

        try:
            spawn('master', ('roscore', '-p', args.port))
            until(ready, 'private ROS master')
            import rospy
            from geometry_msgs.msg import PoseStamped
            from std_msgs.msg import Bool, String
            from navigation_interfaces import validate

            assert validate('robot', robot)
            rospy.init_node('route_v1_probe', disable_signals=True)
            spawn('planner', (sys.executable, '-B', scripts / 'run_topic_node.py',
                             '_map_topic:=' + map_topic, '_start_topic:=' + start_topic,
                             '_goal_topic:=' + planner_goal_topic, '_goal_task_topic:=' + goal_task_topic,
                             '_path_topic:=' + plan_topic, '_status_topic:=' + plan_status_topic,
                             '_route_topic:=' + route_topic, '_require_route_binding:=true',
                             '_min_clearance_m:=0.05'))
            spawn('local', (sys.executable, '-B', LOCAL / 'scripts' / 'run_local_ros_node.py',
                           '_map_topic:=' + map_topic, '_pose_topic:=' + pose_topic,
                           '_obstacles_topic:=' + obs_topic, '_localization_topic:=' + loc_topic,
                           '_route_topic:=' + route_topic, '_route_execution:=true',
                           '_robot_id:=' + robot_id, '_capability_version:=' + profile_version,
                           '_command_topic:=' + command_topic, '_status_topic:=' + status_topic,
                           '_cancel_topic:=' + cancel_topic))
            spawn('bt', (args.bt, '_tree_file:=' + str(BT / 'trees/navigate_with_planner.xml'),
                         '_goal_topic:=' + operator_topic, '_pose_topic:=' + pose_topic,
                         '_planner_goal_topic:=' + planner_goal_topic, '_goal_task_topic:=' + goal_task_topic,
                         '_path_topic:=' + plan_topic, '_path_status_topic:=' + plan_status_topic,
                         '_localization_topic:=' + loc_topic, '_out_goal_topic:=' + PREFIX + '/legacy_out',
                         '_robot_id:=' + robot_id, '_capability_version:=' + profile_version,
                         '_map_id:=' + mapping['map_id'], '_map_version:=' + str(mapping['map_version']),
                         '_reference_type:=path', '_stop_request_topic:=' + PREFIX + '/stop_unused'))

            received = {'route': [], 'task': [], 'status': []}
            subscriptions = [
                rospy.Subscriber(topic, String,
                                 lambda msg, key=key: received[key].append(json.loads(msg.data)),
                                 queue_size=20)
                for key, topic in [('route', route_topic), ('task', goal_task_topic), ('status', status_topic)]
            ]
            pub_map = rospy.Publisher(map_topic, String, queue_size=1, latch=True)
            pub_start = rospy.Publisher(start_topic, PoseStamped, queue_size=1, latch=True)
            pub_pose = rospy.Publisher(pose_topic, PoseStamped, queue_size=1)
            pub_goal = rospy.Publisher(operator_topic, PoseStamped, queue_size=1)
            pub_obstacles = rospy.Publisher(obs_topic, String, queue_size=1)
            pub_loc = rospy.Publisher(loc_topic, Bool, queue_size=1)
            pub_negative = rospy.Publisher(route_topic, String, queue_size=1)

            def pose(xyz):
                message = PoseStamped()
                message.header.frame_id = 'map'
                message.header.stamp = rospy.Time.now()
                message.pose.orientation.w = 1.
                message.pose.position.x, message.pose.position.y, message.pose.position.z = xyz
                return message

            def feedback(xyz=start):
                pub_pose.publish(pose(xyz))
                pub_loc.publish(Bool(data=True))
                pub_obstacles.publish(String(data='[]'))

            until(lambda: (pub_map.get_num_connections() >= 2 and pub_start.get_num_connections()
                           and pub_goal.get_num_connections() and pub_pose.get_num_connections() >= 2),
                  'production subscribers', feedback)
            pub_map.publish(String(data=MAP.read_text()))
            pub_start.publish(pose(start))
            for _ in range(8):
                feedback()
                time.sleep(.04)
            pub_goal.publish(pose(goal))
            route = until(lambda: next(iter(received['route']), None), 'Support Route v1', feedback)
            assert validate('route', route)
            task = next(frame for frame in received['task'] if 'reference_identity' in frame)
            assert route['identity'] == task['reference_identity']
            assert route['identity']['mission_id'] == 'operator'
            assert route['capability'] == {'robot_id': robot_id, 'capability_version': profile_version}
            assert route['path'][0]['xyz'] == list(start) and route['path'][-1]['xyz'] == list(goal)
            assert len(route['transitions']) == 4 and all(edge['kind'] == 'step' for edge in route['transitions'])
            accepted = until(lambda: next((item for item in reversed(received['status'])
                                          if (item.get('reference') or {}).get('route_id') == route['route_id']
                                          and item['reference']['waypoint_index'] > 0), None),
                             'Local Native Route cursor', feedback)
            cursor = accepted['reference']
            assert cursor['identity'] == route['identity'] and cursor['revision'] == route['revision']

            # A repeated start sample must not replace a finite route for the same request.
            pub_start.publish(pose(start))
            for _ in range(8):
                feedback()
                time.sleep(.04)
            assert len(received['route']) == 1

            wrong = copy.deepcopy(route)
            wrong['capability']['capability_version'] = wrong['identity']['capability_version'] = 'unbound'
            pub_negative.publish(String(data=json.dumps(wrong)))
            until(lambda: any(item.get('reference_error') == 'E_LOCAL_REFERENCE_CAPABILITY'
                              for item in received['status']), 'capability negative', feedback)
            assert all(process.poll() is None for _, process in processes)
            assert subscriptions
            print(json.dumps({'type_id': route['type_id'], 'mission_id': route['identity']['mission_id'],
                              'profile': route['capability'], 'points': len(route['path']),
                              'transitions': len(route['transitions']), 'route_revision': route['revision'],
                              'selected_waypoint': cursor['waypoint_index'], 'unique_route': True,
                              'capability_negative': 'E_LOCAL_REFERENCE_CAPABILITY'}, ensure_ascii=False))
        except Exception:
            for name, process in processes:
                print(name, process.poll(), (out / (name + '.txt')).read_text(errors='replace')[-2800:],
                      file=sys.stderr)
            raise
        finally:
            for _, process in reversed(processes):
                if process.poll() is None:
                    os.killpg(process.pid, signal.SIGINT)
                    try:
                        process.wait(timeout=4)
                    except subprocess.TimeoutExpired:
                        os.killpg(process.pid, signal.SIGKILL)
                        process.wait(timeout=4)


if __name__ == '__main__':
    main()
