#!/usr/bin/env python3
import importlib.util
import json
import math
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

MODULE_PATH = Path(__file__).with_name("m2_est_chain_probe.py")
SPEC = importlib.util.spec_from_file_location("m2_est_chain_probe", MODULE_PATH)
PROBE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PROBE)


def record(stamp, pos, quat=(0.0, 0.0, 0.0, 1.0)):
    return {"stamp": stamp, "wall": 0.0, "pos": pos, "quat": quat}


def fixture():
    est = []
    for index in range(10):
        stamp = round(index * 0.1, 3)
        est.append(record(stamp, (-0.2, 0.03, 0.21)))
    est.append(record(0.5, (-0.2, 0.03, 0.21)))
    gt = [record(round(index * 0.05, 3), (0.0, 0.0, 0.11)) for index in range(19)]
    odom = [record(round(index * 0.1, 3), (-0.2, 0.03, 0.21)) for index in range(10)]
    cloud_stamps = [index * 0.1 for index in range(6)]
    cloud_points = [100] * 6
    imu_stamps = [round(index * 0.05, 3) for index in range(19)]
    status = [
        {"ok": True, "_observed_wall": 99.0},
        {"ok": False, "_observed_wall": 99.5},
        {"quality": "converged", "_observed_wall": 111.8},
    ]
    tf_edges = {}
    identity = {"schema": PROBE.SCHEMA}
    tf_matrices = {
        "map->camera_init": PROBE.pose_to_matrix((0.0, 0.0, 0.0), (0, 0, 0, 1)),
        "body->base_link": PROBE.pose_to_matrix((0.0, 0.0, 0.0), (0, 0, 0, 1)),
    }
    args = SimpleNamespace(pair_tol=0.02, skip=0.2)
    return (est, gt, odom, cloud_stamps, cloud_points, imu_stamps, status,
            tf_edges, tf_matrices, args, identity)


class PureMathTests(unittest.TestCase):
    def test_stamp_key_rounds_to_millisecond(self):
        self.assertEqual(PROBE.stamp_key(1.23456), 1.235)
        self.assertEqual(PROBE.stamp_key(1.23444), 1.234)

    def test_stats_uses_population_std(self):
        result = PROBE.stats([1.0, 2.0, 3.0])
        self.assertEqual(result["n"], 3)
        self.assertEqual(result["mean"], 2.0)
        self.assertEqual(result["std"], 0.8165)
        self.assertEqual(result["min"], 1.0)
        self.assertEqual(result["max"], 3.0)

    def test_stats_empty(self):
        result = PROBE.stats([])
        self.assertEqual(result["n"], 0)
        self.assertIsNone(result["mean"])

    def test_ols_slope(self):
        self.assertAlmostEqual(PROBE.ols_slope([0, 1, 2], [0, 2, 4]), 2.0)
        self.assertIsNone(PROBE.ols_slope([1], [1]))

    def test_identity_quaternion_matrix(self):
        matrix = PROBE.pose_to_matrix((1.0, 2.0, 3.0), (0, 0, 0, 1))
        self.assertEqual(PROBE.transform_point(matrix, (0, 0, 0)), (1.0, 2.0, 3.0))
        self.assertEqual(PROBE.matrix_rpy_deg(matrix), [0.0, 0.0, 0.0])

    def test_pitch_15deg_rpy(self):
        angle = math.radians(15.0) / 2.0
        matrix = PROBE.pose_to_matrix((0, 0, 0), (0, math.sin(angle), 0, math.cos(angle)))
        self.assertEqual(PROBE.matrix_rpy_deg(matrix), [0.0, 15.0, 0.0])

    def test_pair_by_stamp_tolerance(self):
        est = {0.0: {}, 1.0: {}}
        gt = {0.01: {}, 1.03: {}}
        self.assertEqual(PROBE.pair_by_stamp(est, gt, 0.02), [(0.0, 0.01)])
        self.assertEqual(PROBE.pair_by_stamp(est, gt, 0.05),
                         [(0.0, 0.01), (1.0, 1.03)])

    def test_nearest_key_tie_prefers_lower(self):
        self.assertEqual(PROBE.nearest_key([0.0, 0.02], 0.01), 0.0)

    def test_rate_hz_uses_unique_stamps(self):
        self.assertEqual(PROBE.rate_hz([0.0, 0.1, 0.2]), 10.0)
        self.assertEqual(PROBE.rate_hz([0.0, 0.0, 0.1]), 20.0)
        self.assertEqual(PROBE.rate_hz([0.0]), 0.0)


