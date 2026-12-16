import copy
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1]))
sys.path.insert(0, str(HERE.parents[2] / 'support'))
import pct_planner as planner
import route_contract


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
        'source': {'uri': 'fixture://pct', 'sha256': 'a' * 64},
    }


def identity(**overrides):
    value = {
        'request_id': 'req-1', 'mission_id': 'mission-1', 'task_id': 'task-1',
        'session_id': 'session-1', 'sender': '/test', 'robot_id': 'sim',
        'capability_version': 'unspecified', 'map_id': 'regression', 'map_version': 1,
        'goal_seq': 1, 'execution_generation': 1, 'created_at': 10.0,
        'reference_type': 'path',
    }
    value.update(overrides)
    return value


class TomogramTest(unittest.TestCase):
    def refused(self, code, value, start, goal, **config):
        with self.assertRaises(planner.PlannerError) as raised:
            planner.plan(value, start, goal, **config)
        self.assertEqual(raised.exception.code, code)

    def test_tomogram_stacks_same_xy_layers_and_finds_step(self):
        low = surface('low', 0.0, [0, 1, 0, 1], [[0, 0, 1]], [step('high', 0.30)])
        high = surface('high', 0.30, [0, 1, 0, 1], [[0, 0, 1]])
        value = map_with(low, high)
        tomogram = planner.build_tomogram(value)
        self.assertEqual(tomogram['stats']['column_count'], 1)
        self.assertEqual(tomogram['stats']['layer_count'], 2)
        self.assertEqual(tomogram['stats']['max_layers_per_column'], 2)
        result = planner.plan(value, (0.5, 0.5, 0.0), (0.5, 0.5, 0.30))
        self.assertEqual(result['backend'], 'pct')
        self.assertEqual([point[3] for point in result['path']], ['low', 'high'])
        self.assertEqual(result['transitions'][0]['kind'], 'step')
        self.assertEqual(result['transitions'][0]['from_surface'], 'low')
        self.assertEqual(result['transitions'][0]['to_surface'], 'high')
        self.assertAlmostEqual(result['length'], 0.30, places=3)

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

    def test_goal_prefers_nearest_height_but_start_picks_support_below(self):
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
        self.assertTrue(planner.plan(map_with(low, high), start, finish,
                                     min_clearance_m=.25)['ok'])
        with_roof = copy.deepcopy(low)
        with_roof['edges'].append(step('roof', .30))
        self.refused('E_PLAN_NO_ROUTE', map_with(with_roof, high, roof), start, finish,
                     min_clearance_m=.25)

    def test_slope_checks_actual_portal_angle(self):
        low = surface('low', 0, [0, 1.05, 0, 1], [[0, 0, 1]],
                      [{'to': 'high', 'kind': 'slope', 'max_slope_deg': 10,
                        'bidirectional': False}])
        high = surface('high', .20, [.95, 2, 0, 1], [[0, 1, 1]])
        start, finish = (.5, .5, 0), (1.5, .5, .20)
        self.refused('E_PLAN_NO_ROUTE', map_with(low, high), start, finish)
        low['edges'][0]['max_slope_deg'] = 12
        result = planner.plan(map_with(low, high), start, finish)
        self.assertTrue(result['ok'])
        self.assertEqual(result['transitions'][0]['kind'], 'slope')

    def test_budget_and_cancel_are_reported_distinctly(self):
        floor = surface('floor', 0, [0, 2, 0, 2],
                        [[0, 0, 1], [1, 0, 1], [1, 1, 1]])
        value = map_with(floor)
        self.refused('E_PLAN_BUDGET_EXCEEDED', value, (.5, .5, 0), (1.5, 1.5, 0), budget=1)
        calls = {'n': 0}

        def cancel():
            calls['n'] += 1
            return calls['n'] > 1

        self.refused('E_PLAN_CANCELLED', value, (.5, .5, 0), (1.5, 1.5, 0), cancel=cancel)

    def test_reference_route_uses_pct_backend_and_envelope(self):
        low = surface('low', 0.0, [0, 1, 0, 1], [[0, 0, 1]], [step('high', 0.30)])
        high = surface('high', 0.30, [0, 1, 0, 1], [[0, 0, 1]])
        value = map_with(low, high)
        result = planner.plan(value, (0.5, 0.5, 0.0), (0.5, 0.5, 0.30))
        route = planner.reference_route(result, value, identity(), revision=2)
        self.assertEqual(route['backend'], 'pct')
        self.assertEqual(route['type_id'], route_contract.ROUTE_TYPE_ID)
        self.assertEqual(route['route_id'], 'req-1')
        self.assertEqual(route['revision'], 2)
        self.assertTrue(route_contract.validate_route(route))
        self.assertTrue(route_contract.validate_reference_route(route))
        self.assertEqual(route['transitions'][0]['kind'], 'step')

    def test_plan_reference_deadline_reports_expired(self):
        low = surface('low', 0.0, [0, 1, 0, 1], [[0, 0, 1]])
        value = map_with(low)
        request = {'map': value, 'start': (0.5, 0.5, 0.0), 'goal': (0.5, 0.5, 0.0)}
        task = identity(deadline_s=0.5)
        output = planner.plan_reference(request, task, revision=1,
                                        clock=lambda: 10.0)
        self.assertEqual(output['outcome'], 'ALREADY_AT_GOAL')
        with self.assertRaises(route_contract.RouteError) as raised:
            planner.plan_reference({'map': value, 'start': (0.5, 0.5, 0.0),
                                    'goal': (1.5, 0.5, 0.0)},
                                   identity(deadline_s=0.5), revision=1,
                                   clock=lambda: 10.6)
        self.assertEqual(raised.exception.code, 'E_REFERENCE_EXPIRED')


if __name__ == '__main__':
    unittest.main()
