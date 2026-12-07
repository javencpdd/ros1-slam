"""R2-02 看门狗与健康监督：单调时钟、多链独立、缺首包/回跳/过期、健康恢复不授权。"""
import threading
import unittest

from safety_core.contracts import ContractViolation, Health
from safety_core.watchdog import (CLOCK_REGRESSION, EXPIRED, NO_FIRST_BEAT, HealthRegistry,
                                  Watchdog)


class FakeClock:
    def __init__(self, start=100.0):
        self.value = float(start)

    def __call__(self):
        return self.value

    def advance(self, delta):
        self.value += delta


class WatchdogTest(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.wd = Watchdog({'source': 0.5, 'permit': 1.0, 'health': 3.0}, clock=self.clock)

    def test_missing_first_beat_is_violation(self):
        found = self.wd.poll()
        reasons = {item.channel: item.reason for item in found}
        self.assertEqual(reasons['source'], NO_FIRST_BEAT)
        self.assertEqual(len(found), 3)

    def test_beat_then_healthy(self):
        for name in self.wd.channels():
            self.wd.beat(name)
        self.assertTrue(self.wd.healthy())
        self.assertEqual(self.wd.violating(), ())

    def test_expired_channel_reported_with_elapsed(self):
        for name in self.wd.channels():
            self.wd.beat(name)
        self.clock.advance(0.6)
        found = self.wd.poll()
        self.assertEqual([item.channel for item in found], ['source'])
        self.assertEqual(found[0].reason, EXPIRED)
        self.assertAlmostEqual(found[0].elapsed_s, 0.6)

    def test_channels_are_independent(self):
        for name in self.wd.channels():
            self.wd.beat(name)
        self.clock.advance(0.6)
        self.wd.beat('source')
        found = self.wd.poll()
        self.assertEqual(found, ())

    def test_second_beat_clears_violation(self):
        for name in self.wd.channels():
            self.wd.beat(name)
        self.clock.advance(2.0)
        self.assertIn('source', [item.channel for item in self.wd.poll()])
        self.wd.beat('source')
        self.assertNotIn('source', self.wd.violating())

    def test_clock_regression_is_violation(self):
        self.wd.beat('source', at=200.0)
        found = self.wd.poll(now=100.0)
        source = [item for item in found if item.channel == 'source'][0]
        self.assertEqual(source.reason, CLOCK_REGRESSION)
        self.assertLess(source.elapsed_s, 0)

    def test_unknown_channel_rejected(self):
        with self.assertRaises(ContractViolation):
            self.wd.beat('nope')

    def test_empty_channels_rejected(self):
        with self.assertRaises(ContractViolation):
            Watchdog({})

    def test_nonpositive_ttl_rejected(self):
        with self.assertRaises(ContractViolation):
            Watchdog({'x': 0.0})

    def test_last_returns_stamp(self):
        self.wd.beat('source')
        self.assertEqual(self.wd.last('source'), 100.0)
        self.assertIsNone(self.wd.last('permit'))

    def test_poll_result_is_sorted(self):
        found = self.wd.poll()
        self.assertEqual([item.channel for item in found], ['health', 'permit', 'source'])

    def test_thread_reports_violation_change_once(self):
        seen = []
        done = threading.Event()

        def on_violation(items):
            seen.append(tuple(item.channel for item in items))
            done.set()

        wd = Watchdog({'only': 0.05}, tick_s=0.01)
        wd.start(on_violation)
        try:
            self.assertTrue(done.wait(1.0), 'watchdog thread did not report')
        finally:
            wd.stop()
        self.assertEqual(seen[0], ('only',))

    def test_thread_survives_callback_exception(self):
        calls = []
        stop = threading.Event()

        def boom(items):
            calls.append(items)
            stop.set()
            raise RuntimeError('boom')

        wd = Watchdog({'only': 0.05}, tick_s=0.01)
        wd.start(boom)
        try:
            self.assertTrue(stop.wait(1.0))
        finally:
            wd.stop()
        self.assertTrue(calls)


class HealthRegistryTest(unittest.TestCase):
    def setUp(self):
        self.registry = HealthRegistry()

    def test_missing_source_is_unknown(self):
        self.assertEqual(self.registry.state_of('sup', 100.0), ('unknown', ('missing',)))
        ok, code, problems = self.registry.require(['sup'], 100.0)
        self.assertFalse(ok)
        self.assertEqual(code, 'E_SAFETY_HEALTH_UNKNOWN')
        self.assertIn('sup:unknown', problems)

    def test_fresh_healthy_passes(self):
        self.registry.update(Health('sup', 'healthy', 100.0, 3.0))
        ok, code, problems = self.registry.require(['sup'], 101.0)
        self.assertTrue(ok, code)
        self.assertEqual(problems, ())

    def test_expired_health_is_unknown(self):
        self.registry.update(Health('sup', 'healthy', 100.0, 3.0))
        self.assertEqual(self.registry.state_of('sup', 104.0), ('unknown', ('expired',)))
        self.assertFalse(self.registry.require(['sup'], 104.0)[0])

    def test_degraded_is_not_usable(self):
        self.registry.update(Health('sup', 'degraded', 100.0, 3.0))
        ok, _code, problems = self.registry.require(['sup'], 100.5)
        self.assertFalse(ok)
        self.assertIn('sup:degraded', problems)

    def test_reasons_tighten_even_when_healthy(self):
        self.registry.update(Health('sup', 'healthy', 100.0, 3.0, reasons=('lidar_stale',)))
        ok, code, problems = self.registry.require(['sup'], 100.5)
        self.assertFalse(ok)
        self.assertEqual(code, 'E_SAFETY_HEALTH_UNKNOWN')
        self.assertIn('sup:lidar_stale', problems)

    def test_require_checks_all_sources(self):
        self.registry.update(Health('sup', 'healthy', 100.0, 3.0))
        ok, _code, problems = self.registry.require(['sup', 'loc'], 100.5)
        self.assertFalse(ok)
        self.assertIn('loc:unknown', problems)

    def test_update_replaces_entry(self):
        self.registry.update(Health('sup', 'healthy', 100.0, 3.0))
        self.registry.update(Health('sup', 'unhealthy', 100.5, 3.0))
        self.assertEqual(self.registry.state_of('sup', 100.9)[0], 'unhealthy')


if __name__ == '__main__':
    unittest.main()
