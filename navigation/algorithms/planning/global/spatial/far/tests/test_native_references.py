import copy
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[2] / 'support'))
sys.path.insert(0, str(HERE.parents[1]))
import far_node as far
import ros_node
import route_contract as contract


def identity(kind, map_id='nist_mapped', map_version=1):
    return {
        'reference_type': kind, 'request_id': 'request-9', 'mission_id': '7',
        'task_id': 'task-2', 'session_id': 'session-1', 'sender': 'verified-probe',
        'goal_seq': 2, 'execution_generation': 5,
        'created_at': 10.0, 'deadline_s': 4.0,
        'robot_id': 'probe', 'capability_version': 'geometry-only-1',
        'map_id': map_id, 'map_version': map_version,
    }


class SupportReferenceTest(unittest.TestCase):
    def setUp(self):
        root = next(parent for parent in HERE.parents if (parent / 'data/maps/registry.json').is_file())
        mapping = json.loads((root / 'data/maps/generated/nist_mapped_v1.json').read_bytes())
        self.request = {'map': mapping, 'start': (-.85, -.35, .116308),
                        'goal': (-.85, -.35, .513317), 'budget': 1000,
                        'min_clearance_m': 0.05}

    def test_same_xy_finite_route_preserves_transitions(self):
        request_identity = identity('path')
        route = ros_node.plan_reference(self.request, request_identity, revision=2, clock=lambda: 10.5)
        self.assertEqual(route['type_id'], 'v9.route/1')
        self.assertEqual(route['identity'], request_identity)
        self.assertEqual(route['revision'], 2)
        self.assertEqual(route['route_id'], request_identity['request_id'])
        self.assertEqual(route['path'][0]['xyz'], list(self.request['start']))
        self.assertEqual(route['path'][-1]['xyz'], list(self.request['goal']))
        self.assertEqual(route['validity'], {'valid_from': 10.5, 'valid_until': 14.0})
        self.assertTrue(route['transitions'])
        self.assertEqual(route['path'][0]['surface_id'], 'm1')
        self.assertEqual(route['path'][-1]['surface_id'], 'm5')
        self.assertTrue(all(edge['kind'] == 'step' for edge in route['transitions']))
        self.assertIsNone(route['cost_decomposition']['risk_expected_m'])
        self.assertTrue(contract.validate_route(route))

    def test_already_at_goal_does_not_fabricate_a_route(self):
        self.request['start'] = self.request['goal'] = (-.851, -.352, .513317)
        result = ros_node.plan_reference(self.request, identity('path'), clock=lambda: 10.5)
        self.assertEqual(result['outcome'], 'ALREADY_AT_GOAL')
        self.assertNotIn('path', result)

    def test_unbound_map_and_cancellation_are_rejected(self):
        with self.assertRaises(contract.RouteError) as wrong:
            ros_node.plan_reference(self.request, identity('path', map_version=2))
        self.assertEqual(wrong.exception.code, 'E_REFERENCE_MAP')
        with self.assertRaises(ros_node.support_planner.PlannerError) as cancelled:
            ros_node.plan_reference(self.request, identity('path'), cancel=lambda: True,
                                    clock=lambda: 10.5)
        self.assertEqual(cancelled.exception.code, 'E_PLAN_CANCELLED')

    def test_rejects_expiry_before_and_during_search(self):
        for times in ([14.0], [10.5, 14.0]):
            with self.subTest(times=times):
                source = iter(times)
                with self.assertRaises(contract.RouteError) as expired:
                    ros_node.plan_reference(self.request, identity('path'), clock=lambda: next(source))
                self.assertEqual(expired.exception.code, 'E_REFERENCE_EXPIRED')

    def test_late_cancel_at_completion_boundary(self):
        from unittest.mock import patch
        with patch.object(ros_node, 'plan_route', return_value={'path': [(0, 0, 0, 'm0')]}):
            with self.assertRaises(ros_node.support_planner.PlannerError) as cancelled:
                ros_node.plan_reference(self.request, identity('path'), cancel=lambda: True,
                                        clock=lambda: 10.5)
        self.assertEqual(cancelled.exception.code, 'E_PLAN_CANCELLED')

    def test_refuses_conflicting_transition_kinds(self):
        low = next(surface for surface in self.request['map']['surfaces']
                   if surface['surface_id'] == 'm1')
        low['edges'].append({'to': 'm2', 'kind': 'slope', 'max_slope_deg': 10.0,
                             'bidirectional': False})
        with self.assertRaises(contract.RouteError) as conflict:
            ros_node.plan_reference(self.request, identity('path'), clock=lambda: 10.5)
        self.assertEqual(conflict.exception.code, 'E_ROUTE_TRANSITION')


