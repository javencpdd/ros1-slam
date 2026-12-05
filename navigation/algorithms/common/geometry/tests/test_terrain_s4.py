"""R3-03 S4：同 XY 多层、未知不自由、断桥不误连、坡度几何、动态障碍时效。"""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str((Path(__file__).resolve().parents[5] / 'navigation' / 'interfaces').resolve()))
sys.path.insert(0, str((Path(__file__).resolve().parents[5] / 'navigation' / 'algorithms' / 'common' / 'geometry').resolve()))
import support_map as rep  # noqa: E402

SOURCE = {'uri': 'design://terrain', 'sha256': 'c' * 64}


def stacked():
    return rep.build_support_map(
        'terrain_map', 0.1, [-5.0, -5.0, 0.0],
        [{'surface_id': 'ground', 'z_reference': 0.0, 'data_uri': 'g.json',
          'footprint': {'min_x': -5, 'min_y': -5, 'max_x': 5, 'max_y': 5},
          'edges': [{'to': 'mezz', 'kind': 'slope', 'max_slope_deg': 12.0,
                     'bidirectional': True}]},
         {'surface_id': 'mezz', 'z_reference': 0.6, 'data_uri': 'm.json',
          'footprint': {'min_x': 2, 'min_y': 1, 'max_x': 4, 'max_y': 3},
          'edges': [{'to': 'ground', 'kind': 'slope', 'max_slope_deg': 12.0,
                     'bidirectional': True}]}],
        None, SOURCE)


class LayeringTests(unittest.TestCase):
    def test_same_xy_keeps_all_layers(self):
        column = rep.column_at(stacked(), 3.0, 2.0)
        self.assertEqual(column.heights(), [0.0, 0.6])
        self.assertEqual(column.surface_at(0.6), 'mezz')
        self.assertAlmostEqual(column.clearance(0.0), 0.6)

    def test_unobserved_is_unknown_not_free(self):
        grid = rep.EvidenceGrid(free_threshold=1)
        self.assertEqual(grid.state(1.0, 2.0, 0.0), 'unknown')
        grid.add_free_evidence(1.0, 2.0, 0.0)
        self.assertEqual(grid.state(1.0, 2.0, 0.0), 'free')


class ConnectivityTests(unittest.TestCase):
    def test_gap_is_not_bridged_by_advice(self):
        left = {'surface_id': 'left', 'z_reference': 0.0,
                'footprint': {'min_x': 0, 'min_y': 0, 'max_x': 1, 'max_y': 1}}
        right = {'surface_id': 'right', 'z_reference': 0.0,
                 'footprint': {'min_x': 3, 'min_y': 0, 'max_x': 4, 'max_y': 1}}
        self.assertEqual(rep.suggest_edges([left, right], 0.10, 0.25), [])
        near = rep.suggest_edges([left, dict(right, footprint={
            'min_x': 1.05, 'min_y': 0, 'max_x': 2.05, 'max_y': 1})], 0.10, 0.25)
        self.assertEqual(len(near), 1)
        self.assertTrue(near[0]['advisory_only'])
        # 建议不写进地图：没有显式 edges 时断桥不能靠"几何邻近"自动成立，
        # 建图会以 E_MAP_DISCONNECTED 拒绝，而不是静默连通。
        with self.assertRaises(rep.RepresentationError) as caught:
            rep.build_support_map(
                'bridge_map', 0.1, [0.0, 0.0, 0.0],
                [{'surface_id': 'left', 'z_reference': 0.0, 'data_uri': 'l.json',
                  'footprint': {'min_x': 0, 'min_y': 0, 'max_x': 1, 'max_y': 1},
                  'edges': []},
                 {'surface_id': 'right', 'z_reference': 0.0, 'data_uri': 'r.json',
                  'footprint': {'min_x': 1.05, 'min_y': 0, 'max_x': 2.05, 'max_y': 1},
                  'edges': []}], None, SOURCE)
        self.assertEqual(caught.exception.code, 'E_REP_CONTRACT')
        self.assertIn('E_MAP_DISCONNECTED', caught.exception.detail)


class SlopeTests(unittest.TestCase):
    def test_geometry_slope_and_declared_limit(self):
        lower = {'surface_id': 'ground', 'z_reference': 0.0,
                 'footprint': {'min_x': 0, 'min_y': 0, 'max_x': 1, 'max_y': 1}}
        upper = {'surface_id': 'mezz', 'z_reference': 0.6,
                 'footprint': {'min_x': 3, 'min_y': 0, 'max_x': 4, 'max_y': 1}}
        self.assertAlmostEqual(rep.edge_slope_deg(lower, upper), 16.699, places=3)
        self.assertFalse(rep.edge_within_declared_slope(
            {'max_slope_deg': 12.0}, lower, upper))
        self.assertTrue(rep.edge_within_declared_slope(
            {'max_slope_deg': 20.0}, lower, upper))
        with self.assertRaises(rep.RepresentationError) as caught:
            rep.edge_within_declared_slope({}, lower, upper)
        self.assertEqual(caught.exception.code, 'E_REP_EDGE_SLOPE')


class DynamicObstacleTests(unittest.TestCase):
    def observation(self, **overrides):
        value = {'x': 1.0, 'y': 2.0, 'z_min': 0.0, 'z_max': 0.4,
                 'stamp': 100.0, 'ttl_s': 2.0, 'source_digest': 'd' * 64}
        value.update(overrides)
        return value

    def test_active_expired_and_stale_source(self):
        active = rep.active_obstacles([self.observation()], 101.5, 'd' * 64)
        self.assertEqual(len(active), 1)
        self.assertAlmostEqual(active[0]['age_s'], 1.5)
        self.assertEqual(rep.active_obstacles([self.observation()], 102.5, 'd' * 64), [])
        with self.assertRaises(rep.RepresentationError) as caught:
            rep.active_obstacles([self.observation()], 101.0, 'e' * 64)
        self.assertEqual(caught.exception.code, 'E_REP_OBS_SOURCE')

    def test_future_stamp_is_rejected(self):
        with self.assertRaises(rep.RepresentationError) as caught:
            rep.active_obstacles([self.observation()], 99.0, 'd' * 64)
        self.assertEqual(caught.exception.code, 'E_REP_OBS_FUTURE')

    def test_map_identity_must_match(self):
        identity = {'map_id': 'terrain_map', 'map_version': 2,
                    'source_sha256': 'd' * 64}
        observation = self.observation(map=dict(identity))
        active = rep.active_obstacles([observation], 101.0,
                                      map_identity=identity)
        self.assertEqual(len(active), 1)
        stale = dict(identity, map_version=1)
        with self.assertRaises(rep.RepresentationError) as caught:
            rep.active_obstacles([observation], 101.0, map_identity=stale)
        self.assertEqual(caught.exception.code, 'E_REP_OBS_SOURCE')


if __name__ == '__main__':
    unittest.main()
