"""Countercontrols for actual command timing and committed-segment execution."""
import copy
import json
import math
import os
import random
import subprocess
import sys
import unittest
from dataclasses import asdict, replace
from pathlib import Path

# 2026-11-18（M7）：测试已移入 tests/，HERE 指回包目录以保持派生语义。
HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
from repo_paths import find  # noqa: E402
import local_native as native
import evaluate
import runtime_probe
from test_local_native import flat, layers, BOX
from test_local_native import ros_node


def record(value, points, config=None, execution=None):
    result = {'map_id': value['map_id'], 'map_version': value['map_version'],
              'trajectory': points, 'config': asdict(config or native.Config())}
    if execution is not None:
        result['execution_trace'] = execution
    return result


def scene_z(value, surface_id):
    return next(surface['z_reference'] for surface in value['surfaces']
                if surface['surface_id'] == surface_id)


def two_floor_boundary():
    """Committed segment and raw samples preserved from R1127 upstairs-r3.

    The source map stays the real scene artifact; this fixture needs no ROS or
    external archive. Use a clock within the original segment lease so expiry
    cannot conceal its completion/support disagreement.
    """
    scene = find('subprojects/simulation/ws/src/gazebo_sim/scenarios/two_floor_nav')
    value = json.loads((scene / 'maps/open.json').read_text())
    cfg = replace(native.Config(), resolution=.4, tick_s=1.2, horizon_s=8.4,
                  validity_s=20., radius_m=.3, height_m=.5, clearance_m=.05,
                  goal_tolerance_m=.2)
    points = [(4.399998579381297, 1.2000004735395717, 0., 7.233),
              (4., 1.2000000000000002, 0., 8.433),
              (3.6000000000000005, 1.2000000000000002, scene_z(value, 'step01'), 9.633)]
    result = dict(ok=True, reason='horizon', trajectory=points,
                  surfaces=['ground_floor', 'ground_floor', 'step01'],
                  map_id=value['map_id'], map_version=value['map_version'],
                  created_at=7.233, valid_until=15.632999000000002)
    return value, result, cfg


