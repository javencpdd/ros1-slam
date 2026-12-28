#!/usr/bin/env python3
"""Capability table Beta posterior and trial store tests (offline)."""
import math
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import capability  # noqa: E402


class BetaTests(unittest.TestCase):
    def test_beta_posterior_and_conservative_estimate(self):
        stats = capability.beta_stats(3, 1)
        # Beta(4, 2): mean 2/3, var 4*2/(36*7) = 8/252
        self.assertAlmostEqual(stats['posterior_mean'], 2 / 3)
        self.assertAlmostEqual(stats['posterior_std'], math.sqrt(8 / 252))
        self.assertAlmostEqual(stats['conservative_p'],
                               stats['posterior_mean'] - stats['posterior_std'])

    def test_small_sample_has_larger_std_than_large_sample(self):
        small = capability.beta_stats(3, 0)
        large = capability.beta_stats(300, 0)
        self.assertGreater(small['posterior_std'], large['posterior_std'])

    def test_beta_quantiles_uniform_prior_and_bounds(self):
        # Beta(1,1) is uniform; exact quantiles equal probability.
        for p in (0.025, 0.5, 0.975):
            self.assertAlmostEqual(capability.beta_quantile(p, 1, 1), p, places=9)
        lo = capability.beta_quantile(.025, 11, 21)
        hi = capability.beta_quantile(.975, 11, 21)
        self.assertTrue(0. < lo < hi < 1.)
        self.assertLess(capability.beta_cdf(lo, 11, 21), .026)
        self.assertGreater(capability.beta_cdf(hi, 11, 21), .974)


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def add(self, success, time_s=4.0, terrain='flat', speed=0.3, reason=''):
        return capability.append_trial({
            'robot_id': 'lite3', 'terrain': terrain, 'speed_mps': speed,
            'success': success, 'time_s': time_s, 'failure_reason': reason,
            'source': 'test'}, base_dir=self.base)

    def test_summary_groups_and_pass_time(self):
        self.add(True, 4.0)
        self.add(True, 5.0)
        self.add(False, 2.5, reason='fell')
        self.add(True, 6.0, terrain='slope', speed=0.2)
        records, invalid = capability.load_trials(self.base)
        self.assertEqual((len(records), invalid), (4, 0))
        rows = capability.summarize(records)
        self.assertEqual(len(rows), 2)
        flat = [row for row in rows if row['terrain'] == 'flat'][0]
        self.assertEqual((flat['n'], flat['success_count'], flat['failure_count']), (3, 2, 1))
        self.assertAlmostEqual(flat['mean_pass_time_s'], 4.5)
        self.assertEqual((flat['beta_alpha'], flat['beta_beta']), (3, 2))
        self.assertEqual(flat['failure_breakdown'], {'fell': 1})
        self.assertTrue(flat['small_sample'])
        slope = [row for row in rows if row['terrain'] == 'slope'][0]
        self.assertAlmostEqual(slope['mean_pass_time_s'], 6.0)

    def test_validation_rejects_bad_records(self):
        base = {'robot_id': 'lite3', 'terrain': 'flat', 'speed_mps': .3,
                'success': True, 'time_s': 4.}
        for override in ({'terrain': 'lava'}, {'speed_mps': 0}, {'speed_mps': float('nan')},
                         {'success': False, 'failure_reason': ''},
                         {'success': True, 'time_s': None},
                         {'robot_id': '../x'}, {'success': 'yes'}):
            payload = dict(base, **override)
            with self.subTest(override=override):
                with self.assertRaises(capability.CapabilityError):
                    capability.validate_record(payload)

    def test_invalid_lines_are_counted_not_crashing(self):
        self.add(True)
        path = capability.trials_path(self.base)
        with path.open('a', encoding='utf-8') as handle:
            handle.write('{bad json}\n')
            handle.write('{"robot_id":"lite3"}\n')
        records, invalid = capability.load_trials(self.base)
        self.assertEqual((len(records), invalid), (1, 2))

    def test_no_field_library_or_linked_trials(self):
        with self.assertRaises(capability.CapabilityError):
            capability.trials_path(Path(self.base) / 'data/lite3')
        pointer = Path(self.base) / 'trials.jsonl'
        pointer.symlink_to(Path(self.base) / 'field')
        with self.assertRaises(capability.CapabilityError):
            self.add(True)
        self.assertFalse((Path(self.base) / 'field').exists())

    def test_manual_record_roundtrip(self):
        record = self.add(True, 4.2, speed=0.3)
        self.assertEqual(record['speed_mps'], 0.3)
        self.assertTrue(record['record_id'])
        self.assertEqual(capability.trials_path(self.base).stat().st_mode & 0o777, 0o600)


if __name__ == '__main__':
    unittest.main()
