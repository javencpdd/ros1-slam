#!/usr/bin/env python3
"""Bounded initial live-evaluation pending route handling and negative controls."""
import copy
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[7]
for _path in (
        ROOT / 'navigation/algorithms/common/traversability',
        ROOT / 'navigation/algorithms/common/geometry',
        ROOT / 'navigation/algorithms/common/local_motion',
        ROOT / 'navigation/algorithms/common/trajectory_validation',
        ROOT / 'navigation/algorithms/planning/global/3d/support',
        ROOT / 'navigation/algorithms/planning/global/3d/pct',
        ROOT / 'navigation/algorithms/planning/local/3d/local_native',
        ROOT / 'navigation/robots/capability',
        ROOT / 'navigation/platform/nav_platform/src'):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

_LOCAL_NATIVE_PATH = str(ROOT / 'navigation/algorithms/planning/local/3d/local_native')
if _LOCAL_NATIVE_PATH in sys.path:
    sys.path.remove(_LOCAL_NATIVE_PATH)
sys.path.insert(0, _LOCAL_NATIVE_PATH)

from navigation_traversability import live, map_v1  # noqa: E402
from navigation_traversability.map_v1 import MapError  # noqa: E402
import local_native as native  # noqa: E402
import ros_node  # noqa: E402
import route_contract  # noqa: E402
import route_execution  # noqa: E402
import support_map as rep  # noqa: E402
import support_planner  # noqa: E402

PROFILE = ROOT / 'navigation/platform/nav_platform/configs/robot/lite3_robot_v2.json'
POLICY = ROOT / 'navigation/platform/nav_platform/configs/robot/lite3_x86_sim_policy.json'


def two_layer_map():
    return rep.build_support_map(
        'trav_map', .1, [0., 0., 0.],
        [{'surface_id': 'low', 'z_reference': 0.0, 'data_uri': 'low://fixture',
          'footprint': {'min_x': 0., 'max_x': .1, 'min_y': 0., 'max_y': .1},
          'cells': {(0, 0)},
          'edges': [{'to': 'high', 'kind': 'step', 'max_step_height_m': .12,
                     'bidirectional': True}]},
         {'surface_id': 'high', 'z_reference': 0.11, 'data_uri': 'high://fixture',
          'footprint': {'min_x': 0., 'max_x': .1, 'min_y': 0., 'max_y': .1},
          'cells': {(0, 0)},
          'edges': [{'to': 'low', 'kind': 'step', 'max_step_height_m': .12,
                     'bidirectional': True}]}],
        None, {'uri': 'fixture://trav_map', 'sha256': 'a' * 64})


def cell(sid, ix, iy, z, **extra):
    value = {'surface_id': sid, 'ix': ix, 'iy': iy, 'covered': True, 'unknown': False,
             'z_mean': z, 'z_min': z, 'z_max': z, 'step_height_m': 0.0,
             'slope_deg': 0.0, 'roughness_m': 0.0, 'overhead_clearance_m': 1.0,
             'support_width_m': 1.0}
    value.update(extra)
    return value


def live_geometry():
    return {
        'observation_id': 'live-feed', 'source': 'fixture', 'frame': 'map',
        'map_id': 'trav_map', 'map_version': 1, 'unknown_policy': 'keep_unknown',
        'tf': {'source_frame': 'map', 'target_frame': 'map'},
        'cells': [cell('low', 0, 0, 0.0, step_height_m=.11),
                  cell('high', 0, 0, .11, step_height_m=.11)],
    }


