#!/usr/bin/env python3
"""lio_t52_turn_frames.py — T-52 转动窗逐帧审计（只读离线）。

以 T-51 的固定运动前对齐（base_to_rslidar + camera_init 15° 锚点）为基准，
以 GT 实际转动起（yaw rate > 0.05 rad/s 连续 2 帧；另报 T-51 的 0.2 约定）为零点：
  - 逐 LIO 帧（每扫描一次、更新后发布）分解 yaw 增量：GT / IMU 陀螺积分 / LIO 发布；
  - 给出 yaw 误差、位置误差（T-51 口径）、相对位移差；
  - 状态 dump 的 bg/ba/grav/cov（10 Hz，扫描节拍）基线 z 值；
  - 可选接入 mappingA.log 的 In/downsamp/effect 计数（wall→sim 由 imu.jsonl 映射）；
  - 判定最后正常帧 / 首个持续异常帧（yaw），并与位置 0.10/0.15 m 持续越线分开。
输出：<out>/turn_frames.json、<out>/turn_frames.csv。
"""
import argparse
import csv
import datetime
import json
import math
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lio_est_gt_align as A  # noqa: E402  (复用 T-51 常量与加载/旋转函数)


def wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def first_sustained(stamps, mask_fn, start_idx, need):
    run = 0
    for i in range(start_idx, len(stamps)):
        if mask_fn(i):
            run += 1
            if run >= need:
                return i - need + 1
        else:
            run = 0
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--mapping-log', default=None)
    ap.add_argument('--align-json', default=None)
    ap.add_argument('--yaw-thr-deg', type=float, default=0.5)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    odom = sorted(A.load_jsonl(os.path.join(a.run, 'odom.jsonl')), key=lambda r: r['stamp'])
    gt = sorted(A.load_jsonl(os.path.join(a.run, 'gt.jsonl')), key=lambda r: r['stamp'])
    cmd = A.load_jsonl(os.path.join(a.run, 'cmd.jsonl'))
    imu = sorted(A.load_jsonl(os.path.join(a.run, 'imu.jsonl')), key=lambda r: r['stamp'])
    state = None
    for cand in ('state.jsonl', 'faster_lio_state.jsonl', 'state_dump.jsonl'):
        sp = os.path.join(a.run, cand)
        if os.path.isfile(sp):
            state = sorted(A.load_jsonl(sp), key=lambda r: r['stamp'])
            break

    # phase boundaries (same mapping as T-51)
    wall = np.array([r['wall'] for r in imu])
    stamp = np.array([r['stamp'] for r in imu])
    phases, prev = [], None
    for r in cmd:
        if r['phase'] != prev:
            phases.append((r['phase'], float(np.interp(r['wall'], wall, stamp))))
            prev = r['phase']
    out_t = next((t for n, t in phases if n == 'out'), None)
    turn_t = next((t for n, t in phases if n == 'turn'), None)
    if out_t is None:
        raise SystemExit('INVALID: no out phase')

    # GT -> body and fixed pre-motion alignment (identical to lio_est_gt_align.py)
    R_brs = A.Ry(A.PITCH_DEG)
    tg = np.array([r['stamp'] for r in gt])
    pg = np.array([r['p'] for r in gt])
    Rg = np.array([A.q_to_R(r['q']) for r in gt])
    pb = pg + np.einsum('nij,j->ni', Rg, A.T_BASE_RS)
    Rb = np.einsum('nij,jk->nik', Rg, R_brs)
    yaw_b = np.unwrap(np.array([math.atan2(R[1, 0], R[0, 0]) for R in Rb]))
    to = np.array([r['stamp'] for r in odom])
    po = np.array([r['p'] for r in odom])
    Ro = np.array([A.q_to_R(r['q']) for r in odom])
    yaw_e0 = np.unwrap(np.array([math.atan2(R[1, 0], R[0, 0])
                                 for R in np.einsum('ij,njk->nik', A.Ry(A.PITCH_DEG), Ro)]))
    al_lo, al_hi = out_t - 2.0, out_t - 0.1
    m_al = (to >= al_lo) & (to <= al_hi)
    if m_al.sum() < 3:
        m_al = to < out_t
    yaw_off = float(np.mean([wrap(v) for v in (np.interp(to[m_al], tg, yaw_b) - yaw_e0[m_al])]))
    Rz = np.array([[math.cos(yaw_off), -math.sin(yaw_off), 0.0],
                   [math.sin(yaw_off), math.cos(yaw_off), 0.0], [0.0, 0.0, 1.0]])
    R_align = Rz @ A.Ry(A.PITCH_DEG)
    pb_i = np.stack([np.interp(to, tg, pb[:, k]) for k in range(3)], axis=1)
    t_off = np.mean(pb_i[m_al] - np.einsum('ij,nj->ni', R_align, po[m_al]), axis=0)
    aligned = np.einsum('ij,nj->ni', R_align, po) + t_off
    err = aligned - pb_i
    yaw_b_i = np.interp(to, tg, yaw_b)
    elon = np.array([err[i, 0] * math.cos(yaw_b_i[i]) + err[i, 1] * math.sin(yaw_b_i[i])
                     for i in range(len(to))])
    elat = np.array([-err[i, 0] * math.sin(yaw_b_i[i]) + err[i, 1] * math.cos(yaw_b_i[i])
                     for i in range(len(to))])
    enorm = np.linalg.norm(err, axis=1)
    # camera_init 系 = 首帧 rslidar（pitch 15°）。与 T-51 同口径：先左乘 Ry(15°) 再取 yaw，
    # 否则纯机体偏航在倾斜系里呈共轭旋转，qyaw 会低至 −4.5°（120° 附近），是坐标伪差。
    yaw_l = np.unwrap(np.array([math.atan2(R[1, 0], R[0, 0])
                                for R in np.einsum('ij,njk->nik', A.Ry(A.PITCH_DEG), Ro)]))
    yaw_err = yaw_l - yaw_b_i

    # GT yaw rate (body) and physical onset (>0.05 rad/s, 2 samples)
    yaw_rate = np.gradient(yaw_b, tg)
    onset05 = None
    for i in range(1, len(tg) - 1):
        if tg[i] >= (turn_t or out_t) - 2.0 and abs(yaw_rate[i]) > 0.05 and abs(yaw_rate[i + 1]) > 0.05:
            onset05 = float(tg[i])
            break
    onset02 = None
    for i in range(len(tg)):
        if tg[i] >= (turn_t or out_t) - 2.0 and abs(yaw_rate[i]) > 0.2:
            onset02 = float(tg[i])
            break
    zero_t = onset05 if onset05 is not None else onset02

    # IMU body yaw-rate stream: w_body_z = wz_rs*cos(pitch) - wx_rs*sin(pitch)
    ti = np.array([r['stamp'] for r in imu])
    wi = np.array([r['gyro'] for r in imu])
    c, s = math.cos(math.radians(A.PITCH_DEG)), math.sin(math.radians(A.PITCH_DEG))
    wz_body = c * wi[:, 2] - s * wi[:, 0]

    # per-LIO-frame quantities
    rows = []
    if zero_t is not None:
        m_anchor = (to >= zero_t - 0.8) & (to <= zero_t - 0.3)
        yaw_anchor = float(np.median(yaw_err[m_anchor])) if m_anchor.any() else float(yaw_err[0])
    else:
        yaw_anchor = 0.0
    for k in range(len(to)):
        t = float(to[k])
        lo = 0.0 if k == 0 else float(to[k - 1])
        msk = (ti >= lo) & (ti < t)
        gyro_d = float(np.trapz(wz_body[msk], ti[msk])) if msk.sum() >= 2 else float('nan')
        dy_l = float(wrap(yaw_l[k] - yaw_l[k - 1])) if k else 0.0
        dy_g = float(wrap(yaw_b_i[k] - yaw_b_i[k - 1])) if k else 0.0
        row = {
            'stamp': t,
            'dt_zero': round(t - zero_t, 3) if zero_t is not None else None,
            'imu_n': int(msk.sum()),
            'gyro_dyaw_deg': round(math.degrees(gyro_d), 4) if not math.isnan(gyro_d) else None,
            'lio_dyaw_deg': round(math.degrees(dy_l), 4),
            'gt_dyaw_deg': round(math.degrees(dy_g), 4),
            'resid_lio_gyro_deg': (round(math.degrees(dy_l - gyro_d), 4)
                                   if not math.isnan(gyro_d) else None),
            'yaw_err_deg': round(math.degrees(yaw_err[k] - yaw_anchor), 4),
            'ex_m': round(float(err[k, 0]), 4), 'ey_m': round(float(err[k, 1]), 4),
            'ez_m': round(float(err[k, 2]), 4), 'norm_m': round(float(enorm[k]), 4),
            'lon_m': round(float(elon[k]), 4), 'lat_m': round(float(elat[k]), 4),
        }
        if state:
            j = int(np.argmin(np.abs(np.array([r['stamp'] for r in state]) - t)))
            sr = state[j]
            if abs(sr['stamp'] - t) < 0.12:
                cov = np.array(sr['cov']).reshape(23, 23)
                row.update({'bg': sr['bg'], 'ba': sr['ba'], 'grav': sr['grav'],
                            'cov_rot2': float(cov[5, 5]), 'cov_ba2': float(cov[20, 20]),
                            'cov_grav2': float(cov[22, 22])})
        rows.append(row)

    # mapping log (optional): wall -> sim via IMU wall/stamp, attach to nearest frame
    map_rows = []
    if a.mapping_log and os.path.isfile(a.mapping_log):
        # 仅适用本日日志前缀 I1208/2026-12-08；跨日日志需改这两处
        pat = re.compile(r'^I1208 (\d\d:\d\d:\d\d\.\d+) .*\[ mapping \]: In num: (\d+) '
                         r'downsamp (\d+) Map grid num: (\d+) effect num : (\d+)')
        for line in open(a.mapping_log, encoding='utf-8', errors='replace'):
            mm = pat.match(line)
            if not mm:
                continue
            ts = datetime.datetime.strptime('2026-12-08 ' + mm.group(1),
                                            '%Y-%m-%d %H:%M:%S.%f').replace(
                                                tzinfo=datetime.timezone.utc).timestamp()
            sim = float(np.interp(ts, wall, stamp))
            k = int(np.argmin(np.abs(to - sim)))
            map_rows.append({'stamp': round(sim, 3), 'in_num': int(mm.group(2)),
                             'downsamp': int(mm.group(3)), 'map_grid': int(mm.group(4)),
                             'effect': int(mm.group(5)), 'frame_stamp': round(float(to[k]), 3)})
    effect_by_frame = {r['frame_stamp']: r for r in map_rows}
    for fr in rows:
        mr = effect_by_frame.get(round(float(fr['stamp']), 3))
        if mr:
            fr['effect'] = mr['effect']
            fr['downsamp'] = mr['downsamp']
            fr['in_num'] = mr['in_num']

    # baselines (pre-turn static straight; excludes 0.3 s before motion onset)
    base = (to >= (turn_t or out_t) - 3.0) & (to <= (turn_t or out_t) - 0.3)
    if base.sum() < 5:
        base = to < (turn_t or out_t)
    b_yaw = np.array([math.degrees(v) for v in yaw_err[base]])
    med_y = float(np.median(b_yaw))
    mad_y = float(np.median(np.abs(b_yaw - med_y))) * 1.4826
    res_base = np.array([rows[i]['resid_lio_gyro_deg'] for i in np.where(base)[0]
                         if rows[i]['resid_lio_gyro_deg'] is not None])
    med_r = float(np.median(res_base)) if len(res_base) else 0.0
    mad_r = float(np.median(np.abs(res_base - med_r))) * 1.4826 if len(res_base) else 0.0
    thr_yaw = a.yaw_thr_deg                     # 物理阈值（默认 0.5°），MAD 仅作旁证
    thr_yaw_6mad = max(a.yaw_thr_deg, 6.0 * mad_y)
    thr_res = max(0.3, 6.0 * mad_r)

    start_i = int(np.searchsorted(to, zero_t)) if zero_t is not None else int(np.searchsorted(to, out_t))
    i_yaw = first_sustained(to, lambda i: abs(rows[i]['yaw_err_deg']) > thr_yaw, start_i, 2)
    i_yaw6 = first_sustained(to, lambda i: abs(rows[i]['yaw_err_deg']) > thr_yaw_6mad, start_i, 2)
    i_res = first_sustained(to, lambda i: (rows[i]['resid_lio_gyro_deg'] is not None and
                                           rows[i]['resid_lio_gyro_deg'] < -thr_res), start_i, 2)
    i_p010 = first_sustained(to, lambda i: enorm[i] > 0.10, start_i, 5)
    i_p015 = first_sustained(to, lambda i: enorm[i] > 0.15, start_i, 5)

    def at(i):
        if i is None:
            return None
        return {'stamp': round(float(to[i]), 3),
                'dt_zero': round(float(to[i] - zero_t), 3) if zero_t is not None else None,
                'yaw_err_deg': rows[i]['yaw_err_deg'], 'resid_deg': rows[i]['resid_lio_gyro_deg'],
                'norm_m': rows[i]['norm_m'], 'effect': rows[i].get('effect')}

    # state-dump first sustained anomaly after onset (6*MAD, 3 frames), baseline pre-turn
    state_first = {}
    if state:
        st_st = np.array([r['stamp'] for r in state])
        base_s = (st_st >= (turn_t or out_t) - 3.0) & (st_st <= (turn_t or out_t) - 0.3)
        for name, getter in (
                ('bg_norm', lambda r: float(np.linalg.norm(r['bg']))),
                ('ba_norm', lambda r: float(np.linalg.norm(r['ba']))),
                ('grav_norm', lambda r: float(np.linalg.norm(r['grav']))),
                ('cov_rot2', lambda r: float(np.array(r['cov']).reshape(23, 23)[5, 5])),
                ('cov_ba2', lambda r: float(np.array(r['cov']).reshape(23, 23)[20, 20])),
                ('cov_grav2', lambda r: float(np.array(r['cov']).reshape(23, 23)[22, 22]))):
            v = np.array([getter(r) for r in state])
            med = float(np.median(v[base_s]))
            mad = float(np.median(np.abs(v[base_s] - med))) * 1.4826
            thr = max(6.0 * mad, 1e-12)
            hit = first_sustained(st_st, lambda i, v=v, med=med, thr=thr: abs(v[i] - med) > thr,
                                  int(np.searchsorted(st_st, zero_t)), 3) if zero_t else None
            state_first[name] = ({'stamp': round(float(st_st[hit]), 3),
                                  'dt_zero': round(float(st_st[hit] - zero_t), 3),
                                  'value': float(v[hit]), 'base_med': med, 'mad': mad}
                                 if hit is not None else None)

    turn_frames = [r for r in rows if zero_t is not None and zero_t - 0.6 <= r['stamp'] <= zero_t + 3.0]
    align_check = None
    if a.align_json and os.path.isfile(a.align_json):
        j = json.load(open(a.align_json, encoding='utf-8'))
        align_check = {'d_yaw_deg': round(abs(j['yaw_offset_deg'] - math.degrees(yaw_off)), 4),
                       'd_t_m': [round(abs(x - y), 4) for x, y in zip(j['t_offset'], t_off)]}
    result = {
        'run': os.path.abspath(a.run),
        'align_check_vs_t51': align_check,
        'phase_boundaries': [(n, round(t, 3)) for n, t in phases],
        'turn_cmd_stamp': round(turn_t, 3) if turn_t else None,
        'gt_turn_onset_005_stamp': round(onset05, 3) if onset05 else None,
        'gt_turn_onset_020_stamp': round(onset02, 3) if onset02 else None,
        'zero_definition': 'GT yaw rate >0.05 rad/s, 2 samples',
        'align': {'yaw_offset_deg': round(math.degrees(yaw_off), 4),
                  't_offset': [round(float(x), 4) for x in t_off],
                  'align_n': int(m_al.sum())},
        'yaw_baseline': {'med_deg': med_y, 'mad_deg': mad_y, 'thr_deg': thr_yaw,
                         'resid_med_deg': med_r, 'resid_mad_deg': mad_r, 'resid_thr_deg': thr_res},
        'last_normal_frame': (at(i_yaw - 1) if i_yaw not in (None, 0) else None),
        'first_abnormal_yaw_frame': at(i_yaw),
        'first_abnormal_yaw_6mad_frame': at(i_yaw6),
        'first_resid_drop_frame': at(i_res),
        'first_pos_010_frame': at(i_p010),
        'first_pos_015_frame': at(i_p015),
        'state_first_anomaly': state_first,
        'effect_turn': ({'pre_median': int(np.median([r['effect'] for r in map_rows
                                                      if turn_t - 4 <= r['stamp'] <= turn_t - 0.3])),
                         'turn_median': int(np.median([r['effect'] for r in map_rows
                                                       if zero_t <= r['stamp'] <= zero_t + 3.0])),
                         'turn_min': int(min(r['effect'] for r in map_rows
                                             if zero_t <= r['stamp'] <= zero_t + 3.0))}
                        if map_rows else None),
        'turn_frames': turn_frames,
    }
    with open(os.path.join(a.out, 'turn_frames.json'), 'w', encoding='utf-8') as fh:
        json.dump(result, fh, ensure_ascii=False, indent=1)
    cols = ['stamp', 'dt_zero', 'imu_n', 'gyro_dyaw_deg', 'lio_dyaw_deg', 'gt_dyaw_deg',
            'resid_lio_gyro_deg', 'yaw_err_deg', 'ex_m', 'ey_m', 'ez_m', 'norm_m', 'lon_m', 'lat_m',
            'effect', 'downsamp', 'in_num', 'bg', 'ba', 'grav', 'cov_rot2', 'cov_ba2', 'cov_grav2']
    with open(os.path.join(a.out, 'turn_frames.csv'), 'w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction='ignore', lineterminator='\n')
        w.writeheader()
        for r in turn_frames:
            w.writerow(r)
    print(json.dumps({k: v for k, v in result.items() if k != 'turn_frames'},
                     ensure_ascii=False, indent=1)[:2400])
    return 0


if __name__ == '__main__':
    sys.exit(main())