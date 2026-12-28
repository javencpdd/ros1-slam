#!/usr/bin/env python3
"""Contract tests for the console world-scene generator (read-only, temp output)."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
SCRIPT = HERE / 'build_world_scenes.py'
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
SPEC = importlib.util.spec_from_file_location('build_world_scenes', SCRIPT)
SCENES = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SCENES)


class WorldSceneTest(unittest.TestCase):
    def test_source_path_uses_sim_then_console_root(self):
        self.assertEqual(
            SCENES.relative_source(SCENES.SIM / 'ws/demo.world'),
            'ws/demo.world',
        )
        self.assertEqual(
            SCENES.relative_source(SCENES.ROOT / 'fixtures/demo.world'),
            'fixtures/demo.world',
        )

    def test_pose_composition_yaw(self):
        matrix = SCENES.pose_matrix('0 0 0 0 0 1.5707963267948966')
        point = SCENES.transform_point(matrix, [1.0, 0.0, 0.0])
        self.assertAlmostEqual(point[0], 0.0, places=5)
        self.assertAlmostEqual(point[1], 1.0, places=5)

    def test_generated_scenes(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run([
                sys.executable, str(SCRIPT),
                '--only', 'm1_world', 'test_yard',
                '--out', tmp,
            ], cwd=str(REPO), capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            out = Path(tmp)

            m1 = json.loads((out / 'm1_world.json').read_text(encoding='utf-8'))
            self.assertEqual(m1['schema'], 'v8-world-scene/v1')
            self.assertEqual(len(m1['boxes']), 9)
            names = {box['name'].split('/')[0] for box in m1['boxes']}
            self.assertIn('obs_1', names)
            self.assertIn('perimeter_north', names)
            obs1 = next(box for box in m1['boxes'] if box['name'].startswith('obs_1/'))
            self.assertEqual(obs1['size'], [0.8, 0.8, 0.8])
            self.assertEqual(obs1['color'], [0.8, 0.4, 0.2])
            self.assertEqual(len(obs1['matrix']), 16)

            yard = json.loads((out / 'test_yard.json').read_text(encoding='utf-8'))
            self.assertEqual(yard['schema'], 'v8-world-scene/v1')
            self.assertEqual(len(yard['boxes']), 716)
            yard_names = {box['name'].split('/')[0] for box in yard['boxes']}
            self.assertEqual(yard_names, {
                'stairs_easy', 'stairs_mid', 'stairs_steep', 'wall_h080', 'wall_h045',
                'ramp_envelope', 'sidewall_envelope', 'stairs_blocked_mid'})
            self.assertGreater(yard['bounds'][3], 7.0)
            self.assertGreater(yard['bounds'][4], 6.0)

            index = json.loads((out / 'worlds.json').read_text(encoding='utf-8'))
            self.assertEqual(len(index['worlds']), 2)
            self.assertEqual({item['id'] for item in index['worlds']},
                             {'m1_world', 'test_yard'})


if __name__ == '__main__':
    unittest.main()
