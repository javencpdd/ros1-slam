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

    def test_poll_exception_is_preserved_for_execute_error_handler(self):
        assembly = mock.Mock()
        assembly.health.side_effect = RuntimeError('health transport')
        with self.assertRaisesRegex(RuntimeError, 'health transport'):
            app_runner.assembly_failed(assembly, {'error': None})


if __name__ == '__main__':
    unittest.main()
