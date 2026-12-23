"""Retain consuming component-health failures for application evidence."""
import sys as _sys
from pathlib import Path as _Path

_BASE = _Path(__file__).resolve().parent.parent
for _entry in ('', 'nodes', 'tools', 'smokes'):
    _sys.path.insert(0, str(_BASE / _entry) if _entry else str(_BASE))
from pathlib import Path
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(_BASE))
import app_runner


class AppHealthTests(unittest.TestCase):
    def test_first_dead_components_and_error_are_retained(self):
        assembly = mock.Mock()
        assembly.health.side_effect = [['carrier'], []]
        result = {'error': None, 'ok': False}
        self.assertTrue(app_runner.assembly_failed(assembly, result))
        assembly.health.assert_called_once_with()
        self.assertEqual(result['assembly_health'], ['carrier'])
        self.assertIn('carrier', result['error'])

    def test_healthy_poll_does_not_manufacture_a_component_failure(self):
        assembly = mock.Mock()
        assembly.health.return_value = []
        result = {'error': None}
        self.assertFalse(app_runner.assembly_failed(assembly, result))
        assembly.health.assert_called_once_with()
        self.assertEqual(result, {'error': None})

    def test_persistent_local_no_route_fails_fast(self):
        tracker = {'reason': '', 'since': 0.0}
        status = {'reason': 'E_LOCAL_NO_ROUTE', 'stop': True,
                  'detail': 'static obstacle blocks the direct goal line'}
        self.assertIsNone(app_runner.local_failfast(tracker, status, 10.0))
        self.assertIsNone(app_runner.local_failfast(tracker, status, 11.5))
        error = app_runner.local_failfast(tracker, status, 12.0)
        self.assertIn('E_LOCAL_NO_ROUTE', error)
        self.assertIn('static obstacle', error)
        self.assertIsNone(app_runner.local_failfast(
            tracker, {'reason': 'E_LOCAL_NOT_READY', 'stop': True}, 13.0))
        self.assertEqual(tracker['reason'], '')
        self.assertIsNone(app_runner.local_failfast(tracker, status, 14.0))
        self.assertIsNone(app_runner.local_failfast(tracker, status, 15.9))
        self.assertIsNotNone(app_runner.local_failfast(tracker, status, 16.0))
        tracker = {'reason': '', 'since': 0.0}
        view_status = {'reason': 'E_TRAV_VIEW_BLOCKED', 'stop': True}
        self.assertIsNone(app_runner.local_failfast(tracker, view_status, 20.0))
        self.assertIsNotNone(app_runner.local_failfast(tracker, view_status, 22.0))

    def test_pending_reference_waits_and_terminal_reference_fails_fast(self):
        tracker = {'reason': '', 'since': 0.0}
        pending = {'reason': 'E_LOCAL_NOT_READY', 'stop': True,
                   'reference_error': 'E_TRAV_LIVE_HOLD',
                   'reference_pending': True,
                   'reference_error_detail': 'pending:E_TRAV_LIVE_SNAPSHOT_MISSING',
                   'live': {'subreason': 'E_TRAV_LIVE_SNAPSHOT_MISSING',
                            'heartbeat_seq': None, 'evaluation_ms': None}}
        self.assertIsNone(app_runner.local_failfast(tracker, pending, 10.0))
        self.assertIsNone(app_runner.local_failfast(tracker, pending, 13.0))
        terminal = {'reason': 'E_LOCAL_NOT_READY', 'stop': True,
                    'reference_error': 'E_TRAV_LIVE_HOLD',
                    'reference_pending': False,
                    'reference_error_detail': 'pending_timeout:awaiting_heartbeat',
                    'live': {'subreason': 'awaiting_heartbeat',
                             'heartbeat_seq': 7, 'evaluation_ms': 312.3}}
        self.assertIsNone(app_runner.local_failfast(tracker, terminal, 14.0))
        self.assertIsNone(app_runner.local_failfast(tracker, terminal, 15.5))
        error = app_runner.local_failfast(tracker, terminal, 16.0)
        self.assertIn('E_TRAV_LIVE_HOLD', error)
        self.assertIn('pending_timeout:awaiting_heartbeat', error)
        self.assertIn('subreason=awaiting_heartbeat', error)
        self.assertIn('heartbeat_seq=7', error)
        self.assertIn('evaluation_ms=312.3', error)

    def test_wait_live_ready_success_and_bounded_timeout(self):
        now = [0.0]

        def clock():
            return now[0]

        def sleep(seconds):
            now[0] += seconds

        state = {}
        publish_calls = []

        def publish_ready():
            publish_calls.append(now[0])
            if len(publish_calls) >= 3:
                state['local_status'] = {
                    'live': {'ready': True, 'heartbeat_seq': 2,
                             'evaluation_ms': 12.5, 'subreason': 'ok'}}

        result = app_runner.wait_live_ready(
            state, publish_ready, timeout_s=10.0, clock=clock, sleep=sleep)
        self.assertTrue(result['ok'], result)
        self.assertEqual(result['live']['heartbeat_seq'], 2)
        self.assertEqual(len(publish_calls), 3)
        self.assertAlmostEqual(result['waited_s'], 0.1, places=6)

        now[0] = 0.0
        calls = []

        def publish_never():
            calls.append(now[0])
            state['local_status'] = {
                'live': {'ready': True, 'heartbeat_seq': 0,
                         'subreason': 'missing_seq'}}

        result = app_runner.wait_live_ready(
            state, publish_never, timeout_s=0.12, clock=clock, sleep=sleep)
        self.assertFalse(result['ok'])
        self.assertEqual(result['reason'], 'live_observation_not_ready')
        self.assertGreaterEqual(result['waited_s'], 0.12)
        self.assertGreater(len(calls), 1)
        self.assertEqual(result['live'].get('subreason'), 'missing_seq')
        self.assertIsNone(app_runner.live_ready_status(
            {'live': {'ready': True, 'heartbeat_seq': 0}}))
        self.assertEqual(app_runner.live_ready_status(
            {'live': {'ready': True, 'heartbeat_seq': 3}})['heartbeat_seq'], 3)
        now[0] = 0.0
        state.clear()
        result = app_runner.wait_live_ready(
            state, lambda: None, timeout_s=float('inf'), clock=clock, sleep=sleep)
        self.assertFalse(result['ok'])
        self.assertAlmostEqual(result['waited_s'], 10.0, places=6)

    def test_poll_exception_is_preserved_for_execute_error_handler(self):
        assembly = mock.Mock()
        assembly.health.side_effect = RuntimeError('health transport')
        with self.assertRaisesRegex(RuntimeError, 'health transport'):
            app_runner.assembly_failed(assembly, {'error': None})


if __name__ == '__main__':
    unittest.main()