class SummarizeTests(unittest.TestCase):
    def build(self):
        est, gt, odom, cloud_stamps, cloud_points, imu_stamps, status, tf_edges, \
            tf_matrices, args, identity = fixture()
        return PROBE.summarize(
            est, gt, odom, cloud_stamps, cloud_points, imu_stamps, status,
            tf_edges, tf_matrices, args, 100.0, 112.0, identity,
        )

    def test_counts_distinguish_unique_and_raw(self):
        report, _pairs, est_index, gt_index, odom_index = self.build()
        self.assertEqual(report["counts"]["est"], 10)
        self.assertEqual(report["counts"]["est_raw"], 11)
        self.assertEqual(report["counts"]["gt"], 19)
        self.assertEqual(report["counts"]["odom"], 10)
        self.assertEqual(report["counts"]["cloud"], 6)
        self.assertEqual(report["counts"]["imu"], 19)
        self.assertEqual(report["counts"]["status"], 3)
        self.assertEqual(report["counts"]["ok"], 1)
        self.assertEqual(report["counts"]["ok_false"], 1)

    def test_series_use_raw_frames(self):
        report, _pairs, _est, _gt, _odom = self.build()
        self.assertEqual(report["est_z_all"]["n"], 11)
        self.assertEqual(report["gt_z_all"]["n"], 19)

    def test_pairing_and_steady(self):
        report, _pairs, _est, _gt, _odom = self.build()
        self.assertEqual(report["pairs"], 10)
        self.assertEqual(report["pair_quality"], 1.0)
        self.assertEqual(report["steady"]["n"], 8)
        self.assertEqual(report["steady"]["dz"]["mean"], 0.1)
        self.assertEqual(report["steady"]["est_z"]["mean"], 0.21)
        self.assertEqual(report["steady"]["gt_z"]["mean"], 0.11)
        self.assertEqual(report["steady"]["raw_z"]["n"], 8)
        self.assertEqual(report["steady"]["dz_slope_mps"], 0.0)

    def test_err_timeline_is_signed_mean(self):
        report, _pairs, _est, _gt, _odom = self.build()
        self.assertEqual(len(report["err_timeline"]), 1)
        bucket = report["err_timeline"][0]
        self.assertEqual(bucket["sim_s"], 0)
        self.assertEqual(bucket["n"], 8)
        self.assertAlmostEqual(bucket["dz"], bucket["est_z"] - bucket["gt_z"])

    def test_invariant_zero_for_identity_chain(self):
        report, _pairs, _est, _gt, _odom = self.build()
        self.assertTrue(report["t1_t2_found"])
        self.assertEqual(report["invariant"]["n"], 8)
        self.assertEqual(report["invariant"]["resid_norm_max"], 0.0)

    def test_status_last_age(self):
        report, _pairs, _est, _gt, _odom = self.build()
        self.assertEqual(report["status_last"]["quality"], "converged")
        self.assertEqual(report["status_last"]["age_s"], 0.2)

    def test_est_gap_max(self):
        report, _pairs, _est, _gt, _odom = self.build()
        self.assertEqual(report["est_gap_max_s"], 0.1)
        self.assertEqual(report["hz"]["est"], 10.0)


class RawWriterTests(unittest.TestCase):
    def test_raw_lines_reconstruct_pairs(self):
        est, gt, odom, cloud_stamps, cloud_points, imu_stamps, status, tf_edges, \
            tf_matrices, args, identity = fixture()
        report, pair_rows, est_index, gt_index, odom_index = PROBE.summarize(
            est, gt, odom, cloud_stamps, cloud_points, imu_stamps, status,
            tf_edges, tf_matrices, args, 100.0, 112.0, identity,
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "raw.jsonl")
            steady_from = PROBE.steady_start_stamp(est_index, args.skip)
            lines = PROBE.write_raw(path, identity, est_index, gt_index, odom_index,
                                    pair_rows, steady_from,
                                    report["est_gap_max_s"], args.pair_tol)
            with open(path, encoding="utf-8") as stream:
                records = [json.loads(line) for line in stream]
        self.assertEqual(lines, len(records))
        header = records[0]
        self.assertEqual(header["kind"], "header")
        self.assertEqual(header["steady_from"], 0.2)
        kinds = [item["kind"] for item in records]
        self.assertEqual(kinds.count("est"), 10)
        self.assertEqual(kinds.count("gt"), 19)
        self.assertEqual(kinds.count("odom"), 10)
        self.assertEqual(kinds.count("pair"), 10)
        steady_pairs = [item for item in records
                        if item["kind"] == "pair" and item["steady"]]
        self.assertEqual(len(steady_pairs), 8)


if __name__ == "__main__":
    unittest.main()
