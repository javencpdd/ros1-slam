#!/usr/bin/env python3
"""B0-1/B0-2/B0-4 analysis from lio_turn_capture.py output."""
import argparse
import json
import math
from pathlib import Path

import numpy as np


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def qmat(q):
    x, y, z, w = q
    n = x * x + y * y + z * z + w * w
    if n <= 0:
        return None
    s = 2.0 / n
    return np.array([
        [1 - s * (y * y + z * z), s * (x * y - z * w), s * (x * z + y * w)],
        [s * (x * y + z * w), 1 - s * (x * x + z * z), s * (y * z - x * w)],
        [s * (x * z - y * w), s * (y * z + x * w), 1 - s * (x * x + y * y)],
    ])


def yaw(q):
    x, y, z, w = q
    return math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))


def unwrap(a):
    return np.unwrap(np.asarray(a, dtype=float))


def rot_y(pitch):
    c, s = math.cos(pitch), math.sin(pitch)
    return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    run, out = Path(args.run), Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    cmd = read_jsonl(run / "cmd.jsonl")
    imu = read_jsonl(run / "imu.jsonl")
    gt = read_jsonl(run / "gt.jsonl")
    odom = read_jsonl(run / "odom.jsonl")
    cloud = read_jsonl(run / "cloud_time.jsonl")

    turn_rows = [r for r in cmd if r["phase"] == "turn"]
    if not turn_rows:
        raise SystemExit("no turn phase in cmd.jsonl")
    t0_wall = turn_rows[0]["wall"]
    back = [r for r in cmd if r["phase"] == "back"]
    t1_wall = back[0]["wall"] if back else turn_rows[-1]["wall"]

    def nearest(rows, wall):
        return min(rows, key=lambda r: abs(r["wall"] - wall))

    imu_turn = [r for r in imu if t0_wall <= r["wall"] <= t1_wall]
    gt_turn = [r for r in gt if r["stamp"] >= nearest(imu, t0_wall)["stamp"] and
               r["stamp"] <= nearest(imu, t1_wall)["stamp"]]
    if not imu_turn or len(gt_turn) < 2:
        raise SystemExit("insufficient turn samples")

    ts = np.array([r["stamp"] for r in imu_turn])
    rates = []
    body_z = []
    for r in imu_turn:
        rmat = qmat(r["q"])
        if rmat is None:
            continue
        w = np.array(r["gyro"], dtype=float)
        rates.append((rmat @ w)[2])
        body_z.append(w[2])
    yaw_int_world = math.degrees(np.trapz(rates, ts)) if len(rates) == len(ts) else None
    yaw_int_body = math.degrees(np.trapz(body_z, ts)) if len(body_z) == len(ts) else None
    gt_yaw = unwrap([yaw(r["q"]) for r in gt_turn])
    gt_change = math.degrees(gt_yaw[-1] - gt_yaw[0])
    b0_1 = {
        "turn_window_wall": [round(t0_wall, 3), round(t1_wall, 3)],
        "turn_window_stamp": [round(float(nearest(imu, t0_wall)["stamp"]), 3),
                              round(float(nearest(imu, t1_wall)["stamp"]), 3)],
        "imu_samples": len(imu_turn),
        "gyro_world_z_integral_deg": None if yaw_int_world is None else round(yaw_int_world, 3),
        "gyro_body_z_integral_deg": None if yaw_int_body is None else round(yaw_int_body, 3),
        "gt_yaw_change_deg": round(gt_change, 3),
        "abs_diff_world_deg": None if yaw_int_world is None else round(abs(yaw_int_world - gt_change), 3),
        "abs_diff_body_deg": None if yaw_int_body is None else round(abs(yaw_int_body - gt_change), 3),
        "contract_lt5_world": None if yaw_int_world is None else bool(abs(yaw_int_world - gt_change) < 5.0),
    }

    c_turn = [r for r in cloud if r["phase"] == "turn" and r.get("time_field") == "float32"]
    ranges = [(r["time_max"] - r["time_min"]) for r in c_turn]
    b0_2 = {
        "turn_frames": len(c_turn),
        "time_min": None if not c_turn else round(min(r["time_min"] for r in c_turn), 6),
        "time_max": None if not c_turn else round(max(r["time_max"] for r in c_turn), 6),
        "range_min": None if not ranges else round(min(ranges), 6),
        "range_max": None if not ranges else round(max(ranges), 6),
        "nonzero_total": int(sum(r.get("time_nonzero", 0) for r in c_turn)),
        "all_zero": bool(c_turn) and all(abs(r["time_min"]) < 1e-9 and abs(r["time_max"]) < 1e-9
                                         for r in c_turn),
        "nominal_scan_period_s": 0.1,
    }

    # B0-4: default-run pose divergence onset vs turn start.
    gt_s = np.array([r["stamp"] for r in gt])
    lio_s = np.array([r["stamp"] for r in odom])
    gt_p = np.array([r["p"] for r in gt])
    lio_p = np.array([r["p"] for r in odom])
    start, end = max(gt_s[0], lio_s[0]), min(gt_s[-1], lio_s[-1])
    mask = (lio_s >= start) & (lio_s <= end)
    ls, lp = lio_s[mask], lio_p[mask]
    gp = np.column_stack([np.interp(ls, gt_s, gt_p[:, i]) for i in range(3)])
    lio_rel = lp - lp[0]
    gt_rel = gp - gp[0]
    err = np.linalg.norm(lio_rel - gt_rel, axis=1)
    err15 = np.linalg.norm(lio_rel @ rot_y(math.radians(15.0)).T - gt_rel, axis=1)
    idx = np.where(err > 0.15)[0]
    idx15 = np.where(err15 > 0.15)[0]
    t_turn0 = b0_1["turn_window_stamp"][0]
    def first(idx, e):
        if not len(idx):
            return None
        i = int(idx[0])
        return {"stamp": round(float(ls[i]), 3), "error_m": round(float(e[i]), 4),
                "turn_start_stamp": t_turn0, "after_turn_start": bool(ls[i] >= t_turn0)}
    b0_4 = {
        "lio_samples": int(len(ls)),
        "error_end_m": round(float(err[-1]), 3),
        "error_end_m_anchor15": round(float(err15[-1]), 3),
        "first_exceed_015": first(idx, err),
        "first_exceed_015_anchor15": first(idx15, err15),
    }

    result = {"run": str(run), "B0_1": b0_1, "B0_2": b0_2, "B0_4": b0_4}
    (out / "turn_contract.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()