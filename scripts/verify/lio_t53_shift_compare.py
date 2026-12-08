#!/usr/bin/env python3
"""lio_t53_shift_compare.py — T-53：2.4 m 转向位置对照 vs B 组 4.85 m（只读离线）。

对每个 run（需要 odom/gt/imu/cmd + T-52 口径的 audit turn_frames.json）给出：
  - GT 实际转向位置（onset 时 x − 运动起点 x）与转窗位移；
  - GT 角速度曲线：稳态中位（°/s）、到 0.5 rad/s 的上升时间；
  - 首个异常帧（相对 onset）、位置 0.10/0.15 m 时刻；
  - onset..+1 s 的 GT / gyro / LIO 航向积分与 LIO−gyro；
并给出 2.4 m 三跑相对 B 组三跑跑间波动的敏感性判定（诊断用，不作验收）。
"""
import argparse
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lio_est_gt_align as A  # noqa: E402


def load(run):
    odom = sorted(A.load_jsonl(os.path.join(run, 'odom.jsonl')), key=lambda r: r['stamp'])
    gt = sorted(A.load_jsonl(os.path.join(run, 'gt.jsonl')), key=lambda r: r['stamp'])
    imu = sorted(A.load_jsonl(os.path.join(run, 'imu.jsonl')), key=lambda r: r['stamp'])
    cmd = A.load_jsonl(os.path.join(run, 'cmd.jsonl'))
    return odom, gt, imu, cmd


def phase_cmd_time(cmd, imu):
    wall = np.array([r['wall'] for r in imu])
    stamp = np.array([r['stamp'] for r in imu])
    phases, prev = [], None
    for r in cmd:
        if r['phase'] != prev:
            phases.append((r['phase'], float(np.interp(r['wall'], wall, stamp))))
            prev = r['phase']
    return dict(phases), wall, stamp


def metrics(run, audit_json):
    odom, gt, imu, cmd = load(run)
    a = json.load(open(audit_json, encoding='utf-8'))
    ph, wall, stamp = phase_cmd_time(cmd, imu)
    out_t = ph['out']
    onset = a['gt_turn_onset_005_stamp']
    tg = np.array([r['stamp'] for r in gt])
    pg = np.array([r['p'] for r in gt])
    yaw_b = np.unwrap(np.array([A.qyaw(r['q']) for r in gt]))
    rate = np.gradient(yaw_b, tg)  # rad/s
    to = np.array([r['stamp'] for r in odom])
    yl = np.unwrap(np.array([math.atan2(R[1, 0], R[0, 0])
                             for R in np.einsum('ij,njk->nik', A.Ry(A.PITCH_DEG),
                                                np.array([A.q_to_R(r['q']) for r in odom]))]))
    ti = np.array([r['stamp'] for r in imu])
    wi = np.array([r['gyro'] for r in imu])
    c, s = math.cos(math.radians(A.PITCH_DEG)), math.sin(math.radians(A.PITCH_DEG))
    wz = c * wi[:, 2] - s * wi[:, 0]

    def gint(a1, b1):
        m = (ti >= a1) & (ti <= b1)
        return float(np.trapz(wz[m], ti[m])) if m.sum() > 1 else float('nan')
    def ld(a1, b1):
        return float(np.interp(b1, to, yl) - np.interp(a1, to, yl))
    def gd(a1, b1):
        return float(np.interp(b1, tg, yaw_b) - np.interp(a1, tg, yaw_b))

    x0 = float(np.interp(out_t, tg, pg[:, 0]))
    x_on = float(np.interp(onset, tg, pg[:, 0]))
    turn_end = float(ph.get('back', onset + 6.0))
    m_turn = (tg >= onset) & (tg <= turn_end)
    x_turn_disp = float(pg[m_turn, 0].max() - pg[m_turn, 0].min()) if m_turn.any() else None
    m_steady = (tg >= onset + 1.0) & (tg <= onset + 3.0)
    steady = float(np.degrees(np.median(np.abs(rate[m_steady])))) if m_steady.any() else None
    t_ramp = None
    for i, t in enumerate(tg):
        if t >= onset and abs(rate[i]) >= 0.5:
            t_ramp = float(t - onset)
            break
    w = a.get('gt_turn_onset_005_stamp')
    first_abn = a.get('first_abnormal_yaw_frame')
    p010 = a.get('first_pos_010_frame')
    p015 = a.get('first_pos_015_frame')
    g1 = math.degrees(gint(onset, onset + 1.0))
    L1 = math.degrees(ld(onset, onset + 1.0))
    G1 = math.degrees(gd(onset, onset + 1.0))
    return {
        'run': os.path.abspath(run),
        'turn_cmd': a.get('turn_cmd_stamp'),
        'gt_onset': w,
        'gt_x_start_m': round(x0, 4),
        'gt_x_at_onset_m': round(x_on, 4),
        'gt_turn_position_m': round(x_on - x0, 4),
        'gt_x_disp_in_turn_m': round(x_turn_disp, 4) if x_turn_disp is not None else None,
        'gt_steady_yaw_rate_dps': round(steady, 2) if steady is not None else None,
        'gt_ramp_to_0p5rad_s': round(t_ramp, 3) if t_ramp is not None else None,
        'first_abnormal_dt_s': first_abn['dt_zero'] if first_abn else None,
        'first_abnormal_yaw_deg': first_abn['yaw_err_deg'] if first_abn else None,
        'pos_010_dt_s': p010['dt_zero'] if p010 else None,
        'pos_015_dt_s': p015['dt_zero'] if p015 else None,
        'onset_plus1': {'gt_deg': round(G1, 2), 'gyro_minus_gt': round(g1 - G1, 2),
                        'lio_minus_gt': round(L1 - G1, 2), 'lio_minus_gyro': round(L1 - g1, 2)},
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', required=True, help='evidence_lio_turnwindow 目录')
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    base = a.base
    b_runs = []
    for i in (1, 2, 3):
        b_runs.append(metrics(os.path.join(base, '..', 'evidence_lio_armB', 'runB%d' % i),
                              os.path.join(base, 'B%d' % i, 'turn_frames.json')))
    s_runs = []
    for i in (1, 2, 3):
        s_runs.append(metrics(os.path.join(base, 'shift24', 'run24_%d' % i),
                              os.path.join(base, 'shift24', 'run24_%d' % i, 'audit', 'turn_frames.json')))

    def rng(vals):
        vals = [v for v in vals if v is not None]
        return [min(vals), max(vals)] if vals else None

    def sens(key):
        br = rng([r['onset_plus1']['lio_minus_gyro'] for r in b_runs])
        sr = rng([r['onset_plus1']['lio_minus_gyro'] for r in s_runs])
        return {'b_range': br, 'shift_range': sr,
                'within_b_range': bool(sr and br and br[0] <= sr[0] and sr[1] <= br[1])}
    res = {'b_group_4p85': b_runs, 'shift_2p4': s_runs,
           'first_second_lio_minus_gyro': sens('x'),
           'b_first_second_range': rng([r['onset_plus1']['lio_minus_gyro'] for r in b_runs]),
           'shift_first_second_range': rng([r['onset_plus1']['lio_minus_gyro'] for r in s_runs]),
           'b_first_abnormal_range': rng([r['first_abnormal_dt_s'] for r in b_runs]),
           'shift_first_abnormal_range': rng([r['first_abnormal_dt_s'] for r in s_runs]),
           'b_pos015_range': rng([r['pos_015_dt_s'] for r in b_runs]),
           'shift_pos015_range': rng([r['pos_015_dt_s'] for r in s_runs])}
    with open(a.out, 'w', encoding='utf-8') as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())