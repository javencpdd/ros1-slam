#!/usr/bin/env python3
import argparse
import json
import math
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import m2_extrinsic_ab as ab  # noqa: E402

T1_IDENTITY = {'xyz': [0.0, 0.0, 0.0], 'rpy_deg': [0.0, 0.0, 0.0]}
ARGS = argparse.Namespace(robot_model='lite3', sensor_set='mid360',
                          estimator_mode='faster_lio',
                          production_robot_id='lite3', simulation_robot_id='generic_sim')
CALIBRATION = ab.ROOT / 'navigation/robots/lite3_calibration/calibration/robot_extrinsics.json'


def calibration_doc():
    with open(CALIBRATION, 'r', encoding='utf-8') as stream:
        return json.load(stream)


def production_point(document):
    t2s, _ = ab.t2_matrices(document, ARGS)
    matrix = t2s['production']
    return ab.transform_point(ab.pose_to_matrix(matrix[:3], matrix[3:]), (0.0, 0.0, 0.0))


def probe_mark(n=1, document=None):
    point = production_point(document or calibration_doc())
    rows = [{'kind': 'odom', 'stamp': 1.0, 'pos': [0.0, 0.0, 0.0],
             'quat': [0.0, 0.0, 0.0, 1.0]}]
    for index in range(n):
        stamp = 1.0 + 0.1 * index
        rows.append({'kind': 'est', 'stamp': stamp, 'pos': list(point)})
        rows.append({'kind': 'gt', 'stamp': stamp, 'pos': list(point)})
        rows.append({'kind': 'pair', 'est_stamp': stamp, 'gt_stamp': stamp,
                     'odom_stamp': 1.0, 'steady': True})
    return rows


def write_raw(rows):
    handle = tempfile.NamedTemporaryFile('w', suffix='.jsonl', delete=False)
    with handle:
        for row in rows:
            handle.write(json.dumps(row) + '\n')
    return handle.name


class ExtrinsicABTest(unittest.TestCase):
    def setUp(self):
        self.doc = calibration_doc()

    def test_production_and_sim_t2_values(self):
        t2s, meta = ab.t2_matrices(self.doc, ARGS)
        prod = t2s['production']
        sim = t2s[ab.SIM_MARK]
        self.assertAlmostEqual(prod[0], 0.076998, places=6)
        self.assertAlmostEqual(prod[1], -0.02329, places=6)
        self.assertAlmostEqual(prod[2], -0.284295, places=6)
        self.assertAlmostEqual(sim[0], 0.087998, places=6)
        self.assertAlmostEqual(sim[1], 0.0, places=6)
        self.assertAlmostEqual(sim[2], -0.328415, places=6)
        self.assertEqual(meta['production']['calibration_id'],
                         'lite3-m2-mid360-factory-20261128')
        self.assertEqual(meta[ab.SIM_MARK]['calibration_id'],
                         'lite3-m2-mid360-sim-zero-20261205')

    def test_delta_isolates_calibration(self):
        raw = write_raw(probe_mark(3))
        try:
            odom, gt, est, pairs = ab.load_raw(raw)
        finally:
            os.unlink(raw)
        report = ab.ab({'tf_chain': {'map->camera_init': T1_IDENTITY}},
                       odom, gt, pairs, ab.t2_matrices(self.doc, ARGS)[0], est)
        self.assertEqual(report['verdict'], 'PASS')
        error = report['per_profile_error']['production']['norm']
        self.assertEqual(error['n'], 3)
        self.assertLess(error['max'], 1e-9)
        delta = report['paired_delta_first_minus_second']['axes']['norm']
        self.assertLess(delta['std'], 1e-9)
        self.assertGreater(delta['mean'], 0.04)

    def test_measured_est_mismatch_fails(self):
        rows = probe_mark(1)
        for row in rows:
            if row['kind'] == 'est':
                row['pos'][0] += 0.01
        raw = write_raw(rows)
        try:
            odom, gt, est, pairs = ab.load_raw(raw)
        finally:
            os.unlink(raw)
        report = ab.ab({'tf_chain': {'map->camera_init': T1_IDENTITY}},
                       odom, gt, pairs, ab.t2_matrices(self.doc, ARGS)[0], est)
        self.assertEqual(report['verdict'], 'FAIL')
        self.assertGreater(report['invariant_against_first_profile']['resid_norm_max'], 0.009)

    def test_no_pairs_invalid(self):
        rows = [row for row in probe_mark(1) if row['kind'] != 'pair']
        raw = write_raw(rows)
        try:
            odom, gt, est, pairs = ab.load_raw(raw)
        finally:
            os.unlink(raw)
        report = ab.ab({'tf_chain': {'map->camera_init': T1_IDENTITY}},
                       odom, gt, pairs, ab.t2_matrices(self.doc, ARGS)[0], est)
        self.assertEqual(report['verdict'], 'INVALID')

    def test_missing_t1_rejected(self):
        with self.assertRaises(ValueError):
            ab.t1_from_probe({'tf_chain': {}})

    def test_est_profile_selects_invariant_reference(self):
        rows = probe_mark(2)
        sim = ab.t2_matrices(self.doc, ARGS)[0][ab.SIM_MARK]
        sim_point = ab.transform_point(ab.pose_to_matrix(sim[:3], sim[3:]), (0.0, 0.0, 0.0))
        for row in rows:
            if row['kind'] in ('est', 'gt'):
                row['pos'] = list(sim_point)
        raw = write_raw(rows)
        try:
            odom, gt, est, pairs = ab.load_raw(raw)
        finally:
            os.unlink(raw)
        t2s = ab.t2_matrices(self.doc, ARGS)[0]
        report = ab.ab({'tf_chain': {'map->camera_init': T1_IDENTITY}},
                       odom, gt, pairs, t2s, est, est_profile=ab.SIM_MARK)
        self.assertEqual(report['verdict'], 'PASS')
        self.assertEqual(report['invariant_against_first_profile']['profile'], ab.SIM_MARK)
        # Default reference stays production; the same measured EST must fail it.
        report_prod = ab.ab({'tf_chain': {'map->camera_init': T1_IDENTITY}},
                            odom, gt, pairs, t2s, est)
        self.assertEqual(report_prod['verdict'], 'FAIL')

    def test_t1_rotation_changes_delta_projection(self):
        t1 = {'xyz': [0.0, 0.0, 0.0], 'rpy_deg': [0.0, 15.0, 0.0]}
        raw = write_raw(probe_mark(1))
        try:
            odom, gt, est, pairs = ab.load_raw(raw)
        finally:
            os.unlink(raw)
        report = ab.ab({'tf_chain': {'map->camera_init': t1}},
                       odom, gt, pairs, ab.t2_matrices(self.doc, ARGS)[0], est)
        delta = report['paired_delta_first_minus_second']['axes']['norm']
        # 15° pitch rotates the body-frame calibration offset; the magnitude is preserved.
        t2s = ab.t2_matrices(self.doc, ARGS)[0]
        offset = [t2s['production'][i] - t2s[ab.SIM_MARK][i] for i in range(3)]
        self.assertAlmostEqual(delta['mean'],
                               math.sqrt(sum(v * v for v in offset)), places=4)


if __name__ == '__main__':
    unittest.main()
