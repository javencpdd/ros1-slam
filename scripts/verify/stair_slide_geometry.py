#!/usr/bin/env python3
"""楼梯滑动诊断几何对照（只读）：世界占位（DAE×sdf×world pose）、地面拟合、特征聚类、
支撑面图逐面对照。输出可再生 JSON，供 evidence_stair_slide_2026-12-12 引用。

用法：stair_slide_geometry.py <repo_root> <out_dir>
"""
import json
import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

ROOT = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]).resolve()
CP, SP = math.cos(math.radians(15.0)), math.sin(math.radians(15.0))

RUNS = {
    'm1_world_v2': ('data/maps/collections/m1_world_v2_20261211_165645/scan.pcd',
                    'data/maps/generated/m1_world_v2_v1.json', None),
    'm1_world': ('data/maps/collections/m1_world_20261211_175756/scan.pcd',
                 'data/maps/generated/m1_world_v1.json', None),
    'nist_stairs_120': ('data/maps/collections/nist_stairs_120_20261211_180200/scan.pcd',
                        'data/maps/generated/nist_stairs_120_recol_v1.json',
                        ('nist_stairs_120', 'subprojects/simulation/ws/src/gazebo_sim/assets/maps/worlds/nist_stairs_120.world')),
    'nist_stairs_120_s020x170': ('data/maps/collections/nist_stairs_120_s020x170_20261211_180449/scan.pcd',
                                 'data/maps/generated/nist_stairs_120_s020x170_recol_v1.json',
                                 ('nist_stairs_120_s020x170',
                                  'subprojects/simulation/ws/src/gazebo_sim/assets/maps/worlds/nist_stairs_120_s020x170.world')),
}


def load_pcd(path):
    raw = Path(path).read_bytes()
    head, body = raw.split(b'DATA binary\n', 1)
    lines = head.decode().splitlines()
    n = int([l for l in lines if l.startswith('POINTS')][0].split()[1])
    fields = [l for l in lines if l.startswith('FIELDS')][0].split()[1:]
    return np.frombuffer(body, dtype=np.float32).reshape(n, len(fields))[:, :3].astype(float)


def to_world(a):
    return np.stack([CP * a[:, 0] + SP * a[:, 2], a[:, 1], -SP * a[:, 0] + CP * a[:, 2] + 0.45], axis=1)


def fit_plane(pts):
    A = np.c_[pts[:, 0], pts[:, 1], np.ones(len(pts))]
    coef, _, _, _ = np.linalg.lstsq(A, pts[:, 2], rcond=None)
    res = pts[:, 2] - (coef[0] * pts[:, 0] + coef[1] * pts[:, 1] + coef[2])
    return coef, float(np.sqrt(np.mean(res ** 2)))


def tilt(coef):
    return math.degrees(math.atan(math.hypot(coef[0], coef[1])))


def world_occupancy(model, world_rel):
    """DAE 顶点 × visual_scene 节点 scale × model.sdf scale × world include pose → 世界占位。"""
    dae = ROOT / 'data/maps/worlds/nist_stairs_120/meshes/nist_stairs_120.dae'
    tree = ET.parse(dae)
    ns = {'c': 'http://www.collada.org/2005/11/COLLADASchema'}
    arr = None
    for fa in tree.iter('{http://www.collada.org/2005/11/COLLADASchema}float_array'):
        if fa.get('id', '').endswith('positions-array'):
            arr = np.array([float(v) for v in fa.text.split()], dtype=float).reshape(-1, 3)
            break
    node_scale = np.array([1.0, 1.0, 1.0])
    for sc in tree.iter('{http://www.collada.org/2005/11/COLLADASchema}scale'):
        node_scale = np.array([float(v) for v in sc.text.split()])
        break
    sdf = ET.parse(ROOT / 'data/maps/worlds' / model / 'model.sdf')
    sdf_scale = np.array([1.0, 1.0, 1.0])
    for sc in sdf.iter('scale'):
        sdf_scale = np.array([float(v) for v in sc.text.split()])
        break
    world = ET.parse(ROOT / world_rel)
    pose = np.zeros(6)
    for inc in world.iter('include'):
        uri = inc.find('uri')
        if uri is not None and uri.text.strip().endswith(model):
            p = inc.find('pose')
            if p is not None:
                pose = np.array([float(v) for v in p.text.split()])
    pts = arr * node_scale * sdf_scale
    pts = pts + np.array([pose[0], pose[1], pose[2]])
    zvals, counts = np.unique(np.round(pts[:, 2], 3), return_counts=True)
    levels = sorted(float(z) for z, c in zip(zvals, counts) if c >= 4)
    return {
        'model': model,
        'node_scale': node_scale.tolist(), 'sdf_scale': sdf_scale.tolist(),
        'world_pose': pose.tolist(),
        'bbox_min': [round(float(v), 3) for v in pts.min(0)],
        'bbox_max': [round(float(v), 3) for v in pts.max(0)],
        'tread_levels_z': levels,
    }


