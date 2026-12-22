#!/usr/bin/env python3
"""Incremental live evaluator equivalence and dependency tests (card D)."""
import copy
import random
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parents[1]
ROOT = Path(__file__).resolve().parents[5]
for path in (HERE, ROOT / 'navigation/algorithms/common/geometry',
             ROOT / 'navigation/algorithms/planning/global/3d/support',
             ROOT / 'navigation/robots/capability',
             ROOT / 'navigation/platform/nav_platform/src'):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))
from navigation_traversability import map_v1, live  # noqa: E402
from test_planner_integration import PROFILE, POLICY, two_layer_map, cell, observation  # noqa: E402
import support_map as rep  # noqa: E402


def _flat_view():
    cells = {(ix, iy) for ix in range(20) for iy in range(20)}
    mapping = rep.build_support_map(
        'inc_flat', .1, [0., 0., 0.],
        [{'surface_id': 'floor', 'z_reference': 0.0, 'data_uri': 'floor://inc',
          'footprint': {'min_x': 0., 'max_x': 2., 'min_y': 0., 'max_y': 2.},
          'cells': cells, 'edges': []}], None,
        {'uri': 'fixture://inc_flat', 'sha256': 'a' * 64})
    rows = [cell('floor', ix, iy, 0.0) for ix, iy in sorted(cells)]
    obs = {'observation_id': 'obs-inc', 'source': 'fixture', 'frame': 'map',
           'map_id': 'inc_flat', 'map_version': 1, 'stamp': 999.0,
           'unknown_policy': 'keep_unknown', 'validity': {'max_age_s': 1000.0},
           'cells': rows}
    view = map_v1.compile_view(mapping, obs, PROFILE, POLICY,
                               scenario='x86_sim_fixture', now=1000.0)
    return view, mapping


