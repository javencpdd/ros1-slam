#!/usr/bin/env python3
"""Offline LIO divergence cause analysis (A1-A5). No ROS, no reruns."""
import argparse
import csv
import json
import math
from pathlib import Path

import numpy as np


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def series(rows, topic):
    data = sorted((r for r in rows if r.get("topic") == topic and "stamp" in r), key=lambda r: r["stamp"])
    return (np.array([r["stamp"] for r in data], dtype=float),
            np.array([[r["x"], r["y"], r["z"]] for r in data], dtype=float))


def rot_y(pitch):
    c, s = math.cos(pitch), math.sin(pitch)
    return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]])


def rotation_rpy(matrix):
    yaw = math.atan2(matrix[1, 0], matrix[0, 0])
    pitch = math.asin(max(-1.0, min(1.0, -matrix[2, 0])))
    roll = math.atan2(matrix[2, 1], matrix[2, 2])
    return [round(math.degrees(v), 3) for v in (roll, pitch, yaw)]


def kabsch(a, b):
    if len(a) < 3:
        return None
    ca, cb = a.mean(axis=0), b.mean(axis=0)
    h = (a - ca).T @ (b - cb)
    u, _, vt = np.linalg.svd(h)
    d = np.sign(np.linalg.det(vt.T @ u.T))
    r = vt.T @ np.diag([1.0, 1.0, d]) @ u.T
    return r


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", default=None)
    parser.add_argument("--out", required=True)
    parser.add_argument("--capture", default=None,
                        help="T-20 capture dir: odom_first.json / odometry.jsonl / raw_frames.jsonl")
    args = parser.parse_args()
    run = Path(args.run) if args.run else None
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    capture_dir = Path(args.capture) if args.capture else None
    if run is not None:
        poses = read_jsonl(run / "poses.jsonl")
        frames_path = run / "frames.jsonl"
        frames = read_jsonl(frames_path) if frames_path.is_file() else []
    elif capture_dir is not None:
        poses = []
        for row in read_jsonl(capture_dir / "odometry.jsonl"):
            poses.append({"topic": "lio", "stamp": row["stamp"], **dict(zip("xyz", row["p"]))})
        for row in read_jsonl(capture_dir / "gt.jsonl"):
            poses.append({"topic": "gt", "stamp": row["stamp"], **dict(zip("xyz", row["p"]))})
        frames = []
    else:
        parser.error("one of --run or --capture is required")
    gt_s, gt = series(poses, "gt")
    lio_s, lio = series(poses, "lio")
    start, end = max(gt_s[0], lio_s[0]), min(gt_s[-1], lio_s[-1])
    mask = (lio_s >= start) & (lio_s <= end)
    lio_s, lio = lio_s[mask], lio[mask]
    gt_i = np.column_stack([np.interp(lio_s, gt_s, gt[:, i]) for i in range(3)])
    gt_rel = gt_i - gt_i[0]
    lio_rel = lio - lio[0]
    err = np.linalg.norm(lio_rel - gt_rel, axis=1)

    a1 = {"quaternion_fields": any("q" in r or "orientation" in r for r in poses),
          "note": "poses.jsonl has x/y/z only; no /Odometry quaternion"}
    n_early = max(20, min(len(rows := lio_rel) - 1, 60))
    r_est = kabsch(lio_rel[:n_early], gt_rel[:n_early])
    if r_est is not None:
        a1["kabsch_rpy_deg"] = rotation_rpy(r_est)
        a1["kabsch_samples"] = n_early

    # A2: early segment ratios dz / horizontal displacement
    h = np.linalg.norm(gt_rel[:, :2], axis=1)
    limit = np.argmax(h > 1.0) if np.any(h > 1.0) else min(len(h) - 1, 60)
    dz = (lio_rel - gt_rel)[:, 2]
    ratio = np.divide(dz[:limit + 1], h[:limit + 1], out=np.full(limit + 1, np.nan),
                      where=h[:limit + 1] > 1e-6)
    a2 = {
        "samples": int(limit + 1),
        "stamp_start": round(float(lio_s[0]), 3),
        "stamp_end": round(float(lio_s[limit]), 3),
        "dz_horizontal_median": round(float(np.nanmedian(ratio)), 4),
        "dz_horizontal_std": round(float(np.nanstd(ratio)), 4),
        "dz_sign_changes": int(np.sum(np.diff(np.sign(dz[:limit + 1])) != 0)),
        "first_exceed_015": None,
    }
    idx = np.where(err > 0.15)[0]
    if len(idx):
        i = int(idx[0]); v = lio_rel[i] - gt_rel[i]
        a2["first_exceed_015"] = {"stamp": round(float(lio_s[i]), 3), "err_m": round(float(err[i]), 4),
                                  "dx": round(float(v[0]), 4), "dy": round(float(v[1]), 4),
                                  "dz": round(float(v[2]), 4)}

    # A3: re-anchor LIO trajectory by pitch values; compare to GT
    pitches = [0.0, math.radians(15.0), math.radians(-15.0)]
    if a1.get("kabsch_rpy_deg"):
        pitches.append(math.radians(a1["kabsch_rpy_deg"][1]))
    a3 = {}
    with (out / "a3_curves.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["stamp", "gt_x", "gt_y", "gt_z", "a0_x", "a0_y", "a0_z",
                         "a15_x", "a15_y", "a15_z", "am15_x", "am15_y", "am15_z"])
        curves = []
        for pitch in pitches[:3]:
            curves.append(lio_rel @ rot_y(pitch).T)
        for i in range(len(lio_s)):
            row = [round(float(lio_s[i]), 3), *[round(float(v), 4) for v in gt_rel[i]]]
            for curve in curves:
                row.extend([round(float(v), 4) for v in curve[i]])
            writer.writerow(row)
        for pitch in pitches:
            curve = lio_rel @ rot_y(pitch).T
            e = np.linalg.norm(curve - gt_rel, axis=1)
            a3[f"pitch_deg_{round(math.degrees(pitch), 2)}"] = {
                "end_m": round(float(e[-1]), 3),
                "max_m": round(float(e.max()), 3),
                "samples_under_015": int((e <= 0.15).sum()),
                "samples": int(len(e)),
                "under_015_all": bool(np.all(e <= 0.15)),
            }

    # A4: raw cloud availability (legacy evidence_pose run)
    if run is not None:
        raw_files = [p for p in run.rglob("*") if p.is_file() and ("raw" in p.name.lower())
                     and p.suffix in (".npy", ".pcd", ".bag", ".bin")]
        a4 = {"raw_cloud_files": [str(p.relative_to(run)) for p in raw_files],
              "raw_frames_in_jsonl": int(sum(1 for r in frames if "raw_total" in r)),
              "note": "raw full frames are not stored; only counts/flypoints"}
    else:
        a4 = {"raw_cloud_files": [], "raw_frames_in_jsonl": 0,
              "note": "not applicable: capture mode uses raw_frames.jsonl"}

    a1_capture = None
    a4_capture = None
    if capture_dir is not None:
        first_path = capture_dir / "odom_first.json"
        odom_path = capture_dir / "odometry.jsonl"
        raw_path = capture_dir / "raw_frames.jsonl"
        if first_path.is_file():
            first = json.loads(first_path.read_text())
            rows = read_jsonl(odom_path) if odom_path.is_file() else []
            window = [r for r in rows if r["stamp"] <= first["stamp"] + 1.0]
            def rpy_of(row):
                x, y, z, w = row["q"]
                return [math.degrees(math.atan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y))),
                        math.degrees(math.asin(max(-1.0, min(1.0, 2 * (w * y - z * x))))),
                        math.degrees(math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z)))]
            rpys = [rpy_of(r) for r in window] if window else [[None, None, None]]
            pitch0 = first.get("rpy_deg", [None, None, None])[1]
            if pitch0 is None:
                pitch_class = "missing"
            elif abs(pitch0) <= 3.0:
                pitch_class = "camera_init_first_body"
            elif abs(abs(pitch0) - 15.0) <= 3.0:
                pitch_class = "camera_init_level"
            else:
                pitch_class = "other"
            a1_capture = {
                "source": str(first_path),
                "first": first,
                "first_1s_samples": len(window),
                "first_1s_roll_range_deg": [round(min(r[0] for r in rpys), 3), round(max(r[0] for r in rpys), 3)],
                "first_1s_pitch_range_deg": [round(min(r[1] for r in rpys), 3), round(max(r[1] for r in rpys), 3)],
                "first_1s_yaw_range_deg": [round(min(r[2] for r in rpys), 3), round(max(r[2] for r in rpys), 3)],
                "pitch_class": pitch_class,
                "odometry_messages": len(rows),
            }
        if raw_path.is_file():
            raw_rows = read_jsonl(raw_path)
            valid = [r for r in raw_rows if r.get("map_error") is None and r.get("total", 0) > 0]
            errors = {}
            for r in raw_rows:
                if r.get("map_error"):
                    errors[r["map_error"]] = errors.get(r["map_error"], 0) + 1
            phases = {}
            for r in valid:
                ph = phases.setdefault(r["phase"], {"frames": 0, "total": 0, "fly": 0})
                ph["frames"] += 1
                ph["total"] += r["total"]
                ph["fly"] += r["fly_map"]
            for ph in phases.values():
                ph["ratio"] = round(ph["fly"] / ph["total"], 6) if ph["total"] else None
            motion_phases = [p for p in phases if p in ("out", "turn", "back")]
            motion_total = sum(phases[p]["total"] for p in motion_phases)
            motion_fly = sum(phases[p]["fly"] for p in motion_phases)
            total = sum(r["fly_map"] for r in valid)
            points = sum(r["total"] for r in valid)
            a4_capture = {
                "source": str(raw_path),
                "frames": len(raw_rows),
                "valid_frames": len(valid),
                "invalid_frames_by_reason": errors,
                "points": points,
                "fly_points": total,
                "ratio": round(total / points, 6) if points else None,
                "motion_points": motion_total,
                "motion_fly_points": motion_fly,
                "motion_ratio": round(motion_fly / motion_total, 6) if motion_total else None,
                "by_phase": phases,
                "gt_age_s": {
                    "min": round(min(r["gt_age"] for r in valid), 3) if valid and "gt_age" in valid[0] else None,
                    "max": round(max(r["gt_age"] for r in valid), 3) if valid and "gt_age" in valid[0] else None,
                },
            }
            with (out / "a4_frames.csv").open("w", newline="") as stream:
                writer = csv.writer(stream, lineterminator="\n")
                writer.writerow(["index", "stamp", "phase", "total", "fly_map", "ratio", "gt_age"])
                for r in raw_rows:
                    ratio = round(r["fly_map"] / r["total"], 6) if r.get("total") else None
                    writer.writerow([r.get("index"), r.get("stamp"), r.get("phase"),
                                     r.get("total"), r.get("fly_map"), ratio, r.get("gt_age")])

    # A5: config files and anchor entries
    root = Path(__file__).resolve().parents[2]
    configs = {
        "m2_mapping_launch": root / "subprojects/simulation/ws/src/lite3_gazebo_sim/launch/m2_mapping.launch",
        "faster_lio_yaml": root / "navigation/algorithms/mapping/lite3_slam/config/faster_lio_outdoor.yaml",
        "m2_gazebo_launch": root / "subprojects/simulation/ws/src/lite3_gazebo_sim/launch/m2_gazebo.launch",
        "urdf": root / "subprojects/simulation/ws/src/lite3_gazebo_sim/urdf/lite3_planar.urdf.xacro",
        "world": root / "subprojects/simulation/ws/src/lite3_gazebo_sim/worlds/m1_world.world",
    }
    a5 = {}
    for name, path in configs.items():
        text = path.read_text() if path.is_file() else ""
        hits = []
        for needle in ("map_spawn", "time_sync_en", "sim_extrinsic_zero", "use_sim_time", "world"):
            if needle in text:
                hits.append(needle)
        a5[name] = {"path": str(path.relative_to(root)), "present": path.is_file(),
                    "keys": hits}

    result = {
        "run": str(run) if run is not None else None,
        "samples": int(len(lio_s)),
        "window": [round(float(lio_s[0]), 3), round(float(lio_s[-1]), 3)],
        "error_end_m": round(float(err[-1]), 3),
        "error_max_m": round(float(err.max()), 3),
        "A1": a1,
        "A2": a2,
        "A3": a3,
        "A4": a4,
        "A5": a5,
        "A1_capture": a1_capture,
        "A4_capture": a4_capture,
        "missing": [],
    }
    if a1_capture is None and not a1["quaternion_fields"]:
        result["missing"].append("A1 /Odometry 首帧四元数")
    if a4_capture is None and (not a4["raw_cloud_files"] or a4["raw_frames_in_jsonl"] == 0):
        result["missing"].append("A4 raw 全帧点云（现有仅计数/飞点）")
    if result["missing"]:
        result["conclusion"] = "d_insufficient_evidence"
    elif a4_capture and a4_capture["ratio"] is not None and a4_capture["ratio"] >= 0.01:
        result["conclusion"] = "b_input_outliers"
    elif a1_capture and a1_capture["pitch_class"] == "camera_init_level":
        result["conclusion"] = "a_anchor_pitch"
    elif a1_capture and a1_capture["pitch_class"] == "camera_init_first_body":
        result["conclusion"] = "c_lio_internal_or_other"
    elif any(v["under_015_all"] for v in a3.values()):
        result["conclusion"] = "a_anchor_pitch"
    else:
        result["conclusion"] = "d_insufficient_evidence"
    (out / "lio_cause.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()