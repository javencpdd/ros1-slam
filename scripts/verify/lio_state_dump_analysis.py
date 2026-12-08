#!/usr/bin/env python3
"""Card B: locate the first abnormal faster_lio internal quantity around divergence.

Inputs: state dump JSONL (grav/bg/ba/23x23 cov per frame), turn capture odom/gt.
Read-only analysis; no parameter changes.
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np

LABELS = [f"pos{i}" for i in range(3)] + [f"rot{i}" for i in range(3)] + \
         [f"offR{i}" for i in range(3)] + [f"offT{i}" for i in range(3)] + \
         [f"vel{i}" for i in range(3)] + [f"bg{i}" for i in range(3)] + \
         [f"ba{i}" for i in range(3)] + ["grav0", "grav1"]


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def rot_y(pitch):
    c, s = math.cos(pitch), math.sin(pitch)
    return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]])


def first_cross(stamps, values, base_mask, k=6.0, floor=1e-9, sustain=3, after=None):
    base = values[base_mask]
    med = float(np.median(base))
    mad = float(np.median(np.abs(base - med))) * 1.4826
    thr = max(k * mad, floor)
    hit = (np.abs(values - med) > thr)
    if after is not None:
        hit &= stamps >= after
    idx = np.where(hit)[0]
    run = 0
    for i in idx:
        run = run + 1 if run and i == prev + 1 else 1
        prev = i
        if run >= sustain:
            return {"stamp": round(float(stamps[i - sustain + 1]), 3), "value": float(values[i - sustain + 1]),
                    "baseline_med": med, "mad": mad, "threshold": thr, "sustain": sustain}
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dump", required=True)
    ap.add_argument("--run", required=True, help="turn capture dir (odom.jsonl/gt.jsonl)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--baseline-end", type=float, default=12.0)
    ap.add_argument("--turn-start", type=float, default=None)
    ap.add_argument("--sustain", type=int, default=3)
    ap.add_argument("--check-stamp", type=float, default=15.977)
    args = ap.parse_args()
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)

    rows = read_jsonl(args.dump)
    stamps = np.array([r["stamp"] for r in rows], dtype=float)
    grav = np.array([r["grav"] for r in rows], dtype=float)
    bg = np.array([r["bg"] for r in rows], dtype=float)
    ba = np.array([r["ba"] for r in rows], dtype=float)
    cov = np.array([r["cov"] for r in rows], dtype=float)
    n = len(rows)
    dof = int(round(math.sqrt(cov.shape[1])))
    cov = cov.reshape(n, dof, dof)
    diag = np.diagonal(cov, axis1=1, axis2=2)

    series = {}
    for i in range(3):
        series[f"grav{i}"] = grav[:, i]
        series[f"bg{i}"] = bg[:, i]
        series[f"ba{i}"] = ba[:, i]
    series["grav_norm"] = np.linalg.norm(grav, axis=1)
    series["bg_norm"] = np.linalg.norm(bg, axis=1)
    series["ba_norm"] = np.linalg.norm(ba, axis=1)
    for i in range(min(dof, len(LABELS))):
        series[f"cov_{LABELS[i]}"] = diag[:, i]
    series["cov_trace"] = np.trace(cov, axis1=1, axis2=2)

    turn_start = args.turn_start
    if turn_start is None:
        tc = Path(args.run) / "analysis_turn" / "turn_contract.json"
        if tc.is_file():
            turn_start = float(json.loads(tc.read_text())["B0_4"]["first_exceed_015_anchor15"]["turn_start_stamp"])
    if turn_start is not None and turn_start > 16.0:
        base_mask = (stamps >= 15.0) & (stamps < turn_start - 0.5)
    else:
        base_mask = stamps < args.baseline_end
    first = {}
    for name, vals in series.items():
        hit = first_cross(stamps, vals, base_mask, sustain=args.sustain, after=turn_start)
        if hit:
            first[name] = hit
    ordered = sorted(first.items(), key=lambda kv: kv[1]["stamp"])
    step_rank = []
    if turn_start is not None:
        pre = (stamps >= turn_start - 2.0) & (stamps < turn_start - 0.2)
        post = (stamps >= turn_start + 1.0) & (stamps < turn_start + 3.0)
        for name, vals in series.items():
            a, b = vals[pre], vals[post]
            if len(a) < 3 or len(b) < 3:
                continue
            sd = float(np.std(a))
            step_rank.append({"name": name, "z": float(abs(np.mean(b) - np.mean(a)) / (sd + 1e-12)),
                              "pre_mean": float(np.mean(a)), "post_mean": float(np.mean(b))})
        step_rank.sort(key=lambda r: -r["z"])

    # GT error with +15 deg anchor, matching T-20/T-33 convention.
    poses = []
    odom_path = Path(args.run) / "odometry.jsonl"
    if not odom_path.is_file():
        odom_path = Path(args.run) / "odom.jsonl"
    for r in read_jsonl(odom_path):
        poses.append({"topic": "lio", "stamp": r["stamp"], **dict(zip("xyz", r["p"]))})
    for r in read_jsonl(Path(args.run) / "gt.jsonl"):
        poses.append({"topic": "gt", "stamp": r["stamp"], **dict(zip("xyz", r["p"]))})
    def arr(topic):
        d = sorted((p for p in poses if p["topic"] == topic), key=lambda p: p["stamp"])
        return np.array([p["stamp"] for p in d]), np.array([[p["x"], p["y"], p["z"]] for p in d])
    gt_s, gt = arr("gt"); lio_s, lio = arr("lio")
    s0, s1 = max(gt_s[0], lio_s[0]), min(gt_s[-1], lio_s[-1])
    m = (lio_s >= s0) & (lio_s <= s1)
    lio_s, lio = lio_s[m], lio[m]
    gt_i = np.column_stack([np.interp(lio_s, gt_s, gt[:, i]) for i in range(3)])
    gt_rel = gt_i - gt_i[0]
    lio_rel = (lio - lio[0]) @ rot_y(math.radians(15.0)).T
    err = np.linalg.norm(lio_rel - gt_rel, axis=1)
    idx = np.where(err > 0.15)[0]
    exceed = None
    if len(idx):
        i = int(idx[0])
        exceed = {"stamp": round(float(lio_s[i]), 3), "err_m": round(float(err[i]), 4),
                  "dx": round(float((lio_rel - gt_rel)[i, 0]), 4),
                  "dy": round(float((lio_rel - gt_rel)[i, 1]), 4),
                  "dz": round(float((lio_rel - gt_rel)[i, 2]), 4)}

    # CSV of raw per-frame quantities
    with (out / "state_series.csv").open("w", newline="") as f:
        head = ["stamp"] + list(series)
        f.write(",".join(head) + "\n")
        for i in range(n):
            f.write(",".join([f"{stamps[i]:.6f}"] + [f"{series[k][i]:.9g}" for k in series]) + "\n")

    result = {
        "dump": args.dump, "frames": n, "dof": dof,
        "dump_window": [round(float(stamps[0]), 3), round(float(stamps[-1]), 3)],
        "baseline_window": [round(float(stamps[base_mask][0]), 3), round(float(stamps[base_mask][-1]), 3)] if base_mask.any() else None,
        "turn_start": turn_start,
        "sustain": args.sustain,
        "check_stamp": args.check_stamp,
        "check_stamp_zscores": {},
        "gt_first_exceed_015_anchor15": exceed,
        "first_anomaly": ordered[:12],
        "turn_step_ranking": step_rank[:12],
        "earliest_anomaly": ordered[0] if ordered else None,
        "label_order": f"state_doF {dof}: pos0-2, rot3-5, offR6-8, offT9-11, vel12-14, bg15-17, ba18-20, grav21-22",
    }
    ci = int(np.argmin(np.abs(stamps - args.check_stamp)))
    for name, vals in series.items():
        base = vals[base_mask]
        med = float(np.median(base)); mad = float(np.median(np.abs(base - med))) * 1.4826
        result["check_stamp_zscores"][name] = {
            "stamp": round(float(stamps[ci]), 3), "value": float(vals[ci]),
            "z": float((vals[ci] - med) / mad) if mad > 0 else None}
    (out / "state_analysis.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()