class IncrementalLiveTests(unittest.TestCase):
    def _obs(self, rows, stamp=1000.0, map_id='trav_map'):
        return {'observation_id': 'inc-live', 'source': 'fixture', 'frame': 'map',
                'map_id': map_id, 'map_version': 1, 'stamp': stamp,
                'unknown_policy': 'keep_unknown', 'validity': {'max_age_s': 100.0},
                'cells': rows}

    def test_single_cell_remote_lost_delete_unknown_and_edges_match_full(self):
        mapping = two_layer_map()
        obs = observation([cell('low', 0, 0, 0.0, step_height_m=.11),
                           cell('high', 0, 0, .11, step_height_m=.11)])
        view = map_v1.compile_view(mapping, obs, PROFILE, POLICY,
                                   scenario='x86_sim_fixture', now=1000.0)
        base_rows = [cell('low', 0, 0, 0.0, step_height_m=.11),
                     cell('high', 0, 0, .11, step_height_m=.11)]
        inc = live.IncrementalLiveEvaluator(view)
        first_obs = self._obs(copy.deepcopy(base_rows))
        first = inc.update(first_obs, now=1000.5, validated=True, version=1)
        self.assertEqual(first, live.evaluate_live(view, first_obs, now=1000.5, validated=True))
        # Single cell geometry change affects step edge.
        rows = copy.deepcopy(base_rows)
        rows[1]['z_mean'] = rows[1]['z_min'] = rows[1]['z_max'] = 2.0
        changed = self._obs(rows, stamp=1000.6)
        self.assertEqual(inc.update(changed, now=1000.6, validated=True, version=2),
                         live.evaluate_live(view, changed, now=1000.6, validated=True))
        # Lost/deleted cell and unknown cell.
        rows = copy.deepcopy(base_rows)
        rows[1]['unknown'] = True
        unknown = self._obs(rows, stamp=1000.7)
        self.assertEqual(inc.update(unknown, now=1000.7, validated=True, version=3),
                         live.evaluate_live(view, unknown, now=1000.7, validated=True))
        deleted = self._obs([rows[0]], stamp=1000.8)
        self.assertEqual(inc.update(deleted, now=1000.8, validated=True, version=4),
                         live.evaluate_live(view, deleted, now=1000.8, validated=True))

    def test_dependency_invalidation_and_version_gap_full_rebuild(self):
        view, _ = _flat_view()
        rows = [cell('floor', ix, iy, 0.0) for ix in range(20) for iy in range(20)]
        inc = live.IncrementalLiveEvaluator(view)
        inc.update(self._obs(rows, map_id='inc_flat'), now=1000.5, validated=True, version=1)
        inc.register_dependency('route-a', [(0.25, 0.25, 0.0), (0.75, 0.25, 0.0)], 0.1)
        # Remote unrelated change keeps dependency valid.
        rows2 = [dict(row) for row in rows]
        rows2[19 * 20 + 19]['unknown'] = True
        inc.update(self._obs(rows2, stamp=1000.6, map_id='inc_flat'),
                   now=1000.6, validated=True, version=2)
        self.assertTrue(inc.dependency_valid('route-a'))
        # Neighbor of swept path invalidates.
        rows3 = [dict(row) for row in rows2]
        for row in rows3:
            if row['ix'] == 4 and row['iy'] == 3:
                row['unknown'] = True
        inc.update(self._obs(rows3, stamp=1000.7, map_id='inc_flat'),
                   now=1000.7, validated=True, version=3)
        self.assertFalse(inc.dependency_valid('route-a'))
        # Version gap (4 -> 6) forces full rebuild and clears unknown dependencies.
        before = inc.full_rebuilds
        inc.update(self._obs(rows3, stamp=1000.8, map_id='inc_flat'),
                   now=1000.8, validated=True, version=4)
        inc.update(self._obs(rows3, stamp=1000.9, map_id='inc_flat'),
                   now=1000.9, validated=True, version=6)
        self.assertEqual(inc.full_rebuilds, before + 1)
        self.assertFalse(inc.dependency_valid('route-a'))

    def test_stale_hold_then_fresh_rebuilds_and_dependency_persists(self):
        view, _ = _flat_view()
        rows = [cell('floor', ix, iy, 0.0) for ix in range(20) for iy in range(20)]
        inc = live.IncrementalLiveEvaluator(view)
        inc.update(self._obs(rows, map_id='inc_flat'), now=1000.5, validated=True, version=1)
        self.assertEqual(inc.evaluation['status'], 'ready')
        stale = live.evaluate_live(
            view, self._obs(rows, stamp=900.0, map_id='inc_flat'),
            now=1000.6, validated=True)
        self.assertEqual(inc.update(self._obs(rows, stamp=900.0, map_id='inc_flat'),
                                    now=1000.6, validated=True, version=2), stale)
        self.assertEqual(inc.evaluation['status'], 'hold')
        fresh_obs = self._obs(rows, stamp=1000.7, map_id='inc_flat')
        self.assertEqual(inc.update(fresh_obs, now=1000.7, validated=True, version=3),
                         live.evaluate_live(view, fresh_obs, now=1000.7, validated=True))
        self.assertEqual(inc.evaluation['status'], 'ready')
        inc.register_dependency('route-stable', [(0.25, 0.25, 0.0)], 0.1)
        rows2 = [dict(row) for row in rows]
        for row in rows2:
            if row['ix'] == 4 and row['iy'] == 4:
                row['unknown'] = True
        inc.update(self._obs(rows2, stamp=1000.8, map_id='inc_flat'),
                   now=1000.8, validated=True, version=4)
        self.assertFalse(inc.dependency_valid('route-stable'))
        rows3 = [dict(row) for row in rows2]
        rows3[0]['unknown'] = True
        inc.update(self._obs(rows3, stamp=1000.9, map_id='inc_flat'),
                   now=1000.9, validated=True, version=5)
        self.assertFalse(inc.dependency_valid('route-stable'))
        with self.assertRaises(map_v1.MapError) as raised:
            inc.update(self._obs(rows3, stamp=1010.0, map_id='inc_flat'),
                       now=1010.0, validated=True, version=4)
        self.assertEqual(raised.exception.code, 'E_TRAV_LIVE_ORDER')
        self.assertEqual(inc.version, 5)

    def test_covered_false_edge_and_random_unchanged_for_lost(self):
        mapping = two_layer_map()
        obs = observation([cell('low', 0, 0, 0.0, step_height_m=.11),
                           cell('high', 0, 0, .11, step_height_m=.11)])
        view = map_v1.compile_view(mapping, obs, PROFILE, POLICY,
                                   scenario='x86_sim_fixture', now=1000.0)
        rows = [cell('low', 0, 0, 0.0, step_height_m=.11),
                cell('high', 0, 0, .11, step_height_m=.11)]
        inc = live.IncrementalLiveEvaluator(view)
        first = self._obs(copy.deepcopy(rows))
        inc.update(first, now=1000.5, validated=True, version=1)
        rows[1]['covered'] = False
        changed = self._obs(rows, stamp=1000.6)
        self.assertEqual(inc.update(changed, now=1000.6, validated=True, version=2),
                         live.evaluate_live(view, changed, now=1000.6, validated=True))

    def test_random_sequences_equal_full_and_incremental_cheaper(self):
        view, _ = _flat_view()
        rows = [cell('floor', ix, iy, 0.0) for ix in range(20) for iy in range(20)]
        inc = live.IncrementalLiveEvaluator(view)
        full_calls = []
        inc_calls = []
        real_eval = live.evaluate_cell

        def counting(view_layers=None):
            pass

        obs = self._obs(rows, map_id='inc_flat')
        full = live.evaluate_live(view, obs, now=1000.5, validated=True)
        with mock.patch.object(live, 'evaluate_cell', side_effect=lambda c, l: (full_calls.append(1) or real_eval(c, l))):
            live.evaluate_live(view, obs, now=1000.5, validated=True)
        inc.update(obs, now=1000.5, validated=True, version=1)
        self.assertEqual(inc.evaluation, full)
        rng = random.Random(7)
        for version in range(2, 22):
            rows = [dict(row) for row in rows]
            if rng.random() < .15:
                rows.pop(rng.randrange(len(rows)))
            else:
                idx = rng.randrange(len(rows))
                choice = rng.random()
                if choice < .3:
                    rows[idx]['unknown'] = True
                elif choice < .5:
                    rows[idx]['unknown'] = False
                    rows[idx]['z_mean'] = rows[idx]['z_min'] = rows[idx]['z_max'] = rng.choice([0.0, 0.1])
                elif choice < .7:
                    rows[idx]['step_height_m'] = rng.choice([0.0, 0.13])
                else:
                    rows[idx]['overhead_clearance_m'] = rng.choice([1.0, 0.1])
            current = self._obs(rows, stamp=1000.0 + version * .1, map_id='inc_flat')
            now = 1000.0 + version * .1
            full = live.evaluate_live(view, current, now=now, validated=True)
            with mock.patch.object(live, 'evaluate_cell', side_effect=lambda c, l: (inc_calls.append(1) or real_eval(c, l))):
                inc_result = inc.update(current, now=now, validated=True, version=version)
            self.assertEqual(inc_result, full)
        self.assertLess(len(inc_calls), len(full_calls))
        self.assertGreater(inc.incremental_updates, 0)
        print('incremental_cells calls_full=%d calls_incremental=%d full_rebuilds=%d incremental_updates=%d'
              % (len(full_calls), len(inc_calls), inc.full_rebuilds, inc.incremental_updates))


if __name__ == '__main__':
    unittest.main()
