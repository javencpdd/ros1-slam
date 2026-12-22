import copy
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1]))
import support_planner as planner


def surface(name, z, box, cells=None, edges=None):
    result = {
        'surface_id': name, 'z_reference': z, 'thickness_m': 0.02,
        'representation': 'elevation_grid', 'data_uri': 'elevation://' + name,
        'traversability': 'supported', 'clearance_min_m': 0.05,
        'footprint': dict(zip(('min_x', 'max_x', 'min_y', 'max_y'), box)),
        'edges': edges or [],
    }
    if cells is not None:
        result['cells'] = {'encoding': 'rle', 'runs': cells}
    return result


def step(target, height):
    return {'to': target, 'kind': 'step', 'max_step_height_m': height,
            'bidirectional': False}


def map_with(*surfaces, obstacles=()):
    return {
        'schema_version': 3, 'map_id': 'regression', 'map_version': 1,
        'kind': 'support_map', 'frame': 'map', 'resolution': 1.0,
        'origin': [0, 0, 0], 'extent': {'width': 2, 'height': 2},
        'cell_states': ['free', 'occupied', 'unknown'],
        'unknown_policy': 'unknown_not_traversable',
        'multiple_surfaces_per_xy': len(surfaces) > 1,
        'surfaces': list(surfaces), 'obstacles': list(obstacles),
        'source': {'uri': 'fixture://support_map_v3', 'sha256': 'a' * 64},
    }


class MeasuredSupportTest(unittest.TestCase):
    def refused(self, code, value, start, goal, **config):
        with self.assertRaises(planner.PlannerError) as raised:
            planner.plan(value, start, goal, **config)
        self.assertEqual(raised.exception.code, code)

    def test_explicit_empty_mask_does_not_get_a_box(self):
        for runs in ([], [[0, 0, 0]], [[0, 0, -1]]):
            with self.subTest(runs=runs):
                empty = surface('level', 0.0, [0, 2, 0, 2], runs)
                self.refused('E_PLAN_GOAL_INVALID', map_with(empty),
                             (0.5, 0.5, 0), (1.5, 0.5, 0))

    def test_empty_middle_layer_cannot_be_a_portal(self):
        low = surface('low', 0.0, [0, 1, 0, 1], [[0, 0, 1]], [step('middle', .3)])
        middle = surface('middle', 0.3, [0, 1, 0, 1], [], [step('high', .3)])
        high = surface('high', 0.6, [0, 1, 0, 1], [[0, 0, 1]])
        self.refused('E_PLAN_NO_ROUTE', map_with(low, middle, high),
                     (.5, .5, 0), (.5, .5, .6))
        middle['cells']['runs'] = [[0, 0, 0]]
        self.refused('E_PLAN_NO_ROUTE', map_with(low, middle, high),
                     (.5, .5, 0), (.5, .5, .6))

    def test_goal_prefers_nearest_height_but_start_still_picks_support_below(self):
        low = surface('low', 0.0, [0, 1, 0, 1], [[0, 0, 1]], [step('high', .09)])
        high = surface('high', 0.09, [0, 1, 0, 1], [[0, 0, 1]])
        value = map_with(low, high)
        result = planner.plan(value, (.5, .5, .08999), (.5, .5, .08999))
        self.assertEqual([point[3] for point in result['path']], ['low', 'high'])
        self.refused('E_PLAN_GOAL_INVALID', value, (.5, .5, 0), (.5, .5, .045))

    def test_diagonal_does_not_connect_an_unknown_corner(self):
        floor = surface('floor', 0.0, [0, 2, 0, 2], [[0, 0, 1], [1, 1, 1]])
        self.refused('E_PLAN_NO_ROUTE', map_with(floor), (.5, .5, 0), (1.5, 1.5, 0))
        floor['cells']['runs'] = [[0, 0, 2], [1, 0, 2]]
        self.assertEqual(len(planner.plan(map_with(floor), (.5, .5, 0), (1.5, 1.5, 0))['path']), 2)

    def test_measured_endpoint_connection_checks_thin_obstacle(self):
        floor = surface('floor', 0, [0, 1, 0, 1], [[0, 0, 1]])
        obstacle = {'obstacle_id': 'thin', 'min': [.30, 0, 0], 'max': [.31, 1, .4]}
        self.refused('E_PLAN_NO_ROUTE', map_with(floor, obstacles=[obstacle]),
                     (.1, .5, 0), (.9, .5, 0), robot_radius_m=0, robot_height_m=.2)

    def test_portal_segment_checks_third_surface_clearance(self):
        low = surface('low', 0, [0, 1.05, 0, 1], [[0, 0, 1]], [step('high', .20)])
        high = surface('high', .20, [.95, 2, 0, 1], [[0, 1, 1]])
        roof = surface('roof', .30, [.8, 1.2, .4, .6])
        start, finish = (.5, .5, 0), (1.5, .5, .20)
        policy = {'min_clearance_m': .25}
        self.assertTrue(planner.plan(map_with(low, high), start, finish, **policy)['ok'])
        with_roof = copy.deepcopy(low)
        with_roof['edges'].append(step('roof', .30))
        self.refused('E_PLAN_NO_ROUTE', map_with(with_roof, high, roof), start, finish, **policy)

    def test_slope_checks_actual_portal_angle(self):
        low = surface('low', 0, [0, 1.05, 0, 1], [[0, 0, 1]],
                      [{'to': 'high', 'kind': 'slope', 'max_slope_deg': 10, 'bidirectional': False}])
        high = surface('high', .20, [.95, 2, 0, 1], [[0, 1, 1]])
        start, finish = (.5, .5, 0), (1.5, .5, .20)
        self.refused('E_PLAN_NO_ROUTE', map_with(low, high), start, finish)
        low['edges'][0]['max_slope_deg'] = 12
        self.assertTrue(planner.plan(map_with(low, high), start, finish)['ok'])


if __name__ == '__main__':
    unittest.main()
