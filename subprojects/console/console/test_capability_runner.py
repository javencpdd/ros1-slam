#!/usr/bin/env python3
"""Pure benchmark option/terrain tests; MuJoCo is not imported."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import capability  # noqa: E402
import capability_runner  # noqa: E402


class RunnerOptionTests(unittest.TestCase):
    def test_default_options_and_command(self):
        opts = capability_runner.validate_options({})
        self.assertEqual(opts['robot_id'], 'lite3')
        self.assertEqual(opts['policy'], 'lite3_walk_policy.onnx')
        self.assertEqual(opts['xml'], 'Lite3.xml')
        self.assertEqual(opts['speeds'], [0.2, 0.3, 0.4])
        self.assertEqual(opts['terrains'], ['flat', 'slope', 'irregular', 'steps'])
        self.assertEqual(opts['trials_per_cell'], 30)
        self.assertTrue(opts['heading_hold'])
        argv = capability_runner.build_argv('/venv/python', opts, base_dir='/tmp/cap', run_id='r1')
        self.assertEqual(argv[0], '/venv/python')
        self.assertIn('--trials', argv)
        self.assertIn('--heading-hold', argv)
        self.assertNotIn(';', ' '.join(argv))

    def test_rejects_bad_bench_requests(self):
        for payload in (
            {'robot_id': '../bad'}, {'policy': '../../x.onnx'}, {'xml': 'x.txt'},
            {'speeds': []}, {'speeds': [0]},
            {'terrains': ['lava']}, {'trials_per_cell': 0},
            {'trials_per_cell': True}, {'heading_hold': 'yes'},
            {'max_seconds': -1}, {'seed_base': True},
        ):
            with self.subTest(payload=payload):
                with self.assertRaises(capability_runner.RunnerError):
                    capability_runner.validate_options(payload)
        self.assertEqual(capability_runner.validate_options(
            {'speeds': [0.2, 0.2, 0.3]})['speeds'], [0.2, 0.3])

    def test_missing_assets_reported_not_raised(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict('os.environ', {'LITE3_DEMO_ROOT': tmp}):
                opts = capability_runner.validate_options({'policy': 'p.onnx'})
                self.assertTrue(opts['policy_path'].startswith(tmp))
                missing = capability_runner.missing_assets(opts)
                self.assertEqual(len(missing), 2)
                with self.assertRaises(capability_runner.RunnerError):
                    capability_runner.validate_options({'policy': 'p.onnx'}, check_assets=True)

    def test_terrain_heights_match_specs(self):
        self.assertEqual(capability_runner.terrain_height('flat', 2., 0.), 0.)
        angle_top = 4.0 * __import__('math').tan(__import__('math').radians(12.5))
        self.assertAlmostEqual(capability_runner.terrain_height('slope', 4., 0.), angle_top)
        self.assertGreater(capability_runner.terrain_height('slope', 3., 0.), 0.)
        self.assertGreaterEqual(capability_runner.terrain_height('irregular', 1.0, 0.0), 0.)
        self.assertTrue(any(b['x1'] <= 4.0001 for b in capability_runner.IRREGULAR_BUMPS))
        self.assertAlmostEqual(capability_runner.terrain_height('steps', 1.1, 0.), 0.125)
        self.assertAlmostEqual(capability_runner.terrain_height('steps', 2.1, 0.), 0.375)
        self.assertAlmostEqual(capability_runner.terrain_height('steps', 3.5, 0.), 0.375)

    def test_terrain_geoms_are_nonempty_for_all_terrains(self):
        for terrain in ('flat', 'slope', 'irregular', 'steps'):
            geoms = capability_runner.terrain_geoms(terrain)
            if terrain == 'flat':
                self.assertEqual(geoms, [])
            else:
                self.assertTrue(geoms)
                self.assertTrue(all('terrain_' in g for g in geoms))
        self.assertIn('quat=', ' '.join(capability_runner.terrain_geoms('slope')))

    def test_max_seconds_floors_and_override(self):
        self.assertEqual(capability_runner.max_seconds_for(0.2), 45.0)
        self.assertEqual(capability_runner.max_seconds_for(0.4), 22.5)
        self.assertEqual(capability_runner.max_seconds_for(0.4, 3.0), 3.0)


if __name__ == '__main__':
    unittest.main()
