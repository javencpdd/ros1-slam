#!/usr/bin/env python3
import json
import math
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import m2_extrinsic_ab as ab  # noqa: E402

T1_IDENTITY = {'xyz': [0.0, 0.0, 0.0], 'rpy_deg': [0.0, 0.0, 0.0]}
ODOM = {'stamp': 1.0, 'pos': [0.0, 0.0, 0.0], 'quat': [0.0, 0.0, 0.0, 1.0]}


def probe_mark(n=1):
    rows = [{'kind': 'odom', 'stamp': 1.0, 'pos': [0.0, 0.0, 0.0],
             'quat': [0.0, 0.0, 0.0, 1.0]}]
    pred = ab.t2_matrices({'schema_version': 1,
                           'base_from_sensor': {'xyz': [0, 0, 0.34],
                                                'rpy': [0, 0.2617993877991494, 0]},
                           'body_from_sensor': {'xyz': [-0.011, -0.02329, 0.04412],
                                                'rpy': [0, 0, 0]}})['production']
    point = ab.transform_point(ab.pose_to_matrix(pred[:3], pred[3:]), (0, 0, 0))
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
        self.doc = {'schema_version': 1,
                    'base_from_sensor': {'xyz': [0, 0, 0.34],
                                         'rpy': [0, 0.2617993877991494, 0]},
                    'body_from_sensor': {'xyz': [-0.011, -0.02329, 0.04412],
                                         'rpy': [0, 0, 0]}}

    def test_production_and_sim_t2_values(self):
        t2s = ab.t2_matrices(self.doc)
        prod = t2s['production']
        sim = t2s[ab.SIM_MARK]
        self.assertAlmostEqual(prod[0], 0.076998, places=6)
        self.assertAlmostEqual(prod[1], -0.02329, places=6)
        self.assertAlmostEqual(prod[2], -0.284295, places=6)
        self.assertAlmostEqual(sim[0], 0.087998, places=6)
        self.assertAlmostEqual(sim[1], 0.0, places=6)
        self.assertAlmostEqual(sim[2], -0.328415, places=6)

    def test_delta_isolates_calibration(self):
        raw = write_raw(probe_mark(3))
        try:
            odom, gt, est, pairs = ab.load_raw(raw)
        finally:
            os.unlink(raw)
        report = ab.ab({'tf_chain': {'map->camera_init': T1_IDENTITY}},
                       odom, gt, pairs, ab.t2_matrices(self.doc), est)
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
                       odom, gt, pairs, ab.t2_matrices(self.doc), est)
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
                       odom, gt, pairs, ab.t2_matrices(self.doc), est)
        self.assertEqual(report['verdict'], 'INVALID')

    def test_missing_t1_rejected(self):
        with self.assertRaises(ValueError):
            ab.t1_from_probe({'tf_chain': {}})

    def test_t1_rotation_changes_delta_projection(self):
        t1 = {'xyz': [0.0, 0.0, 0.0], 'rpy_deg': [0.0, 15.0, 0.0]}
        raw = write_raw(probe_mark(1))
        try:
            odom, gt, est, pairs = ab.load_raw(raw)
        finally:
            os.unlink(raw)
        report = ab.ab({'tf_chain': {'map->camera_init': t1}},
                       odom, gt, pairs, ab.t2_matrices(self.doc), est)
        delta = report['paired_delta_first_minus_second']['axes']['norm']
        # 15° pitch rotates the body-frame calibration offset; the magnitude is preserved.
        t2s = ab.t2_matrices(self.doc)
        offset = [t2s['production'][i] - t2s[ab.SIM_MARK][i] for i in range(3)]
        self.assertAlmostEqual(delta['mean'],
                               math.sqrt(sum(v * v for v in offset)), places=4)


if __name__ == '__main__':
    unittest.main()
