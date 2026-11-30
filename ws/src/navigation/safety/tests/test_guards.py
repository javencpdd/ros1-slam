"""R2-02 守护：健康必需项与定位/停止能力的合取判定。"""
import unittest

from safety_core.contracts import Health
from safety_core.guards import localization_motion_ok, require_healthy, stop_capability_ok
from safety_core.watchdog import HealthRegistry


class GuardsTest(unittest.TestCase):
    def setUp(self):
        self.registry = HealthRegistry()

    def test_no_required_sources_is_ok(self):
        ok, code, problems = require_healthy(self.registry, [], 100.0)
        self.assertTrue(ok)
        self.assertEqual(problems, ())

    def test_missing_required_source_refused(self):
        ok, code, problems = require_healthy(self.registry, ['supervisor'], 100.0)
        self.assertFalse(ok)
        self.assertEqual(code, 'E_SAFETY_HEALTH_UNKNOWN')
        self.assertIn('supervisor:unknown', problems)

    def test_fresh_healthy_passes(self):
        self.registry.update(Health('supervisor', 'healthy', 100.0, 3.0))
        ok, _code, _problems = require_healthy(self.registry, ['supervisor'], 101.0)
        self.assertTrue(ok)

    def test_localization_missing_refused(self):
        ok, code = localization_motion_ok(None, 100.0)
        self.assertFalse(ok)
        self.assertEqual(code, 'E_SAFETY_HEALTH_UNKNOWN')

    def test_localization_expired_refused(self):
        ok, _code = localization_motion_ok(Health('loc', 'healthy', 100.0, 1.0), 102.0)
        self.assertFalse(ok)

    def test_localization_degraded_refused(self):
        ok, _code = localization_motion_ok(Health('loc', 'degraded', 100.0, 3.0), 100.5)
        self.assertFalse(ok)

    def test_localization_with_reasons_refused(self):
        ok, _code = localization_motion_ok(
            Health('loc', 'healthy', 100.0, 3.0, reasons=('tf_stale',)), 100.5)
        self.assertFalse(ok)

    def test_localization_healthy_passes(self):
        ok, _code = localization_motion_ok(Health('loc', 'healthy', 100.0, 3.0), 100.5)
        self.assertTrue(ok)

    def test_stop_capability_must_match(self):
        self.assertTrue(stop_capability_ok('service_stop', 'service_stop')[0])
        self.assertFalse(stop_capability_ok('service_stop', 'process_group_signal')[0])
        self.assertFalse(stop_capability_ok('service_stop', None)[0])
        self.assertFalse(stop_capability_ok('kill', 'kill')[0])


if __name__ == '__main__':
    unittest.main()
