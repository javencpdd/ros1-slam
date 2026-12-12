#!/usr/bin/env python3
"""楼梯滑动诊断离线分析（只读）：est/gt 原始日志 → 配对、分段、z 轨迹、pair_tol 扫描、锚点修正对照。

用法：stair_slide_analyze.py <est_gt_log.json> <out.json>（p95_dxy 用 lower 口径，与 est_gt_ab_probe 一致；另给 p95_dxy_linear）
"""
import json
import math
import statistics
import sys

import numpy as np

SRC, OUT = sys.argv[1], sys.argv[2]
data = json.load(open(SRC, encoding='utf-8'))
est = data['est']
gt = data['gt']


def pair(tol):
    rows = []
    j = 0
    for row in est:
        t = row[0]
        while j + 1 < len(gt) and abs(gt[j + 1][0] - t) <= abs(gt[j][0] - t):
            j += 1
        if abs(gt[j][0] - t) <= tol:
            rows.append((row, gt[j]))
    return rows


def metrics(rows):
    if not rows:
        return {'pairs': 0}
    dxy = [math.hypot(e[1] - g[1], e[2] - g[2]) for e, g in rows]
    dx = [e[1] - g[1] for e, g in rows]
    dy = [e[2] - g[2] for e, g in rows]
    dz = [e[3] - g[3] for e, g in rows]
    s = sorted(dxy)
    return {
        'pairs': len(rows),
        'pair_quality': round(len(rows) / max(1, len(est)), 3),
        'init_err_dxy': round(dxy[0], 4),
        'median_dxy': round(statistics.median(dxy), 4),
        'p95_dxy': round(s[int(0.95 * (len(s) - 1))], 4),
        'p95_dxy_linear': round(float(np.percentile(dxy, 95)), 4),
        'max_dxy': round(max(dxy), 4),
        'signed_dx': {'mean': round(statistics.mean(dx), 4), 'std': round(statistics.pstdev(dx), 4)},
        'signed_dy': {'mean': round(statistics.mean(dy), 4), 'std': round(statistics.pstdev(dy), 4)},
        'signed_dz': {'mean': round(statistics.mean(dz), 4), 'std': round(statistics.pstdev(dz), 4)},
        'final_est': [round(v, 4) for v in est[-1][1:4]],
        'final_gt': [round(v, 4) for v in gt[-1][1:4]],
    }


def segments(rows, width=10.0):
    if not rows:
        return []
    t0 = rows[0][0][0]
    buckets = {}
    for e, g in rows:
        key = int((e[0] - t0) // width)
        buckets.setdefault(key, []).append((e, g))
    out = []
    for key in sorted(buckets):
        rs = buckets[key]
        dxy = [math.hypot(e[1] - g[1], e[2] - g[2]) for e, g in rs]
        out.append({
            'segment': '%d-%ds' % (key * int(width), (key + 1) * int(width)),
            'n': len(rs),
            'median_dxy': round(statistics.median(dxy), 4),
            'est_z': {'min': round(min(e[3] for e, _ in rs), 4), 'max': round(max(e[3] for e, _ in rs), 4)},
            'gt_z': {'min': round(min(g[3] for _, g in rs), 4), 'max': round(max(g[3] for _, g in rs), 4)},
            'est_xy_first': [round(rs[0][0][1], 3), round(rs[0][0][2], 3)],
            'est_xy_last': [round(rs[-1][0][1], 3), round(rs[-1][0][2], 3)],
            'gt_xy_first': [round(rs[0][1][1], 3), round(rs[0][1][2], 3)],
        })
    return out


def anchor_corrected(rows):
    """把 est（PCD=camera_init 系）按 map_anchor T=0,0,0.45,0,15° 变到世界系再与 gt 比。"""
    cp, sp = math.cos(math.radians(15.0)), math.sin(math.radians(15.0))
    dxy = []
    dxy_first = None
    for e, g in rows:
        x, y, z = e[1], e[2], e[3]
        wx = cp * x + sp * z
        wy = y
        wz = -sp * x + cp * z + 0.45
        d = math.hypot(wx - g[1], wy - g[2])
        if dxy_first is None:
            dxy_first = d
        dxy.append(d)
    if not dxy:
        return {}
    s = sorted(dxy)
    return {'init_err_dxy': round(dxy_first, 4),
            'median_dxy': round(statistics.median(dxy), 4),
            'p95_dxy': round(s[int(0.95 * (len(s) - 1))], 4),
        'p95_dxy_linear': round(float(np.percentile(dxy, 95)), 4),
            'max_dxy': round(max(dxy), 4)}


rows_default = pair(0.02)
result = {
    'source': SRC,
    'est_frames': len(est), 'gt_frames': len(gt),
    'est_frame_id': est[0][8] if est else None,
    'est_child_frame_id': est[0][9] if est else None,
    'gt_frame_id': gt[0][8] if gt else None,
    'window_sim_s': round(est[-1][0] - est[0][0], 3) if est else None,
    'baseline_pair_tol_0.02': metrics(rows_default),
    'segments_10s': segments(rows_default),
    'pair_tol_sweep': {str(tol): metrics(pair(tol)) for tol in (0.005, 0.02, 0.05)},
    'anchor_corrected_world_frame': anchor_corrected(rows_default),
}
json.dump(result, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(json.dumps({k: result[k] for k in ('est_frames', 'gt_frames', 'est_frame_id', 'gt_frame_id',
                                         'window_sim_s', 'baseline_pair_tol_0.02',
                                         'anchor_corrected_world_frame')}, ensure_ascii=False))
