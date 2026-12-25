#!/usr/bin/env python3
"""Mock-ROS contract tests for scan_local_bridge identity, live and safety gates."""
import copy
import json
import math
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
TESTS = ROOT / 'navigation/algorithms/common/traversability/tests'
for path in (
        TESTS,
        ROOT / 'navigation/algorithms/common/traversability',
        ROOT / 'navigation/algorithms/common/geometry',
        ROOT / 'navigation/algorithms/planning/global/3d/support',
        ROOT / 'navigation/algorithms/planning/local/3d/scan_planner/plan_manage/scripts',
        ROOT / 'navigation/algorithms/common/local_motion',
        ROOT / 'navigation/robots/capability'):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from test_planner_integration import PROFILE, POLICY, cell
from navigation_traversability import map_v1, live
import support_map as rep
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


class _Bspline:
    def __init__(self):
        self.order = 3
        self.traj_id = 1
        self.start_time = _Time(1000.0)
        self.knots = []
        self.pos_pts = []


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

    def Subscriber(self, topic, msg_type, callback, queue_size=10, **kwargs):
        self.subs[topic] = callback
        return callback

    def spin(self):
        return None

    def is_shutdown(self):
        return self.is_shutdown_flag

    def loginfo(self, *a, **k):
        return None

    def logwarn(self, *a, **k):
        return None

    def logwarn_throttle(self, *a, **k):
        return None


class _FakeModule(types.ModuleType):
    pass


def _install_fake_ros(params):
    ros = _FakeRos(params)
    modules = {}
    source = {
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
        'scan_planner': {},
        'scan_planner.msg': {'Bspline': _Bspline},
        'tf2_ros': {'Buffer': lambda: types.SimpleNamespace(),
                    'TransformListener': lambda buf: None,
                    'TransformException': Exception},
        'tf2_py': {'TransformException': Exception},
    }
    for name, attrs in source.items():
        mod = _FakeModule(name)
        mod.__dict__.update(attrs)
        modules[name] = mod
    modules['rospy'].Time = _Time
    modules['rospy'].Duration = _Duration
    return ros, modules


