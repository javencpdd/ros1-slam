#!/usr/bin/env python3
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path

ROOT = Path('/home/jack/ysc-code/ros1-slam')
TESTS = ROOT / 'navigation/algorithms/common/traversability/tests'
sys.path.insert(0, str(TESTS))
sys.path.insert(0, str(ROOT / 'navigation/algorithms/common/traversability'))
sys.path.insert(0, str(ROOT / 'navigation/algorithms/common/geometry'))
sys.path.insert(0, str(ROOT / 'navigation/algorithms/planning/global/spatial/support'))
sys.path.insert(0, str(ROOT / 'navigation/algorithms/planning/local/spatial/scan/scripts'))
sys.path.insert(0, str(ROOT / 'navigation/algorithms/common/local_motion'))
sys.path.insert(0, str(ROOT / 'navigation/robots/capability'))

from test_planner_integration import (PROFILE, POLICY, two_layer_map, cell,
                                      observation)
from navigation_traversability import map_v1
import support_planner
import route_contract
import scan_local_bridge as bridge


class _Header:
    def __init__(self):
        self.frame_id = ''
        self.stamp = None
        self.seq = 0


class _Vec3:
    def __init__(self, x=0.0, y=0.0, z=0.0):
        self.x, self.y, self.z = x, y, z


class _Quat:
    def __init__(self):
        self.x = self.y = self.z = 0.0
        self.w = 1.0


class _Pose:
    def __init__(self):
        self.position = _Vec3()
        self.orientation = _Quat()


class _PoseStamped:
    def __init__(self):
        self.header = _Header()
        self.pose = _Pose()


class _Twist:
    def __init__(self):
        self.linear = _Vec3()
        self.angular = _Vec3()


class _TwistStamped:
    def __init__(self):
        self.header = _Header()
        self.twist = _Twist()


class _Odometry:
    def __init__(self):
        self.header = _Header()
        self.child_frame_id = ''
        self.pose = types.SimpleNamespace(pose=_Pose())


class _Path:
    def __init__(self):
        self.header = _Header()
        self.poses = []


class _PointCloud2:
    def __init__(self):
        self.header = _Header()


class _String:
    def __init__(self, data=''):
        self.data = data


class _Bool:
    def __init__(self, data=False):
        self.data = data


class _Time:
    clock = [1000.0]

    def __init__(self, sec=0.0):
        self.sec = float(sec)

    def to_sec(self):
        return self.sec

    @classmethod
    def now(cls):
        return cls(cls.clock[0])


class _Duration:
    def __init__(self, sec):
        self.sec = sec


class _FakeRos:
    def __init__(self, params):
        self.params = params
        self.pubs = {}
        self.subs = {}
        self.is_shutdown_flag = False
        self.Time = _Time
        self.Duration = _Duration

    def init_node(self, *a, **k):
        return None

    def get_param(self, name, default=None):
        key = name[1:] if name.startswith('~') else name
        return self.params.get(key, default)

    def get_time(self):
        return _Time.clock[0]

    def Publisher(self, topic, msg_type, queue_size=10, latch=False):
        pub = types.SimpleNamespace(topic=topic, msgs=[], latch=latch)
        pub.publish = lambda msg: pub.msgs.append(msg)
        self.pubs[topic] = pub
        return pub

    def Subscriber(self, topic, msg_type, callback, queue_size=10):
        self.subs[topic] = callback
        return callback

    def spin(self):
        return None

    def is_shutdown(self):
        return self.is_shutdown_flag

    def loginfo(self, *a, **k):
        return None

    def logwarn_throttle(self, *a, **k):
        return None


class _FakeModule(types.ModuleType):
    pass


def _install_fake_ros(params):
    ros = _FakeRos(params)
    modules = {}
    for name, attrs in {
        'rospy': {k: getattr(ros, k) for k in dir(ros) if not k.startswith('_')},
        'std_msgs': {},
        'std_msgs.msg': {'String': _String, 'Bool': _Bool},
        'geometry_msgs': {},
        'geometry_msgs.msg': {'PoseStamped': _PoseStamped, 'Twist': _Twist,
                              'TwistStamped': _TwistStamped},
        'nav_msgs': {},
        'nav_msgs.msg': {'Odometry': _Odometry, 'Path': _Path},
        'sensor_msgs': {},
        'sensor_msgs.msg': {'PointCloud2': _PointCloud2},
        'sensor_msgs.point_cloud2': {},
        'tf2_ros': {'Buffer': lambda: types.SimpleNamespace(),
                    'TransformListener': lambda buf: None,
                    'TransformException': Exception},
        'tf2_py': {'TransformException': Exception},
    }.items():
        mod = _FakeModule(name)
        mod.__dict__.update(attrs)
        modules[name] = mod
    modules['rospy'].Time = _Time
    modules['rospy'].Duration = _Duration
    return ros, modules


class ScanBridgeContractTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.mapping = two_layer_map()
        obs = observation([cell('low', 0, 0, 0.0, step_height_m=.11),
                           cell('high', 0, 0, .11, step_height_m=.11)],
                          validity={'max_age_s': 100000.0})
        self.view = map_v1.compile_view(self.mapping, obs, PROFILE, POLICY,
                                        scenario='x86_sim_fixture', now=1000.0)
        self.view_path = Path(self.tmp.name) / 'view.json'
        self.view_path.write_bytes(map_v1.canonical_bytes(self.view))
        self.map_payload = json.dumps(self.mapping, separators=(',', ':'))

    def _live_obs(self, stamp):
        value = observation([cell('low', 0, 0, 0.0, step_height_m=.11),
                             cell('high', 0, 0, .11, step_height_m=.11)],
                            validity={'max_age_s': 10.0})
        value['stamp'] = stamp
        return value

    def _route(self, seq, revision=1):
        result = support_planner.plan(self.mapping, (.05, .05, 0.0),
                                      (.05, .05, .11),
                                      traversability_map=self.view)
        identity = {'request_id': 'r%d' % seq, 'mission_id': 'm%d' % seq,
                    'task_id': 't%d' % seq, 'session_id': 's1',
                    'sender': '/test', 'robot_id': 'lite3',
                    'capability_version': map_v1.digest_bytes(PROFILE.read_bytes()),
                    'map_id': 'trav_map', 'map_version': 1, 'goal_seq': seq,
                    'execution_generation': 0, 'created_at': 999.0,
                    'reference_type': 'path'}
        route = route_contract.support_reference(result, self.mapping, identity,
                                                 revision=revision)
        route['validity'] = {'valid_from': 999.0, 'valid_until': 2000.0}
        route_contract.validate_reference_route(route)
        return route

    def _goal_task(self, x, y, z, seq):
        return _String(data=json.dumps({
            'x': x, 'y': y, 'z': z, 'mission_id': seq,
            'reference_identity': {'goal_seq': seq}}))

    def _start_bridge(self):
        params = {
            'frame': 'map',
            'pose_in_topic': '/nav/local/pose',
            'cloud_in_topic': '/cloud_registered',
            'goal_in_topic': '/nav/local/goal',
            'localization_topic': '/nav/local/localization_ok',
            'global_path_topic': '/nav/3d/global/path',
            'route_topic': '/nav/local/route',
            'goal_task_topic': '/nav/local/goal_task',
            'input_max_age_s': 1.0,
            'odom_topic': '/scan_local/odom',
            'cloud_out_topic': '/scan_local/cloud_world',
            'scan_goal_topic': '/scan_planner/goal',
            'initial_path_topic': '/initial_path',
            'scan_cmd_topic': '/scan_local/cmd_vel',
            'local_cmd_topic': '/nav/local/cmd_vel_3d',
            'local_twist_topic': '/cmd_vel_raw',
            'local_trajectory_topic': '/nav/local/trajectory',
            'local_status_topic': '/nav/local/status',
            'arrived_topic': '/robot/scan/arrived',
            'cancel_topic': '/nav/local/cancel',
            'cancel_ack_topic': '/nav/local/cancel_ack',
            'map_topic': '/nav_support_map',
            'traversability_view_json': str(self.view_path),
            'require_traversability_view': True,
            'require_live_terrain': True,
            'execution_domain': 'simulation',
            'traversability_profile_json': str(PROFILE),
            'traversability_policy_json': str(POLICY),
            'traversability_scenario': 'x86_sim_fixture',
            'traversability_target': 'x86_sim',
            'max_vel': 0.4,
            'live_observation_topic': '/nav/local/terrain_observation',
        }
        ros, modules = _install_fake_ros(params)
        saved = {name: sys.modules.get(name) for name in modules}
        sys.modules.update(modules)
        try:
            # Re-import only main's imports inside bridge.main; bridge module itself is ROS-free.
            bridge.main()
        finally:
            for name, old in saved.items():
                if old is None:
                    sys.modules.pop(name, None)
                else:
                    sys.modules[name] = old
        # Bridge callbacks hold publisher objects from ros.
        return ros

    def _pose_at(self, x, y, z):
        msg = _PoseStamped()
        msg.header.frame_id = 'map'
        msg.header.stamp = _Time(1000.0)
        msg.pose.position.x, msg.pose.position.y, msg.pose.position.z = x, y, z
        return msg

    def _pose(self, z=0.0):
        return self._pose_at(.05, .05, z)

    def _cloud(self):
        msg = _PointCloud2()
        msg.header.frame_id = 'map'
        return msg

    def _cmd(self, vx=.2):
        msg = _Twist()
        msg.linear.x = vx
        return msg

    def _status(self, ros):
        return json.loads(ros.pubs['/nav/local/status'].msgs[-1].data)

    def _fresh_inputs(self, ros):
        _Time.clock[0] = 1000.0
        ros.subs['/nav/local/pose'](self._pose())
        ros.subs['/scan_local/cloud_registered'] if False else None
        ros.subs['/cloud_registered'](self._cloud())
        ros.subs['/nav/local/localization_ok'](_Bool(True))

    def test_startup_without_map_does_not_revoke_task_and_requires_route(self):
        ros = self._start_bridge()
        self._fresh_inputs(ros)
        # BT task identity arrives before map/route; scan planner already emits cmds.
        ros.subs['/nav/local/goal_task'](self._goal_task(.05, .05, .11, 1))
        ros.subs['/scan_local/cmd_vel'](self._cmd())
        self.assertEqual(self._status(ros)['reason'], 'E_TRAV_MAP_MISMATCH')
        self.assertEqual(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)
        # Map arrives (late callback is allowed), then route/live/goal.
        ros.subs['/nav_support_map'](_String(data=self.map_payload))
        ros.subs['/nav/local/terrain_observation'](
            _String(data=json.dumps(self._live_obs(1000.0))))
        ros.subs['/nav/local/route'](_String(data=json.dumps(self._route(1))))
        ros.subs['/nav/local/goal_task'](self._goal_task(.05, .05, .11, 1))
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')
        self.assertGreater(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)

    def test_route_before_first_live_observation_waits_without_revoking(self):
        ros = self._start_bridge()
        self._fresh_inputs(ros)
        ros.subs['/nav_support_map'](_String(data=self.map_payload))
        ros.subs['/nav/local/goal_task'](self._goal_task(.05, .05, .11, 1))
        ros.subs['/nav/local/route'](_String(data=json.dumps(self._route(1))))
        # Route accepted but live observation has not arrived yet. Scan commands
        # and the goal dispatch must block without revoking the pending task.
        self.assertEqual(self._status(ros)['reason'], 'E_TRAV_LIVE_HOLD')
        ros.subs['/nav/local/goal'](self._pose(.11))
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'E_TRAV_LIVE_HOLD')
        self.assertEqual(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)
        # First fresh live observation resumes the same task identity.
        ros.subs['/nav/local/terrain_observation'](
            _String(data=json.dumps(self._live_obs(1000.0))))
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')
        self.assertGreater(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)

    def test_boundary_route_checks_full_route_and_clipped_slice_separately(self):
        import support_map as rep
        cells = {(ix, iy) for ix in range(5) for iy in range(5)
                 if ix in (0, 4) or iy in (0, 4)}
        mapping = rep.build_support_map(
            'trav_ring', .1, [0., 0., 0.],
            [{'surface_id': 'ring', 'z_reference': 0.0,
              'data_uri': 'ring://fixture',
              'footprint': {'min_x': 0., 'max_x': .5, 'min_y': 0., 'max_y': .5},
              'cells': cells, 'edges': []}],
            None, {'uri': 'fixture://trav_ring', 'sha256': 'c' * 64})
        obs_cells = [cell('ring', ix, iy, 0.0) for ix, iy in sorted(cells)]
        obs = {'observation_id': 'obs-ring', 'source': 'fixture', 'frame': 'map',
               'map_id': 'trav_ring', 'map_version': 1, 'stamp': 999.0,
               'unknown_policy': 'keep_unknown',
               'validity': {'max_age_s': 100000.0}, 'cells': obs_cells}
        view = map_v1.compile_view(mapping, obs, PROFILE, POLICY,
                                   scenario='x86_sim_fixture', now=1000.0)
        self.mapping, self.view = mapping, view
        self.view_path = Path(self.tmp.name) / 'view_ring.json'
        self.view_path.write_bytes(map_v1.canonical_bytes(view))
        self.map_payload = json.dumps(mapping, separators=(',', ':'))
        ros = self._start_bridge()
        ros.subs['/nav/local/pose'](self._pose_at(.05, .05, 0.0))
        ros.subs['/cloud_registered'](self._cloud())
        ros.subs['/nav/local/localization_ok'](_Bool(True))
        ros.subs['/nav_support_map'](_String(data=self.map_payload))
        live = {'observation_id': 'live-ring', 'source': 'fixture', 'frame': 'map',
                'map_id': 'trav_ring', 'map_version': 1, 'stamp': 1000.0,
                'unknown_policy': 'keep_unknown', 'validity': {'max_age_s': 10.0},
                'cells': [cell('ring', ix, iy, 0.0) for ix, iy in sorted(cells)]}
        ros.subs['/nav/local/terrain_observation'](_String(data=json.dumps(live)))
        result = support_planner.plan(mapping, (.05, .05, 0.0), (.45, .45, 0.0),
                                      traversability_map=view)
        identity = {'request_id': 'r1', 'mission_id': 'm1', 'task_id': 't1',
                    'session_id': 's1', 'sender': '/test', 'robot_id': 'lite3',
                    'capability_version': map_v1.digest_bytes(PROFILE.read_bytes()),
                    'map_id': 'trav_ring', 'map_version': 1, 'goal_seq': 1,
                    'execution_generation': 0, 'created_at': 999.0,
                    'reference_type': 'path'}
        route = route_contract.support_reference(result, mapping, identity, revision=1)
        route['validity'] = {'valid_from': 999.0, 'valid_until': 2000.0}
        route_contract.validate_reference_route(route)
        ros.subs['/nav/local/route'](_String(data=json.dumps(route)))
        ros.subs['/nav/local/goal_task'](self._goal_task(.45, .45, 0.0, 1))
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')
        self.assertGreater(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)

    def test_small_backward_ros_clock_jitter_is_not_input_staleness(self):
        ros = self._start_bridge()
        _Time.clock[0] = 1000.5
        ros.subs['/nav/local/pose'](self._pose())
        ros.subs['/cloud_registered'](self._cloud())
        ros.subs['/nav/local/localization_ok'](_Bool(True))
        ros.subs['/nav_support_map'](_String(data=self.map_payload))
        ros.subs['/nav/local/terrain_observation'](
            _String(data=json.dumps(self._live_obs(1000.5))))
        ros.subs['/nav/local/route'](_String(data=json.dumps(self._route(1))))
        ros.subs['/nav/local/goal_task'](self._goal_task(.05, .05, .11, 1))
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')
        _Time.clock[0] = 1000.498
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')

    def test_cancel_revokes_old_route_and_live_expiry_latches_until_new_permit(self):
        ros = self._start_bridge()
        self._fresh_inputs(ros)
        ros.subs['/nav_support_map'](_String(data=self.map_payload))
        ros.subs['/nav/local/terrain_observation'](
            _String(data=json.dumps(self._live_obs(1000.0))))
        ros.subs['/nav/local/route'](_String(data=json.dumps(self._route(1))))
        ros.subs['/nav/local/goal_task'](self._goal_task(.05, .05, .11, 1))
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')
        # Cancel latches and zeroes both command outputs.
        ros.subs['/nav/local/cancel'](_String(data='stop'))
        self.assertEqual(self._status(ros)['reason'], 'cancel')
        self.assertEqual(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)
        self.assertEqual(ros.pubs['/cmd_vel_raw'].msgs[-1].linear.x, 0.0)
        # Replaying the old goal must not revive the route.
        ros.subs['/nav/local/goal_task'](self._goal_task(.05, .05, .11, 1))
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)
        # Fresh route seq=2 resumes, then live observation expiry latches hold.
        ros.subs['/nav/local/route'](_String(data=json.dumps(self._route(2))))
        ros.subs['/nav/local/goal_task'](self._goal_task(.05, .05, .11, 2))
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')
        _Time.clock[0] = 1015.0
        ros.subs['/nav/local/pose'](self._pose())
        ros.subs['/cloud_registered'](self._cloud())
        ros.subs['/nav/local/localization_ok'](_Bool(True))
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'E_TRAV_LIVE_HOLD')
        self.assertEqual(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)
        # Fresh live observation alone does not unlock the revoked task.
        _Time.clock[0] = 1016.0
        ros.subs['/nav/local/pose'](self._pose())
        ros.subs['/cloud_registered'](self._cloud())
        ros.subs['/nav/local/localization_ok'](_Bool(True))
        ros.subs['/nav/local/terrain_observation'](
            _String(data=json.dumps(self._live_obs(1016.0))))
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)
        # New permit: route seq=3 + goal_task seq=3 + fresh live observation.
        route3 = self._route(3)
        ros.subs['/nav/local/route'](_String(data=json.dumps(route3)))
        ros.subs['/nav/local/goal_task'](self._goal_task(.05, .05, .11, 3))
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')
        self.assertGreater(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)


if __name__ == '__main__':
    unittest.main()
