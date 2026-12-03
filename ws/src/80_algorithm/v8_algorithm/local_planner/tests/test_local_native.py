"""Counterexamples for native receding-horizon 3D planning and cutoff."""
import copy
import json
import sys
import unittest
from unittest import mock
from dataclasses import replace
from pathlib import Path

# 2026-11-18（M7）：测试已移入 tests/，HERE 指回包目录以保持派生语义。
HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str((Path(__file__).resolve().parent / '../../../..' / '80_algorithm/v8_algorithm/representation').resolve()))
import support_map
import local_native as native
import evaluate
import importlib.util
_ros_spec = importlib.util.spec_from_file_location('v8_native_local_ros', HERE / 'ros_node.py')
ros_node = importlib.util.module_from_spec(_ros_spec)
_ros_spec.loader.exec_module(ros_node)


# 2026-11-18（M7）：夹具已移到 fixtures.py 并在此 re-export。
# 原因＝这三个夹具被实现文件（runtime_probe.py / demo.py）与跨包（regression/
# a45_3d_test.py）引用，留在测试文件里会造成「实现依赖测试」的架构倒置。
# 本文件仍保留同名导出，既有测试的 `from test_local_native import flat` 不受影响。
from fixtures import BOX, flat, layers  # noqa: E402,F401


