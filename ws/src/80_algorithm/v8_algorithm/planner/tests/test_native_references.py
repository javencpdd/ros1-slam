import copy
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve()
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
        route = ros_node.plan_reference(self.request, request_identity, revision=2)
        self.assertEqual(route['type_id'], 'v9.global_route/1')
        self.assertEqual(route['identity'], request_identity)
        self.assertEqual(route['revision'], 2)
        self.assertEqual(route['route_id'], request_identity['request_id'])
        self.assertEqual(route['path'][0]['surface_id'], 'm1')
        self.assertEqual(route['path'][-1]['surface_id'], 'm5')
        self.assertTrue(all(edge['kind'] == 'step' for edge in route['transitions']))
        self.assertIsNone(route['cost_decomposition']['risk_expected_m'])
        self.assertTrue(contract.validate_route(route))

    def test_already_at_goal_does_not_fabricate_a_route(self):
        self.request['start'] = self.request['goal'] = (-.851, -.352, .513317)
        result = ros_node.plan_reference(self.request, identity('path'))
        self.assertEqual(result['outcome'], 'ALREADY_AT_GOAL')
        self.assertNotIn('path', result)

    def test_unbound_map_and_cancellation_are_rejected(self):
        with self.assertRaises(contract.RouteError) as wrong:
            ros_node.plan_reference(self.request, identity('path', map_version=2))
        self.assertEqual(wrong.exception.code, 'E_REFERENCE_MAP')
        with self.assertRaises(ros_node.support_planner.PlannerError) as cancelled:
            ros_node.plan_reference(self.request, identity('path'), cancel=lambda: True)
        self.assertEqual(cancelled.exception.code, 'E_PLAN_CANCELLED')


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
        self.assertEqual(self.cursor.accept(first, 10.5), 'running')
        self.assertEqual(self.cursor.accept(first, 10.6), 'duplicate')
        with self.assertRaises(contract.RouteError) as gap:
            self.cursor.accept(third, 10.8)
        self.assertEqual(gap.exception.code, 'E_STREAM_SEQUENCE')
        self.assertEqual(self.cursor.accept(second, 10.7), 'running')
        self.assertEqual(self.cursor.accept(third, 10.8), 'running')

    def test_replay_tamper_expiry_and_cancellation(self):
        first = self.result(1, (1., 1., .22), 10.5)
        self.cursor.accept(first, 10.5)
        tampered = copy.deepcopy(first)
        tampered['waypoints'][0]['xyz'][2] = 0.0
        with self.assertRaises(contract.RouteError) as conflict:
            self.cursor.accept(tampered, 10.6)
        self.assertEqual(conflict.exception.code, 'E_STREAM_SEQUENCE')
        self.assertFalse(self.cursor.is_usable(11.5))
        self.adapter.revoke(reason='operator_cancel')
        cancelled = self.adapter.waypoint_reference('map', 11.6)
        self.assertEqual(self.cursor.accept(cancelled, 11.6), 'aborted')
        self.assertEqual(cancelled['reason'], 'operator_cancel')
        self.assertIsNone(self.result(2, (1., 1., .51), 11.7))

    def test_expired_stream_is_unknown_with_no_waypoints(self):
        first = self.result(1, (1., 1., .22), 10.5)
        self.cursor.accept(first, 10.5)
        with self.assertRaises(contract.RouteError) as expired:
            self.cursor.accept(first, 11.6)
        self.assertEqual(expired.exception.code, 'E_STREAM_EXPIRED')
        end = self.adapter.waypoint_reference('map', 11.6)
        self.assertEqual(self.cursor.accept(end, 11.6), 'unknown')
        self.assertFalse(end['waypoints'])

    def test_completed_stream_comes_from_existing_arrival_check(self):
        first = self.result(1, (1., 1., .22), 10.5)
        self.cursor.accept(first, 10.5)
        self.adapter.poll_arrival(self.goal)
        end = self.adapter.waypoint_reference('map', 11.0)
        self.assertEqual(self.cursor.accept(end, 11.0), 'completed')
        self.assertEqual(end['reason'], 'ARRIVED')


if __name__ == '__main__':
    unittest.main()
