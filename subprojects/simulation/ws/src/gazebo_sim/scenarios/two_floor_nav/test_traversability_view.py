"""Rebuild and verify the two_floor open-scene static traversability view."""
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = Path(__file__).resolve().parents[7]
sys.path.insert(0, str(REPO / 'navigation/algorithms/common/traversability'))
from navigation_traversability import builder, map_v1  # noqa: E402
sys.path.insert(0, str(REPO / 'navigation/algorithms/planning/global/3d/support'))
sys.path.insert(0, str(REPO / 'navigation/algorithms/planning/global/3d/pct'))
import pct_planner  # noqa: E402
import support_planner  # noqa: E402

PROFILE = REPO / 'navigation/platform/nav_platform/configs/robot/lite3_robot_v2.json'
POLICY = REPO / 'navigation/platform/nav_platform/configs/robot/lite3_x86_sim_policy.json'
MAP = HERE / 'maps/open.json'
OBS = HERE / 'maps/traversability/open.geometry_observation.json'
VIEW = HERE / 'maps/traversability/open.x86_sim.v1.json'


class TwoFloorViewTests(unittest.TestCase):
    def test_artifact_rebuilds_byte_identical_and_matches_map(self):
        mapping = json.loads(MAP.read_text(encoding='utf-8'))
        observation = json.loads(OBS.read_text(encoding='utf-8'))
        rebuilt_obs = builder.observation_from_support_geometry(
            mapping, overhead_clearance_m=10.0,
            source='two_floor_scene_geometry',
            observation_id='two_floor_open_geometry_v1')
        self.assertEqual(map_v1.canonical_bytes(rebuilt_obs),
                         map_v1.canonical_bytes(observation))
        view, observed = builder.build_view(
            profile_path=PROFILE, policy_path=POLICY, scenario='two_floor_nav',
            support_map=mapping, observation=observation)
        self.assertEqual(observed, observation)
        self.assertEqual(map_v1.canonical_bytes(view), VIEW.read_bytes())
        loaded = map_v1.load_view(VIEW, profile_path=PROFILE, policy_path=POLICY,
                                  scenario='two_floor_nav')
        map_v1.verify_view_for_map(loaded, mapping)
        cells = {(layer['surface_id'], cell['ix'], cell['iy']): cell
                 for layer in loaded['layers'] for cell in layer['cells']}
        # The declared upper-layer detour box must be static-blocked in the view,
        # without blocking the independent lower layer at the same XY cells.
        for ix in (-30, -29):
            for iy in range(-17, -13):
                upper = cells[('upper_floor', ix, iy)]
                self.assertEqual(upper['class'], 'blocked', (ix, iy))
                self.assertFalse(upper['passable'], (ix, iy))
                self.assertEqual(upper['geometry']['overhead_clearance_m'], 0.0)
                self.assertIn('overhead_clearance_m', upper['constraints'])
                lower = cells[('ground_floor', ix, iy)]
                self.assertTrue(lower['passable'], (ix, iy))
                self.assertAlmostEqual(lower['geometry']['overhead_clearance_m'], 1.1)
        self.assertEqual(loaded['summary']['cells']['unknown'], 0)
        self.assertGreater(loaded['summary']['cells']['blocked'], 0)
        self.assertLess(loaded['summary']['cells']['passable'], 6000)
        self.assertEqual(loaded['summary']['edges']['unknown'], 0)
        self.assertGreater(loaded['summary']['edges']['passable'], 0)
        self.assertFalse(loaded['grants_motion'])
        self.assertEqual(loaded['real_robot'], 'prohibited')

    def test_static_box_blocks_direct_and_detour_sweep_passes(self):
        loaded = map_v1.load_view(VIEW, profile_path=PROFILE, policy_path=POLICY,
                                  scenario='two_floor_nav')
        radius = float(loaded['capability']['limits']['circumscribed_radius_m'])
        direct = [(-5.0, -3.0, 1.1, 'upper_floor'),
                  (-6.9, -2.9, 1.1, 'upper_floor')]
        with self.assertRaises(map_v1.MapError) as raised:
            map_v1.verify_route_path(loaded, direct, 0.2, radius=radius)
        self.assertEqual(raised.exception.code, 'E_TRAV_VIEW_BLOCKED')
        detour = [(-5.0, -2.1, 1.1, 'upper_floor'),
                  (-6.0, -2.1, 1.1, 'upper_floor'),
                  (-6.7, -2.4, 1.1, 'upper_floor'),
                  (-6.9, -2.9, 1.1, 'upper_floor')]
        self.assertTrue(map_v1.verify_route_path(loaded, detour, 0.2, radius=radius))

    def test_global_planners_avoid_stair_edge_for_body_sweep(self):
        mapping = json.loads(MAP.read_text(encoding='utf-8'))
        loaded = map_v1.load_view(VIEW, profile_path=PROFILE, policy_path=POLICY,
                                  scenario='two_floor_nav')
        radius = float(loaded['capability']['limits']['circumscribed_radius_m'])
        index = map_v1.ViewIndex(loaded)
        self.assertFalse(map_v1.sweep_point_open(
            loaded, index, (3.1, 1.9, 0.22), 0.2, radius, sid='step02'))
        self.assertTrue(map_v1.sweep_point_open(
            loaded, index, (3.1, 1.5, 0.22), 0.2, radius, sid='step02'))
        start = (6.57, 3.64, 0.0)
        goal = (-5.96, 2.8, 1.1)
        for name, planner in (('support', support_planner), ('pct', pct_planner)):
            with self.subTest(planner=name):
                result = planner.plan(
                    mapping, start, goal, budget=50000,
                    robot_radius_m=0.35, robot_height_m=0.5,
                    min_clearance_m=0.55, traversability_map=loaded)
                map_v1.verify_route_path(
                    loaded, result['path'], 0.2, radius=radius,
                    exempt_cells=index.static_box_cells)
                deep_stairs = [point for point in result['path']
                               if 0.2 < float(point[2]) < 1.1]
                self.assertTrue(deep_stairs, name)
                self.assertLessEqual(
                    max(float(point[1]) for point in deep_stairs), 1.6 + 1e-9, name)

    def test_geometry_observation_requires_explicit_clearance(self):
        mapping = json.loads(MAP.read_text(encoding='utf-8'))
        with self.assertRaises(map_v1.MapError) as raised:
            builder.observation_from_support_geometry(
                mapping, overhead_clearance_m=None, observation_id='bad')
        self.assertEqual(raised.exception.code, 'E_TRAV_OBSERVATION_INVALID')


if __name__ == '__main__':
    unittest.main()