geometry, planes, clusters, surfaces = {}, {}, {}, {}
occupancy = {}
for name, (pcd, smap, world_ref) in RUNS.items():
    a = load_pcd(ROOT / pcd)
    w = to_world(a)
    r = np.hypot(w[:, 0], w[:, 1])
    ground = np.abs(w[:, 2]) < 0.08
    feat = (w[:, 2] >= 0.15) & (w[:, 2] <= 1.8) & (r <= 8.0)
    entry = {'points': len(a),
             'ground_fraction_all': round(float(ground.mean()), 4),
             'ground_fraction_r6': round(float((np.abs(w[r <= 6.0][:, 2]) < 0.08).mean()), 4),
             'feature_points_r8_z015_180': int(feat.sum())}
    if feat.any():
        entry['feature_xy_bbox_r8'] = [round(float(v), 2) for v in
                                       (w[feat][:, 0].min(), w[feat][:, 0].max(),
                                        w[feat][:, 1].min(), w[feat][:, 1].max())]
        hist, edges = np.histogram(w[feat][:, 2], bins=np.arange(0.15, 1.85, 0.05))
        entry['feature_z_top_bins'] = [(round(float(edges[i]), 2), int(hist[i]))
                                       for i in np.argsort(hist)[::-1][:6]]
    m = json.load(open(ROOT / smap))
    entry['support_map'] = {'surfaces': len(m['surfaces']), 'obstacles': len(m.get('obstacles', [])),
                            'surface_z': [round(s['z_reference'], 3) for s in m['surfaces']]}
    geometry[name] = entry

    full_raw, rms_raw = fit_plane(a)
    sub_raw = a[np.abs(a[:, 2] - float(np.median(a[:, 2]))) < 0.6]
    sub_raw_coef, _ = fit_plane(sub_raw)
    full_w, rms_w = fit_plane(w)
    sub_w = w[np.abs(w[:, 2]) < 0.3]
    sub_w_coef, sub_w_rms = fit_plane(sub_w)
    planes[name] = {
        'raw_camera_init_full_points': {'dz_dx': round(float(full_raw[0]), 5), 'dz_dy': round(float(full_raw[1]), 5),
                                        'tilt_deg': round(tilt(full_raw), 3), 'residual_rms_m': round(rms_raw, 4)},
        'raw_camera_init_subset_abs_z_lt_0p6_from_median': {
            'n': int(len(sub_raw)), 'dz_dx': round(float(sub_raw_coef[0]), 5),
            'dz_dy': round(float(sub_raw_coef[1]), 5), 'tilt_deg': round(tilt(sub_raw_coef), 3)},
        'world_frame_full_points': {'dz_dx': round(float(full_w[0]), 5), 'dz_dy': round(float(full_w[1]), 5),
                                    'tilt_deg': round(tilt(full_w), 3), 'residual_rms_m': round(rms_w, 4)},
        'world_frame_subset_abs_z_lt_0p3': {
            'n': int(len(sub_w)), 'dz_dx': round(float(sub_w_coef[0]), 5),
            'dz_dy': round(float(sub_w_coef[1]), 5), 'tilt_deg': round(tilt(sub_w_coef), 3),
            'residual_rms_m': round(sub_w_rms, 4)},
    }

    zc = w[:, 2] - (sub_w_coef[0] * w[:, 0] + sub_w_coef[1] * w[:, 1] + sub_w_coef[2])
    fpts = w[zc > 0.15]
    cell = np.floor(fpts[:, :2] / 0.5).astype(int)
    keys, counts = np.unique(cell, axis=0, return_counts=True)
    order = np.argsort(counts)[::-1][:14]
    clusters[name] = {'feature_points': int(len(fpts)),
                      'clusters_top': [{'cell_xy': [float(keys[i][0] * 0.5), float(keys[i][1] * 0.5)],
                                        'n': int(counts[i])} for i in order]}

    if world_ref:
        occ = world_occupancy(world_ref[0], world_ref[1])
        occupancy[name] = occ
        box_min, box_max = np.array(occ['bbox_min']), np.array(occ['bbox_max'])
        inside = ((fpts[:, 0] >= box_min[0] - 0.05) & (fpts[:, 0] <= box_max[0] + 0.05) &
                  (fpts[:, 1] >= box_min[1] - 0.05) & (fpts[:, 1] <= box_max[1] + 0.05))
        rows = []
        for s in m['surfaces']:
            fp = s['footprint']
            cx = 0.5 * (fp['min_x'] + fp['max_x'])
            cy = 0.5 * (fp['min_y'] + fp['max_y'])
            z = float(s['z_reference'])
            nearest = min(occ['tread_levels_z'], key=lambda lv: abs(lv - z)) if occ['tread_levels_z'] else None
            rows.append({
                'surface_id': s['surface_id'], 'z_reference': round(z, 4),
                'footprint_xy': [round(fp['min_x'], 3), round(fp['max_x'], 3),
                                 round(fp['min_y'], 3), round(fp['max_y'], 3)],
                'center_inside_world_occupancy': bool(box_min[0] - 0.05 <= cx <= box_max[0] + 0.05 and
                                                      box_min[1] - 0.05 <= cy <= box_max[1] + 0.05),
                'nearest_world_level_z': nearest,
                'z_gap_to_world_level_m': None if nearest is None else round(abs(nearest - z), 4),
                'z_aligned_within_0p03': None if nearest is None else bool(abs(nearest - z) <= 0.03),
            })
        surfaces[name] = {'world_occupancy': occ, 'surfaces': rows,
                          'elevated_points_outside_occupancy_fraction': round(float(1.0 - inside.mean()), 4),
                          'elevated_points_total': int(len(fpts))}

json.dump(geometry, open(OUT / 'geometry_check.json', 'w'), ensure_ascii=False, indent=1)
json.dump(planes, open(OUT / 'ground_plane_fit.json', 'w'), ensure_ascii=False, indent=1)
json.dump(clusters, open(OUT / 'feature_clusters.json', 'w'), ensure_ascii=False, indent=1)
json.dump({'occupancy': occupancy, 'surface_comparison': surfaces},
          open(OUT / 'surface_comparison.json', 'w'), ensure_ascii=False, indent=1)
print('wrote geometry_check / ground_plane_fit / feature_clusters / surface_comparison ->', OUT)
