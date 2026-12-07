#!/usr/bin/env python3
"""Attribute Stage A flypoints (|z|>10 m) to phase/position and truth geometry."""
import argparse
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np

try:
    from scipy.spatial import cKDTree
except Exception:  # offline host without scipy: chunked brute force
    cKDTree = None


def parse_pose(text):
    values = [float(v) for v in (text or "0 0 0 0 0 0").split()]
    values += [0.0] * (6 - len(values))
    return values


def rot_z(yaw):
    c, s = math.cos(yaw), math.sin(yaw)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])


def box_surface(center, size, yaw, step):
    axes = [max(int(round(dim / step)), 1) for dim in size]
    lin = [np.linspace(-dim / 2, dim / 2, n) for dim, n in zip(size, axes)]
    points = []
    for axis in range(3):
        others = [i for i in range(3) if i != axis]
        grid = np.meshgrid(lin[others[0]], lin[others[1]], indexing="ij")
        for sign in (-1.0, 1.0):
            face = np.zeros((grid[0].size, 3))
            face[:, axis] = sign * size[axis] / 2
            face[:, others[0]] = grid[0].ravel()
            face[:, others[1]] = grid[1].ravel()
            points.append(face)
    local = np.vstack(points)
    return local @ rot_z(yaw).T + np.asarray(center)


def truth_model(world_path, step=0.1):
    root = ET.parse(world_path).getroot()
    world = root.find("world")
    points = []
    models = []
    for model in world.findall("model"):
        pose = parse_pose(model.findtext("pose"))
        center, yaw = pose[:3], pose[5]
        boxes = model.findall(".//box")
        for box in boxes:
            size = np.array([float(v) for v in box.findtext("size").split()])
            points.append(box_surface(center, size, yaw, step))
            models.append({"name": model.get("name"), "center": center,
                           "size": size.tolist(), "yaw": yaw})
    # ground plane: cover the full extent of the static box models
    if models:
        lows = np.array([np.asarray(m["center"], dtype=float)[:2] - np.asarray(m["size"])[:2] / 2
                         for m in models])
        highs = np.array([np.asarray(m["center"], dtype=float)[:2] + np.asarray(m["size"])[:2] / 2
                          for m in models])
        x0, y0 = lows.min(axis=0) - step
        x1, y1 = highs.max(axis=0) + step
    else:
        x0, y0, x1, y1 = -2.0, -4.5, 7.0, 4.5
    xs = np.arange(x0, x1 + 1e-9, step)
    ys = np.arange(y0, y1 + 1e-9, step)
    gx, gy = np.meshgrid(xs, ys, indexing="ij")
    ground = np.column_stack([gx.ravel(), gy.ravel(), np.zeros(gx.size)])
    points.append(ground)
    return np.vstack(points), models


