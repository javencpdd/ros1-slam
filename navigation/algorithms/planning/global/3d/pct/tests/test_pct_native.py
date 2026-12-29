"""Negative cases for the boundary between PCT_planner and the support-map contract."""
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from test_pct_planner import identity, map_with, planner, step, surface
import pct_native


def reply(*nodes, proposal=()):
    return dict(nodes=nodes, proposal=proposal, expansions=1, diagnostics=dict(
        engine='native', upstream=pct_native.REVISION, device='fixture',
        cuda_ms=dict(t_map=1., t_trav=2., t_simp=3.)))


class NativeTest(unittest.TestCase):
    start = (.5, .5, 0.)
    goal = (1.5, .5, 0.)

    def setUp(self):
        self.mapping = map_with(surface('ground', 0., [0, 2, 0, 2]))

    def test_missing_runtime_never_selects_cpu(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(pct_native, 'ROOT', Path(folder)):
            with self.assertRaisesRegex(planner.PlannerError, 'E_PLAN_NATIVE_UNAVAILABLE'):
                planner.plan(self.mapping, self.start, self.goal, engine='native')
            cpu = planner.plan(self.mapping, self.start, self.goal, engine='cpu')
            self.assertEqual(cpu['tomogram']['engine'], 'cpu')

    def test_one_search_for_route_and_path_preserves_source_clock(self):
        request = dict(map=self.mapping, start=self.start, goal=self.goal)
        with mock.patch.object(pct_native, 'run_worker', return_value=reply((0, 0, 0), (0, 1, 0))) as worker:
            path, route = planner.plan_with_reference(
                request, identity(), engine='native', clock=lambda: 10.2, default_validity_s=1.)
            worker.assert_called_once()
            self.assertEqual(route['validity'], dict(valid_from=10.2, valid_until=11.))
            self.assertEqual([list(pt[:3]) for pt in path['path']], [pt['xyz'] for pt in route['path']])
            self.assertEqual(path['tomogram']['path_source'], 'pct_astar')
            with self.assertRaisesRegex(planner.route_contract.RouteError, 'E_REFERENCE_EXPIRED'):
                planner.plan_with_reference(
                    request, identity(), engine='native', clock=lambda: 11., default_validity_s=1.)
            worker.assert_called_once()

    def test_worker_cannot_create_a_portal_or_cut_a_corner(self):
        layers = map_with(surface('lo', 0., [0, 2, 0, 2], edges=[step('hi', .30)]),
                          surface('hi', .30, [0, 2, 0, 2]))
        diagonal = map_with(surface('lo', 0., [0, 2, 0, 2], [[0, 0, 1], [1, 1, 1]]))
        for mapping, goal, last in ((layers, (1.5, .5, .30), (1, 1, 0)),
                                    (diagonal, (1.5, 1.5, 0.), (0, 1, 1))):
            with mock.patch.object(pct_native, 'run_worker', return_value=reply((0, 0, 0), last)):
                with self.assertRaisesRegex(planner.PlannerError, 'forbidden edge'):
                    planner.plan(mapping, self.start, goal, engine='native')

    def test_wrong_worker_revision_or_endpoint_is_rejected(self):
        wrong = reply((0, 0, 0), (0, 1, 0))
        wrong['diagnostics']['upstream'] = 'other'
        for value in (wrong, reply((0, 0, 0)), reply((0, 0, 0), (-1, 1, 0))):
            with mock.patch.object(pct_native, 'run_worker', return_value=value):
                with self.assertRaisesRegex(planner.PlannerError, 'E_PLAN_NATIVE'):
                    planner.plan(self.mapping, self.start, self.goal, engine='native')

    def test_unsafe_smoothing_keeps_native_cells(self):
        for mid, expected in [((1., .5), 'pct_gpmp'), ((.75, 1.4), 'pct_astar')]:
            value = reply((0, 0, 0), (0, 1, 0), proposal=[self.start[:2], mid, self.goal[:2]])
            with mock.patch.object(pct_native, 'run_worker', return_value=value):
                result = planner.plan(self.mapping, self.start, self.goal, engine='native')
            self.assertEqual(result['tomogram']['path_source'], expected)
            self.assertEqual(len(result['path']), 3 if expected == 'pct_gpmp' else 2)

    def test_running_worker_is_reaped_when_cancelled(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(pct_native, 'ROOT', Path(folder)):
            (Path(folder) / 'worker.py').write_text('import time\ntime.sleep(30)\n')
            with mock.patch.object(pct_native.subprocess, 'Popen') as spawn:
                process = spawn.return_value
                process.poll.return_value = None
                with self.assertRaisesRegex(planner.PlannerError, 'E_PLAN_CANCELLED'):
                    pct_native.run_worker({}, mock.Mock(side_effect=[False, True]))
                process.kill.assert_called_once()
                process.wait.assert_called_once()


if __name__ == '__main__':
    unittest.main()