class NativeTests(unittest.TestCase):
    def test_straight_three_dimensional_arrival(self):
        result = native.plan(flat(), (0., 0., 0.), (1., 0., 0.), now=10.)
        self.assertEqual(result['reason'], 'arrived')
        self.assertEqual(result['trajectory'][-1][:3], (1., 0., 0.))
        self.assertTrue(evaluate.evaluate(flat(), result, [], now=10.)['ok'])
        self.assertEqual(result['capability_domain'], 'experimental_kinematic_carrier')

    def test_new_obstacle_changes_motion_and_independent_evaluator_agrees(self):
        clear = native.plan(flat(), (0., 0., 0.), (1.6, 0., 0.))
        blocked = native.plan(flat(), (0., 0., 0.), (1.6, 0., 0.), [BOX])
        self.assertNotEqual(clear['trajectory'], blocked['trajectory'])
        self.assertGreater(max(abs(p[1]) for p in blocked['trajectory']), .5)
        self.assertTrue(evaluate.evaluate(flat(), blocked, [BOX], now=0.)['ok'])
        self.assertFalse(evaluate.evaluate(flat(), clear, [BOX], now=0.)['ok'])

    def test_moving_obstacle_predicted_in_time(self):
        moving = dict(BOX, velocity=[0., -.8, 0.], min=[.6, .8, -.05], max=[1., 1.2, .8])
        result = native.plan(flat(), (0., 0., 0.), (1.6, 0., 0.), [moving])
        self.assertTrue(evaluate.evaluate(flat(), result, [moving])['ok'])

    def test_swept_collision_detects_between_safe_endpoints(self):
        cfg = native.Config(radius_m=.01, clearance_m=.01, max_speed_mps=3.)
        thin = {'min': [.49, -.05, -.05], 'max': [.51, .05, .5]}
        box = native._obstacles([thin])[0]
        self.assertTrue(native._swept_hit((0., 0., 0., 0.), (1., 0., 0., 1.), box, cfg))
        # Fast transverse motion crosses the robot even though both endpoint poses are clear.
        moving = dict(thin, min=[-.05, -.05, -.05], max=[.05, .05, .5], velocity=[2., 0., 0.])
        box = native._obstacles([moving])[0]
        self.assertTrue(native._swept_hit((1., 0., 0., 0.), (1., 0., 0., 1.), box, cfg))

    def test_stop_tail_checks_intervening_cell_hole_even_with_valid_endpoints(self):
        value = support_map.build_support_map(
            'tiny_tail', .001, [0., 0., 0.],
            [{'surface_id': 'tiny', 'z_reference': 0., 'data_uri': 'fixture://tiny',
              'footprint': {'min_x': 0., 'max_x': .002, 'min_y': 0., 'max_y': .002},
              'cells': {(0, 0), (1, 1)}, 'edges': []}], None,
            {'uri': 'fixture://tiny', 'sha256': 'a' * 64})
        raw, end = (.001 - .1e-6, .001 - .2e-6, 0.), (.001 + .3e-6, .001 + .2e-6, 0.)
        cfg = native.Config()
        surface = value['surfaces'][0]
        for p in (raw, end):
            self.assertTrue(support_map.contains_xy(surface, value['resolution'], *p[:2],
                                                    cfg.radius_m, support_map.surface_cells(surface)))
        result = dict(ok=True, map_id=value['map_id'], map_version=value['map_version'],
                      created_at=0., valid_until=2., surfaces=['tiny', 'tiny'],
                      trajectory=[(raw[0] - .2e-6, raw[1], 0., 0.), (*raw, 1.)])
        out = native.track_segment(value, result, raw, .1, [], cfg,
                                   feedback_pose=raw, previous_velocity=(4e-5, 4e-5, 0.))
        self.assertFalse(out['complete'], out)
        self.assertEqual(out['velocity'], [0., 0., 0.])

    def test_tail_along_valid_grid_boundary_is_not_supercover_rejected(self):
        value = support_map.build_support_map(
            'tiny_boundary', .001, [0., 0., 0.],
            [{'surface_id': 'tiny', 'z_reference': 0., 'data_uri': 'fixture://tiny',
              'footprint': {'min_x': 0., 'max_x': .002, 'min_y': 0., 'max_y': .002},
              'cells': {(1, 0), (1, 1)}, 'edges': []}], None,
            {'uri': 'fixture://tiny', 'sha256': 'a' * 64})
        raw = (.001, .001 - .4e-6, 0.)
        result = dict(ok=True, map_id=value['map_id'], map_version=value['map_version'],
                      created_at=0., valid_until=2., surfaces=['tiny', 'tiny'],
                      trajectory=[(raw[0], raw[1] - .05e-6, 0., 0.), (*raw, 1.)])
        out = native.track_segment(value, result, raw, .1, [], feedback_pose=raw,
                                   previous_velocity=(0., 8e-5, 0.))
        self.assertTrue(out['complete'], out)

    def test_overshoot_wrong_height_does_not_certify_target_support(self):
        value = flat()
        result = native.plan(value, (0., 0., 0.), (1., 0., 0.))
        target = result['trajectory'][1]
        raw = (target[0] + .2, target[1], 2e-6)
        out = native.track_segment(value, result, raw, .01, [], feedback_pose=raw)
        self.assertFalse(out['complete'], out)
        self.assertEqual(out['reason'], 'E_LOCAL_SUPPORT')

    def test_cellless_completion_uses_existing_radius_and_vertical_tail(self):
        value = flat()
        cfg = native.Config()
        result = dict(ok=True, map_id=value['map_id'], map_version=value['map_version'],
                      created_at=0., valid_until=2., surfaces=['ground', 'ground'],
                      trajectory=[(2.8, 0., 0., 0.), (2.85, 0., 0., 1.)])
        sid = value['surfaces'][0]['surface_id']
        result['surfaces'] = [sid, sid]
        raw = (2.85 + .5e-6, 0., 0.)
        out = native.track_segment(value, result, raw, .1, [], cfg, feedback_pose=raw)
        self.assertFalse(out['complete'], out)
        # A timed hold may finish only after its vertical stop tail is supported.
        result['trajectory'] = [(0., 0., 0., 0.), (0., 0., 0., 1.)]
        out = native.track_segment(value, result, (0., 0., 0.), 1.1, [], cfg,
                                   previous_velocity=(0., 0., 2e-4))
        self.assertFalse(out['complete'], out)
        self.assertEqual(out['reason'], 'hold')
        settled = native.track_segment(value, result, (0., 0., 0.), 1.1, [], cfg)
        self.assertTrue(settled['complete'], settled)
        early = native.track_segment(value, result, (0., 0., 0.), .9, [], cfg)
        self.assertFalse(early['complete'], early)
        self.assertEqual(early['reason'], 'hold')

    def test_tail_coverage_rejects_huge_values_without_unbounded_enumeration(self):
        surface = {'surface_id': 'tiny', 'z_reference': 0.,
                   'footprint': {'min_x': 0., 'max_x': 1e11, 'min_y': 0., 'max_y': .001}}
        cfg = native.Config()
        raw, far = (.0005, .0005, 0.), (1e10 + .0005, .0005, 0.)
        far_cell = (int(far[0] / .001 + 1e-9), 0)
        self.assertTrue(support_map.contains_xy(surface, .001, *far[:2], cfg.radius_m,
                                                cells={(0, 0), far_cell}))
        # Neither an unsupported huge endpoint nor a sparse supported far end
        # may start a coordinate-sized loop. The bound comes from cell count.
        with mock.patch.object(native, 'range', side_effect=AssertionError('unbounded enumeration'), create=True):
            self.assertFalse(native._support_contains_segment(surface, .001, raw, far, cfg,
                                                              cells={(0, 0)}))
            self.assertFalse(native._support_contains_segment(surface, .001, raw, far, cfg,
                                                              cells={(0, 0), far_cell}))
            self.assertFalse(native._support_contains_segment(surface, 1e-308, raw, (1e308, 0., 0.), cfg,
                                                              cells={(0, 0)}))
            self.assertFalse(native._support_contains_segment(surface, .001, raw, (float('inf'), 0., 0.), cfg,
                                                              cells={(0, 0)}))
        value = support_map.build_support_map(
            'huge_tail', .001, [0., 0., 0.],
            [{'surface_id': 'tiny', 'z_reference': 0., 'data_uri': 'fixture://tiny',
              'footprint': {'min_x': 0., 'max_x': .001, 'min_y': 0., 'max_y': .001},
              'cells': {(0, 0)}, 'edges': []}], None,
            {'uri': 'fixture://tiny', 'sha256': 'a' * 64})
        result = dict(ok=True, map_id=value['map_id'], map_version=value['map_version'],
                      created_at=0., valid_until=2., surfaces=['tiny', 'tiny'],
                      trajectory=[(.0004, .0005, 0., 0.), (*raw, 1.)])
        out = native.track_segment(value, result, raw, .1, [], cfg,
                                   previous_velocity=(1e12, 0., 0.))
        self.assertFalse(out['complete'], out)
        self.assertEqual(out['velocity'], [0., 0., 0.])

    def test_track_advances_when_pose_is_past_the_committed_waypoint(self):
        value = flat()
        result = native.plan(value, (0., 0., 0.), (1., 0., 0.), now=0.)
        target = result['trajectory'][1]
        out = native.track_segment(value, result, (target[0] + .2, target[1], target[2]),
                                   .01, [], config=replace(native.Config(), validity_s=2.))
        self.assertTrue(out['complete'])
        self.assertEqual(out['reason'], 'segment_complete')

    def test_no_route_refuses_and_clears_command(self):
        wall = {'min': [-.15, -3., -.1], 'max': [.15, 3., 1.]}
        with self.assertRaises(native.LocalError) as caught:
            native.plan(flat(), (-.4, 0., 0.), (1.4, 0., 0.), [wall])
        self.assertEqual(caught.exception.code, 'E_LOCAL_NO_ROUTE')
        self.assertEqual(native.command(None, 0., 'single_floor', 2)['velocity'], [0., 0., 0.])

    def test_blocked_goal_line_with_unreachable_horizon_refused_early(self):
        box = {'min': [.8, -.3, 0.], 'max': [1., .3, .5]}
        cfg = replace(native.Config(), horizon_s=2.)
        with self.assertRaises(native.LocalError) as caught:
            native.plan(flat(), (0., 0., 0.), (2., 0., 0.), [box], config=cfg)
        self.assertEqual(caught.exception.code, 'E_LOCAL_NO_ROUTE')

    def test_goal_inside_inflated_obstacle_refused_before_partial_progress(self):
        box = {'min': [1.25, -.2, 0.], 'max': [1.55, .2, .5]}
        with self.assertRaises(native.LocalError) as caught:
            native.plan(flat(), (0., 0., 0.), (1.4, 0., 0.), [box])
        self.assertEqual(caught.exception.code, 'E_LOCAL_NO_ROUTE')
        # Inactive or laterally clear obstacles do not refuse the goal.
        inactive = dict(box, active_until=-1.)
        self.assertTrue(native.plan(flat(), (0., 0., 0.), (1.4, 0., 0.), [inactive])['ok'])
        aside = dict(box, min=[1.25, .8, 0.], max=[1.55, 1.2, .5])
        self.assertTrue(native.plan(flat(), (0., 0., 0.), (1.4, 0., 0.), [aside])['ok'])

    def test_short_step_is_locally_searched_and_z_matters(self):
        value = layers()
        result = native.plan(value, (-.4, 0., 0.), (.6, 0., .15),
                             config=replace(native.Config(), tick_s=1.2, validity_s=2.0))
        self.assertEqual(result['reason'], 'arrived')
        self.assertIn('deck', result['surfaces'])
        self.assertEqual(result['trajectory'][-1][2], .15)
        self.assertTrue(evaluate.evaluate(value, result, [])['ok'])
        # Same XY, wrong layer is not accepted as arrival.
        with self.assertRaises(native.LocalError) as caught:
            native.plan(value, (-.4, 0., 0.), (.6, 0., 0.))
        self.assertEqual(caught.exception.code, 'E_LOCAL_SUPPORT')

    def test_slope_edge_honours_declared_and_config_limits(self):
        def value(limit):
            v = layers()
            edge = v['surfaces'][0]['edges'][0]
            edge.pop('max_step_height_m', None)
            edge.update(kind='slope', max_slope_deg=limit)
            return v

        cfg = replace(native.Config(), tick_s=1.2, validity_s=2., max_slope_deg=40.)
        legal = native.plan(value(40.), (-.4, 0., 0.), (.6, 0., .15), config=cfg)
        self.assertEqual(legal['reason'], 'arrived')
        self.assertIn('deck', legal['surfaces'])

        # A slope steeper than the edge's declared limit is not crossable.
        edge_refused = native.plan(value(5.), (-.4, 0., 0.), (.6, 0., .15), config=cfg)
        self.assertEqual(edge_refused['reason'], 'horizon')
        self.assertNotIn('deck', edge_refused['surfaces'])
        self.assertTrue(all(abs(p[2]) < 1e-9 for p in edge_refused['trajectory']))

        # The robot profile/config limit is the second, stricter gate.
        with self.assertRaises(native.LocalError) as caught:
            native.plan(value(40.), (-.4, 0., 0.), (.6, 0., .15),
                        config=replace(cfg, max_slope_deg=10.))
        self.assertEqual(caught.exception.code, 'E_LOCAL_NO_ROUTE')

    def test_same_xy_two_layers_remain_distinct(self):
        value = layers()
        value['surfaces'][0]['footprint']['max_x'] = 3.
        value['surfaces'][1]['z_reference'] = .6
        value['surfaces'][0]['edges'][0]['max_step_height_m'] = .7
        cfg = replace(native.Config(), tick_s=1., max_speed_mps=1., max_step_m=.7)
        low = native.plan(value, (.4, 0., 0.), (1.4, 0., 0.), config=cfg)
        high = native.plan(value, (.4, 0., .6), (1.4, 0., .6), config=cfg)
        self.assertEqual(set(low['surfaces']), {'ground'})
        self.assertEqual(set(high['surfaces']), {'deck'})
        self.assertNotEqual(low['trajectory'], high['trajectory'])

    def test_3d_obstacle_does_not_flatten_distinct_layers(self):
        value = layers()
        value['surfaces'][0]['footprint']['max_x'] = 3.
        value['surfaces'][1]['z_reference'] = .6
        value['surfaces'][0]['edges'][0]['max_step_height_m'] = .7
        low_box = dict(BOX, min=[.6, -.2, 0.], max=[1., .2, .2])
        result = native.plan(value, (.4, 0., .6), (1.4, 0., .6), [low_box])
        self.assertEqual(result['reason'], 'arrived')
        self.assertTrue(all(p[2] == .6 for p in result['trajectory']))
        self.assertTrue(evaluate.evaluate(value, result, [low_box])['ok'])

    def test_expiry_map_change_localization_stop_each_tick(self):
        value = flat()
        result = native.plan(value, (0., 0., 0.), (1., 0., 0.), now=5.)
        self.assertFalse(native.command(result, 5.1, value['map_id'], value['map_version'])['stop'])
        for stamp, map_id, version, local_ok, reason in [
            (6., value['map_id'], 2, True, 'E_LOCAL_EXPIRED'),
            (4., value['map_id'], 2, True, 'E_LOCAL_EXPIRED'),
            (5.1, value['map_id'], 3, True, 'E_LOCAL_MAP_STALE'),
            (5.1, 'other_map', 2, True, 'E_LOCAL_MAP_STALE'),
            (5.1, value['map_id'], 2, False, 'E_LOCAL_LOCALIZATION')]:
            out = native.command(result, stamp, map_id, version, local_ok)
            self.assertTrue(out['stop'])
            self.assertEqual(out['velocity'], [0., 0., 0.])
            self.assertEqual(out['reason'], reason)

    def test_budget_and_cancel_distinct_from_no_route(self):
        with self.assertRaises(native.LocalError) as caught:
            native.plan(flat(), (0., 0., 0.), (2., 0., 0.), config=replace(native.Config(), max_expansions=1))
        self.assertEqual(caught.exception.code, 'E_LOCAL_BUDGET')
        with self.assertRaises(native.LocalError) as caught:
            native.plan(flat(), (0., 0., 0.), (2., 0., 0.), cancel=lambda: True)
        self.assertEqual(caught.exception.code, 'E_LOCAL_CANCELLED')

    def test_predicted_support_loss_holds_zero_while_feedback_is_on_support(self):
        value = flat()
        result = native.plan(value, (0., 0., 0.), (1., 0., 0.), now=0.)
        out = native.track_segment(value, result, (0., 0., 0.5), 0., [],
                                   feedback_pose=(0., 0., 0.), uncertainty_m=0.)
        self.assertTrue(out['stop'])
        self.assertEqual(out['velocity'], [0., 0., 0.])
        self.assertIn(out['reason'], ('hold', 'E_LOCAL_SUPPORT'))

    def test_prohibited_robot_profile_is_not_promoted(self):
        profile = json.loads((Path(__file__).resolve().parent / '../../../..' / '../../navigation/platform/nav_platform' / 'contracts/fixtures/robot_lite3_design.json').read_text())
        with self.assertRaises(native.LocalError) as caught:
            native.plan(flat(), (0., 0., 0.), (1., 0., 0.), robot_profile=profile)
        self.assertEqual(caught.exception.code, 'E_TRAJ_CAPABILITY_UNVERIFIED')

    def test_v2_profiles_keep_the_same_local_consumer_contract(self):
        base = Path(__file__).resolve().parent / '../../../..' / '../../navigation/platform/nav_platform' / 'contracts/fixtures'
        declared = json.loads((base / 'robot_lite3_v2_declared.json').read_text())
        with self.assertRaises(native.LocalError) as caught:
            native.plan(flat(), (0., 0., 0.), (1., 0., 0.), robot_profile=declared)
        self.assertEqual(caught.exception.code, 'E_TRAJ_CAPABILITY_UNVERIFIED')
        tested = json.loads((base / 'robot_v2_tested_fixture.json').read_text())
        config = replace(native.Config(), radius_m=0.3, height_m=0.5, clearance_m=0.3)
        self.assertEqual(native._profile_limits(tested, config), (0.1, 20.0))

    def test_nonfinite_and_malformed_inputs_refused(self):
        for kwargs in ({'start': (0., 0., float('nan'))}, {'now': float('inf')},
                       {'obstacles': [{'min': [0, 0, 0], 'max': [0, 1, 1]}]},
                       {'obstacles': None}, {'obstacles': ['bad_box']},
                       {'config': replace(native.Config(), max_expansions=1.5)}):
            args = {'map_value': flat(), 'start': (0., 0., 0.), 'goal': (1., 0., 0.)}
            args.update(kwargs)
            with self.assertRaises(native.LocalError):
                native.plan(**args)

    def test_horizon_has_finite_progress_and_terminal_hold(self):
        result = native.plan(flat(), (0., 0., 0.), (2.8, 0., 0.),
                             config=replace(native.Config(), horizon_s=2.))
        self.assertEqual(result['reason'], 'horizon')
        self.assertEqual(result['trajectory'][-1][:3], result['trajectory'][-2][:3])
        self.assertLessEqual(result['trajectory'][-1][3], 2.)
        self.assertLess(result['valid_until'], result['trajectory'][-1][3])

    def test_full_horizon_terminal_hold_stays_inside_time_budget(self):
        # These start times reproduced E_TRAJ_TIME from a full tick hold appended
        # at the horizon boundary (floating roundoff, ~12% of sampled starts).
        value = flat()
        value['surfaces'][0]['footprint']['max_x'] = 50.
        for k in (1701, 1714, 1717, 1730, 1733):
            result = native.plan(value, (0., 0., 0.), (20., 0., 0.),
                                 now=k * .002,
                                 config=replace(native.Config(), tick_s=.5))
            self.assertLessEqual(result['trajectory'][-1][3] - result['trajectory'][0][3], 6.)

    def test_input_heartbeats_fail_closed(self):
        self.assertIsNone(ros_node.freshness(10., 9.5, 9.5, 9.5, True, 1.))
        self.assertEqual(ros_node.freshness(10., 9.5, 9.5, 9.5, False, 1.), 'E_LOCAL_LOCALIZATION')
        self.assertEqual(ros_node.freshness(10., 9.5, 9.5, 9., True, 1.), 'E_LOCAL_LOCALIZATION')
        self.assertEqual(ros_node.freshness(10., 9., 9.5, 9.5, True, 1.), 'E_LOCAL_POSE_STALE')
        self.assertEqual(ros_node.freshness(10., 9.5, 9., 9.5, True, 1.), 'E_LOCAL_OBSTACLES_STALE')

    def test_thin_static_roof_counterexample_is_refused_and_independently_red(self):
        value = layers()
        value['surfaces'][0]['footprint'] = {'min_x': -2., 'max_x': 3., 'min_y': -2., 'max_y': 2.}
        value['surfaces'][1]['footprint'] = {'min_x': .09, 'max_x': .11, 'min_y': -.05, 'max_y': .05}
        # Reviewer counterexample: lattice endpoints x=0,.2 are outside roof,
        # while the segment and even the starting robot envelope intersect it.
        with self.assertRaises(native.LocalError) as caught:
            native.plan(value, (0., 0., 0.), (.2, 0., 0.))
        self.assertEqual(caught.exception.code, 'E_LOCAL_CLEARANCE')
        wrong = {'map_id': value['map_id'], 'map_version': value['map_version'],
                 'config': native.asdict(native.Config()), 'trajectory': [(0., 0., 0., 0.), (.2, 0., 0., .5)]}
        verdict = evaluate.evaluate(value, wrong, [])
        self.assertFalse(verdict['ok'])
        self.assertIn('static_collision', verdict['failures'])
        self.assertGreater(len(verdict['static_collisions']), 0)

    def test_thin_roof_between_clear_body_endpoints_cannot_be_tunneled(self):
        value = layers()
        value['surfaces'][0]['footprint'] = {'min_x': -2., 'max_x': 3., 'min_y': -2., 'max_y': 2.}
        value['surfaces'][1]['footprint'] = {'min_x': .099, 'max_x': .101, 'min_y': -.01, 'max_y': .01}
        cfg = replace(native.Config(), radius_m=.001, clearance_m=.001)
        result = native.plan(value, (0., 0., 0.), (.2, 0., 0.), config=cfg)
        self.assertGreater(max(abs(p[1]) for p in result['trajectory']), 0.)
        self.assertTrue(evaluate.evaluate(value, result, [])['ok'])

    def test_step_edge_with_small_footprint_overlap_is_traversable(self):
        value = support_map.build_support_map(
            'dead_band', .2, [-2., -2., 0.],
            [{'surface_id': 'ground', 'z_reference': 0., 'data_uri': 'fixture://ground',
              'footprint': {'min_x': -2., 'max_x': 0., 'min_y': -1., 'max_y': 1.},
              'edges': [{'to': 'step1', 'kind': 'step', 'max_step_height_m': .198,
                         'bidirectional': True}]},
             {'surface_id': 'step1', 'z_reference': .198, 'data_uri': 'fixture://step1',
              'footprint': {'min_x': -.05, 'max_x': 3., 'min_y': -1., 'max_y': 1.}, 'edges': []}],
            None, {'uri': 'fixture://dead_band', 'sha256': 'a' * 64})
        config = replace(native.Config(), tick_s=1.2, max_step_m=.3, validity_s=2.)
        result = native.plan(value, (-.3, 0., 0.), (.5, 0., .198), config=config)
        self.assertEqual(result['reason'], 'arrived')
        self.assertIn('step1', result['surfaces'])
        self.assertEqual(result['trajectory'][-1][2], .198)
        self.assertTrue(evaluate.evaluate(value, result, [])['ok'])


