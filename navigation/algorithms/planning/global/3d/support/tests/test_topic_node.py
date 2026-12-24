"""Pure adapter tests: support planner request/path/refusal."""
import copy
import json
import sys
import unittest
from pathlib import Path

# 2026-11-18（M7）：测试已移入 tests/，HERE 指回包目录以保持派生语义。
HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
from repo_paths import find  # noqa: E402
sys.path.insert(0, str(find('navigation/platform/nav_platform/src')))
import topic_node  # noqa: E402
import support_planner  # noqa: E402

FIXTURE = find('navigation/platform/nav_platform/contracts/fixtures/map_ml_two_surfaces.json')


class TopicNodeTests(unittest.TestCase):
    def test_map_envelope_and_plan(self):
        value = json.loads(FIXTURE.read_text())
        envelope = json.dumps({'ok': True, 'map': value})
        self.assertEqual(topic_node.map_from_message(envelope), value)
        result = topic_node.plan_request(value, (3., 2., .6), (3.5, 2., .6))
        points = topic_node.legacy.to_path_points(result)
        self.assertGreaterEqual(len(points), 2)
        self.assertLess(((points[-1][0] - 3.5) ** 2 + (points[-1][1] - 2.) ** 2
                         + (points[-1][2] - .6) ** 2) ** .5, .1)

    def test_raw_map_and_bad_messages(self):
        value = json.loads(FIXTURE.read_text())
        self.assertEqual(topic_node.map_from_message(json.dumps(value)), value)
        for text in ('[]', '"x"', '{"map": []}', '3'):
            with self.assertRaises(ValueError):
                topic_node.map_from_message(text)

    def test_cancel_predicate_is_honoured(self):
        value = json.loads(FIXTURE.read_text())
        calls = []

        def cancel():
            calls.append(1)
            return len(calls) >= 2
        with self.assertRaises(support_planner.PlannerError) as caught:
            support_planner.plan(value, (3., 2., .6), (3.8, 2., .6), cancel=cancel)
        self.assertEqual(caught.exception.code, 'E_PLAN_CANCELLED')

    def test_refusal_keeps_reason_code(self):
        try:
            support_planner.plan({}, (0., 0., 0.), (1., 0., 0.))
        except support_planner.PlannerError as error:
            refused = topic_node.legacy.refusal(error)
        else:
            self.fail('expected PlannerError')
        self.assertFalse(refused['ok'])
        self.assertEqual(refused['reason'], 'E_PLAN_MAP_INVALID')

    @staticmethod
    def goal_task_payload(goal_seq=3, mission="mission_a", session="session_a",
                          execution_generation=0, start=(5., 1., 0.11),
                          start_seq=None):
        x, y, z = start
        payload = {
            'mission_id': goal_seq, 'task_id': goal_seq, 'request_id': goal_seq,
            'path_revision': 0, 'waypoint_index': 0,
            'execution_generation': execution_generation,
            'session_id': session, 'robot_id': 'robot',
            'map_id': 'map_a', 'map_version': 1,
            'capability_version': 'cap_a', 'reference_type': 'path',
            'x': -7.1, 'y': 1.1, 'z': 1.1, 'frame': 'map',
            'start': {'x': x, 'y': y, 'z': z, 'frame': 'map',
                      'seq': goal_seq if start_seq is None else start_seq},
            'reference_identity': {
                'request_id': 'req_a', 'task_id': 'req_a', 'mission_id': mission,
                'session_id': session, 'sender': '/bt_console', 'goal_seq': goal_seq,
                'execution_generation': execution_generation,
                'robot_id': 'robot', 'capability_version': 'cap_a',
                'map_id': 'map_a', 'map_version': 1, 'created_at': 20.0,
                'reference_type': 'path'},
        }
        return json.dumps(payload)

    def test_atomic_start_goal_is_order_independent_and_rejects_stale_start(self):
        # Historical ordering: old latched /start first, then atomic task.
        first = topic_node.new_planner_state()
        self.assertTrue(topic_node.accept_start_pose(
            first, (0., 0., 0.), 'map', 0, 'map'))
        topic_node.apply_goal_task(first, self.goal_task_payload(), 'map', True)
        self.assertEqual(first['start'], (5., 1., 0.11))
        self.assertEqual(first['atomic_start_seq'], 3)

        # Reverse ordering: atomic task first; a delayed old /start must not win.
        second = topic_node.new_planner_state()
        topic_node.apply_goal_task(second, self.goal_task_payload(), 'map', True)
        self.assertFalse(topic_node.accept_start_pose(
            second, (0., 0., 0.), 'map', 0, 'map'))
        self.assertFalse(topic_node.accept_start_pose(
            second, (1., 2., 3.), 'map', 2, 'map'))
        self.assertEqual(second['start'], first['start'])
        self.assertEqual(second['goal'], first['goal'])

        # Once atomic owns start, even a delayed /start with a matching seq is
        # ignored because ROS transport may rewrite header.seq.
        self.assertFalse(topic_node.accept_start_pose(
            second, (5., 1., 0.11), 'map', 3, 'map'))
        self.assertEqual(second['start'], first['start'])

    def test_bad_atomic_start_has_no_partial_state_update(self):
        state = topic_node.new_planner_state()
        before = copy.deepcopy(state)
        payload = json.loads(self.goal_task_payload())
        payload['start']['x'] = float('nan')
        with self.assertRaises(ValueError):
            topic_node.apply_goal_task(state, json.dumps(payload), 'map', True)
        self.assertEqual(state, before)

        with self.assertRaises(topic_node.route_contract.RouteError):
            topic_node.apply_goal_task(
                state, self.goal_task_payload(start_seq=2), 'map', True)
        self.assertEqual(state, before)

    def test_legacy_start_works_only_before_atomic_owner(self):
        legacy_state = topic_node.new_planner_state()
        self.assertTrue(topic_node.accept_start_pose(
            legacy_state, (4., 3., 0.2), 'map', 0, 'map'))
        self.assertEqual(legacy_state['start'], (4., 3., 0.2))

        atomic = topic_node.new_planner_state()
        topic_node.apply_goal_task(atomic, self.goal_task_payload(), 'map', True)
        direct = json.loads(self.goal_task_payload(goal_seq=4))
        direct.pop('start')
        topic_node.apply_goal_task(atomic, json.dumps(direct), 'map', True)
        self.assertEqual(atomic['atomic_start_seq'], 3)
        self.assertFalse(topic_node.accept_start_pose(
            atomic, (4., 3., 0.2), 'map', 0, 'map'))
        self.assertEqual(atomic['start'], (5., 1., 0.11))


if __name__ == '__main__':
    unittest.main()
