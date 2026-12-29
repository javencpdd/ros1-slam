#!/usr/bin/env python3
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import scan_local_bridge as bridge


class ScanLocalBridgeTests(unittest.TestCase):
    def test_terminal_spline_keeps_last_actual_segment(self):
        path = [(0., 0., 1.1, 'upper'), (.2, 0., 1.1, 'upper'), (.4, 0., 1.1, 'upper')]
        spline = [(.36, 0., 1.13), (.4, 0., 1.52)]
        result = bridge.bspline_route_slice(path, spline, (.35, 0., 1.1), (.4, 0., 1.1), .44)
        self.assertEqual(result, path[-2:])
        duplicate = path + [(.4000000000000001, 0., 1.1, 'upper')]
        self.assertEqual(bridge.bspline_route_slice(duplicate, spline, (.35, 0., 1.1),
                                                     (.4, 0., 1.1), .44), path[-2:])
        self.assertEqual(bridge.bspline_route_slice([], spline, path[0], path[-1]), [])

    def test_projection_preserves_small_terminal_settling_only(self):
        path = [(0., 0., 0., 'ground'), (.2, 0., 0., 'ground')]
        pts = [(.15, .001, .4), (.1474, .002, .4)]

        def project(nodes, samples):
            return bridge.project_points_to_route({}, nodes, samples, .2, view_index=bridge.types.SimpleNamespace(cell=lambda *_: {'passable': True}))

        result = project(path, pts)
        self.assertEqual([p[:2] for p in result], [p[:2] for p in pts])
        self.assertIsNone(project(path, pts + [(.1449, .002, .4)]))
        self.assertIsNone(project([path[0], (.2, 0., .1, 'step')], pts))

    def test_fixture_obstacles_bind_to_map_and_time(self):
        ref = dict(map_id='m', map_version=1)
        box = dict(map=ref, stamp=1., velocity=[.2, -.1, 0.], min=[0., 0., 0.], max=[1., 1., 1.])
        self.assertEqual(bridge.moving_boxes([box], 3., ref)[0]['min'], [.4, -.2, 0.])
        for bad in (dict(map=dict(ref, map_id='wrong')), dict(stamp=5.),
                    dict(velocity=[0., math.nan, 0.]), dict(min=[2., 0., 0.])):
            with self.assertRaises(ValueError):
                bridge.moving_boxes([dict(box, **bad)], 3., ref)

    def test_rotate_world_and_yaw(self):
        self.assertEqual(bridge.rotate_xy(1.0, 0.0, 0.0), (1.0, 0.0))
        x, y = bridge.rotate_xy(1.0, 0.0, math.pi / 2)
        self.assertAlmostEqual(x, 0.0, places=9)
        self.assertAlmostEqual(y, 1.0, places=9)

    def test_straight_reference_endpoint(self):
        points = bridge.straight_reference((0.0, 0.0, 0.0), (1.0, 0.0, 0.11))
        self.assertGreaterEqual(len(points), 2)
        self.assertEqual(points[0], (0.0, 0.0, 0.0))
        self.assertAlmostEqual(points[-1][0], 1.0)
        self.assertAlmostEqual(points[-1][2], 0.11)

    def test_transform_identity_and_translation(self):
        identity = (0.0, 0.0, 0.0, 1.0)
        out = bridge.transform_points([(1.0, 2.0, 3.0)], (0.5, -0.5, 0.25), identity)
        self.assertEqual(out, [(1.5, 1.5, 3.25)])

    def test_command_velocity_fails_closed_without_localization_or_after_arrival(self):
        self.assertEqual(bridge.command_velocity(0.4, 0.1, 0.0, False, False), (0.0, 0.0))
        self.assertEqual(bridge.command_velocity(0.4, 0.1, 0.0, True, True), (0.0, 0.0))
        self.assertEqual(bridge.command_velocity(0.4, 0.1, 0.0, False, True, True), (0.0, 0.0))
        self.assertEqual(bridge.command_velocity(0.4, 0.1, 0.0, False, True), (0.4, 0.1))

    def test_reference_points_clip_to_pose_and_active_goal(self):
        path = [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (2.0, 0.0, 0.0), (3.0, 0.0, 0.0)]
        points = bridge.reference_points(path, (0.9, 0.0, 0.0), (2.1, 0.0, 0.0))
        self.assertEqual(points[0], (0.9, 0.0, 0.0))
        self.assertEqual(points[-1], (2.1, 0.0, 0.0))
        self.assertNotIn((3.0, 0.0, 0.0), points)
        self.assertIn((1.0, 0.0, 0.0), points)


if __name__ == '__main__':
    unittest.main()