def nearest(points, truth):
    if len(points) == 0:
        return np.zeros(0)
    if cKDTree is not None:
        return cKDTree(truth).query(points, k=1)[0]
    out = np.empty(len(points))
    for start in range(0, len(points), 512):
        chunk = points[start:start + 512]
        delta = chunk[:, None, :] - truth[None, :, :]
        out[start:start + len(chunk)] = np.sqrt(
            (delta * delta).sum(axis=2)).min(axis=1)
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", required=True)
    parser.add_argument("--world", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--step", type=float, default=0.1)
    args = parser.parse_args()
    run = Path(args.run)
    frames = [json.loads(line) for line in (run / "frames.jsonl").read_text().splitlines() if line.strip()]
    if not frames:
        raise SystemExit("no frames recorded")
    phases = {}
    for frame in frames:
        phase = frame.get("phase", "unknown")
        entry = phases.setdefault(phase, {"frames": 0, "total": 0, "fly": 0,
                                          "raw_total": 0, "raw_fly": 0, "raw_frames": 0})
        entry["frames"] += 1
        entry["total"] += int(frame["total"])
        entry["fly"] += int(frame["fly"])
        if "raw_total" in frame:
            entry["raw_frames"] += 1
            entry["raw_total"] += int(frame["raw_total"])
            entry["raw_fly"] += int(frame.get("raw_fly", 0))
    fly_frames = [frame for frame in frames if frame.get("fly", 0) > 0 and frame.get("mapped")]
    points = []
    phase_points = {}
    for frame in fly_frames:
        path = run / "fly" / ("frame_%06d.npy" % frame["index"])
        if path.is_file():
            data = np.load(path)
            points.append(data)
            phase_points.setdefault(frame.get("phase", "unknown"), []).append(data)
    points = np.vstack(points) if points else np.zeros((0, 3), dtype=np.float32)
    for entry in phases.values():
        entry["fly_ratio"] = round(entry["fly"] / entry["total"], 6) if entry["total"] else 0.0
        entry["raw_fly_ratio"] = (round(entry["raw_fly"] / entry["raw_total"], 6)
                                  if entry["raw_total"] else None)
    total = sum(entry["total"] for entry in phases.values())
    fly_total = sum(entry["fly"] for entry in phases.values())
    raw_total = sum(entry.get("raw_total", 0) for entry in phases.values())
    raw_fly = sum(entry.get("raw_fly", 0) for entry in phases.values())
    raw_missing = sum(1 for frame in frames if frame.get("raw_missing"))
    result = {
        "frames": len(frames),
        "fly_frames": len(fly_frames),
        "total_points": total,
        "fly_points": fly_total,
        "fly_ratio": round(fly_total / total, 6) if total else 0.0,
        "raw_points": raw_total,
        "raw_fly_points": raw_fly,
        "raw_fly_ratio": round(raw_fly / raw_total, 6) if raw_total else None,
        "raw_missing_frames": raw_missing,
        "input_branch": ("invalid" if raw_missing or raw_total == 0 else
                         "B_registration_only" if raw_fly == 0 else "A_input_already_wild"),
        "phases": phases,
        "map_transform_missing": sum(1 for frame in frames if frame.get("fly") and not frame.get("mapped")),
    }
    if fly_total == 0 or len(points) == 0:
        result["conclusion"] = "no_flypoints"
        result["rationale"] = "recorded registered cloud has no |z|>10 points"
    else:
        minimum = points.min(axis=0)
        maximum = points.max(axis=0)
        centroid = points.mean(axis=0)
        cells = np.floor(points / 1.0).astype(np.int64)
        unique, counts = np.unique(cells, axis=0, return_counts=True)
        top = int(counts.max())
        dominant_share = top / len(points)
        diagonal = float(np.linalg.norm(maximum - minimum))
        truth, models = truth_model(args.world, args.step)
        distances = nearest(points.astype(np.float64), truth)
        phase_keys = [key for key in phases if phases[key]["fly"] > 0]
        dominant_phase = max(phase_keys, key=lambda key: phases[key]["fly"]) if phase_keys else None
        dominant_phase_share = (phases[dominant_phase]["fly"] / fly_total) if dominant_phase else 0.0
        ratios = [phases[key]["fly_ratio"] for key in phase_keys]
        result.update({
            "bbox": {"min": [round(float(v), 3) for v in minimum],
                     "max": [round(float(v), 3) for v in maximum],
                     "diagonal_m": round(diagonal, 3)},
            "centroid": [round(float(v), 3) for v in centroid],
            "dominant_cell": [int(v) for v in unique[int(np.argmax(counts))]],
            "dominant_cell_share": round(float(dominant_share), 4),
            "unique_1m_cells": int(len(unique)),
            "dominant_phase": dominant_phase,
            "dominant_phase_share": round(float(dominant_phase_share), 4),
            "phase_ratio_span": round(float(max(ratios) - min(ratios)), 6) if ratios else 0.0,
            "truth_samples": int(len(truth)),
            "truth_nn_median_m": round(float(np.median(distances)), 3),
            "truth_nn_p90_m": round(float(np.quantile(distances, 0.9)), 3),
            "truth_near_0_3_frac": round(float((distances <= 0.3).mean()), 4),
            "truth_free_gt_2m_frac": round(float((distances > 2.0).mean()), 4),
        })
        phase_positions = {}
        for phase, datasets in phase_points.items():
            data = np.vstack(datasets)
            phase_distances = nearest(data.astype(np.float64), truth)
            phase_positions[phase] = {
                "points": int(len(data)),
                "bbox_min": [round(float(v), 3) for v in data.min(axis=0)],
                "bbox_max": [round(float(v), 3) for v in data.max(axis=0)],
                "centroid": [round(float(v), 3) for v in data.mean(axis=0)],
                "truth_nn_median_m": round(float(np.median(phase_distances)), 3),
                "truth_free_gt_2m_frac": round(float((phase_distances > 2.0).mean()), 4),
            }
        result["phase_positions"] = phase_positions
        if dominant_phase and dominant_phase_share >= 0.7 and result["phase_ratio_span"] >= 0.02:
            result["conclusion"] = "a_phase"
            result["rationale"] = ">=70%% flypoints in phase %s (ratio span %.3f)" % (
                dominant_phase, result["phase_ratio_span"])
        elif dominant_share >= 0.5 or diagonal <= 2.0:
            result["conclusion"] = "a_position"
            result["rationale"] = "dominant 1m cell %.2f, bbox diagonal %.2f m" % (
                dominant_share, diagonal)
        else:
            result["conclusion"] = "b_scattered"
            result["rationale"] = "no phase/cell concentration (phase %.2f, cell %.2f, diag %.2f)" % (
                dominant_phase_share, dominant_share, diagonal)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()