class FarReferenceTest(unittest.TestCase):
    def setUp(self):
        self.identity = identity('waypoint_stream')
        self.adapter = far.AdapterState()
        self.goal = (2.0, 2.0, .6)
        self.pose = (0.0, 0.0, .1)
        request = {'mission_id': 7, 'execution_generation': 5,
                   'frame': 'map', 'reference_identity': self.identity}
        self.assertEqual(self.adapter.on_task_identity(request, now=10.0), 'new')
        self.adapter.on_goal(self.goal)
        self.adapter.set_target(self.goal)
        self.request_id = self.adapter.next_request_id()
        self.adapter.on_goal_request(10.0)
        self.cursor = contract.StreamCursor(self.identity, self.request_id, 'map')

    def accept(self, value, moment):
        return self.cursor.accept(value, moment, execution_generation=5, active_request_id='request-9')

    def result(self, seq, waypoint, moment):
        self.adapter.on_waypoint(self.pose, waypoint, request_id=self.request_id,
                                 now=moment, result_gen=seq, produced_at=moment - .05)
        return self.adapter.waypoint_reference('map', moment)

    def test_updates_are_sequenced_without_reissuing_task(self):
        first = self.result(1, (1., 1., .22), 10.5)
        duplicate_pose_refresh = self.adapter.waypoint_reference('map', 10.6)
        self.assertIsNone(duplicate_pose_refresh)
        second = self.result(2, (1., 1., .22), 10.7)
        third = self.result(3, (1., 1., .51), 10.8)
        self.assertEqual([x['seq'] for x in (first, second, third)], [1, 2, 3])
        self.assertEqual([x['revision'] for x in (first, second, third)], [1, 1, 2])
        self.assertEqual(third['waypoints'], [{'xyz': [1., 1., .51]}])
        self.assertEqual(third['identity'], self.identity)
        self.assertEqual(self.accept(first, 10.5), 'running')
        self.assertEqual(self.accept(first, 10.6), 'duplicate')
        with self.assertRaises(contract.RouteError) as gap:
            self.accept(third, 10.8)
        self.assertEqual(gap.exception.code, 'E_STREAM_SEQUENCE')
        self.assertEqual(self.accept(second, 10.85), 'running')
        changed_without_revision = dict(third, revision=second['revision'])
        with self.assertRaises(contract.RouteError) as change:
            self.accept(changed_without_revision, 10.86)
        self.assertEqual(change.exception.code, 'E_STREAM_SEQUENCE')
        self.assertEqual(self.accept(third, 10.87), 'running')

    def test_replay_tamper_expiry_and_cancellation(self):
        first = self.result(1, (1., 1., .22), 10.5)
        self.accept(first, 10.5)
        tampered = copy.deepcopy(first)
        tampered['waypoints'][0]['xyz'][2] = 0.0
        with self.assertRaises(contract.RouteError) as conflict:
            self.accept(tampered, 10.6)
        self.assertEqual(conflict.exception.code, 'E_STREAM_SEQUENCE')
        self.assertFalse(self.cursor.is_usable(11.5, execution_generation=5, active_request_id='request-9'))
        self.adapter.revoke(reason='operator_cancel')
        cancelled = self.adapter.waypoint_reference('map', 11.6)
        self.assertEqual(self.accept(cancelled, 11.6), 'aborted')
        self.assertEqual(cancelled['reason'], 'operator_cancel')
        self.assertIsNone(self.result(2, (1., 1., .51), 11.7))

    def test_expired_stream_is_unknown_with_no_waypoints(self):
        first = self.result(1, (1., 1., .22), 10.5)
        self.accept(first, 10.5)
        with self.assertRaises(contract.RouteError) as expired:
            self.accept(first, 11.6)
        self.assertEqual(expired.exception.code, 'E_STREAM_EXPIRED')
        end = self.adapter.waypoint_reference('map', 11.6)
        self.assertEqual(self.accept(end, 11.6), 'unknown')
        self.assertFalse(end['waypoints'])

    def test_completed_stream_comes_from_existing_arrival_check(self):
        first = self.result(1, (1., 1., .22), 10.5)
        self.accept(first, 10.5)
        self.adapter.poll_arrival(self.goal)
        end = self.adapter.waypoint_reference('map', 11.0)
        self.assertEqual(self.accept(end, 11.0), 'completed')
        self.assertEqual(end['reason'], 'ARRIVED')

    def test_deadline_beats_late_arrival(self):
        first = self.result(1, (1., 1., .22), 10.5)
        self.accept(first, 10.5)
        self.adapter.poll_arrival(self.goal)
        end = self.adapter.waypoint_reference('map', 14.05)
        forged = dict(end, end_state='completed', reason='ARRIVED')
        with self.assertRaises(contract.RouteError) as late:
            self.accept(forged, 14.05)
        self.assertEqual(late.exception.code, 'E_STREAM_EXPIRED')
        self.assertEqual(self.accept(end, 14.05), 'unknown')

    def test_clock_rollback_cannot_restore_an_expired_reference(self):
        first = self.result(1, (1., 1., .22), 10.5)
        self.accept(first, 10.5)
        self.assertFalse(self.cursor.is_usable(11.5, execution_generation=5, active_request_id='request-9'))
        self.assertFalse(self.cursor.is_usable(10.6, execution_generation=5, active_request_id='request-9'))
        with self.assertRaises(contract.RouteError):
            self.accept(first, 10.6)

    def test_missing_result_generation_cannot_overwrite_cache(self):
        first = self.result(1, (1., 1., .22), 10.5)
        self.assertEqual(first['seq'], 1)
        self.assertIsNone(self.result(None, (1., 1., .51), 10.6))
        self.assertEqual(self.adapter.cache_result_gen, 1)
        second = self.result(2, (1., 1., .51), 10.7)
        self.assertEqual(second['seq'], 2)

    def test_next_execution_needs_a_fresh_request_and_cannot_relabel_old_data(self):
        first = self.result(1, (1., 1., .22), 10.5)
        self.accept(first, 10.5)
        changed = {'mission_id': 7, 'execution_generation': 6, 'frame': 'map'}
        self.assertEqual(self.adapter.on_task_identity(changed, now=10.6), 'same')
        self.assertFalse(self.cursor.is_usable(10.6, execution_generation=6, active_request_id='request-10'))
        self.assertIsNone(self.adapter.refresh_frame(self.pose, now=10.6))
        ended = self.adapter.waypoint_reference('map', 10.6)
        self.assertEqual(ended['end_state'], 'aborted')
        changed['reference_identity'] = dict(self.identity, execution_generation=6, request_id='request-10')
        self.assertEqual(self.adapter.on_task_identity(changed, now=10.7), 'new_reference')
        self.adapter.on_goal(self.goal)
        self.adapter.set_target(self.goal)
        new_request_id = self.adapter.next_request_id()
        self.adapter.on_goal_request(10.7)
        self.assertNotEqual(self.request_id, new_request_id)
        self.assertIsNone(self.result(2, (1., 1., .57), 11.2))
        self.request_id = new_request_id
        new_frame = self.result(1, (1., 1., .57), 11.3)
        self.assertEqual(new_frame['identity']['execution_generation'], 6)
        self.assertEqual(new_frame['seq'], 1)

    def test_producer_wont_reuse_clock_after_rollback(self):
        self.assertIsNotNone(self.result(1, (1., 1., .22), 10.5))
        self.assertIsNone(self.adapter.waypoint_reference('map', 11.0))
        self.assertIsNone(self.result(2, (1., 1., .51), 10.6))
        self.assertIsNone(self.result(3, (1., 1., .51), 11.1))

    def test_reference_result_timestamp_skew_is_bounded_and_diagnosable(self):
        # C++ FAR 与 Python 适配器各自缓存 /clock，生产时间可略超前接收时刻；
        # 只容忍 RESULT_CLOCK_SKEW_S，超出仍拒绝并带 detail 可定位。
        path, gait, text, _ = self.adapter.on_waypoint(
            self.pose, (1., 1., .22), request_id=self.request_id,
            now=10.5, result_gen=1, produced_at=10.5 + far.RESULT_CLOCK_SKEW_S * 0.4)
        self.assertEqual(len(path), 2)
        self.assertTrue(json.loads(text)['ok'])
        reference = self.adapter.waypoint_reference('map', 10.5)
        self.assertIsNotNone(reference)
        self.assertEqual(reference['validity']['valid_from'], 10.5)
        self.assertEqual(self.accept(reference, 10.5), 'running')

        bad = far.AdapterState()
        self.assertEqual(bad.on_task_identity({
            'mission_id': 7, 'execution_generation': 5, 'frame': 'map',
            'reference_identity': self.identity}, now=10.0), 'new')
        bad.on_goal(self.goal)
        bad.set_target(self.goal)
        request_id = bad.next_request_id()
        bad.on_goal_request(10.0)
        _p, _g, late_text, _ = bad.on_waypoint(
            self.pose, (1., 1., .22), request_id=request_id, now=10.5,
            result_gen=1, produced_at=10.5 + far.RESULT_CLOCK_SKEW_S + 0.01)
        late = json.loads(late_text)
        self.assertEqual(late['reason'], 'E_FAR_REFERENCE_RESULT')
        self.assertEqual(late['detail'], 'produced_after_receive')
        self.assertGreaterEqual(bad.rejected_results, 1)
        _p, _g, early_text, _ = bad.on_waypoint(
            self.pose, (1., 1., .22), request_id=request_id, now=10.5,
            result_gen=2, produced_at=self.identity['created_at'] - far.RESULT_CLOCK_SKEW_S - 0.01)
        early = json.loads(early_text)
        self.assertEqual(early['reason'], 'E_FAR_REFERENCE_RESULT')
        self.assertEqual(early['detail'], 'produced_before_created')

    def test_reference_result_past_skew_is_admitted_and_clamped(self):
        _p, _g, text, _ = self.adapter.on_waypoint(
            self.pose, (1., 1., .22), request_id=self.request_id, now=10.5,
            result_gen=1, produced_at=self.identity['created_at'] - far.RESULT_CLOCK_SKEW_S * 0.4)
        self.assertTrue(json.loads(text)['ok'])
        reference = self.adapter.waypoint_reference('map', 10.5)
        self.assertIsNotNone(reference)
        self.assertGreaterEqual(reference['validity']['valid_from'], self.identity['created_at'])
        self.assertEqual(self.accept(reference, 10.5), 'running')

    def test_clock_rollback_rejects_with_diagnostic_even_with_skew(self):
        self.assertIsNotNone(self.result(1, (1., 1., .22), 10.5))
        self.assertIsNone(self.adapter.waypoint_reference('map', 11.0))
        _p, _g, text, _ = self.adapter.on_waypoint(
            self.pose, (1., 1., .51), request_id=self.request_id, now=10.6,
            result_gen=2, produced_at=10.55)
        payload = json.loads(text)
        self.assertEqual(payload['reason'], 'E_FAR_REFERENCE_RESULT')
        self.assertEqual(payload['detail'], 'clock_invalid')

    def test_direct_replacement_keeps_old_terminal_and_invalidates_consumer(self):
        frame = self.result(1, (1., 1., .22), 10.5)
        self.assertEqual(self.accept(frame, 10.5), 'running')
        changed = {'mission_id': 8, 'execution_generation': 5, 'frame': 'map',
                   'reference_identity': dict(self.identity, mission_id='8')}
        self.assertEqual(self.adapter.on_task_identity(changed, now=10.6), 'ignored')
        changed['reference_identity']['request_id'] = 'request-10'
        self.assertEqual(self.adapter.on_task_identity(changed, now=10.6), 'new')
        old = self.adapter.waypoint_reference('map', 10.6)
        self.assertEqual(old['stream_id'], self.request_id)
        self.assertEqual(old['end_state'], 'aborted')
        self.assertEqual(old['reason'], 'E_FAR_REFERENCE_REPLACED')
        self.assertFalse(self.cursor.is_usable(10.6, execution_generation=5, active_request_id='request-10'))
        self.assertIsNone(self.adapter.waypoint_reference('map', 10.7))


