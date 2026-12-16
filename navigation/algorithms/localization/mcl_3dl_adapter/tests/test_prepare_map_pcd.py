from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import prepare_map_pcd as prep


class PrepareMapPcdTest(unittest.TestCase):
    def test_pitch_yaw_translation(self):
        points = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])
        out = prep.apply_transform(points, (0.0, 0.0, 0.45, 0.0, 15.0))
        self.assertAlmostEqual(out[0, 2], 0.45)
        self.assertAlmostEqual(out[1, 0], np.cos(np.radians(15.0)))
        self.assertAlmostEqual(out[1, 2], 0.45 - np.sin(np.radians(15.0)))
        self.assertAlmostEqual(out[2, 1], 1.0)

    def test_binary_pcd_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / 'map.pcd')
            points = np.array([[1.0, 2.0, 3.0], [-1.0, 0.5, 0.25]], dtype='<f4')
            prep.write_pcd(path, points)
            _rows, xyz = prep.read_pcd(path)
            self.assertEqual(xyz.shape, (2, 3))
            self.assertTrue(np.allclose(xyz, points))


if __name__ == '__main__':
    unittest.main()