class PendingRouteTestBase(unittest.TestCase):
    def setUp(self):
        self.mapping = two_layer_map()
        obs = {'observation_id': 'obs-plan', 'source': 'fixture', 'frame': 'map',
               'map_id': 'trav_map', 'map_version': 1, 'stamp': 999.0,
               'unknown_policy': 'keep_unknown',
               'validity': {'max_age_s': 10.0},
               'cells': [cell('low', 0, 0, 0.0, step_height_m=.11),
                         cell('high', 0, 0, .11, step_height_m=.11)]}
        self.view = map_v1.compile_view(self.mapping, obs, PROFILE, POLICY,
                                        scenario='x86_sim_fixture', now=1000.0)
        self.identity = {
            'request_id': 'r1', 'mission_id': 'm1', 'task_id': 't1',
            'session_id': 's1', 'sender': '/test', 'robot_id': 'lite3',
            'capability_version': self.view['capability']['capability_version'],
            'map_id': 'trav_map', 'map_version': 1, 'goal_seq': 1,
            'execution_generation': 1, 'created_at': 1.0, 'reference_type': 'path'}
        self.route = self._route(self.identity)
        self.config = native.Config(max_step_m=.12, max_slope_deg=15.0)
        self.goals = []

    def _route(self, identity, valid_until=2000.0):
        route = route_contract.support_reference(
            support_planner.plan(self.mapping, (.05, .05, 0.0), (.05, .05, .11),
                                 traversability_map=self.view),
            self.mapping, identity)
        route.update(validity={'valid_from': 0.0, 'valid_until': valid_until})
        return route

    def _accept_goal(self, shared, xyz, meta=None):
        self.goals.append((tuple(xyz), dict(meta or {})))
        shared.update(goal=tuple(xyz), generation=shared.get('generation', 0) + 1)
        return True

    def shared(self):
        return {
            'map': self.mapping, 'map_version': 1, 'generation': 0, 'goal': None,
            'mission_id': 0, 'path_revision': 0, 'waypoint_index': 0, 'exec_gen': 0,
            'revoked_mission': -1, 'reference': None, 'last_error': 'ok',
            'route_execution': True, 'route_capability': self.route['capability'],
            'traversability_view': self.view, 'require_traversability_view': True,
            'require_live_terrain': True, 'live_pending_max_s': 5.0,
            'live_wall_at': -1e100, 'live_wall_lease': 0.0, 'live_runtime': None,
            'live_seen_ready': False, 'live_evaluation_ms': None,
            'live_evaluate_calls': None, 'live_reused': None,
            'live_last_error': None, 'live_last_error_detail': None,
            'pending_route': None, 'pending_route_at': -1e100,
            'pending_deadline': None, 'pending_live_detail': None,
            'reference_pending': False, 'reference_error_detail': None,
        }

    def hold(self, shared, reason, seen_ready=False):
        shared.update(live_evaluation={'status': 'hold', 'reason': reason},
                      live_runtime=None, live_wall_at=-1e100, live_wall_lease=0.0,
                      live_seen_ready=seen_ready, live_last_error=reason,
                      live_last_error_detail=reason)

    def apply_ready(self, shared, evaluation, heartbeat=None, snapshot=None):
        runtime = live.make_live_runtime(
            evaluation, heartbeat or {}, time.monotonic(), snapshot=snapshot)
        now_wall = time.monotonic()
        runtime['received_wall'] = now_wall
        shared.update(live_evaluation=evaluation, live_runtime=runtime,
                      live_wall_at=now_wall, live_wall_lease=10.0,
                      live_seen_ready=True, live_evaluation_ms=312.333,
                      live_evaluate_calls=1, live_reused=False,
                      live_last_error=None, live_last_error_detail=None)

    def make_feed(self):
        feed = live.LiveObservationFeed(self.view)
        snapshot = live.build_live_snapshot(
            live_geometry(), 'gen-local',
            capability_version=self.view['capability']['capability_version'],
            snapshot_version=1)
        return feed, snapshot

    def ready_evaluation(self):
        feed, snapshot = self.make_feed()
        feed.on_snapshot(snapshot)
        result = feed.on_heartbeat(live.build_live_heartbeat(
            snapshot, 1000.0, 1, validity={'max_age_s': 10.0}), 1000.5)
        return result, snapshot, feed


