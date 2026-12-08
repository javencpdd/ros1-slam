#!/usr/bin/env python3
"""lio_stagea_imu_diff.py — Stage A IMU 输入实测分析（只读）。

输入：lio_stagea_imu_probe.py 的 run 目录（imu/gt/odom/cmd/tf_static/meta，及可选的
      analysis/state_analysis.json）与真机全量抽取（real_imu_all/real_odom_all，可选）。
输出：逐相位逐轴读数、加速度尖峰与 Δv、GT 比力模型残差、init G/|mean_acc| 归一化、
      内部量/轨迹的先后顺序。

用法：
  python3 scripts/verify/lio_stagea_imu_diff.py --run <dir> --out <json> [--real-dir <dir>]
  python3 scripts/verify/lio_stagea_imu_diff.py --selftest
"""
import argparse
import json
import math
import os
import sys

import numpy as np

G = 9.81
G_VEC = np.array([0.0, 0.0, -G])
SPIKE_MAD_K = 6.0
URDF_PITCH_DEG = 15.0


def load_jsonl(path):
    rows = []
    if not os.path.isfile(path):
        return rows
    with open(path, encoding='utf-8', errors='replace') as fh:
        for line in fh:
            line = line.strip()
            if line:
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    pass
    return rows


def quat_to_R(q):
    x, y, z, w = q
    n = x * x + y * y + z * z + w * w
    if n <= 0:
        return np.eye(3)
    s = 2.0 / n
    return np.array([
        [1 - s * (y * y + z * z), s * (x * y - z * w), s * (x * z + y * w)],
        [s * (x * y + z * w), 1 - s * (x * x + z * z), s * (y * z - x * w)],
        [s * (x * z - y * w), s * (y * z + x * w), 1 - s * (x * x + y * y)]])


def quat_angle_axis(q):
    q = np.array(q, float)
    q /= np.linalg.norm(q) + 1e-15
    if q[3] < 0:
        q = -q
    ang = 2 * math.atan2(float(np.linalg.norm(q[:3])), float(q[3]))
    axis = q[:3] / (np.linalg.norm(q[:3]) + 1e-15)
    return math.degrees(ang), axis


def sg2_accel(pos5, dt):
    return (2 * pos5[0] - pos5[1] - 2 * pos5[2] - pos5[3] + 2 * pos5[4]) / (7.0 * dt * dt)


def phase_series(cmd, imu_wall, imu_stamp):
    """把 cmd 的相位边界映射到 IMU stamp 域。"""
    b = []
    prev = None
    for r in cmd:
        if r['phase'] != prev:
            b.append((r['phase'], float(np.interp(r['wall'], imu_wall, imu_stamp))))
            prev = r['phase']
    return b


def stats(vecs):
    v = np.array(vecs, float)
    if len(v) == 0:
        return {'n': 0}
    n = np.linalg.norm(v, axis=1)
    return {'n': int(len(v)),
            'mean': [round(float(x), 4) for x in v.mean(axis=0)],
            'std': [round(float(x), 4) for x in v.std(axis=0)],
            'norm_mean': round(float(n.mean()), 4),
            'norm_std': round(float(n.std()), 4),
            'norm_min': round(float(n.min()), 4),
            'norm_max': round(float(n.max()), 4)}