class DefaultReferenceTests(unittest.TestCase):
    """Standalone goal_task without reference_identity still gets a valid WaypointStream envelope."""

    def test_goal_task_without_reference_identity_gets_valid_envelope(self):
        task = {
            'mission_id': 7, 'execution_generation': 2, 'frame': 'map',
            'request_id': 'req-7', 'task_id': 'task-7', 'session_id': 'session-1',
            'robot_id': 'probe', 'capability_version': 'capability-1',
            'map_id': 'nist_mapped', 'map_version': 1, 'x': 2.0, 'y': 2.0, 'z': 0.6,
        }
        completed = far.complete_task_identity(task, 'map', 10.0)
        self.assertNotIn('reference_identity', task, 'input payload must not be mutated')
        identity = completed['reference_identity']
        self.assertEqual(identity['reference_type'], 'waypoint_stream')
        self.assertEqual(identity['request_id'], 'req-7')
        self.assertEqual(identity['mission_id'], '7')
        self.assertEqual(identity['created_at'], 10.0)
        contract.reference_identity(identity, 'waypoint_stream')

        adapter = far.AdapterState()
        self.assertEqual(adapter.on_task_identity(completed, now=10.0), 'new')
        adapter.reference_frame = 'map'
        adapter.on_goal((2.0, 2.0, 0.6))
        adapter.set_target((2.0, 2.0, 0.6))
        request_id = adapter.next_request_id()
        adapter.on_goal_request(10.1)
        adapter.on_far_path(10.1, (2.0, 2.0, 0.6))
        adapter.on_waypoint((0.0, 0.0, 0.1), (1.0, 1.0, 0.22), request_id=request_id,
                            now=10.5, result_gen=1, produced_at=10.45)
        reference = adapter.waypoint_reference('map', 10.5)
        self.assertIsNotNone(reference)
        self.assertEqual(reference['identity'], identity)
        self.assertEqual(reference['end_state'], 'running')
        self.assertTrue(reference['waypoints'])

    def test_explicit_reference_identity_is_preserved(self):
        explicit = identity('waypoint_stream')
        task = {'mission_id': 7, 'execution_generation': 5, 'frame': 'map',
                'reference_identity': explicit}
        completed = far.complete_task_identity(task, 'map', 10.0)
        self.assertIs(completed['reference_identity'], explicit)

    def test_missing_mission_is_left_for_existing_rejection(self):
        bad = {'frame': 'map', 'request_id': 'r'}
        self.assertEqual(far.complete_task_identity(bad, 'map', 10.0), bad)


if __name__ == '__main__':
    unittest.main()