class PendingRouteOrderTests(PendingRouteTestBase):
    def test_heartbeat_before_snapshot_pends_then_ready_accepts(self):
        shared = self.shared()
        feed, snapshot = self.make_feed()
        heartbeat = live.build_live_heartbeat(
            snapshot, 1000.0, 1, validity={'max_age_s': 10.0})
        with self.assertRaises(MapError) as raised:
            feed.on_heartbeat(heartbeat, 1000.5)
        self.assertEqual(raised.exception.code, 'E_TRAV_LIVE_SNAPSHOT_MISSING')
        self.hold(shared, 'E_TRAV_LIVE_SNAPSHOT_MISSING')
        self.assertFalse(route_execution.accept_route(
            shared, self.route, 1000.5, self._accept_goal, self.config))
        self.assertIsNone(shared['goal'])
        self.assertTrue(shared['reference_pending'])
        self.assertEqual(shared['reference_error'], 'E_TRAV_LIVE_HOLD')
        self.assertEqual(shared['reference_error_detail'],
                         'pending:E_TRAV_LIVE_SNAPSHOT_MISSING')
        self.assertEqual(shared['pending_route']['route_id'], self.route['route_id'])
        self.assertEqual(shared['pending_deadline'], 1005.5)
        diag = route_execution.live_diagnostics(shared, now=1000.5)
        self.assertFalse(diag['ready'])
        self.assertEqual(diag['error'], 'E_TRAV_LIVE_HOLD')
        self.assertEqual(diag['subreason'], 'E_TRAV_LIVE_SNAPSHOT_MISSING')
        self.assertTrue(diag['pending'])
        self.assertFalse(diag['seen_ready'])
        # retry while still pending keeps the same bounded pending route
        self.assertIsNone(route_execution.retry_pending_route(
            shared, 1000.8, self._accept_goal, self.config))
        self.assertEqual(shared['pending_deadline'], 1005.5)
        self.assertIsNone(shared['goal'])
        # snapshot arrives, pending heartbeat evaluates ready, retry admits the route
        feed.on_snapshot(snapshot)
        pending_hb = feed.pending_heartbeat
        result = feed.on_heartbeat(pending_hb, 1000.9)
        self.assertEqual(result['evaluation']['status'], 'ready')
        self.apply_ready(shared, result['evaluation'], result['heartbeat'], snapshot)
        self.assertIsNone(route_execution.retry_pending_route(
            shared, 1000.9, self._accept_goal, self.config))
        self.assertEqual(shared['goal'], (.05, .05, 0.0))
        self.assertIsNone(shared['pending_route'])
        self.assertFalse(shared['reference_pending'])
        self.assertIsNone(shared['reference_error'])
        self.assertEqual(shared['active_route']['route_id'], self.route['route_id'])
        self.assertEqual(len(self.goals), 1)
        diag = route_execution.live_diagnostics(shared, now=1000.9)
        self.assertTrue(diag['ready'])
        self.assertEqual(diag['heartbeat_seq'], 1)
        self.assertEqual(diag['evaluation_ms'], 312.333)

    def test_snapshot_first_awaiting_heartbeat_pends_then_accepts(self):
        shared = self.shared()
        feed, snapshot = self.make_feed()
        feed.on_snapshot(snapshot)
        self.hold(shared, 'awaiting_heartbeat')
        self.assertFalse(route_execution.accept_route(
            shared, self.route, 1000.5, self._accept_goal, self.config))
        self.assertTrue(shared['reference_pending'])
        self.assertEqual(shared['reference_error_detail'], 'pending:awaiting_heartbeat')
        self.assertEqual(route_execution.live_diagnostics(shared, now=1000.5)['subreason'],
                         'awaiting_heartbeat')
        result = feed.on_heartbeat(live.build_live_heartbeat(
            snapshot, 1000.6, 1, validity={'max_age_s': 10.0}), 1000.6)
        self.apply_ready(shared, result['evaluation'], result['heartbeat'], snapshot)
        self.assertIsNone(route_execution.retry_pending_route(
            shared, 1000.6, self._accept_goal, self.config))
        self.assertEqual(shared['goal'], (.05, .05, 0.0))
        self.assertIsNone(shared['pending_route'])

    def test_route_before_any_live_evidence_pends_then_accepts(self):
        shared = self.shared()
        self.assertFalse(route_execution.accept_route(
            shared, self.route, 1000.5, self._accept_goal, self.config))
        self.assertTrue(shared['reference_pending'])
        self.assertEqual(shared['reference_error'], 'E_TRAV_LIVE_MISSING')
        self.assertEqual(shared['reference_error_detail'], 'pending:no_evaluation')
        diag = route_execution.live_diagnostics(shared, now=1000.5)
        self.assertEqual(diag['subreason'], 'no_evaluation')
        self.assertTrue(diag['pending'])
        result, snapshot, _feed = self.ready_evaluation()
        self.apply_ready(shared, result['evaluation'], result['heartbeat'], snapshot)
        self.assertIsNone(route_execution.retry_pending_route(
            shared, 1000.7, self._accept_goal, self.config))
        self.assertEqual(shared['goal'], (.05, .05, 0.0))

    def test_pending_max_s_override_is_used(self):
        shared = self.shared()
        shared['live_pending_max_s'] = 2.0
        self.hold(shared, 'awaiting_heartbeat')
        self.assertFalse(route_execution.accept_route(
            shared, self.route, 1000.5, self._accept_goal, self.config))
        self.assertEqual(shared['pending_deadline'], min(1002.5, 2000.0))
        source = Path(ros_node.__file__).read_text(encoding='utf-8')
        self.assertIn('live_pending_max_s=live_pending_max_s', source)

    def test_ros_accept_reference_keeps_pending_identity_for_stale_replacement(self):
        shared = self.shared()
        shared['require_traversability_view'] = True
        shared['require_live_terrain'] = True
        identity2 = dict(self.identity, request_id='r2', mission_id='m2',
                         task_id='t2', session_id='s2', goal_seq=2)
        new_route = self._route(identity2)
        self.hold(shared, 'awaiting_heartbeat')
        self.assertFalse(ros_node.accept_reference(
            shared, new_route, 'path', 1000.5, self.config))
        self.assertEqual(shared['pending_route']['identity']['goal_seq'], 2)
        self.assertFalse(ros_node.accept_reference(
            shared, self.route, 'path', 1001.0, self.config))
        self.assertEqual(shared['reference_error'], 'E_LOCAL_STALE_TASK_VERSION')
        self.assertIsNone(shared['pending_route'])

    def test_retry_before_live_ready_keeps_pending(self):
        shared = self.shared()
        self.hold(shared, 'awaiting_heartbeat')
        route_execution.accept_route(shared, self.route, 1000.5,
                                     self._accept_goal, self.config)
        self.assertIsNone(route_execution.retry_pending_route(
            shared, 1001.0, self._accept_goal, self.config))
        self.assertIsNotNone(shared['pending_route'])
        self.assertTrue(shared['reference_pending'])
        self.assertEqual(shared['pending_deadline'], 1005.5)
        self.assertIsNone(shared['goal'])


