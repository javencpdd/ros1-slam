#!/usr/bin/env python3
"""Quantify when LIO pose departs from GT using poses.jsonl (no verdict)."""
import argparse
import csv
import json
import math
import time
from pathlib import Path

import numpy as np


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def series(rows, topic):
    data = sorted((r for r in rows if r.get("topic") == topic and "stamp" in r), key=lambda r: r["stamp"])
    stamps = np.array([r["stamp"] for r in data], dtype=float)
    xyz = np.array([[r["x"], r["y"], r["z"]] for r in data], dtype=float)
    return stamps, xyz


def phase_for(stamp, frames):
    if not frames:
        return "unknown"
    return min(frames, key=lambda r: abs(r["stamp"] - stamp))["phase"]


def svg_plot(rows, first, path):
    pts = np.array([[r["gt_rel_x"], r["gt_rel_y"], r["lio_rel_x"], r["lio_rel_y"]] for r in rows])
    lo = pts[:, :2].min(axis=0) - 1.0
    hi = pts[:, :2].max(axis=0) + 1.0
    scale = 900.0 / max(hi[0] - lo[0], hi[1] - lo[1], 1e-6)
    def xy(x, y):
        return (60 + (x - lo[0]) * scale, 900 - 60 - (y - lo[1]) * scale)
    gt = " ".join("%.1f,%.1f" % xy(r["gt_rel_x"], r["gt_rel_y"]) for r in rows[::5])
    lio = " ".join("%.1f,%.1f" % xy(r["lio_rel_x"], r["lio_rel_y"]) for r in rows[::5])
    fx, fy = xy(first["gt_rel_x"], first["gt_rel_y"])
    lx, ly = xy(first["lio_rel_x"], first["lio_rel_y"])
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="1000">
<rect width="100%" height="100%" fill="white"/>
<text x="60" y="35" font-size="20">LIO vs GT relative trajectory (map frame)</text>
<polyline points="{gt}" fill="none" stroke="#1f77b4" stroke-width="2"/>
<polyline points="{lio}" fill="none" stroke="#d62728" stroke-width="2"/>
<line x1="{fx:.1f}" y1="{fy:.1f}" x2="{lx:.1f}" y2="{ly:.1f}" stroke="#2ca02c" stroke-width="2" stroke-dasharray="6,4"/>
<circle cx="{fx:.1f}" cy="{fy:.1f}" r="5" fill="#1f77b4"/><circle cx="{lx:.1f}" cy="{ly:.1f}" r="5" fill="#d62728"/>
<text x="{fx+8:.1f}" y="{fy-8:.1f}" font-size="14" fill="#1f77b4">first exceed GT</text>
<text x="{lx+8:.1f}" y="{ly-8:.1f}" font-size="14" fill="#d62728">first exceed LIO</text>
<text x="60" y="960" font-size="14">blue=GT red=LIO; first exceed at {first["stamp"]:.3f}s ({first["phase"]})</text>
</svg>'''
    Path(path).write_text(svg)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", help="directory containing poses.jsonl")
    parser.add_argument("--out", required=True)
    parser.add_argument("--threshold", type=float, default=0.15)
    parser.add_argument("--sample-ros", action="store_true", help="sample /clock, /livox/imu, /rslidar_points stamps")
    parser.add_argument("--count", type=int, default=5)
    args = parser.parse_args()
    if args.sample_ros:
        import rospy
        from rosgraph_msgs.msg import Clock
        from sensor_msgs.msg import Imu, PointCloud2
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        samples = {"clock": [], "imu": [], "scan": []}
        rospy.init_node("time_domain_probe", anonymous=True)
        deadline_holder = {"at": time.time() + 3.5}

        def stamp(topic, msg):
            if topic == "clock":
                samples[topic].append({"wall": time.time(),
                                       "stamp": msg.clock.to_sec()})
            elif len(samples[topic]) < args.count:
                samples[topic].append({"wall": time.time(),
                                       "stamp": msg.header.stamp.to_sec()})

        rospy.Subscriber("/clock", Clock, lambda m: stamp("clock", m), queue_size=200)
        rospy.Subscriber("/livox/imu", Imu, lambda m: stamp("imu", m), queue_size=20)
        rospy.Subscriber("/rslidar_points", PointCloud2, lambda m: stamp("scan", m), queue_size=5)
        while time.time() < deadline_holder["at"] and any(
                len(samples[name]) < args.count for name in ("imu", "scan")):
            rospy.sleep(0.05)
        rospy.sleep(0.5)
        result = {}
        for key, values in samples.items():
            result[key] = values
            if values:
                result[key + "_median_dt"] = round(float(np.median(np.diff([v["stamp"] for v in values]))), 6) if len(values) > 1 else None
        # pairwise nearest stamp offset at similar wall time
        if samples["clock"] and samples["imu"] and samples["scan"]:
            for name in ("imu", "scan"):
                pairs = []
                for item in samples[name]:
                    nearest = min(samples["clock"], key=lambda c: abs(c["wall"] - item["wall"]))
                    pairs.append(item["stamp"] - nearest["stamp"])
                result[name + "_minus_clock_median"] = round(float(np.median(pairs)), 6)
                result[name + "_minus_clock_max_abs"] = round(float(np.max(np.abs(pairs))), 6)
        (out / "time_domain.json").write_text(json.dumps(result, indent=2) + "\n")
        print(json.dumps(result, indent=2))
        return
    if not args.run:
        raise SystemExit("--run is required unless --sample-ros is used")
    poses = read_jsonl(Path(args.run) / "poses.jsonl")
    frames = read_jsonl(Path(args.run) / "frames.jsonl")
    gt_s, gt = series(poses, "gt")
    lio_s, lio = series(poses, "lio")
    start = max(gt_s[0], lio_s[0])
    end = min(gt_s[-1], lio_s[-1])
    mask = (lio_s >= start) & (lio_s <= end)
    lio_s, lio = lio_s[mask], lio[mask]
    gt_i = np.column_stack([np.interp(lio_s, gt_s, gt[:, i]) for i in range(3)])
    gt_rel = gt_i - gt_i[0]
    lio_rel = lio - lio[0]
    err = np.linalg.norm(lio_rel - gt_rel, axis=1)
    rows = []
    for i, stamp in enumerate(lio_s):
        rows.append({
            "stamp": round(float(stamp), 3),
            "gt_x": round(float(gt_i[i, 0]), 4), "gt_y": round(float(gt_i[i, 1]), 4),
            "gt_z": round(float(gt_i[i, 2]), 4),
            "lio_x": round(float(lio[i, 0]), 4), "lio_y": round(float(lio[i, 1]), 4),
            "lio_z": round(float(lio[i, 2]), 4),
            "gt_rel_x": round(float(gt_rel[i, 0]), 4), "gt_rel_y": round(float(gt_rel[i, 1]), 4),
            "lio_rel_x": round(float(lio_rel[i, 0]), 4), "lio_rel_y": round(float(lio_rel[i, 1]), 4),
            "err_m": round(float(err[i]), 4),
            "phase": phase_for(stamp, frames),
        })
    first_index = int(np.argmax(err > args.threshold)) if np.any(err > args.threshold) else None
    first = rows[first_index] if first_index is not None else None
    summary = {
        "samples": len(rows),
        "start_stamp": round(float(start), 3),
        "end_stamp": round(float(end), 3),
        "first_exceed_threshold_m": args.threshold,
        "first_exceed": first,
        "thresholds": {},
        "error_end_m": rows[-1]["err_m"],
        "error_max_m": round(float(err.max()), 4),
        "error_min_m": round(float(err.min()), 4),
        "monotonic_after_first": None,
        "increase_steps": int((np.diff(err[first_index:]) > 0).sum()) if first_index is not None else None,
        "decrease_steps": int((np.diff(err[first_index:]) < 0).sum()) if first_index is not None else None,
        "max_error_jump": None,
        "timestamp": {
            "gt_first": round(float(gt_s[0]), 3), "gt_last": round(float(gt_s[-1]), 3),
            "lio_first": round(float(lio_s[0]), 3), "lio_last": round(float(lio_s[-1]), 3),
            "gt_median_dt": round(float(np.median(np.diff(gt_s))), 6),
            "lio_median_dt": round(float(np.median(np.diff(lio_s))), 6),
            "raw_vs_cloud_dt_median": round(float(np.median([r["raw_dt"] for r in frames if "raw_dt" in r])), 6) if frames and "raw_dt" in frames[0] else None,
            "raw_vs_cloud_dt_max": round(float(np.max([abs(r["raw_dt"]) for r in frames if "raw_dt" in r])), 6) if frames and "raw_dt" in frames[0] else None,
        },
    }
    for threshold in (0.15, 0.5, 1.0, 5.0):
        above = np.where(err > threshold)[0]
        entry = {"first_stamp": None, "first_phase": None, "sustained_stamp": None,
                 "sustained_phase": None, "direction": None}
        if len(above):
            i0 = int(above[0])
            entry["first_stamp"] = rows[i0]["stamp"]
            entry["first_phase"] = rows[i0]["phase"]
            vec = lio_rel[i0] - gt_rel[i0]
            norm = float(np.linalg.norm(vec))
            entry["direction"] = {
                "dx": round(float(vec[0]), 4), "dy": round(float(vec[1]), 4),
                "dz": round(float(vec[2]), 4), "norm_m": round(norm, 4),
                "azimuth_deg": round(math.degrees(math.atan2(float(vec[1]), float(vec[0]))), 2)}
            for i in range(len(err) - 10):
                if np.all(err[i:i + 10] > threshold):
                    entry["sustained_stamp"] = rows[i]["stamp"]
                    entry["sustained_phase"] = rows[i]["phase"]
                    break
        summary["thresholds"][str(threshold)] = entry
    if first_index is not None:
        diff = np.diff(err[first_index:])
        summary["monotonic_after_first"] = bool(np.all(diff >= 0) or np.all(diff <= 0))
        jump = np.diff(err)
        j = int(np.argmax(jump)) if len(jump) else None
        if j is not None:
            summary["max_error_jump"] = {
                "stamp": rows[j + 1]["stamp"], "phase": rows[j + 1]["phase"],
                "delta_m": round(float(jump[j]), 4), "err_before": rows[j]["err_m"],
                "err_after": rows[j + 1]["err_m"]}
        vec = lio_rel[first_index] - gt_rel[first_index]
        norm = float(np.linalg.norm(vec))
        summary["first_direction"] = {
            "dx": round(float(vec[0]), 4), "dy": round(float(vec[1]), 4), "dz": round(float(vec[2]), 4),
            "norm_m": round(norm, 4), "azimuth_deg": round(math.degrees(math.atan2(float(vec[1]), float(vec[0]))), 2)}
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "pose_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    with (out / "pose_alignment.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    if first is not None:
        svg_plot(rows, first, out / "pose_trajectory.svg")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()