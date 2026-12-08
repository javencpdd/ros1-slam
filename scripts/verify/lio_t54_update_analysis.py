#!/usr/bin/env python3
"""lio_t54_update_analysis.py — T-54：解析 update probe（更新前/后位姿）并与 GT 对照。

输入 run 目录需含 odom.jsonl/gt.jsonl/imu.jsonl/cmd.jsonl 与 update_probe.jsonl。
输出 update_analysis.json 与逐扫描 CSV（转窗附近）：
  - pre/post 的 Ry(15°) 对齐 yaw（与 T-52 同口径）、GT body yaw、pre/post 误差；
  - 每扫描更新修正 d_yaw、位置修正、effect、残差统计；
  - 首个 post 持续异常帧、该帧 pre 是否仍正常；
  - onset..+1 s 的 Σd_yaw（更新修正）与 pre/post 相对 GT 的偏差。
"""
import argparse
import csv
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lio_est_gt_align as A  # noqa: E402


def wrap_deg(a):
    return (a + 180.0) % 360.0 - 180.0


def qyaw_aligned(q):
    R = A.Ry(A.PITCH_DEG) @ A.q_to_R(q)
    return math.atan2(R[1, 0], R[0, 0])  # rad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    probe = sorted(A.load_jsonl(os.path.join(a.run, 'update_probe.jsonl')), key=lambda r: r['stamp'])
    gt = sorted(A.load_jsonl(os.path.join(a.run, 'gt.jsonl')), key=lambda r: r['stamp'])
    imu = sorted(A.load_jsonl(os.path.join(a.run, 'imu.jsonl')), key=lambda r: r['stamp'])
    cmd = A.load_jsonl(os.path.join(a.run, 'cmd.jsonl'))
    odom = sorted(A.load_jsonl(os.path.join(a.run, 'odom.jsonl')), key=lambda r: r['stamp'])
    tg = np.array([r['stamp'] for r in gt])
    yg = np.unwrap(np.array([A.qyaw(r['q']) for r in gt]))  # rad, unwrapped
    wall = np.array([r['wall'] for r in imu])
    stamp = np.array([r['stamp'] for r in imu])
    phases, prev = [], None
    for r in cmd:
        if r['phase'] != prev:
            phases.append((r['phase'], float(np.interp(r['wall'], wall, stamp))))
            prev = r['phase']
    ph = dict(phases)
    turn_cmd = ph.get('turn')
    out_t = ph.get('out')
    rate = np.gradient(yg, tg)
    onset = None
    for i in range(1, len(tg) - 1):
        if tg[i] >= (turn_cmd or out_t) - 2.0 and abs(rate[i]) > 0.05 and abs(rate[i + 1]) > 0.05:
            onset = float(tg[i])
            break

    pre_u = np.unwrap(np.array([qyaw_aligned(r['pre_q']) for r in probe]))
    post_u = np.unwrap(np.array([qyaw_aligned(r['post_q']) for r in probe]))
    rows = []
    prev_stamp = None
    for k, r in enumerate(probe):
        pre = pre_u[k]
        post = post_u[k]
        g = float(np.interp(r['stamp'], tg, yg))
        sweep = 0.0 if prev_stamp is None else math.degrees(
            np.interp(r['stamp'], tg, yg) - np.interp(prev_stamp, tg, yg))
        rows.append({
            'stamp': r['stamp'], 'pre_yaw': math.degrees(pre), 'post_yaw': math.degrees(post),
            'd_yaw': math.degrees(wrap_deg(post - pre)), 'gt_yaw': math.degrees(g),
            'pre_err': math.degrees(wrap_deg(pre - g)), 'post_err': math.degrees(wrap_deg(post - g)),
            'effect': r.get('effect'), 'res_n': r.get('res_n'),
            'res_abs_mean': r.get('res_abs_mean'), 'sweep_rot_deg': sweep,
            'gn_step_deg': r.get('gn_step_deg'), 'gn_h_yaw': r.get('gn_h_yaw'),
            'gn_g_yaw': r.get('gn_g_yaw'), 'gn_n': r.get('gn_n'),
            'd_pos': r.get('d_pos'), 'seq': r.get('seq'),
        })
        prev_stamp = r['stamp']
    ts = np.array([r['stamp'] for r in rows])
    base = (ts >= (turn_cmd or out_t) - 3.0) & (ts <= (turn_cmd or out_t) - 0.3)
    if base.sum() < 5:
        base = ts < (turn_cmd or out_t)
    pre_base = np.array([rows[i]['pre_err'] for i in np.where(base)[0]])
    post_base = np.array([rows[i]['post_err'] for i in np.where(base)[0]])

    start_i = int(np.searchsorted(ts, onset))
    i_first = None
    run = 0
    for i in range(start_i, len(rows)):
        if abs(rows[i]['post_err']) > 0.5:
            run += 1
            if run >= 2:
                i_first = i - 1
                break
        else:
            run = 0

    def win(a1, b1):
        m = [r for r in rows if a1 <= r['stamp'] <= b1]
        return {
            'n': len(m),
            'sum_d_yaw': round(float(sum(r['d_yaw'] for r in m)), 3),
            'mean_pre_err': round(float(np.mean([r['pre_err'] for r in m])), 3) if m else None,
            'mean_post_err': round(float(np.mean([r['post_err'] for r in m])), 3) if m else None,
            'mean_effect': round(float(np.mean([r['effect'] for r in m if r['effect'] is not None])), 1) if m else None,
            'mean_res_abs': (round(float(np.mean([r['res_abs_mean'] for r in m
                                                  if r['res_abs_mean'] is not None])), 4) if m else None),
            'sum_gn_step': (round(float(sum(r['gn_step_deg'] for r in m
                                           if r['gn_step_deg'] is not None)), 3)
                            if any(r['gn_step_deg'] is not None for r in m) else None),
            'mean_gn_step': (round(float(np.mean([r['gn_step_deg'] for r in m
                                                 if r['gn_step_deg'] is not None])), 3)
                             if any(r['gn_step_deg'] is not None for r in m) else None),
            'n_gn': int(sum(1 for r in m if r['gn_step_deg'] is not None)),
        }
    turn_frames = [r for r in rows if onset is not None and onset - 0.4 <= r['stamp'] <= onset + 2.0]
    result = {
        'run': os.path.abspath(a.run),
        'phase_boundaries': [(n, round(t, 3)) for n, t in phases],
        'turn_cmd': round(turn_cmd, 3) if turn_cmd else None,
        'gt_onset_005': round(onset, 3) if onset else None,
        'baseline_pre_err_deg': {'med': round(float(np.median(pre_base)), 3),
                                 'mad': round(float(np.median(np.abs(pre_base - np.median(pre_base))) * 1.4826), 3)},
        'baseline_post_err_deg': {'med': round(float(np.median(post_base)), 3),
                                  'mad': round(float(np.median(np.abs(post_base - np.median(post_base))) * 1.4826), 3)},
        'first_post_abnormal': (rows[i_first] if i_first is not None else None),
        'onset_plus1': win(onset, onset + 1.0) if onset else None,
        'after_plus1_to_3': win(onset + 1.0, onset + 3.0) if onset else None,
        'turn_frames': turn_frames,
    }
    with open(os.path.join(a.out, 'update_analysis.json'), 'w', encoding='utf-8') as fh:
        json.dump(result, fh, ensure_ascii=False, indent=1)
    cols = ['stamp', 'seq', 'pre_yaw', 'post_yaw', 'd_yaw', 'gt_yaw', 'pre_err', 'post_err',
            'effect', 'res_n', 'res_abs_mean', 'sweep_rot_deg',
            'gn_step_deg', 'gn_h_yaw', 'gn_g_yaw', 'gn_n']
    with open(os.path.join(a.out, 'update_turn.csv'), 'w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction='ignore', lineterminator='\n')
        w.writeheader()
        for r in turn_frames:
            w.writerow(r)
    print(json.dumps({k: v for k, v in result.items() if k != 'turn_frames'},
                     ensure_ascii=False, indent=1)[:2200])
    return 0


if __name__ == '__main__':
    sys.exit(main())