if __name__ == '__main__':
    unittest.main(verbosity=2)


class StackedSupportTests(unittest.TestCase):
    """阻塞二 b/c：支撑取机身下方；格集让 bbox 空角不再冒充接触面。"""

    def stacked(self, with_cells=True):
        resolution = 0.2
        ground_cells = [[i, j] for i in range(-5, 10) for j in range(-5, 5)]
        mat_cells = [[i, j] for i in range(5, 10) for j in range(0, 5)]
        surfaces = [
            {'surface_id': 'ground', 'z_reference': 0.0, 'data_uri': 'fixture://ground',
             'footprint': {'min_x': -1., 'max_x': 2., 'min_y': -1., 'max_y': 1.},
             'edges': [{'to': 'mat', 'kind': 'step', 'max_step_height_m': 0.12,
                        'bidirectional': True}]},
            {'surface_id': 'mat', 'z_reference': 0.10, 'data_uri': 'fixture://mat',
             'footprint': {'min_x': -1., 'max_x': 2., 'min_y': -1., 'max_y': 1.},
             'edges': []},
        ]
        if with_cells:
            surfaces[0]['cells'] = ground_cells
            surfaces[1]['cells'] = mat_cells
        return support_map.build_support_map('stacked', resolution, [-1., -1., 0.],
                                             surfaces, None,
                                             {'uri': 'fixture://stacked', 'sha256': 'b' * 64})

    def test_support_prefers_at_or_below(self):
        choices = [{'surface_id': 'ground', 'z_reference': 0.0},
                   {'surface_id': 'mat', 'z_reference': 0.10}]
        self.assertEqual(support_map.select_support(choices, 0.05)['surface_id'], 'ground')
        self.assertEqual(support_map.select_support(choices, 0.10)['surface_id'], 'mat')
        self.assertEqual(support_map.select_support(choices, -0.20)['surface_id'], 'ground')

    def test_cell_set_ignores_empty_part_of_mat_box(self):
        cfg = native.Config(support_tol_m=0.05)
        # 位姿在 y=-0.5，落在 mat 的 bbox 内但不在实格上 ⇒ 不算低顶棚
        result = native.plan(self.stacked(True), (0.5, -0.5, 0.0), (1.5, -0.5, 0.0),
                             now=0., config=cfg)
        self.assertEqual(result['reason'], 'arrived')
        # 同几何但只有 bbox（v1/v2 地图）：低顶棚覆盖整块 ⇒ 仍按老语义拒绝
        with self.assertRaises(native.LocalError) as caught:
            native.plan(self.stacked(False), (0.5, -0.5, 0.0), (1.5, -0.5, 0.0),
                        now=0., config=cfg)
        self.assertIn(caught.exception.code, ('E_LOCAL_CLEARANCE', 'E_LOCAL_CHECKER'))


class ObstacleIndexTests(unittest.TestCase):
    def test_query_returns_only_near_boxes(self):
        boxes = []
        for i in range(20):
            boxes.append({'min': [i * 2.0, 0., 0.], 'max': [i * 2.0 + 0.5, 0.5, 1.]})
        obstacles = native._obstacles(boxes)
        index = native._ObstacleIndex(obstacles, cell_m=1.0)
        a, b = (0., 0.2, 0.5, 0.), (1.0, 0.2, 0.5, 1.0)
        found = index.query(a, b, margin=0.4)
        xs = sorted(round(item[0][0], 2) for item in found)
        self.assertEqual(xs, [0.0])   # 只有覆盖段包围盒的盒子进候选
        self.assertEqual(index.query((-5., -5., 0.5, 0.), (-4., -4., 0.5, 1.)), [])
