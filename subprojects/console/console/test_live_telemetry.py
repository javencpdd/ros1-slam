"""Offline checks for the planner feedback shown alongside the BT."""
import json
import unittest

import live_telemetry as relay


class PlannerFeedbackTests(unittest.TestCase):
    def test_local_identity_is_optional_and_strict(self):
        self.assertEqual(relay.local_status_payload(json.dumps({
            'reason': 'track', 'reference': {'identity': {'goal_seq': 3}}})),
            {'reason': 'track', 'stop': False, 'latched': False, 'goal_seq': 3})
        for reference in (None, [], {'identity': {'goal_seq': True}}, {'identity': 'bad'}):
            result = relay.local_status_payload(json.dumps({'reference': reference}))
            self.assertIsNone(result['goal_seq'])

    def test_transient_updates_do_not_count_as_results(self):
        idle = relay.global_feedback(None, '{"ok":false,"reason":"E_PLAN_NOT_READY"}')
        running = relay.global_feedback(idle, '{"ok":false,"reason":"E_PLAN_RUNNING"}')
        self.assertGreater(running['running_at'], 0)
        ready = relay.global_feedback(running, '{"ok":true,"points":13}')
        self.assertIsNone(ready['running_at'])
        self.assertEqual(ready['results'], [{'points': 13}])
        self.assertEqual(running['results'], [])  # Published snapshots are immutable.

    def test_replies_are_bounded_and_include_planner_errors(self):
        result = None
        for count in [13, 28, 15, 27]:
            result = relay.global_feedback(result, json.dumps({'ok': True, 'points': count}))
        result = relay.global_feedback(result, '{"ok":false,"code":"E_NO_PATH"}')
        self.assertEqual(result['results'], [
            {'points': 28}, {'points': 15}, {'points': 27}, {'error': 'E_NO_PATH'}])
        for malformed in ('[]', 'bad', '{}', '{"ok":true,"points":false}'):
            self.assertIs(relay.global_feedback(result, malformed), result)