def find_tf(tf_rows, parent, child):
    for r in tf_rows:
        if r.get('parent') == parent and r.get('child') == child:
            ang, axis = quat_angle_axis(r['q'])
            return {'t': r['t'], 'q': r['q'], 'angle_deg': round(ang, 4),
                    'axis': [round(float(x), 5) for x in axis]}
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run')
    ap.add_argument('--out')
    ap.add_argument('--real-dir')
    ap.add_argument('--selftest', action='store_true')
    a = ap.parse_args()

    if a.selftest:
        # 已知单位：静止、pitch=15°、g=9.81 → f=[-2.539,0,9.476]
        R = np.array([[math.cos(math.radians(15)), 0, math.sin(math.radians(15))],
                      [0, 1, 0],
                      [-math.sin(math.radians(15)), 0, math.cos(math.radians(15))]])
        f = R.T @ np.array([0, 0, 9.81])
        ok1 = abs(f[0] + 9.81 * math.sin(math.radians(15))) < 1e-9 and abs(f[2] - 9.81 * math.cos(math.radians(15))) < 1e-9
        ang, axis = quat_angle_axis([0, math.sin(math.radians(7.5)), 0, math.cos(math.radians(7.5))])
        ok2 = abs(ang - 15) < 1e-9 and abs(abs(axis[1]) - 1) < 1e-9
        print('[%s] 静止比力模型 f=[%.3f %.3f %.3f]' % ('PASS' if ok1 else 'FAIL', *f))
        print('[%s] 四元数角度正控 %.2f° axis=%s' % ('PASS' if ok2 else 'FAIL', ang, np.round(axis, 3)))
        ok = ok1 and ok2
        print('SELFTEST', 'PASS' if ok else 'FAIL')
        return 0 if ok else 1

    if not a.run or not a.out:
        ap.error('需要 --run 与 --out')
    run = a.run
    meta = json.load(open(os.path.join(run, 'meta.json'), encoding='utf-8'))
    imu = load_jsonl(os.path.join(run, 'imu.jsonl'))
    gt = load_jsonl(os.path.join(run, 'gt.jsonl'))
    odom = load_jsonl(os.path.join(run, 'odom.jsonl'))
    cmd = load_jsonl(os.path.join(run, 'cmd.jsonl'))
    tf = load_jsonl(os.path.join(run, 'tf_static.jsonl'))
    imu.sort(key=lambda r: r['stamp'])
    gt.sort(key=lambda r: r['stamp'])
    out = {'run': os.path.abspath(run), 'meta_counts': meta.get('counts'),
           'phase_log': meta.get('phase_log')}

    wall = np.array([r['wall'] for r in imu])
    stamp = np.array([r['stamp'] for r in imu])
    acc = np.array([r['acc'] for r in imu])
    gyr = np.array([r['gyro'] for r in imu])
    dt = float(np.median(np.diff(stamp))) if len(stamp) > 1 else 0.005

    # 1) 运行时 TF（base_link→rslidar）
    tf_br = find_tf(tf, 'base_link', 'rslidar')
    out['tf_base_rslidar'] = tf_br
    out['tf_check'] = {'urdf_pitch_deg': URDF_PITCH_DEG,
                       'runtime_pitch_deg': tf_br['angle_deg'] if tf_br else None,
                       'axis_y': tf_br['axis'][1] if tf_br else None,
                       'z_matches': bool(tf_br and abs(tf_br['t'][2] - 0.34) < 1e-6)}
    R_br = quat_to_R(tf_br['q']) if tf_br else np.eye(3)

    # 2) 相位
    phases = phase_series(cmd, wall, stamp)
    out['phase_boundaries'] = [(p[0], round(p[1], 3)) for p in phases]

    def phase_of(t):
        name = None
        for nm, ts in phases:
            if ts <= t:
                name = nm
        return name

    # 3) init 窗（首个相位边界之前的静止段；不足 0.5 s 记 missing）
    first_phase_ts = phases[0][1] if phases else stamp[0]
    pre_mask = stamp < first_phase_ts
    init = {'pre_duration_s': round(float(first_phase_ts - stamp[0]), 3)}
    if pre_mask.sum() >= 100:   # ≥0.5 s @200Hz
        for N in (10, 20, 40):
            sel = acc[pre_mask][:N]
            m = sel.mean(axis=0)
            init['N%d' % N] = {
                'mean_acc': [round(float(x), 4) for x in m],
                'norm': round(float(np.linalg.norm(m)), 4),
                'g_over_norm': round(G / float(np.linalg.norm(m)), 6),
                'per_axis_std': [round(float(x), 4) for x in sel.std(axis=0)]}
        init['status'] = 'captured'
    else:
        init['status'] = 'missing'
        init['reason'] = '探针在首个相位边界前不足 0.5 s 启动，未覆盖 LIO 初始化窗'
        sel = acc[:20]
        init['earliest_reference'] = {
            'N': int(len(sel)), 'mean_acc': [round(float(x), 4) for x in sel.mean(axis=0)],
            'norm': round(float(np.linalg.norm(sel.mean(axis=0))), 4)}
    out['init_window'] = init

    # 3b) LIO 首个测量 bundle 的初始化复算（imu_processing.hpp：mean_acc/cov_acc 用首帧前全部 IMU）
    st_path = os.path.join(run, 'state.jsonl')
    first_frame = None
    if os.path.isfile(st_path):
        try:
            with open(st_path, encoding='utf-8') as fh:
                first_frame = json.loads(fh.readline()).get('stamp')
        except Exception:
            first_frame = None
    if first_frame is not None:
        bundle = acc[stamp <= first_frame]
        bst = stamp[stamp <= first_frame]
        if len(bundle) > 2:
            m = bundle.mean(axis=0)
            cov = ((bundle - m) ** 2).mean(axis=0)
            keep = np.ones(len(bundle), bool)
            bnorm = np.linalg.norm(bundle, axis=1)
            bmed = float(np.median(bnorm))
            bmad = float(np.median(np.abs(bnorm - bmed))) * 1.4826
            keep = bnorm <= bmed + SPIKE_MAD_K * max(bmad, 1e-9)
            m2 = bundle[keep].mean(axis=0) if keep.any() else m
            out['init_bundle'] = {
                'first_frame_stamp': round(float(first_frame), 3),
                'n': int(len(bundle)),
                'mean_acc': [round(float(x), 4) for x in m],
                'norm': round(float(np.linalg.norm(m)), 4),
                'g_over_norm': round(G / float(np.linalg.norm(m)), 6),
                'cov_diag': [round(float(x), 4) for x in cov],
                'n_excl_spikes': int(keep.sum()),
                'mean_excl_spikes': [round(float(x), 4) for x in m2],
                'norm_excl_spikes': round(float(np.linalg.norm(m2)), 4),
                'cov_diag_excl': [round(float(x), 4) for x in ((bundle[keep] - m2) ** 2).mean(axis=0)] if keep.any() else None,
                'spike_in_bundle': int((~keep).sum()),
            }

    # 4) 逐相位统计
    bounds = [p[1] for p in phases] + [stamp[-1] + 1e-9]
    per_phase = {}
    for i, (nm, ts) in enumerate(phases):
        lo, hi = bounds[i], bounds[i + 1]
        m = (stamp >= lo) & (stamp < hi)
        if m.sum() == 0:
            continue
        per_phase[nm] = {'acc': stats(acc[m]), 'gyro': stats(gyr[m]),
                         'window': [round(float(stamp[m][0]), 3), round(float(stamp[m][-1]), 3)]}
    out['phases'] = per_phase
    alt = np.linalg.norm(np.diff(acc, axis=0), axis=1) / 2.0
    talt = 0.5 * (stamp[1:] + stamp[:-1])
    per_alt = {}
    for i, (nm, ts) in enumerate(phases):
        lo3, hi3 = bounds[i], bounds[i + 1]
        m3 = (talt >= lo3) & (talt < hi3)
        if m3.any():
            per_alt[nm] = {'alt_median': round(float(np.median(alt[m3])), 3),
                           'alt_p90': round(float(np.percentile(alt[m3], 90)), 3)}
    out['alternation_by_phase'] = per_alt

    # 5) 尖峰检测（|acc| 相对中位数 > k·MAD）
    an = np.linalg.norm(acc, axis=1)
    med = float(np.median(an))
    mad = float(np.median(np.abs(an - med))) * 1.4826
    thr = med + SPIKE_MAD_K * max(mad, 1e-9)
    idx = np.where(an > thr)[0]
    spikes = []
    gt_t = np.array([r['stamp'] for r in gt])
    gt_p = np.array([r['p'] for r in gt])
    gt_v = np.gradient(gt_p, gt_t, axis=0) if len(gt) > 3 else np.zeros_like(gt_p)
    for i in idx:
        t = float(stamp[i])
        a_vec = acc[i]
        dv = a_vec * dt
        j = int(np.argmin(np.abs(gt_t - t)))
        dv_gt = gt_v[min(j + 1, len(gt_v) - 1)] - gt_v[max(j - 1, 0)]
        phase_start = None
        for _nm, _ts in phases:
            if _ts <= t:
                phase_start = _ts
        spikes.append({'stamp': round(t, 3), 'phase': phase_of(t),
                       'phase_offset_s': round(t - phase_start, 3) if phase_start is not None else None,
                       'acc': [round(float(x), 2) for x in a_vec],
                       'absacc': round(float(an[i]), 3),
                       'dv_imu': [round(float(x), 3) for x in dv],
                       'dv_imu_norm': round(float(np.linalg.norm(dv)), 3),
                       'dv_gt_norm': round(float(np.linalg.norm(dv_gt)), 3),
                       'dv_gt': [round(float(x), 3) for x in dv_gt]})
    out['spikes'] = {'k_mad': SPIKE_MAD_K, 'median_absacc': round(med, 3),
                     'mad': round(mad, 4), 'threshold': round(thr, 3),
                     'count': int(len(spikes)),
                     'count_ge30': int(sum(1 for s in spikes if s['absacc'] >= 30.0)),
                     'list': spikes}

    # 6) 比力模型残差（GT→期望 f，含重力）
    tg = gt_t
    qgt = np.array([r['q'] for r in gt])
    acc_w = []
    for i in range(4, len(gt)):
        dti = float(tg[i] - tg[i - 1])
        if dti <= 1e-9:
            continue
        acc_w.append((tg[i], sg2_accel(gt_p[i - 4:i + 1], dti)))
    if acc_w:
        ta = np.array([x[0] for x in acc_w])
        aw = np.array([x[1] for x in acc_w])
        aw_i = np.stack([np.interp(stamp, ta, aw[:, k]) for k in range(3)], axis=1)
        # R_world_rslidar = R_world_base(q_gt) @ R_base_rslidar
        Rwb = np.array([quat_to_R(q) for q in qgt])
        Rwb_i = Rwb[np.clip(np.searchsorted(tg, stamp), 0, len(qgt) - 1)]
        f_exp = np.einsum('nij,nj->ni', np.transpose(Rwb_i @ R_br, (0, 2, 1)), aw_i + np.array([0, 0, G]))
        spike_mask = np.zeros(len(stamp), bool)
        spike_mask[idx] = True
        resid = acc - f_exp
        scale = G / (np.linalg.norm(init.get('N20', {}).get('mean_acc', [0, 0, 0])) + 1e-9) \
            if init.get('status') == 'captured' else None
        out['force_model'] = {
            'residual_all': stats(resid),
            'residual_excl_spikes': stats(resid[~spike_mask]) if (~spike_mask).any() else {'n': 0},
            'residual_norm_mean_excl': round(float(np.linalg.norm(resid[~spike_mask], axis=1).mean()), 4)
            if (~spike_mask).any() else None,
            'lio_scale_g_over_mean': scale,
            'normalized_residual_excl': stats(resid[~spike_mask] * scale) if (scale and (~spike_mask).any()) else None,
        }
    else:
        out['force_model'] = None

    # 6b) 转向局部 0.15 m：以 turn-2 s 处 odom 与 GT 做局部对齐（平移+航向），之后首达 0.15 m
    turn_ts = None
    for _nm, _ts in phases:
        if _nm == 'turn':
            turn_ts = _ts
            break
    if turn_ts is not None and len(odom) > 10 and len(gt) > 10:
        tg = np.array([r['stamp'] for r in gt])
        pg = np.array([r['p'] for r in gt])
        qg = np.array([r['q'] for r in gt])
        to = np.array([r['stamp'] for r in odom])
        po = np.array([r['p'] for r in odom])
        qo = np.array([r['q'] for r in odom])
        def yaw(q):
            return math.atan2(2 * (q[3] * q[2] + q[0] * q[1]), 1 - 2 * (q[1] * q[1] + q[2] * q[2]))
        t0 = turn_ts - 2.0
        ig = int(np.argmin(np.abs(tg - t0)))
        io_ = int(np.argmin(np.abs(to - t0)))
        dyaw = yaw(qg[ig]) - yaw(qo[io_])
        Rz = np.array([[math.cos(dyaw), -math.sin(dyaw), 0], [math.sin(dyaw), math.cos(dyaw), 0], [0, 0, 1]])
        off = pg[ig] - Rz @ po[io_]
        # 在 odom 时间栅格上比较
        pg_i = np.stack([np.interp(to, tg, pg[:, k]) for k in range(3)], axis=1)
        err = np.linalg.norm((np.einsum('ij,nj->ni', Rz, po) + off) - pg_i, axis=1)
        sel = to >= turn_ts
        first = None
        if sel.any():
            idx = np.where(sel & (err > 0.15))[0]
            if len(idx):
                first = float(to[idx[0]])
        out['turn_local_015'] = {'align_stamp': round(float(to[io_]), 3),
                                 'first_above_015_stamp': round(first, 3) if first else None,
                                 'after_turn_s': round(first - turn_ts, 3) if first else None}

    # 6c) GT 几何（相位转角/直行/回程）与 LIO 回环误差
    if len(gt) > 10 and len(odom) > 10:
        tg = np.array([r['stamp'] for r in gt])
        pg = np.array([r['p'] for r in gt])
        yaw_g = np.unwrap([math.atan2(2 * (q[3] * q[2] + q[0] * q[1]),
                                      1 - 2 * (q[1] * q[1] + q[2] * q[2]))
                           for q in (r['q'] for r in gt)])
        to = np.array([r['stamp'] for r in odom])
        po = np.array([r['p'] for r in odom])
        yo = np.unwrap([math.atan2(2 * (q[3] * q[2] + q[0] * q[1]),
                                   1 - 2 * (q[1] * q[1] + q[2] * q[2]))
                        for q in (r['q'] for r in odom)])
        geo = {}
        bounds2 = [p[1] for p in phases] + [stamp[-1] + 1e-9]
        for i, (nm, ts) in enumerate(phases):
            lo2, hi2 = bounds2[i], bounds2[i + 1]
            m = (tg >= lo2) & (tg < hi2)
            if m.sum() < 2:
                continue
            seg = pg[m]
            path = float(np.linalg.norm(np.diff(seg, axis=0), axis=1).sum())
            dyaw = float(yaw_g[m][-1] - yaw_g[m][0])
            geo[nm] = {'yaw_change_deg': round(math.degrees(dyaw), 2),
                       'path_len_m': round(path, 3),
                       'start_xy': [round(float(seg[0][0]), 3), round(float(seg[0][1]), 3)],
                       'end_xy': [round(float(seg[-1][0]), 3), round(float(seg[-1][1]), 3)]}
        geo['start_end_dist_m'] = round(float(np.linalg.norm(pg[-1] - pg[0])), 3)
        # LIO 回环误差：在首共同时刻对齐 odom→GT（平移+航向），比较末端与最大误差
        t0 = max(tg[0], to[0])
        ig = int(np.argmin(np.abs(tg - t0)))
        io_ = int(np.argmin(np.abs(to - t0)))
        dyaw0 = yaw_g[ig] - yo[io_]
        Rz = np.array([[math.cos(dyaw0), -math.sin(dyaw0), 0],
                       [math.sin(dyaw0), math.cos(dyaw0), 0], [0, 0, 1]])
        off = pg[ig] - Rz @ po[io_]
        pg_i = np.stack([np.interp(to, tg, pg[:, k]) for k in range(3)], axis=1)
        err = np.linalg.norm((np.einsum('ij,nj->ni', Rz, po) + off) - pg_i, axis=1)
        out['gt_geometry'] = geo
        out['loop_error'] = {'align_stamp': round(float(t0), 3),
                             'end_err_m': round(float(err[-1]), 3),
                             'max_err_m': round(float(err.max()), 3),
                             'gt_path_m': round(float(np.linalg.norm(np.diff(pg, axis=0), axis=1).sum()), 3),
                             'lio_path_m': round(float(np.linalg.norm(np.diff(po, axis=0), axis=1).sum()), 3)}

    # 6d) 相位切换窗的脉冲峰值/积分（B 组对照用）
    if phases and len(imu) > 10:
        gt_v = None
        if len(gt) > 3:
            gt_t = np.array([r['stamp'] for r in gt])
            gt_p = np.array([r['p'] for r in gt])
            gt_v = np.gradient(gt_p, gt_t, axis=0)
        trans = []
        for nm, b in phases:
            w = (stamp >= b - 0.25) & (stamp <= b + 0.5)
            if w.sum() < 5:
                continue
            aw = acc[w]
            anw = np.linalg.norm(aw, axis=1)
            dv_frames = anw * dt
            gt_dv = None
            if gt_v is not None:
                i0 = int(np.searchsorted(gt_t, b - 0.25))
                i1 = int(np.searchsorted(gt_t, b + 0.5))
                if 0 <= i0 < len(gt_v) and 0 <= i1 < len(gt_v) and i1 > i0:
                    gt_dv = round(float(np.linalg.norm(gt_v[min(i1, len(gt_v) - 1)] - gt_v[i0])), 3)
            trans.append({'phase': nm, 'window': [round(float(b - 0.25), 3), round(float(b + 0.5), 3)],
                          'peak_absacc': round(float(anw.max()), 3),
                          'max_frame_dv': round(float(dv_frames.max()), 4),
                          'sum_absacc_dt': round(float((anw * dt).sum()), 3),
                          'gt_dv_abs': gt_dv})
        out['transition_metrics'] = trans

    # 7) 内部量/轨迹时序（若带 state_analysis.json）
    ana = os.path.join(run, 'analysis', 'state_analysis.json')
    if os.path.isfile(ana):
        d = json.load(open(ana, encoding='utf-8'))
        turn_start = d.get('turn_start')
        first015 = (d.get('gt_first_exceed_015_anchor15') or {}).get('stamp')
        first_anom = (d.get('first_anomaly') or [])
        first = {k: v.get('stamp') for k, v in
                 [(x[0], x[1]) for x in first_anom]} if first_anom else {}
        cov_first = min([first.get(k) for k in ('cov_ba0', 'cov_ba1', 'cov_grav0', 'cov_grav1')
                         if first.get(k) is not None], default=None)
        nearest_spike = None
        if turn_start is not None and spikes:
            nearest_spike = min(spikes, key=lambda s: abs(s['stamp'] - turn_start))['stamp']
        out['ordering'] = {
            'turn_start': turn_start,
            'turn_spike_stamp': nearest_spike,
            'turn_spike_offset_ms': round((nearest_spike - turn_start) * 1000, 1)
            if (nearest_spike and turn_start) else None,
            'first_015m_stamp': first015,
            'first_015m_after_turn_s': round(first015 - turn_start, 3) if (first015 and turn_start) else None,
            'first_internal_anomaly': first,
            'first_cov_ba_grav_sustained': cov_first,
            'first_cov_after_turn_s': round(cov_first - turn_start, 3) if (cov_first and turn_start) else None,
            'ranking_top5': [x['name'] for x in (d.get('turn_step_ranking') or [])[:5]],
        }
    else:
        out['ordering'] = None

    # 8) 真机侧（可选）：分相位 + 尖峰扫描（只读抽取）
    if a.real_dir:
        r_imu = load_jsonl(os.path.join(a.real_dir, 'real_imu_all.jsonl'))
        r_odom = load_jsonl(os.path.join(a.real_dir, 'real_odom_all.jsonl'))
        if r_imu and r_odom:
            rt = np.array([r['stamp'] for r in r_imu])
            ra = np.array([r['acc'] for r in r_imu]) * G   # g → m/s²
            ro = sorted(r_odom, key=lambda r: r['stamp'])
            ot = np.array([r['stamp'] for r in ro])
            op = np.array([r['p'] for r in ro])
            oq = np.array([r['q'] for r in ro])
            sp = np.linalg.norm(np.gradient(op, ot, axis=0), axis=1)
            yaw = np.unwrap([math.atan2(2 * (q[3] * q[2] + q[0] * q[1]),
                                        1 - 2 * (q[1] * q[1] + q[2] * q[2]))
                             for q in oq])
            yr = np.gradient(yaw, ot)
            # 最近邻把相位贴到 IMU 时间
            j = np.clip(np.searchsorted(ot, rt), 0, len(ot) - 1)
            sp_i, yr_i = sp[j], yr[j]
            rm = {'turn': np.abs(yr_i) > 0.3,
                  'straight': (sp_i > 0.3) & (np.abs(yr_i) < 0.1),
                  'static': sp_i < 0.05}
            rm['stop'] = rm['static'] & (rt > rt[rm['turn']].max() if rm['turn'].any() else True)
            real_ph = {}
            for nm, m in rm.items():
                if m.any():
                    real_ph[nm] = stats(ra[m])
            an_r = np.linalg.norm(ra, axis=1)
            med_r = float(np.median(an_r))
            mad_r = float(np.median(np.abs(an_r - med_r))) * 1.4826
            idx_r = np.where(an_r > med_r + SPIKE_MAD_K * max(mad_r, 1e-9))[0]
            out['real'] = {'phases': real_ph,
                           'spike_scan': {'k_mad': SPIKE_MAD_K, 'threshold': round(med_r + SPIKE_MAD_K * max(mad_r, 1e-9), 3),
                                          'count': int(len(idx_r)),
                                          'max_absacc': round(float(an_r.max()), 3)},
                           'n': int(len(rt)), 'duration_s': round(float(rt[-1] - rt[0]), 1)}
    with open(a.out, 'w', encoding='utf-8') as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    print('readings ->', a.out)
    print(json.dumps({'init': init.get('status'), 'spikes': out['spikes']['count'],
                      'tf_runtime_pitch': out['tf_check']['runtime_pitch_deg'],
                      'spike_list': [(s['phase'], s['stamp'], s['dv_imu_norm'], s['dv_gt_norm'])
                                     for s in spikes],
                      'ordering': out.get('ordering')}, ensure_ascii=False)[:1200])
    return 0


if __name__ == '__main__':
    sys.exit(main())