class ExecutionTests(unittest.TestCase):
    def test_r3_actual_feedback_cannot_complete_in_removed_ground_cell(self):
        value, result, cfg = two_floor_boundary()
        raw = (3.9999990071222777, 1.1999999999988245, 0.)
        self.assertLess(native._distance(raw, result['trajectory'][1]), 1e-6)
        with self.assertRaises(native.LocalError) as caught:
            native.plan(value, raw, (-5.9, 1.1, scene_z(value, 'upper_floor')), now=8., config=cfg)
        self.assertEqual(caught.exception.code, 'E_LOCAL_SUPPORT')
        for estimate in (raw, result['trajectory'][1][:3], (4. + 1e-6, raw[1], 0.)):
            out = native.track_segment(value, result, estimate, 8., [], cfg,
                                       feedback_pose=raw, previous_velocity=(0., 0., 0.))
            self.assertFalse(out['complete'], out)
            self.assertGreater(out['velocity'][0], 0., out)
            self.assertAlmostEqual(native._distance(out['velocity'], (0., 0., 0.)), 5e-5, places=15)

    def test_r3_supported_raw_waits_for_outgoing_command_tail(self):
        value, result, cfg = two_floor_boundary()
        for gap in (1.0054127e-8, .4e-6):
            raw = (4. + gap, 1.2, 0.)
            out = native.track_segment(value, result, raw, 8., [], cfg,
                                       feedback_pose=raw, previous_velocity=(-5e-5, 0., 0.))
            self.assertFalse(out['complete'], out)
            self.assertEqual(out['reason'], 'hold')
            self.assertEqual(out['velocity'], [0., 0., 0.])
        # The same tail directed into ground is not a blanket refusal.
        raw = (4. + .4e-6, 1.2, 0.)
        inward = native.track_segment(value, result, raw, 8., [], cfg,
                                      feedback_pose=raw, previous_velocity=(5e-5, 0., 0.))
        self.assertTrue(inward['complete'], inward)
        stopped = native.track_segment(value, result, raw, 8., [], cfg,
                                       feedback_pose=raw, previous_velocity=(0., 0., 0.))
        self.assertTrue(stopped['complete'], stopped)

    def test_source_age_prediction_cannot_hide_an_already_crossed_boundary(self):
        value, result, cfg = two_floor_boundary()
        raw = (4. + .4e-6, 1.2, 0.)
        velocity = (-2e-5, 0., 0.)
        predicted = ros_node.feedback_at(raw, 8., 8.03, [(8., velocity)])
        self.assertLess(predicted[0], 4.)
        out = native.track_segment(value, result, predicted, 8.03, [], cfg,
                                   feedback_pose=raw, previous_velocity=velocity)
        self.assertFalse(out['complete'], out)
        self.assertEqual(out['velocity'], [0., 0., 0.])

    def test_r3_far_overshoot_and_wrong_layer_hold_are_safe_refusals(self):
        value, result, cfg = two_floor_boundary()
        outside = (3.998, 1.2, 0.)
        out = native.track_segment(value, result, outside, 8., [], cfg, feedback_pose=outside)
        self.assertFalse(out['complete'])
        self.assertEqual(out['reason'], 'E_LOCAL_SUPPORT')
        hold = dict(result, trajectory=[result['trajectory'][1], (4., 1.2, 0., 9.633)],
                    surfaces=['ground_floor', 'ground_floor'])
        wrong_layer = (4., 1.2, scene_z(value, 'step01'))
        out = native.track_segment(value, hold, wrong_layer, 10., [], cfg,
                                   feedback_pose=wrong_layer)
        self.assertFalse(out['complete'])
        self.assertEqual(out['reason'], 'E_LOCAL_SUPPORT')
        micro_outside = (3.9999990071222777, 1.1999999999988245, 0.)
        early = native.track_segment(value, hold, hold['trajectory'][0][:3], 8.5, [], cfg,
                                     feedback_pose=micro_outside)
        self.assertFalse(early['complete'])
        self.assertEqual(early['reason'], 'hold')
        due = native.track_segment(value, hold, hold['trajectory'][0][:3], 10., [], cfg,
                                   feedback_pose=micro_outside)
        self.assertFalse(due['complete'])
        self.assertEqual(due['velocity'], [0., 0., 0.])
        self.assertEqual(due['reason'], 'E_LOCAL_SUPPORT')

    def test_r3_micro_correction_keeps_original_collision_and_lease_guards(self):
        value, result, cfg = two_floor_boundary()
        raw = (3.9999990071222777, 1.1999999999988245, 0.)
        estimate = result['trajectory'][1][:3]
        box = {'min': [3.9, 1.1, -.1], 'max': [4.1, 1.3, .5]}
        blocked = native.track_segment(value, result, estimate, 8., [box], cfg,
                                       feedback_pose=raw)
        self.assertEqual(blocked['reason'], 'E_LOCAL_COLLISION')
        expired = native.track_segment(value, result, estimate, result['valid_until'], [], cfg,
                                       feedback_pose=raw)
        self.assertEqual(expired['reason'], 'E_LOCAL_EXPIRED')
        stale = native.track_segment(dict(value, map_version=value['map_version'] + 1),
                                     result, estimate, 8., [], cfg, feedback_pose=raw)
        self.assertEqual(stale['reason'], 'E_LOCAL_MAP_STALE')
        # Raw feedback is not a new recovery authority beyond the old 5e-6 band.
        far_raw = (4. - 6e-6, 1.2, 0.)
        refused = native.track_segment(value, result, estimate, 8., [], cfg, feedback_pose=far_raw)
        self.assertEqual(refused['velocity'], [0., 0., 0.])
        self.assertFalse(refused['complete'])

    def test_r3_late_stop_and_delayed_feedback_settle_before_next_plan(self):
        value, result, cfg = two_floor_boundary()
        for initial_gap in (1.0054127e-8, .4e-6, 1.5e-6):
            actual = (4. + initial_gap, 1.2, 0.)
            feedback, feedback_stamp = actual, 8.
            velocity = previous = (-5e-5, 0., 0.)
            history = [(7.9, velocity)]
            pending, samples = [], []
            next_control, next_sample = 8., 8.02
            done = False
            for tick in range(1501):
                now = 8. + tick * .001
                if tick:
                    actual = tuple(actual[i] + velocity[i] * .001 for i in range(3))
                while pending and pending[0][0] <= now + 1e-10:
                    _, velocity = pending.pop(0)
                if now + 1e-10 >= next_sample:
                    # Preserve source stamp: 20ms sampling, 12ms delivery age.
                    samples.append((now + .012, actual, now))
                    next_sample += .02
                while samples and samples[0][0] <= now + 1e-10:
                    _, feedback, feedback_stamp = samples.pop(0)
                if not done and now + 1e-10 >= next_control:
                    estimated = ros_node.feedback_at(feedback, feedback_stamp, now, history)
                    uncertainty = ros_node.feedback_uncertainty(
                        feedback_stamp, now, history, cfg.command_latency_bound_s)
                    out = native.track_segment(value, result, estimated, now, [], cfg,
                                               control_period_s=.05, feedback_pose=feedback,
                                               uncertainty_m=uncertainty, previous_velocity=previous)
                    self.assertFalse(out['reason'].startswith('E_LOCAL_'), (initial_gap, actual, out))
                    history.append((now, tuple(out['velocity'])))
                    pending.append((now + cfg.command_latency_bound_s, tuple(out['velocity'])))
                    previous = tuple(out['velocity'])
                    next_control += .05
                    done = bool(out.get('complete'))
                if done and not pending and velocity == (0., 0., 0.):
                    break
            self.assertTrue(done, (initial_gap, actual, now))
            support = native._support_at(value, actual, cfg)
            self.assertIsNotNone(support, (initial_gap, actual))
            self.assertEqual(support['surface_id'], 'ground_floor')
            self.assertLessEqual(native._distance(actual, result['trajectory'][1]), 1e-6)
            next_plan = native.plan(value, actual, (-5.9, 1.1, scene_z(value, 'upper_floor')),
                                    now=now, config=cfg)
            self.assertTrue(next_plan['ok'], next_plan)
            self.assertEqual(next_plan['surfaces'][0], 'ground_floor')
            self.assertIn('step01', next_plan['surfaces'])

    def r4_step07_boundary(self):
        value, _, cfg = two_floor_boundary()
        step07_z, step08_z = scene_z(value, 'step07'), scene_z(value, 'step08')
        points = [(-1.1999993871081196, 1.2000000000000002, step07_z, 35.95),
                  (-1.5999999999999992, 1.2000000000000002, step07_z, 37.150000000000006),
                  (-1.9999999999999993, 1.2000000000000002, step08_z, 38.35)]
        result = dict(ok=True, reason='horizon', trajectory=points,
                      surfaces=['step07', 'step07', 'step08'],
                      map_id=value['map_id'], map_version=value['map_version'],
                      created_at=35.95, valid_until=44.349999000000004)
        return value, result, cfg

    def test_r4_uncertain_boundary_command_waits_for_transport_to_settle(self):
        value, result, cfg = self.r4_step07_boundary()
        step07_z = scene_z(value, 'step07')
        raw = (-1.5941907245137572, 1.2000000000000002, step07_z)
        estimate = (-1.5961842589083763, 1.2000000000000002, step07_z)
        previous = (-.16612786621826311, 0., 0.)
        uncertainty = .0016612786621826312
        out = native.track_segment(value, result, estimate, 37.187, [], cfg,
                                   feedback_pose=raw, uncertainty_m=uncertainty,
                                   previous_velocity=previous)
        self.assertEqual(out['reason'], 'hold')
        self.assertEqual(out['velocity'], [0., 0., 0.])
        horizon = .05 + cfg.command_latency_bound_s
        direction = tuple((result['trajectory'][1][i] - estimate[i]) /
                          native._distance(estimate, result['trajectory'][1]) for i in range(3))
        uncertain_end = tuple(estimate[i] + previous[i] * cfg.command_latency_bound_s +
                              direction[i] * uncertainty for i in range(3))
        surface = next(s for s in value['surfaces'] if s['surface_id'] == 'step07')
        self.assertTrue(native._support_contains_segment(
            surface, value['resolution'], estimate, uncertain_end, cfg,
            cells=native.rep.surface_cells(surface)), out)

    def test_r6_transfer_overshoot_continues_without_certifying_completion(self):
        value, _, cfg = two_floor_boundary()
        step01_z, step02_z = scene_z(value, 'step01'), scene_z(value, 'step02')
        points = [(3.200000581520538, 1.2000000000000004, step01_z, 26.331),
                  (2.800000000000001, 1.2000000000000002, step02_z, 27.531),
                  (2.4000000000000012, 1.2000000000000002, step02_z, 28.730999999999998)]
        result = dict(ok=True, reason='horizon', trajectory=points,
                      surfaces=['step01', 'step02', 'step02'],
                      map_id=value['map_id'], map_version=value['map_version'],
                      created_at=26.331, valid_until=34.730999)
        raw = (2.798944544270814, 1.2000000000000004,
               step02_z + (.3213405496344323 - .32))
        out = native.track_segment(value, result, raw, 28.253, [], cfg,
                                   feedback_pose=raw,
                                   previous_velocity=(-.005203299868033577, 0., .06632328429074345))
        self.assertEqual(out['reason'], 'track', out)
        self.assertFalse(out['complete'])
        self.assertGreater(out['velocity'][0], 0., out)
        self.assertLess(out['velocity'][2], 0., out)

    def test_extreme_uncertainty_fails_closed_before_collision_expansion(self):
        value, result, cfg = self.r4_step07_boundary()
        step07_z = scene_z(value, 'step07')
        raw = (-1.5941907245137572, 1.2000000000000002, step07_z)
        estimate = (-1.5961842589083763, 1.2000000000000002, step07_z)
        previous = (-.16612786621826311, 0., 0.)
        for uncertainty in (float('nan'), float('inf'), -float('inf'), -.1):
            out = native.track_segment(value, result, estimate, 37.187, [], cfg,
                                       feedback_pose=raw, uncertainty_m=uncertainty,
                                       previous_velocity=previous)
            self.assertEqual(out['reason'], 'E_LOCAL_INPUT', out)
            self.assertEqual(out['velocity'], [0., 0., 0.])
        for uncertainty in (1e6, 1e12, 1e308, sys.float_info.max, 10**1000):
            out = native.track_segment(value, result, estimate, 37.187, [], cfg,
                                       feedback_pose=raw, uncertainty_m=uncertainty,
                                       previous_velocity=previous)
            self.assertEqual(out['reason'], 'hold', out)
            self.assertEqual(out['velocity'], [0., 0., 0.])
        raw = (-1.6002, 1.2000000000000002, step07_z)
        estimate = (-1.60015, 1.2000000000000002, step07_z)
        baseline = native.track_segment(value, result, estimate, 37.187, [], cfg,
                                        feedback_pose=raw, uncertainty_m=0.)
        corrected = native.track_segment(value, result, estimate, 37.187, [], cfg,
                                         feedback_pose=raw, uncertainty_m=.005)
        self.assertEqual(corrected, baseline)

    def test_r4_delayed_boundary_approach_settles_without_leaving_step07(self):
        value, result, cfg = self.r4_step07_boundary()
        step07_z = scene_z(value, 'step07')
        actual = (-1.5607932351004374, 1.2000000000000002, step07_z)
        feedback, feedback_stamp = actual, 37.
        velocity = previous = (-.6, 0., 0.)
        history = [(36.9, velocity)]
        pending, samples = [], []
        next_control, next_sample = 37., 37.02
        done = False
        for tick in range(7001):
            now = 37. + tick * .001
            if tick:
                actual = tuple(actual[i] + velocity[i] * .001 for i in range(3))
            support = native._support_at(value, actual, cfg)
            self.assertIsNotNone(support, (now, actual))
            self.assertEqual(support['surface_id'], 'step07', (now, actual))
            while pending and pending[0][0] <= now + 1e-10:
                _, velocity = pending.pop(0)
            if now + 1e-10 >= next_sample:
                samples.append((now + .012, actual, now))
                next_sample += .02
            while samples and samples[0][0] <= now + 1e-10:
                _, feedback, feedback_stamp = samples.pop(0)
            if not done and now + 1e-10 >= next_control:
                estimated = ros_node.feedback_at(feedback, feedback_stamp, now, history)
                uncertainty = ros_node.feedback_uncertainty(
                    feedback_stamp, now, history, cfg.command_latency_bound_s)
                out = native.track_segment(value, result, estimated, now, [], cfg,
                                           control_period_s=.05, feedback_pose=feedback,
                                           uncertainty_m=uncertainty, previous_velocity=previous)
                self.assertFalse(out['reason'].startswith('E_LOCAL_'), (now, actual, out))
                history.append((now, tuple(out['velocity'])))
                pending.append((now + cfg.command_latency_bound_s, tuple(out['velocity'])))
                previous = tuple(out['velocity'])
                next_control += .03
                done = bool(out.get('complete'))
            if done and not pending and velocity == (0., 0., 0.):
                break
        self.assertTrue(done, (actual, now))
        self.assertLessEqual(native._distance(actual, result['trajectory'][1]), 1e-6)
        next_plan = native.plan(value, actual, (-5.9, 1.1, scene_z(value, 'upper_floor')),
                                now=now, config=cfg)
        self.assertTrue(next_plan['ok'], next_plan)
        self.assertIn('step08', next_plan['surfaces'])

    def test_feedback_uncertainty_includes_same_stamp_pending_zero(self):
        history = [(1., (.5, 0., 0.)), (1.1, (0., 0., 0.))]
        self.assertEqual(ros_node.feedback_uncertainty(1.1, 1.12, history, .01), .005)
        self.assertEqual(ros_node.feedback_uncertainty(1.1, 1.1, history, .01), .005)
        self.assertEqual(ros_node.feedback_uncertainty(1.099, 1.1, history, .01), .005)

    def test_timestamped_feedback_predicts_all_issued_command_changes(self):
        predicted = ros_node.feedback_at((.1, 0., .025), 1., 1.1,
                                        [(.9, (.5, 0., .125)), (1.05, (0., 0., 0.))])
        self.assertAlmostEqual(predicted[0], .125)
        self.assertAlmostEqual(predicted[2], .03125)
        with self.assertRaises(ValueError):
            ros_node.feedback_at((0., 0., 0.), 2., 1., [])

    def test_terminal_roundoff_keeps_raw_position_and_other_roof_red(self):
        value = layers()
        raw = (.2, 0., .15 - 2.5e-7)
        cfg = replace(native.Config(), tick_s=1.2, validity_s=2.0)
        result = native.plan(value, raw, (.6, 0., .15), config=cfg)
        self.assertEqual(result['trajectory'][0][:3], raw)
        evidence = record(value, [(*raw, 0.), (.6, 0., .15, 1.2)], cfg)
        self.assertTrue(evaluate.evaluate(value, evidence, [])['ok'])

    def test_moving_box_reserves_tracker_braking_distance_before_departure(self):
        cfg = replace(native.Config(), tick_s=1.2, horizon_s=8.4, validity_s=8.,
                      resolution=.4, radius_m=.3, clearance_m=.05, goal_tolerance_m=.2)
        box = dict(BOX, stamp=5.675, min=[-1.208, -.45, 0.], max=[-1.008, -.25, .5],
                   velocity=[0., .45, 0.])
        value = flat()
        start, goal = (0., 0., 0.), (-.567, 0., 0.)
        path = native.plan(value, start, goal, [box], now=7.196, config=cfg)
        self.assertEqual(path['trajectory'][1][:3], start)
        out = native.track_segment(value, path, start, 7.282, [box], cfg)
        self.assertEqual(out['hold_branch'], 'waiting_target_time')
        self.assertEqual(out['velocity'], [0., 0., 0.])
        later = native.plan(value, start, goal, [box], now=8.5, config=cfg)
        self.assertEqual(native.track_segment(value, later, start, 8.55, [box], cfg)['reason'], 'track')

    def test_interior_transfer_requires_exact_path_contacts_and_directed_step(self):
        value = layers()
        config = replace(native.Config(), tick_s=1.2, validity_s=2.)
        path = native.plan(value, (-.4, 0., 0.), (.6, 0., .15), config=config)
        mid = (-.1, 0., .075)
        out = native.track_segment(value, path, mid, .6, [], config)
        self.assertFalse(out['stop'])
        self.assertFalse(out['complete'])
        for raw in ((-.1, .002, .075), (-.1, 0., .076), (-.1, 0., .5)):
            out = native.track_segment(value, path, mid, .6, [], config, feedback_pose=raw)
            self.assertEqual(out['reason'], 'E_LOCAL_SUPPORT')
        value['surfaces'][0]['edges'].clear()
        self.assertEqual(native.track_segment(value, path, mid, .6, [], config)['reason'],
                         'E_LOCAL_SUPPORT')

    def test_delayed_feedback_terminal_controller_settles_with_replan(self):
        value = layers()
        goal = (.6, 0., .15)
        cfg = replace(native.Config(), tick_s=1.2, validity_s=2.0)
        result = native.plan(value, (-.4, 0., 0.), goal, config=cfg)
        actual, velocity = (-.4, 0., 0.), (0., 0., 0.)
        feedback, feedback_stamp = actual, 0.
        history, pending = [], []
        execution, contacts = [(*actual, 0.)], [(*actual, 0.)]
        next_pose, next_control = 0., 0.
        previous_command = (0., 0., 0.)
        done = False
        # Explicit 1 ms command transport and 10.5 ms pose sampling reproduce
        # the ROS loop's delayed terminal feedback without loosening 1e-6.
        for tick in range(45000):
            now = tick * .0001
            while pending and pending[0][0] <= now:
                _stamp, velocity = pending.pop(0)
            actual = tuple(actual[i] + velocity[i] * .0001 for i in range(3))
            if tick:
                sample = (*actual, now)
                execution.append(sample)
                if any(abs(actual[2] - s['z_reference']) <= 1e-6 for s in value['surfaces']):
                    contacts.append(sample)
            if now + 1e-10 >= next_pose:
                feedback, feedback_stamp = actual, now
                next_pose += .0105
            if now + 1e-10 >= next_control:
                estimate = ros_node.feedback_at(feedback, feedback_stamp, now, history)
                uncertainty = ros_node.feedback_uncertainty(feedback_stamp, now, history, cfg.command_latency_bound_s)
                out = native.track_segment(value, result, estimate, now, [], cfg, control_period_s=.0506,
                                           feedback_pose=feedback, uncertainty_m=uncertainty,
                                           previous_velocity=previous_command)
                history.append((now, tuple(out['velocity'])))
                pending.append((now + .001, tuple(out['velocity'])))
                previous_command = tuple(out['velocity'])
                next_control += .0506
                if out.get('complete'):
                    done = True
            if not done and now >= result['valid_until']:
                result = native.plan(value, actual, goal, [], now=now, config=cfg)
            if done and pending == [] and not any(abs(v) > 0 for v in velocity):
                break
        self.assertTrue(done, (actual, now))
        self.assertLess(now, result['valid_until'])
        self.assertLessEqual(native._distance(actual, result['trajectory'][1]), 1e-6)
        verdict = evaluate.evaluate(value, record(value, contacts, cfg, execution), [])
        self.assertTrue(verdict['ok'], (verdict['failures'], max(p[2] for p in execution),
                                       verdict['static_collisions'][:2]))
    def test_jittered_transport_completes_without_crossing_contact(self):
        value = layers()
        goal = (.6, 0., .15)
        cfg = replace(native.Config(), tick_s=1.2, validity_s=2.0)
        for seed in range(10):
            rng = random.Random(seed)
            result = native.plan(value, (-.4, 0., 0.), goal, config=cfg)
            actual, velocity = (-.4, 0., 0.), (0., 0., 0.)
            feedback, feedback_stamp = actual, 0.
            history, pending = [], []
            previous_command = (0., 0., 0.)
            execution, contacts = [(*actual, 0.)], [(*actual, 0.)]
            next_pose, next_control, done = 0., 0., False
            for tick in range(3000):
                now = tick * .001
                while pending and pending[0][0] <= now:
                    _stamp, velocity = pending.pop(0)
                actual = tuple(actual[i] + velocity[i] * .001 for i in range(3))
                if tick:
                    sample = (*actual, now)
                    execution.append(sample)
                    if any(abs(actual[2] - s['z_reference']) <= 1e-6 for s in value['surfaces']):
                        contacts.append(sample)
                if now + 1e-10 >= next_pose:
                    feedback, feedback_stamp = actual, now
                    next_pose += .0105
                if now + 1e-10 >= next_control:
                    estimate = ros_node.feedback_at(feedback, feedback_stamp, now, history)
                    uncertainty = ros_node.feedback_uncertainty(
                        feedback_stamp, now, history, cfg.command_latency_bound_s)
                    out = native.track_segment(
                        value, result, estimate, now, [], cfg, control_period_s=.0506,
                        feedback_pose=feedback, uncertainty_m=uncertainty,
                        previous_velocity=previous_command)
                    history.append((now, tuple(out['velocity'])))
                    pending.append((now + rng.uniform(0., .010), tuple(out['velocity'])))
                    previous_command = tuple(out['velocity'])
                    next_control += .0506
                    if out.get('complete'):
                        done = True
                    if not done and now >= result['valid_until']:
                        result = native.plan(value, actual, goal, [], now=now, config=cfg)
                if done and pending == [] and not any(abs(v) > 0 for v in velocity):
                    break
            self.assertTrue(done, (seed, actual, now))
            self.assertLessEqual(max(p[2] for p in execution), .15 + 1e-6, seed)
            verdict = evaluate.evaluate(value, record(value, contacts, cfg, execution), [])
            self.assertTrue(verdict['ok'], (seed, verdict, max(p[2] for p in execution)))

    def test_slightly_off_target_is_docked_not_completed(self):
        # General completion check: a pose 9.66e-6 past the deck target is not
        # certified; the controller commands toward the target. (This is not the
        # R841 step regression: the plan's first segment is 0.618 m, so the
        # zero-length terminal branch never runs here.)
        value = layers()
        cfg = replace(native.Config(), tick_s=1.2, validity_s=4.)
        result = native.plan(value, (-.4, 0., 0.), (.6, 0., .15), config=cfg)
        target = result['trajectory'][1]
        after = target[3] + .01
        self.assertLess(after, result['valid_until'])
        pose = (target[0] + 3.9e-5, 0., target[2] + 9.66e-6)
        out = native.track_segment(value, result, pose, after, [], config=cfg,
                                   feedback_pose=pose, uncertainty_m=0.)
        self.assertFalse(out.get('complete', False))
        self.assertLess(out['velocity'][2], 0.)
        settle = native.track_segment(value, result, target[:3], after, [], config=cfg)
        self.assertTrue(settle['complete'])
        self.assertEqual(settle['velocity'], [0., 0., 0.])

    def test_in_flight_uncertainty_blocks_contact_certification(self):
        # An in-flight command can still move the carrier off the support after
        # the pose sample; completion must wait until gap + uncertainty <= 1e-6.
        # Removing the uncertainty term from track_segment makes this red.
        value = layers()
        cfg = replace(native.Config(), tick_s=1.2, validity_s=4.)
        result = native.plan(value, (-.4, 0., 0.), (.6, 0., .15), config=cfg)
        target = result['trajectory'][1]
        when = result['created_at'] + .1
        blocked = native.track_segment(value, result, target[:3], when, [], config=cfg,
                                       feedback_pose=target[:3], uncertainty_m=5e-6,
                                       previous_velocity=(5e-4, 0., 0.))
        self.assertFalse(blocked.get('complete', False))
        settled = native.track_segment(value, result, target[:3], when, [], config=cfg,
                                       feedback_pose=target[:3], uncertainty_m=0.,
                                       previous_velocity=(0., 0., 0.))
        self.assertTrue(settled['complete'])

    def test_receipt_integrator_keeps_hold_and_all_command_changes(self):
        position, stamp, velocity, samples = runtime_probe.integrate_received(
            (0., 0., 0.), 0., (0., 0., 0.), [(.4, (1., 0., 0.)), (.5, (0., 1., 0.))], .6)
        self.assertAlmostEqual(position[0], .1)
        self.assertAlmostEqual(position[1], .1)
        self.assertEqual(samples[0], (0., 0., 0., .4))
        self.assertEqual([p[3] for p in samples], [.4, .5, .6])
        with self.assertRaises(ValueError):
            runtime_probe.integrate_received(position, stamp, velocity, [(.59, (1., 0., 0.))], .7)

    def test_transport_gate_keeps_stop_zero_and_ignores_idle_zero(self):
        epoch = 100.
        receipts = [
            {'source_stamp': 90., 'received_at': 99.9, 'velocity': [0., 0., 0.]},
            {'source_stamp': 100.1, 'received_at': 100.105, 'velocity': [.5, 0., 0.]},
            {'source_stamp': 100.2, 'received_at': 100.211, 'velocity': [0., 0., 0.]},
            {'source_stamp': 100.3, 'received_at': 100.4, 'velocity': [0., 0., 0.]},
            {'source_stamp': 100.4, 'received_at': 100.402, 'velocity': [.5, 0., 0.]},
            {'source_stamp': 100.5, 'received_at': 100.501, 'velocity': [0., 0., 0.]},
        ]
        latencies = runtime_probe.motion_transport_latencies(receipts, epoch)
        for actual, expected in zip(latencies, [.005, .011, .002, .001]):
            self.assertAlmostEqual(actual, expected, places=9)
        self.assertEqual(len(latencies), 4)
        violations = [v for v in latencies if v > .01]
        self.assertEqual(len(violations), 1)
        self.assertAlmostEqual(violations[0], .011, places=9)

    def test_transport_gate_ignores_all_zero_stream(self):
        receipts = [
            {'source_stamp': 10. + index * .1, 'received_at': 10. + index * .1 + .05,
             'velocity': [0., 0., 0.]}
            for index in range(20)]
        self.assertEqual(runtime_probe.motion_transport_latencies(receipts, 10.), [])

    def test_original_dynamic_failure_requires_actual_hold_trace(self):
        # Fixed numerical counterexample derived from the preserved failed ROS
        # artifact: omitting the wait starts lateral movement too early relative
        # to a box moving down at the ORIGINAL -0.4 m/s.
        value = flat()
        moving = dict(BOX, min=[.6, .8, -.05], max=[1., 1.2, .8], velocity=[0., -.4, 0.], stamp=0.)
        a, b = (.2, .565, 0., 2.304), (.4, .4422, 0., 2.927)
        compressed = evaluate.evaluate(value, record(value, [a, b]), [moving])
        self.assertFalse(compressed['ok'])
        self.assertIn('dynamic_collision', compressed['failures'])
        actual = [a, (.2, .565, 0., 2.427), b]
        complete = evaluate.evaluate(value, record(value, [a, b], execution=actual), [moving])
        self.assertTrue(complete['ok'], complete)
        # Feeding the actually unsafe path remains red; receipt logging is not
        # permission to suppress an independently observed collision.
        unsafe = evaluate.evaluate(value, record(value, [a, b], execution=[a, b]), [moving])
        self.assertFalse(unsafe['ok'])

    def test_delayed_execution_rechecks_moving_box_at_execution_time(self):
        value = flat()
        config = replace(native.Config(), resolution=.4, max_speed_mps=.8, validity_s=2.)
        moving = {'min': [.6, 1.5, -.05], 'max': [1., 1.7, .8], 'velocity': [0., -1., 0.]}
        result = native.plan(value, (0., 0., 0.), (.4, 0., 0.), [moving], config=config)
        self.assertEqual(result['trajectory'][1][:3], (.4, 0., 0.))
        ontime = native.track_segment(value, result, (0., 0., 0.), 0., [moving], config)
        delayed = native.track_segment(value, result, (0., 0., 0.), .7, [moving], config)
        self.assertFalse(ontime['stop'])
        self.assertTrue(delayed['stop'])
        self.assertEqual(delayed['reason'], 'E_LOCAL_COLLISION')

    def test_controller_keeps_committed_target_until_actual_feedback_arrives(self):
        value = flat()
        config = replace(native.Config(), validity_s=2.)
        result = native.plan(value, (0., 0., 0.), (.4, .4, 0.), config=config)
        first = result['trajectory'][1]
        midway = tuple(first[i] / 2 for i in range(3))
        out = native.track_segment(value, result, midway, .6, [], config)
        self.assertEqual(out['segment_target'], list(first[:3]))
        done = native.track_segment(value, result, first[:3], .6, [], config)
        self.assertTrue(done['complete'])
        self.assertEqual(done['velocity'], [0., 0., 0.])

    def test_execution_trace_cannot_hide_unsupported_body_samples(self):
        value = flat()
        a, b = (0., 0., 0., 0.), (.2, 0., 0., .5)
        bad = [a, (.1, 0., .6, .25), b]
        verdict = evaluate.evaluate(value, record(value, [a, b], execution=bad), [])
        self.assertIn('execution_unsupported', verdict['failures'])
        mismatch = evaluate.evaluate(value, record(value, [a, b], execution=[a, (.3, 0., 0., .5)]), [])
        self.assertIn('execution_contact_mismatch', mismatch['failures'])

    def test_execution_transfer_requires_declared_edge_and_actual_line(self):
        value = layers()
        config = replace(native.Config(), tick_s=1.2, validity_s=2.0)
        a, b = (-.4, 0., 0., 0.), (.2, 0., .15, 1.2)
        actual = [a, (-.1, 0., .075, .6), b]
        good = evaluate.evaluate(value, record(value, [a, b], config, actual), [])
        self.assertTrue(good['ok'], good)
        bad = [a, (-.1, .3, .075, .6), b]
        verdict = evaluate.evaluate(value, record(value, [a, b], config, bad), [])
        self.assertIn('execution_unsupported', verdict['failures'])

    def test_continuous_feedback_replans_only_after_segment_completion(self):
        for name, value, start, goal, obstacles, config in (
            ('dynamic', flat(), (0., 0., 0.), (1.2, 0., 0.),
             [dict(BOX, min=[.6, .8, -.05], max=[1., 1.2, .8], velocity=[0., -.4, 0.])], native.Config()),
            ('step', layers(), (-.4, 0., 0.), (.6, 0., .15), [],
             replace(native.Config(), tick_s=1.2, validity_s=2.0))):
            actual, command, active = start, (0., 0., 0.), None
            execution, contacts = [(*start, 0.)], [(*start, 0.)]
            for tick in range(2500):
                stamp = tick * .01
                if tick % 5 == 0:
                    if active is None:
                        active = native.plan(value, actual, goal, obstacles, now=stamp, config=config)
                    output = native.track_segment(value, active, actual, stamp, obstacles, config,
                                                  previous_velocity=command)
                    command = output['velocity']
                    if output['complete'] or output['reason'].startswith('E_LOCAL_'):
                        active = None
                actual = tuple(actual[i] + .01 * command[i] for i in range(3))
                point = (*actual, stamp + .01)
                execution.append(point)
                if any(abs(actual[2] - s['z_reference']) <= 1e-6 for s in value['surfaces']):
                    contacts.append(point)
                if native._distance(actual, goal) <= .08 and abs(actual[2] - goal[2]) <= 1e-6:
                    break
            self.assertLessEqual(native._distance(actual, goal), .08, (name, actual))
            cfg = replace(config, horizon_s=execution[-1][3] + 1.)
            verdict = evaluate.evaluate(value, record(value, contacts, cfg, execution), obstacles)
            self.assertTrue(verdict['ok'], (name, verdict))

    def test_ros_node_inherits_probe_group_and_is_reaped(self):
        with open(os.devnull, 'wb') as stream:
            process = runtime_probe.start_node([sys.executable, '-c', 'import time; time.sleep(30)'], stream)
            try:
                self.assertEqual(os.getpgid(process.pid), os.getpgrp())
            finally:
                process.terminate()
                process.wait(timeout=5.)
            self.assertIsNotNone(process.returncode)


if __name__ == '__main__':
    unittest.main(verbosity=2)