class ScanBridgeContractTests(unittest.TestCase):
    def test_static_map_boxes_are_forwarded_as_local_scan_surface_points(self):
        mapping = {'obstacles': [
            {'obstacle_id': 'upper_detour_box',
             'min': [-6.0, -3.4, 1.1], 'max': [-5.5, -2.6, 2.0]},
            {'obstacle_id': 'far_box',
             'min': [20.0, 20.0, 0.0], 'max': [21.0, 21.0, 1.0]}]}
        points = bridge.static_obstacle_surface_points(
            mapping, (-4.7, -3.0, 1.1), max_range=5.0, spacing=0.10)
        self.assertTrue(points)
        self.assertIn((-5.5, -3.0, 1.5), points)
        self.assertFalse(any(x >= 20.0 for x, _y, _z in points))
        self.assertTrue(all(-9.7 <= x <= 0.3 and -8.0 <= y <= 2.0
                            for x, y, _z in points))

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.mapping, self.view = self._flat_fixture()
        self.view_path = Path(self.tmp.name) / 'view.json'
        self.view_path.write_bytes(map_v1.canonical_bytes(self.view))
        self.map_payload = json.dumps(self.mapping, separators=(',', ':'))

    def _flat_fixture(self):
        cells = {(ix, iy) for ix in range(20) for iy in range(20)}
        mapping = rep.build_support_map(
            'trav_map', .1, [0., 0., 0.],
            [{'surface_id': 'floor', 'z_reference': 0.0,
              'data_uri': 'floor://fixture',
              'footprint': {'min_x': 0., 'max_x': 2., 'min_y': 0., 'max_y': 2.},
              'cells': cells, 'edges': []}],
            None, {'uri': 'fixture://trav_map', 'sha256': 'a' * 64})
        obs_cells = [cell('floor', ix, iy, 0.0) for ix, iy in sorted(cells)]
        obs = {'observation_id': 'obs-flat', 'source': 'fixture', 'frame': 'map',
               'map_id': 'trav_map', 'map_version': 1, 'stamp': 999.0,
               'unknown_policy': 'keep_unknown',
               'validity': {'max_age_s': 100000.0}, 'cells': obs_cells}
        view = map_v1.compile_view(mapping, obs, PROFILE, POLICY,
                                   scenario='x86_sim_fixture', now=1000.0)
        return mapping, view

    def _live_msg(self, stamp, omit=()):
        cells = []
        for layer in self.view['layers']:
            sid = layer['surface_id']
            for item in layer['cells']:
                if item.get('class') != 'passable' or not item.get('passable'):
                    continue
                if (sid, item['ix'], item['iy']) in omit:
                    continue
                row = cell(sid, item['ix'], item['iy'], item.get('z_mean', 0.0))
                row.update(item.get('geometry') or {})
                cells.append(row)
        return {'observation_id': 'live', 'source': 'fixture', 'frame': 'map',
                'map_id': 'trav_map', 'map_version': 1, 'stamp': stamp,
                'unknown_policy': 'keep_unknown', 'validity': {'max_age_s': 10.0},
                'cells': cells}

    def _snapshot_message(self, version=1, generation='gen-1', omit=(), unknown=()):
        raw = self._live_msg(0.0, omit)
        unknown = set(unknown)
        for row in raw['cells']:
            if (row['surface_id'], row['ix'], row['iy']) in unknown:
                row['unknown'] = True
        raw['tf'] = {'source_frame': 'map', 'target_frame': 'map'}
        capability = (self.view.get('capability') or {}).get('capability_version')
        return live.build_live_snapshot(
            raw, generation, capability_version=capability, snapshot_version=version)

    def _heartbeat_message(self, snapshot, stamp, seq, validity=None, fault=None):
        return live.build_live_heartbeat(
            snapshot, stamp, seq, validity=validity or {'max_age_s': 10.0},
            fault=fault)

    def _send_live_protocol(self, ros, snapshot, stamp, seq=1):
        ros.subs['/nav/local/terrain_observation_snapshot'](
            _String(data=json.dumps(snapshot)))
        ros.subs['/nav/local/terrain_observation'](
            _String(data=json.dumps(self._heartbeat_message(snapshot, stamp, seq))))

    def _setup_snapshot_task(self, ros, seq=1, snapshot=None, hb_seq=1):
        snapshot = snapshot or self._snapshot_message()
        stamp = _Time.clock[0]
        ros.subs['/nav_support_map'](_String(data=self.map_payload))
        ros.subs['/nav/local/goal_task'](self._goal_task(1.55, .45, 0.0, seq))
        self._send_live_protocol(ros, snapshot, stamp, hb_seq)
        ros.subs['/nav/local/route'](_String(data=json.dumps(self._route(seq))))
        ros.subs['/planning/bspline'](self._bspline(seq=seq))
        return snapshot

    def _identity(self, seq, revision=1, request_id=None):
        return {'request_id': request_id or 'r%d' % seq,
                'mission_id': 'm%d' % seq, 'task_id': 't%d' % seq,
                'session_id': 's1', 'sender': '/test', 'robot_id': 'lite3',
                'capability_version': map_v1.digest_bytes(PROFILE.read_bytes()),
                'map_id': 'trav_map', 'map_version': 1, 'goal_seq': seq,
                'execution_generation': 0, 'created_at': 999.0,
                'reference_type': 'path'}

    def _route(self, seq, revision=1, goal=(1.55, .45, 0.0), identity=None):
        result = support_planner.plan(self.mapping, (.45, .45, 0.0), goal,
                                      traversability_map=self.view)
        route = route_contract.support_reference(
            result, self.mapping, identity or self._identity(seq), revision=revision)
        route['validity'] = {'valid_from': 999.0, 'valid_until': 2000.0}
        route_contract.validate_reference_route(route)
        return route

    def _goal_task(self, x, y, z, seq, identity=None):
        ident = dict(identity or self._identity(seq))
        return _String(data=json.dumps({
            'x': x, 'y': y, 'z': z, 'mission_id': seq,
            'reference_identity': ident}))

    def _bspline(self, identity=None, points=None, seq=1):
        bs = _Bspline()
        bs.start_time = _Time(_Time.clock[0])
        if points is None:
            points = [(.45, .45, 0.0), (1.0, .45, 0.0), (1.55, .45, 0.0)]
        bs.pos_pts = [_Vec3(*p) for p in points]
        n = len(points)
        p = min(3, n - 1)
        bs.order = p
        step = 100.0
        bs.knots = ([0.0] * (p + 1)
                    + [float(i) * step for i in range(1, n - p)]
                    + [float(n - p) * step] * (p + 1))
        return bs

    def _start_bridge(self, **overrides):
        params = {
            'frame': 'map',
            'pose_in_topic': '/nav/local/pose',
            'cloud_in_topic': '/cloud_registered',
            'goal_in_topic': '/nav/local/goal',
            'localization_topic': '/nav/local/localization_ok',
            'global_path_topic': '/nav/3d/global/path',
            'route_topic': '/nav/local/route',
            'goal_task_topic': '/nav/local/goal_task',
            'bspline_topic': '/planning/bspline',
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
            'live_compute_async': False,
        }
        params.update(overrides)
        ros, modules = _install_fake_ros(params)
        saved = {name: sys.modules.get(name) for name in modules}
        sys.modules.update(modules)
        try:
            bridge.main()
        finally:
            for name, old in saved.items():
                if old is None:
                    sys.modules.pop(name, None)
                else:
                    sys.modules[name] = old
        return ros

    def _pose_at(self, x, y, z):
        msg = _PoseStamped()
        msg.header.frame_id = 'map'
        msg.header.stamp = _Time.now()
        msg.pose.position.x, msg.pose.position.y, msg.pose.position.z = x, y, z
        return msg

    def _pose(self, z=0.0):
        return self._pose_at(.45, .45, z)

    def _cloud(self):
        msg = _PointCloud2()
        msg.header.frame_id = 'map'
        msg.header.stamp = _Time.now()
        return msg

    def _cmd(self, vx=.2):
        msg = _Twist()
        msg.linear.x = vx
        return msg

    def _status(self, ros):
        return json.loads(ros.pubs['/nav/local/status'].msgs[-1].data)

    def _fresh_inputs(self, ros):
        ros.subs['/nav/local/pose'](self._pose())
        ros.subs['/cloud_registered'](self._cloud())
        ros.subs['/nav/local/localization_ok'](_Bool(True))

    def _setup_task(self, ros, seq=1, have_live=True, have_map=True, have_bspline=True):
        if have_map:
            ros.subs['/nav_support_map'](_String(data=self.map_payload))
        ros.subs['/nav/local/goal_task'](self._goal_task(1.55, .45, 0.0, seq))
        if have_live:
            ros.subs['/nav/local/terrain_observation'](
                _String(data=json.dumps(self._live_msg(_Time.clock[0]))))
        ros.subs['/nav/local/route'](_String(data=json.dumps(self._route(seq))))
        if have_bspline:
            ros.subs['/planning/bspline'](self._bspline(seq=seq))

    def test_startup_without_map_does_not_revoke_task_and_needs_route(self):
        ros = self._start_bridge()
        self._fresh_inputs(ros)
        ros.subs['/nav/local/goal_task'](self._goal_task(1.55, .45, 0.0, 1))
        ros.subs['/scan_local/cmd_vel'](self._cmd())
        self.assertEqual(self._status(ros)['reason'], 'E_TRAV_MAP_MISMATCH')
        self.assertEqual(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)
        ros.subs['/nav_support_map'](_String(data=self.map_payload))
        ros.subs['/nav/local/terrain_observation'](
            _String(data=json.dumps(self._live_msg(_Time.clock[0]))))
        ros.subs['/nav/local/route'](_String(data=json.dumps(self._route(1))))
        ros.subs['/planning/bspline'](self._bspline(seq=1))
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')
        self.assertGreater(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)

    def test_route_before_first_live_waits_without_revoking(self):
        ros = self._start_bridge()
        self._fresh_inputs(ros)
        ros.subs['/nav_support_map'](_String(data=self.map_payload))
        ros.subs['/nav/local/goal_task'](self._goal_task(1.55, .45, 0.0, 1))
        ros.subs['/nav/local/route'](_String(data=json.dumps(self._route(1))))
        ros.subs['/nav/local/goal'](self._pose_at(1.55, .45, 0.0))
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'E_TRAV_LIVE_HOLD')
        self.assertEqual(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)
        ros.subs['/nav/local/terrain_observation'](
            _String(data=json.dumps(self._live_msg(_Time.clock[0]))))
        ros.subs['/planning/bspline'](self._bspline(seq=1))
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')
        self.assertGreater(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)

    def test_status_live_diagnostics_not_ready_before_observation(self):
        ros = self._start_bridge()
        self._fresh_inputs(ros)
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        live = self._status(ros)['live']
        self.assertTrue(live['configured'])
        self.assertFalse(live['ready'])
        self.assertEqual(live['error'], 'E_TRAV_LIVE_MISSING')
        self.assertEqual(live['subreason'], 'no_evaluation')
        self.assertIsNone(live['heartbeat_seq'])
        self.assertIsNone(live['evaluation_ms'])
        self.assertFalse(live['seen_ready'])

    def test_status_live_diagnostics_ready_after_snapshot_heartbeat(self):
        ros = self._start_bridge()
        self._fresh_inputs(ros)
        snapshot = self._snapshot_message()
        self._send_live_protocol(ros, snapshot, _Time.clock[0], 1)
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        live = self._status(ros)['live']
        self.assertTrue(live['configured'])
        self.assertTrue(live['ready'])
        self.assertIsNone(live['error'])
        self.assertEqual(live['subreason'], 'ok')
        self.assertEqual(live['evaluation_status'], 'ready')
        self.assertEqual(live['heartbeat_seq'], 1)
        self.assertTrue(live['seen_ready'])
        self.assertIsInstance(live['evaluation_ms'], float)
        self.assertGreaterEqual(live['evaluation_ms'], 0.0)
        self.assertEqual(live['evaluate_calls'], 1)
        self.assertFalse(live['reused'])
        self.assertFalse(live['pending'])

    def test_status_live_diagnostics_expired_and_fault_hold(self):
        old = _Time.clock[0]
        try:
            ros = self._start_bridge()
            self._fresh_inputs(ros)
            snapshot = self._snapshot_message()
            self._send_live_protocol(ros, snapshot, _Time.clock[0], 1)
            ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
            self.assertTrue(self._status(ros)['live']['ready'])
            _Time.clock[0] = old + 15.0
            ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
            live = self._status(ros)['live']
            self.assertFalse(live['ready'])
            self.assertEqual(live['error'], 'E_TRAV_LIVE_HOLD')
            self.assertEqual(live['subreason'], 'observation_expired')
            self.assertEqual(live['heartbeat_seq'], 1)

            ros = self._start_bridge()
            self._fresh_inputs(ros)
            snapshot = self._snapshot_message()
            self._send_live_protocol(ros, snapshot, old, 1)
            _Time.clock[0] = old + 0.1
            ros.subs['/nav/local/terrain_observation'](_String(data=json.dumps(
                self._heartbeat_message(snapshot, _Time.clock[0], 2,
                                        fault={'clock_regressed': True,
                                               'fault_reason': 'clock_rollback'}))))
            ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
            live = self._status(ros)['live']
            self.assertFalse(live['ready'])
            self.assertEqual(live['error'], 'E_TRAV_LIVE_HOLD')
            self.assertEqual(live['subreason'], 'clock_rollback')
            self.assertTrue(live['clock_regressed'])
            self.assertEqual(live['heartbeat_seq'], 2)
        finally:
            _Time.clock[0] = old

    def test_route_identity_monotonic_rejects_older_sequence(self):
        ros = self._start_bridge()
        self._fresh_inputs(ros)
        self._setup_task(ros, 2)
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')
        ros.subs['/nav/local/route'](_String(data=json.dumps(self._route(1))))
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)
        self.assertEqual(self._status(ros)['reason'], 'E_LOCAL_STALE_TASK_VERSION')

    def test_goal_task_identity_mismatch_is_rejected(self):
        ros = self._start_bridge()
        self._fresh_inputs(ros)
        ros.subs['/nav_support_map'](_String(data=self.map_payload))
        ros.subs['/nav/local/goal_task'](self._goal_task(1.55, .45, 0.0, 2))
        ros.subs['/nav/local/terrain_observation'](
            _String(data=json.dumps(self._live_msg(_Time.clock[0]))))
        ros.subs['/nav/local/route'](_String(data=json.dumps(self._route(2))))
        ros.subs['/planning/bspline'](self._bspline(seq=2))
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')
        bad_identity = self._identity(2, request_id='other')
        ros.subs['/nav/local/goal_task'](
            self._goal_task(1.55, .45, 0.0, 2, identity=bad_identity))
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)
        self.assertEqual(self._status(ros)['reason'], 'E_REFERENCE_IDENTITY')

    def test_cancel_before_route_keeps_new_goal_task_pending(self):
        ros = self._start_bridge()
        self._fresh_inputs(ros)
        ros.subs['/nav/local/cancel'](_String(data='stop'))
        ros.subs['/nav/local/goal_task'](self._goal_task(1.55, .45, 0.0, 1))
        ros.subs['/nav_support_map'](_String(data=self.map_payload))
        ros.subs['/nav/local/terrain_observation'](
            _String(data=json.dumps(self._live_msg(_Time.clock[0]))))
        ros.subs['/nav/local/route'](_String(data=json.dumps(self._route(1))))
        ros.subs['/planning/bspline'](self._bspline(seq=1))
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')
        self.assertGreater(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)

    def test_cancel_requires_new_goal_task_and_route_plus_new_bspline(self):
        ros = self._start_bridge()
        self._fresh_inputs(ros)
        self._setup_task(ros, 2)
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')
        ros.subs['/nav/local/cancel'](_String(data='stop'))
        self.assertEqual(self._status(ros)['reason'], 'cancel')
        # Replaying old goal_task does not revive the old task.
        ros.subs['/nav/local/goal_task'](self._goal_task(1.55, .45, 0.0, 2))
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)
        # New Route seq 3 without a matching new goal_task must not reuse old goal.
        ros.subs['/nav/local/route'](_String(data=json.dumps(self._route(3))))
        ros.subs['/planning/bspline'](self._bspline(seq=3))
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)
        # Matching new identity + goal_task + bspline resumes.
        ros.subs['/nav/local/goal_task'](self._goal_task(1.55, .45, 0.0, 3))
        ros.subs['/planning/bspline'](self._bspline(seq=3))
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')
        self.assertGreater(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)

    def test_new_goal_task_before_new_route_after_cancel_resumes(self):
        ros = self._start_bridge()
        self._fresh_inputs(ros)
        self._setup_task(ros, 2)
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')
        ros.subs['/nav/local/cancel'](_String(data='stop'))
        self.assertEqual(self._status(ros)['reason'], 'cancel')
        ros.subs['/nav/local/goal_task'](self._goal_task(1.55, .45, 0.0, 3))
        ros.subs['/nav/local/route'](_String(data=json.dumps(self._route(3))))
        ros.subs['/planning/bspline'](self._bspline(seq=3))
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')
        self.assertGreater(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)

    def test_missing_actual_bspline_blocks_then_valid_bspline_tracks(self):
        ros = self._start_bridge()
        self._fresh_inputs(ros)
        self._setup_task(ros, 1, have_bspline=False)
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'E_LOCAL_ACTUAL_TRAJECTORY')
        self.assertEqual(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)
        ros.subs['/planning/bspline'](self._bspline(seq=1))
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')
        self.assertGreater(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)

    def test_invalid_bspline_after_valid_blocks_even_with_cached_reference(self):
        ros = self._start_bridge()
        self._fresh_inputs(ros)
        self._setup_task(ros, 1)
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')
        bad = self._bspline(seq=1)
        bad.knots = []
        ros.subs['/planning/bspline'](bad)
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'E_LOCAL_ACTUAL_TRAJECTORY')
        self.assertEqual(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)

    def test_actual_bspline_with_live_unknown_blocks_even_if_reference_clear(self):
        ros = self._start_bridge()
        self._fresh_inputs(ros)
        self._setup_task(ros, 1)
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')
        live = self._live_msg(_Time.clock[0], omit={('floor', 10, 10)})
        ros.subs['/nav/local/terrain_observation'](_String(data=json.dumps(live)))
        bad_path = [(.45, .45, 0.0), (1.05, 1.05, 0.0), (1.55, .45, 0.0)]
        ros.subs['/planning/bspline'](self._bspline(seq=1, points=bad_path))
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'E_TRAV_LIVE_BLOCKED')
        self.assertEqual(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)

    def test_live_unknown_between_points_and_sweep_blocks_path(self):
        # Direct helper check: unknown column between two endpoints must block.
        live = self._live_msg(_Time.clock[0], omit={('floor', 10, iy)
                                                         for iy in range(20)})
        evaluation = self._live_eval(live)
        view = self.view
        index = map_v1.ViewIndex(view)
        self.assertIsNone(bridge.view_path_error(
            view, [(.45, .45, .0), (1.55, .45, .0)], .1, view_index=index))
        self.assertEqual(bridge.live_path_error(
            view, evaluation, [(.45, .45, .0), (1.55, .45, .0)], .1,
            view_index=index, now=_Time.clock[0], validated=True),
            'E_TRAV_LIVE_BLOCKED')
        self.assertEqual(bridge.live_path_error(
            view, evaluation, [(.45, .45, .0), (1.55, .45, .0)], .1,
            view_index=index, now=_Time.clock[0], validated=True, radius=.363593),
            'E_TRAV_LIVE_BLOCKED')

    @staticmethod
    def _view_traversability(view):
        return {'schema': view.get('schema'), 'view_id': view.get('view_id'),
                'content_sha256': view.get('content_sha256'),
                'capability_version': (view.get('capability') or {}).get('capability_version')}

    def _live_eval(self, live):
        from navigation_traversability import live as live_mod
        return live_mod.evaluate_live(self.view, live, now=_Time.clock[0],
                                      validated=True)

    def test_live_ros_time_expiry_rechecked_on_command_cache_hit(self):
        ros = self._start_bridge()
        self._fresh_inputs(ros)
        self._setup_task(ros, 1)
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')
        old = _Time.clock[0]
        try:
            _Time.clock[0] = old + 15.0
            ros.subs['/nav/local/pose'](self._pose())
            ros.subs['/cloud_registered'](self._cloud())
            ros.subs['/nav/local/localization_ok'](_Bool(True))
            ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
            self.assertEqual(self._status(ros)['reason'], 'E_TRAV_LIVE_HOLD')
            self.assertEqual(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)
        finally:
            _Time.clock[0] = old

    def test_live_wall_lease_expiry_holds_with_frozen_ros_clock(self):
        ros = self._start_bridge()
        self._fresh_inputs(ros)
        self._setup_task(ros, 1)
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')
        real_monotonic = bridge.time.monotonic
        try:
            base = time_now = real_monotonic()
            bridge.time.monotonic = lambda: time_now + 30.0
            ros.subs['/nav/local/pose'](self._pose())
            ros.subs['/cloud_registered'](self._cloud())
            ros.subs['/nav/local/localization_ok'](_Bool(True))
            ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
            self.assertEqual(self._status(ros)['reason'], 'E_TRAV_LIVE_HOLD')
            self.assertEqual(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)
        finally:
            bridge.time.monotonic = real_monotonic

    def test_stale_source_stamp_does_not_refresh_pose_freshness(self):
        ros = self._start_bridge()
        self._fresh_inputs(ros)
        self._setup_task(ros, 1)
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')
        stale_pose = self._pose()
        stale_pose.header.stamp = _Time(1.0)
        ros.subs['/nav/local/pose'](stale_pose)
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'E_LOCAL_POSE_STALE')
        self.assertEqual(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)

    def test_bad_cloud_frame_is_rejected(self):
        ros = self._start_bridge()
        self._fresh_inputs(ros)
        self._setup_task(ros, 1)
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')
        bad_frame = self._cloud()
        bad_frame.header.frame_id = 'bogus'
        ros.subs['/cloud_registered'](bad_frame)
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'E_TRAV_INPUT_STALE')
        self.assertEqual(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)

    def test_direct_startup_without_live_gate_is_refused(self):
        params = {'~traversability_view_json': str(self.view_path),
                  '~require_traversability_view': True,
                  '~require_live_terrain': False,
                  '~execution_domain': 'simulation',
                  '~traversability_profile_json': str(PROFILE),
                  '~traversability_policy_json': str(POLICY),
                  '~traversability_scenario': 'x86_sim_fixture'}
        ros, modules = _install_fake_ros({k[1:]: v for k, v in params.items()})
        saved = {name: sys.modules.get(name) for name in modules}
        sys.modules.update(modules)
        try:
            with self.assertRaises(ValueError):
                bridge.main()
        finally:
            for name, old in saved.items():
                if old is None:
                    sys.modules.pop(name, None)
                else:
                    sys.modules[name] = old

    def test_boundary_route_checks_full_route_and_clipped_slice_separately(self):
        cells = {(ix, iy) for ix in range(40) for iy in range(40)
                 if not (10 <= ix <= 29 and 10 <= iy <= 29)}
        mapping = rep.build_support_map(
            'trav_ring', .1, [0., 0., 0.],
            [{'surface_id': 'ring', 'z_reference': 0.0,
              'data_uri': 'ring://fixture',
              'footprint': {'min_x': 0., 'max_x': 4., 'min_y': 0., 'max_y': 4.},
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
        ros.subs['/nav/local/pose'](self._pose_at(.5, .5, 0.0))
        ros.subs['/cloud_registered'](self._cloud())
        ros.subs['/nav/local/localization_ok'](_Bool(True))
        ros.subs['/nav_support_map'](_String(data=self.map_payload))
        live_cells = []
        for layer in view['layers']:
            sid = layer['surface_id']
            for item in layer['cells']:
                if item.get('class') == 'passable' and item.get('passable'):
                    row = cell(sid, item['ix'], item['iy'], item.get('z_mean', 0.0))
                    row.update(item.get('geometry') or {})
                    live_cells.append(row)
        live = {'observation_id': 'live-ring', 'source': 'fixture', 'frame': 'map',
                'map_id': 'trav_ring', 'map_version': 1, 'stamp': _Time.clock[0],
                'unknown_policy': 'keep_unknown', 'validity': {'max_age_s': 10.0},
                'cells': live_cells}
        ros.subs['/nav/local/terrain_observation'](_String(data=json.dumps(live)))
        path = [(.5 + i * .1, .5, 0.0, 'ring') for i in range(31)]
        path += [(3.5, .6 + i * .1, 0.0, 'ring') for i in range(30)]
        result = {'map_id': 'trav_ring', 'map_version': 1, 'path': path,
                  'transitions': [], 'length': 6.0,
                  'traversability': self._view_traversability(view)}
        identity = self._identity(1)
        identity.update({'request_id': 'r1', 'task_id': 't1', 'mission_id': 'm1',
                         'map_id': 'trav_ring', 'created_at': 999.0})
        route = route_contract.support_reference(result, mapping, identity, revision=1)
        route['validity'] = {'valid_from': 999.0, 'valid_until': 2000.0}
        route_contract.validate_reference_route(route)
        ros.subs['/nav/local/goal_task'](
            self._goal_task(3.5, 3.5, 0.0, 1, identity=identity))
        ros.subs['/nav/local/route'](_String(data=json.dumps(route)))
        path_xyz = [(p['xyz'][0], p['xyz'][1], p['xyz'][2]) for p in route['path']]
        ros.subs['/planning/bspline'](self._bspline(seq=1, points=path_xyz))
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')
        self.assertGreater(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)


    def test_snapshot_heartbeat_late_subscriber_waits_then_tracks(self):
        ros = self._start_bridge()
        self._fresh_inputs(ros)
        snapshot = self._snapshot_message()
        stamp = _Time.clock[0]
        ros.subs['/nav_support_map'](_String(data=self.map_payload))
        ros.subs['/nav/local/goal_task'](self._goal_task(1.55, .45, 0.0, 1))
        ros.subs['/nav/local/terrain_observation'](
            _String(data=json.dumps(self._heartbeat_message(snapshot, stamp, 1))))
        ros.subs['/nav/local/route'](_String(data=json.dumps(self._route(1))))
        ros.subs['/planning/bspline'](self._bspline(seq=1))
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'E_TRAV_LIVE_HOLD')
        self.assertEqual(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)
        ros.subs['/nav/local/terrain_observation_snapshot'](
            _String(data=json.dumps(snapshot)))
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')
        self.assertGreater(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)

    def test_heartbeat_does_not_renew_cloud_freshness_or_1s_gate(self):
        ros = self._start_bridge()
        self._fresh_inputs(ros)
        snapshot = self._setup_snapshot_task(ros, 1)
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')
        old_time = _Time.clock[0]
        try:
            _Time.clock[0] = old_time + 1.2
            ros.subs['/nav/local/pose'](self._pose())
            ros.subs['/nav/local/localization_ok'](_Bool(True))
            ros.subs['/nav/local/terrain_observation'](_String(data=json.dumps(
                self._heartbeat_message(snapshot, _Time.clock[0], 2))))
            ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
            self.assertEqual(self._status(ros)['reason'], 'E_TRAV_INPUT_STALE')
            self.assertEqual(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)
        finally:
            _Time.clock[0] = old_time

    def test_stale_replay_heartbeat_ignored_and_version_mismatch_holds(self):
        ros = self._start_bridge()
        self._fresh_inputs(ros)
        snapshot = self._setup_snapshot_task(ros, 1)
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')
        stamp = _Time.clock[0]
        ros.subs['/nav/local/terrain_observation'](_String(data=json.dumps(
            self._heartbeat_message(snapshot, stamp + 0.05, 2))))
        ros.subs['/nav/local/terrain_observation'](_String(data=json.dumps(
            self._heartbeat_message(snapshot, stamp, 1))))
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')
        bad = self._heartbeat_message(snapshot, stamp + 0.1, 3)
        bad['snapshot_version'] = 99
        ros.subs['/nav/local/terrain_observation'](_String(data=json.dumps(bad)))
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'E_TRAV_LIVE_HOLD')
        self.assertEqual(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)

    def test_heartbeat_fault_holds_on_cached_command(self):
        ros = self._start_bridge()
        self._fresh_inputs(ros)
        snapshot = self._setup_snapshot_task(ros, 1)
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')
        stamp = _Time.clock[0]
        faulted = self._heartbeat_message(
            snapshot, stamp + 0.05, 2,
            fault={'clock_regressed': True, 'fault_reason': 'clock_rollback'})
        ros.subs['/nav/local/terrain_observation'](_String(data=json.dumps(faulted)))
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'E_TRAV_LIVE_HOLD')
        self.assertEqual(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)

    def test_single_cell_snapshot_change_blocks_old_geometry_reuse(self):
        ros = self._start_bridge()
        self._fresh_inputs(ros)
        snapshot = self._setup_snapshot_task(ros, 1)
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')
        stamp = _Time.clock[0]
        changed = self._snapshot_message(version=2, unknown={('floor', 4, 4)})
        ros.subs['/nav/local/terrain_observation_snapshot'](
            _String(data=json.dumps(changed)))
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'E_TRAV_LIVE_HOLD')
        self.assertEqual(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)
        ros.subs['/nav/local/terrain_observation'](_String(data=json.dumps(
            self._heartbeat_message(changed, stamp + 0.05, 2))))
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertTrue(self._status(ros)['stop'])
        self.assertTrue(self._status(ros)['reason'].startswith('E_TRAV_LIVE'))
        self.assertEqual(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)
        old = self._heartbeat_message(snapshot, stamp + 0.1, 3)
        ros.subs['/nav/local/terrain_observation'](_String(data=json.dumps(old)))
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)


    def _obstacle_fixture(self):
        cells = {(ix, iy) for ix in range(20) for iy in range(20)}
        mapping = rep.build_support_map(
            'trav_map', .1, [0., 0., 0.],
            [{'surface_id': 'floor', 'z_reference': 0.0,
              'data_uri': 'floor://fixture',
              'footprint': {'min_x': 0., 'max_x': 2., 'min_y': 0., 'max_y': 2.},
              'cells': cells, 'edges': []}],
            None, {'uri': 'fixture://trav_map', 'sha256': 'a' * 64},
            obstacles=[{'obstacle_id': 'box', 'min': [0.95, 0.25, 0.0],
                        'max': [1.05, 0.35, 1.0]}])
        obs_cells = [cell('floor', ix, iy, 0.0) for ix, iy in sorted(cells)]
        obs = {'observation_id': 'obs-flat', 'source': 'fixture', 'frame': 'map',
               'map_id': 'trav_map', 'map_version': 1, 'stamp': 999.0,
               'unknown_policy': 'keep_unknown',
               'validity': {'max_age_s': 100000.0}, 'cells': obs_cells}
        self.mapping = mapping
        self.view = map_v1.compile_view(mapping, obs, PROFILE, POLICY,
                                        scenario='x86_sim_fixture', now=1000.0)
        self.view_path.write_bytes(map_v1.canonical_bytes(self.view))
        self.map_payload = json.dumps(self.mapping, separators=(',', ':'))
        sweep = bridge.view_sweep_radius(self.view)
        result = support_planner.plan(
            mapping, (.45, .45, 0.0), (1.55, .45, 0.0),
            robot_radius_m=sweep, robot_height_m=.436,
            traversability_map=self.view)
        route = route_contract.support_reference(
            result, mapping, self._identity(1), revision=1)
        route['validity'] = {'valid_from': 999.0, 'valid_until': 2000.0}
        route_contract.validate_reference_route(route)
        return route

    def _obstacle_task(self, bspline_points):
        route = self._obstacle_fixture()
        ros = self._start_bridge()
        self._fresh_inputs(ros)
        ros.subs['/nav_support_map'](_String(data=self.map_payload))
        ros.subs['/nav/local/goal_task'](self._goal_task(1.55, .45, 0.0, 1))
        snapshot = self._snapshot_message()
        self._send_live_protocol(ros, snapshot, _Time.clock[0], 1)
        ros.subs['/nav/local/route'](_String(data=json.dumps(route)))
        ros.subs['/planning/bspline'](
            self._bspline(points=bspline_points, seq=1))
        command = self._cmd(0.)
        command.linear.y = .2
        ros.subs['/scan_local/cmd_vel'](command)
        return ros

    def _stair_fixture(self):
        """Four-layer stair corridor with wide steps for the body sweep."""
        specs = (
            ('upper_floor', .33, range(0, 10)),
            ('step02', .22, range(10, 20)),
            ('step01', .11, range(20, 30)),
            ('floor', 0.0, range(30, 40)),
        )
        neighbors = {
            'upper_floor': ('step02',),
            'step02': ('upper_floor', 'step01'),
            'step01': ('step02', 'floor'),
            'floor': ('step01',),
        }
        surfaces = []
        obs_cells = []
        for sid, z, xs in specs:
            cells = {(x, y) for x in xs for y in range(4, 16)}
            edges = [{'to': other, 'kind': 'step', 'max_step_height_m': .12,
                      'bidirectional': True} for other in neighbors[sid]]
            surfaces.append({
                'surface_id': sid, 'z_reference': z,
                'data_uri': sid + '://fixture',
                'footprint': {'min_x': 0., 'max_x': 4., 'min_y': .4, 'max_y': 1.6},
                'cells': cells, 'edges': edges,
            })
            obs_cells.extend(cell(sid, ix, iy, z) for ix, iy in sorted(cells))
        mapping = rep.build_support_map(
            'trav_map', .1, [0., 0., 0.], surfaces, None,
            {'uri': 'fixture://trav_stairs', 'sha256': 'a' * 64})
        obs = {'observation_id': 'obs-stairs', 'source': 'fixture', 'frame': 'map',
               'map_id': 'trav_map', 'map_version': 1, 'stamp': 999.0,
               'unknown_policy': 'keep_unknown',
               'validity': {'max_age_s': 100000.0}, 'cells': obs_cells}
        view = map_v1.compile_view(mapping, obs, PROFILE, POLICY,
                                   scenario='x86_sim_fixture', now=1000.0)
        self.mapping, self.view = mapping, view
        self.view_path = Path(self.tmp.name) / 'view_stairs.json'
        self.view_path.write_bytes(map_v1.canonical_bytes(view))
        self.map_payload = json.dumps(mapping, separators=(',', ':'))

    def _stair_route(self, start, goal, identity):
        result = support_planner.plan(
            self.mapping, start, goal,
            robot_radius_m=bridge.view_sweep_radius(self.view),
            robot_height_m=bridge.view_body_height(self.view),
            traversability_map=self.view)
        route = route_contract.support_reference(
            result, self.mapping, identity, revision=1)
        route['validity'] = {'valid_from': 999.0, 'valid_until': 2000.0}
        route_contract.validate_reference_route(route)
        return route, result

    def test_short_corner_reference_accepts_detour_bspline(self):
        detour = [(.45, .45, 0.0), (.45, 1.2, 0.0),
                  (1.55, 1.2, 0.0), (1.55, .45, 0.0)]
        ros = self._obstacle_task(detour)
        status = self._status(ros)
        self.assertFalse(status['stop'])
        self.assertEqual(status['reason'], 'track')
        self.assertGreater(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.y, 0.0)
        # A command towards the box would consume the lateral margin.
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'E_TRAV_VIEW_BLOCKED')
        self.assertEqual(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.)

    def test_cut_corner_straight_bspline_blocked_by_static_obstacle(self):
        straight = [(.45, .45, 0.0), (1.0, .45, 0.0), (1.55, .45, 0.0)]
        ros = self._obstacle_task(straight)
        status = self._status(ros)
        self.assertTrue(status['stop'])
        self.assertEqual(status['reason'], 'E_TRAV_VIEW_BLOCKED')
        self.assertEqual(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)

    def test_stair_bspline_and_command_use_route_support_projection(self):
        self._stair_fixture()
        start, goal = (3.05, 1.13, 0.0), (.45, 1.05, .33)
        identity = self._identity(1)
        route, result = self._stair_route(start, goal, identity)
        ros = self._start_bridge()
        self._fresh_inputs(ros)
        ros.subs['/nav/local/pose'](self._pose_at(*start))
        ros.subs['/nav_support_map'](_String(data=self.map_payload))
        ros.subs['/nav/local/goal_task'](
            self._goal_task(.45, 1.05, .33, 1, identity=identity))
        snapshot = self._snapshot_message()
        self._send_live_protocol(ros, snapshot, _Time.clock[0], 1)
        ros.subs['/nav/local/route'](_String(data=json.dumps(route)))

        body_height = math.ceil(bridge.view_body_height(self.view) * 100.0) / 100.0
        stair_points = [(p[0], p[1], p[2] + body_height) for p in result['path']]
        ros.subs['/planning/bspline'](
            self._bspline(seq=1, points=stair_points))
        raw_prediction = [start, (start[0] - .07, start[1] - .07, start[2])]
        self.assertEqual(bridge.view_path_error(
            self.view, raw_prediction, self.mapping['resolution'],
            radius=bridge.view_sweep_radius(self.view)), 'E_TRAV_VIEW_BLOCKED')

        command = self._cmd(-.14)
        command.linear.y = -.14
        ros.subs['/scan_local/cmd_vel'](command)
        status = self._status(ros)
        self.assertFalse(status['stop'])
        self.assertEqual(status['reason'], 'track')
        self.assertLess(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)
        self.assertLess(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.y, 0.0)

        cut = [(p[0], 1.35 if 6 <= index <= 18 else p[1], p[2] + body_height)
               for index, p in enumerate(result['path'])]
        ros.subs['/planning/bspline'](self._bspline(seq=1, points=cut))
        ros.subs['/scan_local/cmd_vel'](command)
        status = self._status(ros)
        self.assertTrue(status['stop'])
        self.assertEqual(status['reason'], 'E_TRAV_VIEW_BLOCKED')
        self.assertEqual(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)

    def test_two_floor_stair_portal_projection_uses_view_cells(self):
        scene = ROOT / 'subprojects/simulation/ws/src/gazebo_sim/scenarios/two_floor_nav'
        mapping = json.loads((scene / 'maps/open.json').read_bytes())
        view = map_v1.load_view(scene / 'maps/traversability/open.x86_sim.v1.json')
        index = map_v1.ViewIndex(view)
        start, goal = (6.57, 3.64, 0.0), (-5.96, 2.8, 1.1)
        result = support_planner.plan(
            mapping, start, goal, budget=50000, robot_radius_m=.35,
            robot_height_m=.5, min_clearance_m=.55, traversability_map=view)
        route = result['path']
        radius = bridge.view_sweep_radius(view)

        for pose, target in (
                ((4.07, 2.02, 0.0), (4.0, 1.95, 0.0)),
                ((4.03, 1.95, 0.0), (3.96, 1.88, 0.0))):
            command = bridge.project_command_path(
                view, route, pose, goal, [pose, target], .2, view_index=index)
            self.assertTrue(command)
            self.assertIsNone(bridge.view_path_error(
                view, command, .2, radius=radius, view_index=index))
            for first, second in zip(command, command[1:]):
                if first[3] == second[3]:
                    continue
                self.assertNotEqual(
                    (int(math.floor(first[0] / .2 + 1e-9)),
                     int(math.floor(first[1] / .2 + 1e-9))),
                    (int(math.floor(second[0] / .2 + 1e-9)),
                     int(math.floor(second[1] / .2 + 1e-9))))

        spline = self._bspline(points=[
            (x, y, z + .44) for x, y, z, _sid in route])
        samples = bridge.sample_bspline_xyz(spline)
        route_slice = bridge.reference_route_slice(route, start, goal)
        projected = bridge.project_points_to_route(
            view, route_slice, samples, .2, view_index=index)
        self.assertTrue(projected)
        self.assertIsNone(bridge.view_path_error(
            view, projected, .2, radius=radius, view_index=index))

        # The carrier can advance past the first samples of a still-published
        # B-spline.  Projection must anchor at the spline start instead of
        # slicing from the newer pose on step01.
        moving_pose = (3.979, 1.956, .11)
        covering = bridge.bspline_route_slice(
            route, samples, moving_pose, goal, bridge.view_body_height(view))
        self.assertEqual(covering[0][3], 'ground_floor')
        projected = bridge.project_points_to_route(
            view, covering, samples, .2, view_index=index)
        self.assertTrue(projected)
        self.assertIsNone(bridge.view_path_error(
            view, projected, .2, radius=radius, view_index=index))

        # A command close to the stair edge may cross a declared portal into
        # the neighbouring passable surface even though the global route stays
        # on ground_floor.  Projection must follow the view portal and keep the
        # directed static/live edge checks.
        ground_start, ground_goal = (6.57, 3.64, 0.0), (-0.16, -1.98, 0.0)
        ground_route = support_planner.plan(
            mapping, ground_start, ground_goal, budget=50000, robot_radius_m=.35,
            robot_height_m=.5, min_clearance_m=.55,
            traversability_map=view)['path']
        pose, target = (4.045, 1.412, 0.0), (3.989, 1.312, 0.0)
        command = bridge.project_command_path(
            view, ground_route, pose, ground_goal, [pose, target], .2,
            view_index=index)
        self.assertIn('step01', {point[3] for point in command})
        self.assertIsNone(bridge.view_path_error(
            view, command, .2, radius=radius, view_index=index))
        live_cells = []
        for layer in view['layers']:
            sid = layer['surface_id']
            for item in layer['cells']:
                if item.get('class') != 'passable' or not item.get('passable'):
                    continue
                row = cell(sid, item['ix'], item['iy'], item.get('z_mean', 0.0))
                row.update(item.get('geometry') or {})
                live_cells.append(row)
        observation = {
            'observation_id': 'live-two-floor', 'source': 'fixture', 'frame': 'map',
            'map_id': 'two_floor_nav', 'map_version': 1, 'stamp': 1000.0,
            'unknown_policy': 'keep_unknown', 'validity': {'max_age_s': 10.0},
            'cells': live_cells,
        }
        evaluation = live.evaluate_live(view, observation, now=1000.0,
                                        validated=True)
        self.assertIsNone(bridge.live_path_error(
            view, evaluation, command, .2, view_index=index, now=1000.0,
            validated=True, radius=radius))
        portal_start, portal_goal = (1.04, -2.11, 0.0), (-1.32, 3.75, 0.0)
        portal_route = support_planner.plan(
            mapping, portal_start, portal_goal, budget=50000,
            robot_radius_m=.35, robot_height_m=.5, min_clearance_m=.55,
            traversability_map=view)['path']
        for boundary_pose in ((3.7898, .0216, 0.0), (3.7898, .0216, .11)):
            boundary_slice = bridge.reference_route_slice(
                portal_route, boundary_pose, portal_goal, view=view,
                resolution=.2, view_index=index)
            self.assertEqual(boundary_slice[0][3], 'step01')
            self.assertIsNone(bridge.view_path_error(
                view, boundary_slice, .2, radius=radius, view_index=index))
            self.assertIsNone(bridge.live_path_error(
                view, evaluation, boundary_slice, .2, view_index=index,
                now=1000.0, validated=True, radius=radius))
        anticipation = bridge.reference_route_slice(
            portal_route, (3.696, -.20, 0.0), portal_goal, view=view,
            resolution=.2, view_index=index)
        self.assertIsNone(bridge.bspline_support_height_error(
            view, anticipation,
            [(3.696, -.20, .436), (3.696, -.044, .548),
             (3.696, -.021, .562), (3.696, .02, .55)]))
        self.assertEqual(bridge.bspline_support_height_error(
            view, anticipation, [(3.696, -.20, 1.0)]),
            'E_LOCAL_ACTUAL_SUPPORT')

    def test_publish_trajectory_uses_actual_bspline_and_keeps_reference(self):
        ros = self._start_bridge()
        self._fresh_inputs(ros)
        snapshot = self._snapshot_message()
        ros.subs['/nav_support_map'](_String(data=self.map_payload))
        ros.subs['/nav/local/goal_task'](self._goal_task(1.55, .45, 0.0, 1))
        self._send_live_protocol(ros, snapshot, _Time.clock[0], 1)
        route = self._route(1)
        ros.subs['/nav/local/route'](_String(data=json.dumps(route)))
        self.assertEqual(ros.pubs['/nav/local/trajectory'].msgs, [])
        bspline_points = [(.45, .45, 0.0), (.80, .58, 0.0),
                          (1.20, .58, 0.0), (1.55, .45, 0.0)]
        ros.subs['/planning/bspline'](self._bspline(points=bspline_points, seq=1))
        payloads = [json.loads(m.data) for m in ros.pubs['/nav/local/trajectory'].msgs]
        self.assertEqual(len(payloads), 1)
        payload = payloads[0]
        self.assertEqual(payload['trajectory_kind'], 'actual_bspline')
        self.assertEqual(len(payload['trajectory']), 120)
        reference = payload['reference_path']
        route_xy = [[p['xyz'][0], p['xyz'][1], p['xyz'][2]] for p in route['path']]
        self.assertEqual(reference, route_xy)
        self.assertNotEqual([[p[0], p[1], p[2]] for p in payload['trajectory']],
                            reference)
        self.assertEqual(payload['route_identity'], route['identity'])
        self.assertEqual(payload['identity'], route['identity'])
        self.assertEqual(payload['route_id'], route.get('route_id'))
        self.assertEqual(payload['traj_id'], 1)
        self.assertEqual(payload['order'], 3)
        self.assertEqual(len(payload['control_points']), 4)
        self.assertEqual(len(payload['knots']), 8)
        self.assertGreater(payload['duration'], 0.0)
        self.assertLessEqual(payload['tracking_error_m'],
                             payload['tracking_error_limit_m'])
        self.assertEqual(payload['safety_gate_reason'], 'ok')
        ros.subs['/robot/scan/arrived'](_Bool(True))
        arrived = [json.loads(m.data) for m in ros.pubs['/nav/local/trajectory'].msgs][-1]
        self.assertEqual(arrived['reason'], 'arrived')
        self.assertEqual(arrived['safety_gate_reason'], 'arrived')
        self.assertEqual(arrived['trajectory_kind'], 'actual_bspline')

    def test_tracking_deviation_halts_with_zero_speed(self):
        ros = self._start_bridge()
        self._fresh_inputs(ros)
        self._setup_snapshot_task(ros, 1)
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')
        ros.subs['/nav/local/pose'](self._pose_at(1.45, 1.45, 0.0))
        ros.subs['/cloud_registered'](self._cloud())
        ros.subs['/nav/local/localization_ok'](_Bool(True))
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        status = self._status(ros)
        self.assertTrue(status['stop'])
        self.assertEqual(status['reason'], 'E_LOCAL_TRACKING_DEVIATION')
        self.assertEqual(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)

    def test_command_prediction_segment_blocks_unsafe_command(self):
        ros = self._start_bridge(command_predict_s=8.0)
        self._fresh_inputs(ros)
        self._setup_snapshot_task(ros, 1)
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        status = self._status(ros)
        self.assertTrue(status['stop'])
        self.assertEqual(status['reason'], 'E_TRAV_VIEW_BLOCKED')
        self.assertEqual(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)

    def test_actual_bspline_must_match_route_support_layer(self):
        cells = {(ix, iy) for ix in range(20) for iy in range(20)}
        mapping = rep.build_support_map(
            'trav_map', .1, [0., 0., 0.],
            [{'surface_id': 'floor', 'z_reference': 0.0,
              'data_uri': 'floor://fixture',
              'footprint': {'min_x': 0., 'max_x': 2., 'min_y': 0., 'max_y': 2.},
              'cells': cells,
              'edges': [{'to': 'upper', 'kind': 'step',
                         'max_step_height_m': 1.0, 'bidirectional': True}]},
             {'surface_id': 'upper', 'z_reference': 1.0,
              'data_uri': 'upper://fixture',
              'footprint': {'min_x': 0., 'max_x': 2., 'min_y': 0., 'max_y': 2.},
              'cells': cells,
              'edges': [{'to': 'floor', 'kind': 'step',
                         'max_step_height_m': 1.0, 'bidirectional': True}]}],
            None, {'uri': 'fixture://trav_map', 'sha256': 'a' * 64})
        obs_cells = []
        for sid, z in (('floor', 0.0), ('upper', 1.0)):
            obs_cells.extend(cell(sid, ix, iy, z) for ix, iy in sorted(cells))
        obs = {'observation_id': 'obs-flat', 'source': 'fixture', 'frame': 'map',
               'map_id': 'trav_map', 'map_version': 1, 'stamp': 999.0,
               'unknown_policy': 'keep_unknown',
               'validity': {'max_age_s': 100000.0}, 'cells': obs_cells}
        self.mapping = mapping
        self.view = map_v1.compile_view(mapping, obs, PROFILE, POLICY,
                                        scenario='x86_sim_fixture', now=1000.0)
        self.view_path.write_bytes(map_v1.canonical_bytes(self.view))
        self.map_payload = json.dumps(self.mapping, separators=(',', ':'))
        ros = self._start_bridge()
        self._fresh_inputs(ros)
        self._setup_snapshot_task(ros, 1)
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')
        wrong = [(.45, .45, 1.0), (1.0, .45, 1.0), (1.55, .45, 1.0)]
        ros.subs['/planning/bspline'](self._bspline(points=wrong, seq=1))
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        status = self._status(ros)
        self.assertTrue(status['stop'])
        self.assertEqual(status['reason'], 'E_LOCAL_ACTUAL_SUPPORT')
        self.assertEqual(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)

    def test_actual_bspline_rejects_next_lifted_layer_height_on_flat_route(self):
        ros = self._start_bridge()
        self._fresh_inputs(ros)
        self._setup_snapshot_task(ros, 1)
        wrong_z = math.ceil(bridge.view_body_height(self.view) * 100.0) / 100.0 + .11
        wrong = [(.45, .45, wrong_z), (1.0, .45, wrong_z), (1.55, .45, wrong_z)]
        ros.subs['/planning/bspline'](self._bspline(points=wrong, seq=1))
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        status = self._status(ros)
        self.assertTrue(status['stop'])
        self.assertEqual(status['reason'], 'E_LOCAL_ACTUAL_SUPPORT')
        self.assertEqual(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)

    def test_route_revision_invalidates_actual_bspline_cache(self):
        ros = self._start_bridge()
        self._fresh_inputs(ros)
        self._setup_snapshot_task(ros, 1)
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')

        revised = self._route(1, revision=2)
        ros.subs['/nav/local/route'](_String(data=json.dumps(revised)))
        self.assertEqual(self._status(ros)['reason'], 'track')
        calls = {'view': 0, 'live': 0}
        original_view = bridge.view_path_error
        original_live = bridge.live_path_error

        def counted_view(*args, **kwargs):
            calls['view'] += 1
            return original_view(*args, **kwargs)

        def counted_live(*args, **kwargs):
            calls['live'] += 1
            return original_live(*args, **kwargs)

        bridge.view_path_error = counted_view
        bridge.live_path_error = counted_live
        try:
            ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        finally:
            bridge.view_path_error = original_view
            bridge.live_path_error = original_live
        self.assertEqual(self._status(ros)['reason'], 'track')
        self.assertGreaterEqual(calls['view'], 1)
        self.assertGreaterEqual(calls['live'], 1)

    def test_bspline_update_does_not_rescan_route_or_slice(self):
        ros = self._start_bridge()
        self._fresh_inputs(ros)
        self._setup_snapshot_task(ros, 1)
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')
        calls = []
        original_live = bridge.live_path_error
        original_view = bridge.view_path_error

        def wrap_live(*args, **kwargs):
            calls.append(('live', args[2]))
            return original_live(*args, **kwargs)

        def wrap_view(*args, **kwargs):
            calls.append(('view', args[1]))
            return original_view(*args, **kwargs)

        bridge.live_path_error = wrap_live
        bridge.view_path_error = wrap_view
        try:
            points = [(.45, .45, 0.0), (1.0, .47, 0.0), (1.55, .45, 0.0)]
            ros.subs['/planning/bspline'](self._bspline(seq=2, points=points))
            ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        finally:
            bridge.live_path_error = original_live
            bridge.view_path_error = original_view
        self.assertEqual(self._status(ros)['reason'], 'track')
        self.assertEqual(len(calls), 2)
        self.assertEqual({kind for kind, _ in calls}, {'live', 'view'})

    def test_same_half_meter_bucket_grid_cross_rechecks_slice(self):
        ros = self._start_bridge()
        self._fresh_inputs(ros)
        self._setup_snapshot_task(ros, 1)
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')
        calls = []
        original_live = bridge.live_path_error
        original_view = bridge.view_path_error

        def wrap_live(*args, **kwargs):
            calls.append(args[2])
            return original_live(*args, **kwargs)

        def wrap_view(*args, **kwargs):
            calls.append(args[1])
            return original_view(*args, **kwargs)

        bridge.live_path_error = wrap_live
        bridge.view_path_error = wrap_view
        try:
            ros.subs['/nav/local/pose'](self._pose_at(.51, .45, 0.0))
            ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        finally:
            bridge.live_path_error = original_live
            bridge.view_path_error = original_view
        self.assertEqual(self._status(ros)['reason'], 'track')
        self.assertGreaterEqual(len(calls), 1)

    def test_cache_digests_use_geometry_not_object_identity(self):
        points = [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0)]
        first = bridge._route_geometry_digest(points, self.view)
        second = bridge._route_geometry_digest([tuple(p) for p in points], self.view)
        self.assertEqual(first, second)
        changed = bridge._route_geometry_digest(
            [(0.0, 0.0, 0.0), (1.01, 0.0, 0.0)], self.view)
        self.assertNotEqual(first, changed)
        slices = [[(0.0, 0.0, 0.0), (0.5, 0.0, 0.0)]]
        self.assertEqual(bridge._slice_geometry_digest(slices, self.view),
                         bridge._slice_geometry_digest(
                             [[(0.0, 0.0, 0.0), (0.5, 0.0, 0.0)]], self.view))
        self.assertNotEqual(bridge._slice_geometry_digest(slices, self.view),
                            bridge._slice_geometry_digest(
                                [[(0.0, 0.0, 0.0), (0.5, 0.1, 0.0)]], self.view))

    def test_async_live_ready_without_route_not_cancelled_by_blocked_ticks(self):
        blocking, entered, release = self._patch_slow_heartbeat()
        ros = self._start_bridge(live_compute_async=True)
        self._fresh_inputs(ros)
        ros.subs['/nav_support_map'](_String(data=self.map_payload))
        snapshot = self._snapshot_message()
        stamp = _Time.clock[0]
        ros.subs['/nav/local/terrain_observation_snapshot'](
            _String(data=json.dumps(snapshot)))
        time.sleep(0.2)
        blocking['on'] = True
        ros.subs['/nav/local/terrain_observation'](_String(data=json.dumps(
            self._heartbeat_message(snapshot, stamp, 1))))
        self.assertTrue(entered.wait(1.0))
        for _ in range(5):
            self._fresh_inputs(ros)
            ros.subs['/scan_local/cmd_vel'](self._cmd(.0))
            status = self._status(ros)
            self.assertEqual(status['reason'], 'E_TRAV_ROUTE_MISSING')
            self.assertFalse(status['live']['ready'])
            self.assertTrue(status['live']['pending'])
        blocking['on'] = False
        release.set()
        deadline = time.monotonic() + 2.0
        live = None
        while time.monotonic() < deadline:
            self._fresh_inputs(ros)
            ros.subs['/scan_local/cmd_vel'](self._cmd(.0))
            live = self._status(ros)['live']
            if live.get('ready'):
                break
            time.sleep(0.01)
        self.assertIsNotNone(live)
        self.assertTrue(live.get('ready'), live)
        self.assertEqual(live['heartbeat_seq'], 1)
        self.assertEqual(live['subreason'], 'ok')
        self.assertFalse(live['pending'])

    def test_async_live_callbacks_do_not_block_and_cancel_wins(self):
        import threading
        import time as _time
        entered = threading.Event()
        release = threading.Event()
        blocking = {'on': False}
        calls = []
        original_eval = live.evaluate_live

        def slow_eval(view, observation, now=None, validated=False):
            calls.append(now)
            if blocking['on']:
                entered.set()
                release.wait(2.0)
            return original_eval(view, observation, now=now, validated=validated)

        live.evaluate_live = slow_eval
        try:
            ros = self._start_bridge(live_compute_async=True)
            self._fresh_inputs(ros)
            snapshot = self._snapshot_message()
            stamp = _Time.clock[0]
            ros.subs['/nav_support_map'](_String(data=self.map_payload))
            ros.subs['/nav/local/goal_task'](self._goal_task(1.55, .45, 0.0, 1))
            callbacks = []
            started = _time.perf_counter()
            ros.subs['/nav/local/terrain_observation_snapshot'](
                _String(data=json.dumps(snapshot)))
            ros.subs['/nav/local/terrain_observation'](_String(data=json.dumps(
                self._heartbeat_message(snapshot, stamp, 1))))
            callbacks.append((_time.perf_counter() - started) * 1000.0)
            self.assertLess(callbacks[-1], 50.0)
            _time.sleep(0.05)
            ros.subs['/nav/local/route'](_String(data=json.dumps(self._route(1))))
            ros.subs['/planning/bspline'](self._bspline(seq=1))
            self._fresh_inputs(ros)
            ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
            self.assertEqual(self._status(ros)['reason'], 'track')
            blocking['on'] = True
            changed = self._snapshot_message(version=2, unknown={('floor', 19, 19)})
            started = _time.perf_counter()
            ros.subs['/nav/local/terrain_observation_snapshot'](
                _String(data=json.dumps(changed)))
            ros.subs['/nav/local/terrain_observation'](_String(data=json.dumps(
                self._heartbeat_message(changed, stamp + 0.05, 2))))
            callbacks.append((_time.perf_counter() - started) * 1000.0)
            self.assertTrue(entered.wait(1.0))
            ros.subs['/nav/local/terrain_observation'](_String(data=json.dumps(
                self._heartbeat_message(changed, stamp + 0.06, 3))))
            ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
            self.assertEqual(self._status(ros)['reason'], 'E_TRAV_LIVE_HOLD')
            self.assertEqual(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)
            cancel_started = _time.perf_counter()
            ros.subs['/nav/local/cancel'](_String(data='stop'))
            ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
            cancel_ms = (_time.perf_counter() - cancel_started) * 1000.0
            self.assertEqual(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)
            release.set()
            _time.sleep(0.2)
            ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
            self.assertEqual(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)
            self.assertIn(self._status(ros)['reason'], ('cancel', 'E_LOCAL_CANCELLED'))
            callbacks.sort()
            p95 = callbacks[min(len(callbacks) - 1, int(0.95 * len(callbacks)))]
            p99 = callbacks[-1]
            print('async_live_callback_ms=%.3f p95_ms=%.3f p99_ms=%.3f cancel_ms=%.3f eval_calls=%d'
                  % (callbacks[0], p95, p99, cancel_ms, len(calls)))
        finally:
            release.set()
            live.evaluate_live = original_eval

    def _patch_slow_heartbeat(self):
        import threading
        entered = threading.Event()
        release = threading.Event()
        blocking = {'on': False}
        original = live.LiveObservationFeed.on_heartbeat

        def slow_heartbeat(feed, raw, now):
            if blocking['on']:
                entered.set()
                release.wait(2.0)
            return original(feed, raw, now)

        live.LiveObservationFeed.on_heartbeat = slow_heartbeat

        def restore():
            release.set()
            live.LiveObservationFeed.on_heartbeat = original

        self.addCleanup(restore)
        return blocking, entered, release

    def _async_start_track(self):
        ros = self._start_bridge(live_compute_async=True)
        self._fresh_inputs(ros)
        snapshot = self._snapshot_message()
        stamp = _Time.clock[0]
        ros.subs['/nav_support_map'](_String(data=self.map_payload))
        ros.subs['/nav/local/goal_task'](self._goal_task(1.55, .45, 0.0, 1))
        ros.subs['/nav/local/terrain_observation_snapshot'](
            _String(data=json.dumps(snapshot)))
        ros.subs['/nav/local/terrain_observation'](_String(data=json.dumps(
            self._heartbeat_message(snapshot, stamp, 1))))
        time.sleep(0.2)
        ros.subs['/nav/local/route'](_String(data=json.dumps(self._route(1))))
        ros.subs['/planning/bspline'](self._bspline(seq=1))
        self._fresh_inputs(ros)
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')
        self.assertGreater(ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)
        return ros, snapshot, stamp

    def test_async_same_geometry_heartbeat_pending_does_not_latch_stop(self):
        blocking, entered, release = self._patch_slow_heartbeat()
        ros, snapshot, stamp = self._async_start_track()
        blocking['on'] = True
        ros.subs['/nav/local/terrain_observation'](_String(data=json.dumps(
            self._heartbeat_message(snapshot, stamp + 0.05, 2))))
        self.assertTrue(entered.wait(1.0))
        for _ in range(3):
            self._fresh_inputs(ros)
            ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
            status = self._status(ros)
            self.assertEqual(status['reason'], 'E_TRAV_LIVE_HOLD')
            self.assertTrue(status['stop'])
            self.assertEqual(
                ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)
        blocking['on'] = False
        release.set()
        deadline = time.monotonic() + 2.0
        recovered = False
        while time.monotonic() < deadline:
            self._fresh_inputs(ros)
            ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
            if (self._status(ros)['reason'] == 'track'
                    and ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x > 0.0):
                recovered = True
                break
            time.sleep(0.01)
        self.assertTrue(recovered, self._status(ros))
        self.assertFalse(self._status(ros)['stop'])

    def test_async_pending_fault_heartbeat_still_latches_hold(self):
        blocking, entered, release = self._patch_slow_heartbeat()
        ros, snapshot, stamp = self._async_start_track()
        blocking['on'] = True
        faulted = self._heartbeat_message(
            snapshot, stamp + 0.05, 2,
            fault={'clock_regressed': True, 'fault_reason': 'clock_rollback'})
        ros.subs['/nav/local/terrain_observation'](_String(data=json.dumps(faulted)))
        self.assertTrue(entered.wait(1.0))
        self._fresh_inputs(ros)
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'E_TRAV_LIVE_HOLD')
        self.assertEqual(
            ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)
        blocking['on'] = False
        release.set()
        time.sleep(0.15)
        ros.subs['/nav/local/terrain_observation'](_String(data=json.dumps(
            self._heartbeat_message(snapshot, stamp + 0.10, 3))))
        time.sleep(0.15)
        self._fresh_inputs(ros)
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'E_TRAV_LIVE_HOLD')
        self.assertTrue(self._status(ros)['stop'])
        self.assertEqual(
            ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)

    def test_async_route_during_pending_holds_until_next_heartbeat(self):
        blocking, entered, release = self._patch_slow_heartbeat()
        ros = self._start_bridge(live_compute_async=True)
        self._fresh_inputs(ros)
        snapshot = self._snapshot_message()
        stamp = _Time.clock[0]
        ros.subs['/nav_support_map'](_String(data=self.map_payload))
        ros.subs['/nav/local/goal_task'](self._goal_task(1.55, .45, 0.0, 1))
        ros.subs['/nav/local/terrain_observation_snapshot'](
            _String(data=json.dumps(snapshot)))
        ros.subs['/nav/local/terrain_observation'](_String(data=json.dumps(
            self._heartbeat_message(snapshot, stamp, 1))))
        time.sleep(0.2)
        blocking['on'] = True
        ros.subs['/nav/local/terrain_observation'](_String(data=json.dumps(
            self._heartbeat_message(snapshot, stamp + 0.05, 2))))
        self.assertTrue(entered.wait(1.0))
        ros.subs['/nav/local/route'](_String(data=json.dumps(self._route(1))))
        ros.subs['/planning/bspline'](self._bspline(seq=1))
        self.assertEqual(self._status(ros)['reason'], 'E_TRAV_LIVE_HOLD')
        self.assertTrue(self._status(ros)['stop'])
        self._fresh_inputs(ros)
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'E_TRAV_LIVE_HOLD')
        self.assertEqual(
            ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)
        blocking['on'] = False
        release.set()
        time.sleep(0.15)
        self._fresh_inputs(ros)
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'E_TRAV_LIVE_HOLD')
        self.assertEqual(
            ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x, 0.0)
        ros.subs['/nav/local/terrain_observation'](_String(data=json.dumps(
            self._heartbeat_message(snapshot, stamp + 0.10, 3))))
        deadline = time.monotonic() + 2.0
        recovered = False
        while time.monotonic() < deadline:
            self._fresh_inputs(ros)
            ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
            if (self._status(ros)['reason'] == 'track'
                    and ros.pubs['/nav/local/cmd_vel_3d'].msgs[-1].twist.linear.x > 0.0):
                recovered = True
                break
            time.sleep(0.01)
        self.assertTrue(recovered, self._status(ros))

    def test_6000_cells_100_heartbeats_do_not_rescan_route_or_bspline(self):
        cells = {(ix, iy) for ix in range(100) for iy in range(60)}
        mapping = rep.build_support_map(
            'trav_map', .1, [0., 0., 0.],
            [{'surface_id': 'floor', 'z_reference': 0.0,
              'data_uri': 'floor://big',
              'footprint': {'min_x': 0., 'max_x': 10., 'min_y': 0., 'max_y': 6.},
              'cells': cells, 'edges': []}],
            None, {'uri': 'fixture://trav_map', 'sha256': 'a' * 64})
        obs_cells = [cell('floor', ix, iy, 0.0) for ix, iy in sorted(cells)]
        obs = {'observation_id': 'obs-flat', 'source': 'fixture', 'frame': 'map',
               'map_id': 'trav_map', 'map_version': 1, 'stamp': 999.0,
               'unknown_policy': 'keep_unknown',
               'validity': {'max_age_s': 100000.0}, 'cells': obs_cells}
        self.mapping = mapping
        self.view = map_v1.compile_view(mapping, obs, PROFILE, POLICY,
                                        scenario='x86_sim_fixture', now=1000.0)
        self.view_path = Path(self.tmp.name) / 'view_big.json'
        self.view_path.write_bytes(map_v1.canonical_bytes(self.view))
        self.map_payload = json.dumps(self.mapping, separators=(',', ':'))
        ros = self._start_bridge()
        self._fresh_inputs(ros)
        snapshot = self._snapshot_message()
        self.assertEqual(len(snapshot['cells']), 6000)
        stamp = _Time.clock[0]
        ros.subs['/nav_support_map'](_String(data=self.map_payload))
        ros.subs['/nav/local/goal_task'](self._goal_task(5.45, .45, 0.0, 1))
        route = self._route(1, goal=(5.45, .45, 0.0))
        ros.subs['/nav/local/route'](_String(data=json.dumps(route)))
        path_xyz = [(p['xyz'][0], p['xyz'][1], p['xyz'][2]) for p in route['path']]
        bspline_points = [path_xyz[0], path_xyz[len(path_xyz) // 2], path_xyz[-1]]
        ros.subs['/planning/bspline'](self._bspline(seq=1, points=bspline_points))
        # Building 6000 cells and routing can outlast the 1 s wall freshness
        # lease. Refresh real inputs before live evaluation so this test
        # measures cache reuse, not an expiry latch during fixture setup.
        self._fresh_inputs(ros)
        self._send_live_protocol(ros, snapshot, stamp, 1)
        self._fresh_inputs(ros)
        ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
        self.assertEqual(self._status(ros)['reason'], 'track')
        calls = {'evaluate': 0, 'live_path': 0, 'view_path': 0}
        original_eval = live.evaluate_live
        original_live_path = bridge.live_path_error
        original_view_path = bridge.view_path_error

        def counted_eval(*args, **kwargs):
            calls['evaluate'] += 1
            return original_eval(*args, **kwargs)

        def counted_live_path(*args, **kwargs):
            calls['live_path'] += 1
            return original_live_path(*args, **kwargs)

        def counted_view_path(*args, **kwargs):
            calls['view_path'] += 1
            return original_view_path(*args, **kwargs)

        live.evaluate_live = counted_eval
        bridge.live_path_error = counted_live_path
        bridge.view_path_error = counted_view_path
        try:
            started = time.perf_counter()
            for index in range(100):
                heartbeat_stamp = stamp + (index + 1) * 0.001
                ros.subs['/nav/local/terrain_observation'](_String(data=json.dumps(
                    self._heartbeat_message(snapshot, heartbeat_stamp, index + 2))))
                self._fresh_inputs(ros)
                ros.subs['/scan_local/cmd_vel'](self._cmd(.2))
                self.assertEqual(self._status(ros)['reason'], 'track')
            elapsed = time.perf_counter() - started
        finally:
            live.evaluate_live = original_eval
            bridge.live_path_error = original_live_path
            bridge.view_path_error = original_view_path
        self.assertEqual(calls, {'evaluate': 0, 'live_path': 0, 'view_path': 0})
        print('scan_bridge_snapshot_timing cells=6000 heartbeats=100 '
              'evaluate_calls=%d route_live_calls=%d view_path_calls=%d elapsed_s=%.6f'
              % (calls['evaluate'], calls['live_path'], calls['view_path'], elapsed))



class ReferencePathRegressionTests(unittest.TestCase):
    def test_scan_reference_path_initialization_wires_global_points(self):
        root = ROOT
        fsm = (root / 'navigation/algorithms/planning/local/3d/scan_planner/plan_manage/src/scan_replan_fsm.cpp').read_text(encoding='utf-8')
        manager = (root / 'navigation/algorithms/planning/local/3d/scan_planner/plan_manage/src/planner_manager.cpp').read_text(encoding='utf-8')
        self.assertIn('planner_manager_->global_data_.getPosition(t)', fsm)
        self.assertIn('reference_points', fsm)
        self.assertIn('reboundReplan(start_pt_, start_vel_, start_acc_, local_target_pt_, local_target_vel_, (have_new_target_ || flag_use_poly_init), flag_randomPolyTraj, reference_points)', fsm)
        self.assertIn('const bool using_reference_path = !reference_points.empty()', manager)
        self.assertIn('UniformBspline::parameterizeToBspline(ts, point_set, start_end_derivatives, ctrl_pts)', manager)
        self.assertIn('constexpr double min_height_change = 0.05', fsm)
        self.assertIn('const bool height_change', fsm)
        self.assertIn('waypoints.push_back(previous_wp)', fsm)
        self.assertIn('if (first || height_change || (wp - last_wp).norm() >= min_dist)', fsm)

    def test_scan_graph_controller_lateral_speed_matches_planner(self):
        launch = (ROOT / 'navigation/robots/bringup/launch/scan_local_graph.launch'
                  ).read_text(encoding='utf-8')
        self.assertIn('<arg name="max_vel" default="0.40"/>', launch)
        self.assertIn('<param name="/scan_local/closed_loop_controller/max_vx" '
                      'value="$(arg max_vel)" type="double"/>', launch)
        self.assertIn('<param name="/scan_local/closed_loop_controller/max_vy" '
                      'value="$(arg max_vel)" type="double"/>', launch)

    def test_reference_replan_starts_from_actual_odom_pose(self):
        fsm = (ROOT / 'navigation/algorithms/planning/local/3d/scan_planner/plan_manage'
               '/src/scan_replan_fsm.cpp').read_text(encoding='utf-8')
        start = fsm.index('bool SCANReplanFSM::planFromCurrentTraj()')
        end = fsm.index('void SCANReplanFSM::setStartStateFromOdomOrCurrentTraj()', start)
        block = fsm[start:end]
        self.assertIn('start_pt_ = odom_pos_;', block)
        self.assertNotIn('start_pt_ = info->position_traj_.evaluateDeBoorT(t_cur);', block)


class LiveGeometryKeyTests(unittest.TestCase):
    def test_geometry_key_ignores_stamp_and_tracks_cells(self):
        base = {'observation_id': 'live-1', 'frame': 'map', 'map_id': 'm',
                'map_version': 1, 'unknown_policy': 'keep_unknown',
                'cells': [{'surface_id': 'g', 'ix': 0, 'iy': 0, 'passable': True}]}
        first = dict(base, stamp=10.0, validity={'max_age_s': 4.0})
        second = dict(base, stamp=11.0, validity={'max_age_s': 4.0})
        self.assertEqual(bridge._live_geometry_key(first), bridge._live_geometry_key(second))
        changed = dict(base, cells=[{'surface_id': 'g', 'ix': 1, 'iy': 0, 'passable': True}])
        self.assertNotEqual(bridge._live_geometry_key(first), bridge._live_geometry_key(changed))


if __name__ == '__main__':
    unittest.main()
