#!/usr/bin/env python3
"""Pure tests for the 3D kinematic carrier integrator (R3-06D 迁入 lite3_tracking)."""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import kinematic3d_node as carrier  # noqa: E402


class KinematicCarrierTests(unittest.TestCase):
    def test_integrate_uses_map_velocity_and_yaw_rate(self):
        x, y, z, yaw = carrier.integrate((3., 2., .6), 0., (.2, -.1, .05, .3), .5)
        self.assertAlmostEqual(x, 3.1)
        self.assertAlmostEqual(y, 1.95)
        self.assertAlmostEqual(z, .625)
        self.assertAlmostEqual(yaw, .15)

    def test_integrate_zero_is_stationary(self):
        self.assertEqual(carrier.integrate((1., 2., 3.), .4, (0., 0., 0., 0.), 1.),
                         (1., 2., 3., .4))

    def test_support_snap_clamps_to_declared_surface(self):
        surfaces = [{'traversability': 'supported', 'z_reference': .198798,
                     'footprint': {'min_x': -1.7, 'max_x': 1.7,
                                   'min_y': -1.7, 'max_y': -.98}}]
        self.assertEqual(carrier.snap_support(0., -1.4, .19923, surfaces), .198798)
        self.assertEqual(carrier.snap_support(0., -1.4, .24, surfaces), .24)
        self.assertEqual(carrier.snap_support(0., -2.2, .19923, surfaces), .19923)


if __name__ == '__main__':
    unittest.main()
