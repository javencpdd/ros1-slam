#!/usr/bin/env python3
"""Road-network conservative route planner tests (offline)."""
import math
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import route_planner  # noqa: E402


def row(robot, terrain, speed, mean, std, time_s=None):
    return {'robot_id': robot, 'terrain': terrain, 'speed_mps': speed,
            'posterior_mean': mean, 'posterior_std': std,
            'mean_pass_time_s': time_s}


def network():
    return {
        'network_id': 'test-net',
        'nodes': [{'id': 'A', 'x': 0, 'y': 0}, {'id': 'B', 'x': 1, 'y': 0},
                  {'id': 'C', 'x': 1, 'y': 1}, {'id': 'D', 'x': 2, 'y': 0}],
        'edges': [
            {'id': 'AB', 'from': 'A', 'to': 'B', 'length_m': 10, 'terrain': 'flat'},
            {'id': 'BD', 'from': 'B', 'to': 'D', 'length_m': 10, 'terrain': 'flat'},
            {'id': 'AC', 'from': 'A', 'to': 'C', 'length_m': 6, 'terrain': 'flat'},
            {'id': 'CD', 'from': 'C', 'to': 'D', 'length_m': 8, 'terrain': 'slope'},
        ],
    }


class RoutePlannerTests(unittest.TestCase):
    def test_time_risk_cost_and_parallel_speed_edges(self):
        rows = [
            row('lite3', 'flat', 0.2, .9, .1, 20.0),
            row('lite3', 'flat', 0.4, .8, .15, 10.0),
            row('lite3', 'slope', 0.2, .95, .05, 10.0),
        ]
        result = route_planner.plan_route(network(), rows, 'lite3', 'A', 'D', lam=2.0)
        self.assertEqual(result['verdict'], 'ROUTE')
        # Via C (slope) succeeds; verify exact time = mean_time * edge_len / 4
        self.assertEqual([step['edge_id'] for step in result['steps']], ['AC', 'CD'])
        steps = result['steps']
        self.assertAlmostEqual(steps[0]['time_s'], 6 / 4 * 10.0)
        self.assertAlmostEqual(steps[1]['time_s'], 8 / 4 * 10.0)
        self.assertEqual(steps[0]['speed_mps'], 0.4)
        p1, p2 = .8 - .15, .95 - .05
        self.assertAlmostEqual(steps[0]['probability'], p1)
        self.assertAlmostEqual(steps[1]['probability'], p2)
        total_risk = -math.log(p1) - math.log(p2)
        self.assertAlmostEqual(result['risk'], total_risk)
        self.assertAlmostEqual(result['success_probability'], p1 * p2)
        self.assertAlmostEqual(result['total_cost'], result['time_s'] + 2.0 * total_risk)

    def test_lambda_prefers_safe_slower_route(self):
        rows = [
            row('lite3', 'flat', 0.4, .75, .20, 6.0),    # p=.55, fast but risky
            row('lite3', 'slope', 0.4, .99, .01, 20.0),  # p=.98, slower
        ]
        # Make direct flat route fast but risky, slope route slower but safe.
        net = {'nodes': ['A', 'B', 'C'],
               'edges': [
                   {'id': 'flat', 'from': 'A', 'to': 'B', 'length_m': 4, 'terrain': 'flat'},
                   {'id': 'flat2', 'from': 'B', 'to': 'C', 'length_m': 4, 'terrain': 'flat'},
                   {'id': 'slope', 'from': 'A', 'to': 'C', 'length_m': 4, 'terrain': 'slope'},
               ]}
        low = route_planner.plan_route(net, rows, 'lite3', 'A', 'C', lam=0.0)
        high = route_planner.plan_route(net, rows, 'lite3', 'A', 'C', lam=20.0)
        self.assertEqual([s['edge_id'] for s in low['steps']], ['flat', 'flat2'])
        self.assertEqual([s['edge_id'] for s in high['steps']], ['slope'])

    def test_planner_chooses_faster_or_slower_speed_per_edge(self):
        rows = [
            row('lite3', 'flat', 0.2, .99, .01, 20.0),
            row('lite3', 'flat', 0.4, .60, .10, 10.0),
        ]
        net = {'nodes': ['A', 'B'], 'edges': [
            {'id': 'e', 'from': 'A', 'to': 'B', 'length_m': 4, 'terrain': 'flat'}]}
        fast = route_planner.plan_route(net, rows, 'lite3', 'A', 'B', lam=0.0)
        self.assertEqual(fast['steps'][0]['speed_mps'], 0.4)
        self.assertAlmostEqual(fast['steps'][0]['time_s'], 10.0)
        safe = route_planner.plan_route(net, rows, 'lite3', 'A', 'B', lam=100.0)
        self.assertEqual(safe['steps'][0]['speed_mps'], 0.2)
        self.assertAlmostEqual(safe['steps'][0]['time_s'], 20.0)

    def test_missing_capability_fails_closed_and_reports_skipped(self):
        rows = [row('lite3', 'flat', 0.3, .9, .1, 12.0)]
        net = {'nodes': ['A', 'B'], 'edges': [
            {'id': 'e', 'from': 'A', 'to': 'B', 'length_m': 4, 'terrain': 'steps'}]}
        result = route_planner.plan_route(net, rows, 'lite3', 'A', 'B', lam=1.0)
        self.assertEqual(result['verdict'], 'NO_ROUTE')
        self.assertEqual(result['reason'], 'E_ROUTE_NO_CAPABILITY')
        self.assertTrue(result['skipped'])
        other = route_planner.plan_route(net, rows, 'm20', 'A', 'B', lam=1.0)
        self.assertEqual(other['verdict'], 'NO_ROUTE')

    def test_zero_conservative_probability_is_not_used(self):
        rows = [row('lite3', 'flat', 0.3, .3, .5, None)]
        net = {'nodes': ['A', 'B'], 'edges': [
            {'id': 'e', 'from': 'A', 'to': 'B', 'length_m': 4, 'terrain': 'flat'}]}
        result = route_planner.plan_route(net, rows, 'lite3', 'A', 'B', lam=1.0)
        self.assertEqual(result['verdict'], 'NO_ROUTE')
        self.assertEqual(result['reason'], 'E_ROUTE_NO_CAPABILITY')

    def test_directed_edges_and_validation(self):
        net = {'directed': True, 'nodes': ['A', 'B'], 'edges': [
            {'id': 'e', 'from': 'A', 'to': 'B', 'length_m': 2, 'terrain': 'flat'}]}
        rows = [row('lite3', 'flat', 0.3, .9, .1, 8.0)]
        forward = route_planner.plan_route(net, rows, 'lite3', 'A', 'B', lam=1.0)
        backward = route_planner.plan_route(net, rows, 'lite3', 'B', 'A', lam=1.0)
        self.assertEqual(forward['verdict'], 'ROUTE')
        self.assertEqual(backward['verdict'], 'NO_ROUTE')
        for bad in (
            {'nodes': ['A'], 'edges': []},
            {'nodes': ['A', 'A'], 'edges': [{'from': 'A', 'to': 'A', 'length_m': 1,
                                              'terrain': 'flat'}]},
            {'nodes': ['A', 'B'], 'edges': [{'from': 'A', 'to': 'C', 'length_m': 1,
                                              'terrain': 'flat'}]},
            {'nodes': ['A', 'B'], 'edges': [{'from': 'A', 'to': 'B', 'length_m': -1,
                                              'terrain': 'flat'}]},
        ):
            with self.subTest(net=bad):
                with self.assertRaises(route_planner.RouteError):
                    route_planner.validate_network(bad)
        with self.assertRaises(route_planner.RouteError):
            route_planner.plan_route(network(), rows, 'lite3', 'A', 'D', lam=-1)


if __name__ == '__main__':
    unittest.main()