class PendingRouteNegativeTests(PendingRouteTestBase):
    def _pending(self, shared, now=1000.5, valid_until=2000.0):
        self.route = self._route(self.identity, valid_until=valid_until)
        shared['route_capability'] = self.route['capability']
        self.hold(shared, 'awaiting_heartbeat')
        self.assertFalse(route_execution.accept_route(
            shared, self.route, now, self._accept_goal, self.config))
        self.assertTrue(shared['reference_pending'])

    def test_pending_timeout_rejects_and_never_revives(self):
        shared = self.shared()
        self._pending(shared)
        self.assertEqual(route_execution.retry_pending_route(
            shared, 1005.6, self._accept_goal, self.config), 'E_TRAV_LIVE_HOLD')
        self.assertEqual(shared['reference_error_detail'],
                         'pending_timeout:awaiting_heartbeat')
        self.assertIsNone(shared['pending_route'])
        self.assertFalse(shared['reference_pending'])
        self.assertIsNone(shared['goal'])
        result, snapshot, _feed = self.ready_evaluation()
        self.apply_ready(shared, result['evaluation'], result['heartbeat'], snapshot)
        self.assertIsNone(route_execution.retry_pending_route(
            shared, 1005.7, self._accept_goal, self.config))
        self.assertIsNone(shared['goal'])
        self.assertEqual(self.goals, [])

    def test_pending_route_expiry_rejects_and_never_revives(self):
        shared = self.shared()
        self._pending(shared, valid_until=1003.0)
        self.assertEqual(route_execution.retry_pending_route(
            shared, 1003.1, self._accept_goal, self.config), 'E_LOCAL_REFERENCE_EXPIRED')
        self.assertEqual(shared['reference_error_detail'], 'pending_route_expired')
        self.assertIsNone(shared['pending_route'])
        result, snapshot, _feed = self.ready_evaluation()
        self.apply_ready(shared, result['evaluation'], result['heartbeat'], snapshot)
        self.assertIsNone(route_execution.retry_pending_route(
            shared, 1003.2, self._accept_goal, self.config))
        self.assertIsNone(shared['goal'])
        self.assertEqual(self.goals, [])

    def test_real_live_fault_while_pending_rejects_and_never_revives(self):
        shared = self.shared()
        self._pending(shared)
        self.hold(shared, 'observation_expired')
        self.assertEqual(route_execution.retry_pending_route(
            shared, 1001.0, self._accept_goal, self.config), 'E_TRAV_LIVE_HOLD')
        self.assertEqual(shared['reference_error_detail'], 'observation_expired')
        self.assertIsNone(shared['pending_route'])
        result, snapshot, _feed = self.ready_evaluation()
        self.apply_ready(shared, result['evaluation'], result['heartbeat'], snapshot)
        self.assertIsNone(route_execution.retry_pending_route(
            shared, 1001.5, self._accept_goal, self.config))
        self.assertIsNone(shared['goal'])
        self.assertEqual(self.goals, [])

    def test_live_fault_fields_after_ready_rejected(self):
        shared = self.shared()
        result, snapshot, feed = self.ready_evaluation()
        faulted = feed.on_heartbeat(live.build_live_heartbeat(
            snapshot, 1000.9, 2, validity={'max_age_s': 10.0},
            fault={'packet_lost': True, 'fault_reason': 'packet_gap'}), 1000.9)
        self.apply_ready(shared, faulted['evaluation'], faulted['heartbeat'], snapshot)
        shared['live_seen_ready'] = True
        self.assertFalse(route_execution.accept_route(
            shared, self.route, 1001.0, self._accept_goal, self.config))
        self.assertEqual(shared['reference_error'], 'E_TRAV_LIVE_HOLD')
        self.assertEqual(shared['reference_error_detail'], 'packet_gap')
        self.assertFalse(shared['reference_pending'])
        self.assertIsNone(shared['goal'])

    def test_cancel_clears_pending_and_never_revives(self):
        shared = self.shared()
        self._pending(shared)
        self.assertTrue(route_execution.cancel_pending(shared, 1001.0))
        self.assertIsNone(shared['pending_route'])
        self.assertFalse(shared['reference_pending'])
        self.assertEqual(shared['reference_error_detail'], 'cancelled_while_pending')
        result, snapshot, _feed = self.ready_evaluation()
        self.apply_ready(shared, result['evaluation'], result['heartbeat'], snapshot)
        self.assertIsNone(route_execution.retry_pending_route(
            shared, 1001.5, self._accept_goal, self.config))
        self.assertIsNone(shared['goal'])
        self.assertEqual(self.goals, [])
        # retransmission after cancel is rejected by revoked_mission (fail-closed)
        self.assertFalse(route_execution.accept_route(
            shared, self.route, 1001.6, self._accept_goal, self.config))
        self.assertEqual(shared['reference_error'], 'E_LOCAL_TASK_REVOKED')
        self.assertIsNone(shared['goal'])

    def test_localization_loss_clears_pending_and_revokes_old_route(self):
        shared = self.shared()
        self._pending(shared)
        shared.update(pose_error='E_LOCAL_POSE', pose_invalid_since=0.0, mission_id=0)
        self.assertTrue(ros_node.drop_task_on_pose_invalid(shared, 100.0, 2.0))
        self.assertEqual(shared['revoked_mission'], 1)
        self.assertIsNone(shared['pending_route'])
        self.assertFalse(shared['reference_pending'])
        shared.update(pose_error=None)
        result, snapshot, _feed = self.ready_evaluation()
        self.apply_ready(shared, result['evaluation'], result['heartbeat'], snapshot)
        self.assertFalse(route_execution.accept_route(
            shared, self.route, 1001.5, self._accept_goal, self.config))
        self.assertEqual(shared['reference_error'], 'E_LOCAL_TASK_REVOKED')
        self.assertIsNone(shared['goal'])

    def test_stale_frame_clears_and_revokes_pending_no_revival(self):
        shared = self.shared()
        identity2 = dict(self.identity, request_id='r2', mission_id='m2',
                         task_id='t2', session_id='s2', goal_seq=2)
        new_route = self._route(identity2)
        shared['route_capability'] = self.route['capability']
        self.hold(shared, 'awaiting_heartbeat')
        self.assertFalse(route_execution.accept_route(
            shared, new_route, 1000.5, self._accept_goal, self.config))
        self.assertFalse(ros_node.accept_reference(
            shared, self.route, 'path', 1001.0, self.config))
        self.assertEqual(shared['reference_error'], 'E_LOCAL_STALE_TASK_VERSION')
        self.assertIsNone(shared['pending_route'])
        self.assertGreaterEqual(shared['revoked_mission'], 2)
        result, snapshot, _feed = self.ready_evaluation()
        self.apply_ready(shared, result['evaluation'], result['heartbeat'], snapshot)
        self.assertFalse(ros_node.accept_reference(
            shared, self.route, 'path', 1001.5, self.config))
        self.assertEqual(shared['reference_error'], 'E_LOCAL_TASK_REVOKED')
        self.assertIsNone(shared['goal'])

    def test_expired_new_route_revokes_old_pending_no_revival(self):
        shared = self.shared()
        self._pending(shared)
        expired = self._route(dict(self.identity, request_id='r2', mission_id='m2',
                                   task_id='t2', session_id='s2', goal_seq=2),
                              valid_until=1.0)
        self.assertFalse(route_execution.accept_route(
            shared, expired, 1001.0, self._accept_goal, self.config))
        self.assertEqual(shared['reference_error'], 'E_LOCAL_REFERENCE_EXPIRED')
        self.assertIsNone(shared['pending_route'])
        self.assertGreaterEqual(shared['revoked_mission'], 1)
        result, snapshot, _feed = self.ready_evaluation()
        self.apply_ready(shared, result['evaluation'], result['heartbeat'], snapshot)
        self.assertFalse(route_execution.accept_route(
            shared, self.route, 1001.5, self._accept_goal, self.config))
        self.assertEqual(shared['reference_error'], 'E_LOCAL_TASK_REVOKED')
        self.assertIsNone(shared['goal'])

    def test_malformed_reference_clears_and_revokes_pending(self):
        shared = self.shared()
        self._pending(shared)
        self.assertFalse(ros_node.accept_reference(
            shared, ['not', 'an', 'object'], 'path', 1001.0, self.config))
        self.assertEqual(shared['reference_error'], 'E_LOCAL_REFERENCE_MALFORMED')
        self.assertIsNone(shared['pending_route'])
        self.assertGreaterEqual(shared['revoked_mission'], 1)
        result, snapshot, _feed = self.ready_evaluation()
        self.apply_ready(shared, result['evaluation'], result['heartbeat'], snapshot)
        self.assertFalse(ros_node.accept_reference(
            shared, self.route, 'path', 1001.5, self.config))
        self.assertEqual(shared['reference_error'], 'E_LOCAL_TASK_REVOKED')
        self.assertIsNone(shared['goal'])

    def test_map_mismatch_while_pending_rejects_and_never_revives(self):
        shared = self.shared()
        self._pending(shared)
        original = copy.deepcopy(shared['map'])
        shared['map'] = copy.deepcopy(shared['map'])
        shared['map']['map_id'] = 'other_map'
        self.assertFalse(route_execution.accept_route(
            shared, shared['pending_route'], 1001.0, self._accept_goal, self.config,
            internal_retry=True))
        self.assertEqual(shared['reference_error'], 'E_LOCAL_REFERENCE_MAP')
        self.assertIsNone(shared['pending_route'])
        shared['map'] = original
        result, snapshot, _feed = self.ready_evaluation()
        self.apply_ready(shared, result['evaluation'], result['heartbeat'], snapshot)
        self.assertIsNone(route_execution.retry_pending_route(
            shared, 1001.5, self._accept_goal, self.config))
        self.assertIsNone(shared['goal'])
        self.assertFalse(route_execution.accept_route(
            shared, self.route, 1001.6, self._accept_goal, self.config))
        self.assertEqual(shared['reference_error'], 'E_LOCAL_TASK_REVOKED')

    def test_capability_mismatch_while_pending_rejects_and_never_revives(self):
        shared = self.shared()
        self._pending(shared)
        original = dict(shared['route_capability'])
        shared['route_capability'] = dict(shared['route_capability'],
                                          capability_version='other')
        self.assertFalse(route_execution.accept_route(
            shared, shared['pending_route'], 1001.0, self._accept_goal, self.config,
            internal_retry=True))
        self.assertEqual(shared['reference_error'], 'E_LOCAL_REFERENCE_CAPABILITY')
        self.assertIsNone(shared['pending_route'])
        shared['route_capability'] = original
        result, snapshot, _feed = self.ready_evaluation()
        self.apply_ready(shared, result['evaluation'], result['heartbeat'], snapshot)
        self.assertIsNone(route_execution.retry_pending_route(
            shared, 1001.5, self._accept_goal, self.config))
        self.assertIsNone(shared['goal'])

    def test_stale_route_cannot_replace_pending(self):
        shared = self.shared()
        identity2 = dict(self.identity, request_id='r2', mission_id='m2',
                         task_id='t2', session_id='s2', goal_seq=2)
        new_route = self._route(identity2)
        shared['route_capability'] = self.route['capability']
        self.hold(shared, 'awaiting_heartbeat')
        self.assertFalse(route_execution.accept_route(
            shared, new_route, 1000.5, self._accept_goal, self.config))
        self.assertEqual(shared['pending_route']['identity']['goal_seq'], 2)
        # older goal_seq arriving as a replacement is rejected fail-closed
        self.assertFalse(route_execution.accept_route(
            shared, self.route, 1001.0, self._accept_goal, self.config))
        self.assertEqual(shared['reference_error'], 'E_LOCAL_STALE_TASK_VERSION')
        self.assertIsNone(shared['pending_route'])
        result, snapshot, _feed = self.ready_evaluation()
        self.apply_ready(shared, result['evaluation'], result['heartbeat'], snapshot)
        self.assertIsNone(route_execution.retry_pending_route(
            shared, 1001.5, self._accept_goal, self.config))
        self.assertIsNone(shared['goal'])

    def test_new_route_replaces_pending_and_old_never_executes(self):
        shared = self.shared()
        self._pending(shared)
        old_route = copy.deepcopy(shared['pending_route'])
        identity2 = dict(self.identity, request_id='r2', mission_id='m2',
                         task_id='t2', session_id='s2', goal_seq=2)
        new_route = self._route(identity2)
        # new invalid (expired) route clears pending and cannot resurrect old route
        bad = self._route(identity2, valid_until=1.0)
        self.assertFalse(route_execution.accept_route(
            shared, bad, 1001.0, self._accept_goal, self.config))
        self.assertIsNone(shared['pending_route'])
        self.assertEqual(shared['reference_error'], 'E_LOCAL_REFERENCE_EXPIRED')
        self.assertIsNone(shared['goal'])
        result, snapshot, _feed = self.ready_evaluation()
        self.apply_ready(shared, result['evaluation'], result['heartbeat'], snapshot)
        self.assertIsNone(route_execution.retry_pending_route(
            shared, 1001.2, self._accept_goal, self.config))
        self.assertIsNone(shared['goal'])
        # old pending A cannot be revived by retransmission after replacement failure
        self.assertFalse(route_execution.accept_route(
            shared, old_route, 1001.3, self._accept_goal, self.config))
        self.assertEqual(shared['reference_error'], 'E_LOCAL_TASK_REVOKED')

        # fresh pending A then replacement valid B; ready executes only B
        shared2 = self.shared()
        shared2['route_capability'] = self.route['capability']
        self.hold(shared2, 'awaiting_heartbeat')
        self.assertFalse(route_execution.accept_route(
            shared2, self.route, 1000.5, self._accept_goal, self.config))
        self.assertFalse(route_execution.accept_route(
            shared2, new_route, 1001.0, self._accept_goal, self.config))
        self.assertEqual(shared2['pending_route']['identity']['goal_seq'], 2)
        self.assertNotEqual(shared2['pending_route'], old_route)
        self.apply_ready(shared2, result['evaluation'], result['heartbeat'], snapshot)
        self.assertIsNone(route_execution.retry_pending_route(
            shared2, 1001.2, self._accept_goal, self.config))
        self.assertEqual(shared2['active_route']['identity']['goal_seq'], 2)
        self.assertEqual(shared2['goal'], (.05, .05, 0.0))
        self.assertEqual(len(self.goals), 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
