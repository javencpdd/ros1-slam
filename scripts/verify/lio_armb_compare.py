#!/usr/bin/env python3
"""lio_armb_compare.py — A/B 组对照汇总（只读）。

输入：各跑目录（含 imu_readings.json；可选 analysis/state_analysis.json、同目录 console 由调用方另给）。
输出：每跑 A④/脉冲峰值/帧 Δv/GT 转角与回程/回环误差/协方差首持续 + 组间中位数对照。
用法：python3 lio_armb_compare.py --a <dir> --a <dir> --a <dir> --b <dir> --b <dir> --b <dir> --out <json>
"""
import argparse
import json
import os
import re
import sys


def load_json(path):
    try:
        return json.load(open(path, encoding='utf-8'))
    except Exception:
        return None


def read_fly(console):
    try:
        txt = open(console, encoding='utf-8', errors='replace').read()
        m = re.findall(r'fly_ratio=([0-9.]+)', txt)
        return float(m[-1]) if m else None
    except Exception:
        return None


def summarize(run_dir, console=None):
    r = load_json(os.path.join(run_dir, 'imu_readings.json')) or {}
    ana = load_json(os.path.join(run_dir, 'analysis', 'state_analysis.json')) or {}
    trans = r.get('transition_metrics') or []
    peaks = [t['peak_absacc'] for t in trans]
    frame_dv = [t['max_frame_dv'] for t in trans]
    geo = r.get('gt_geometry') or {}
    loop = r.get('loop_error') or {}
    first015 = (ana.get('gt_first_exceed_015_anchor15') or {}).get('stamp')
    cov = None
    fa = ana.get('first_anomaly') or []
    for name, d in fa:
        if name in ('cov_ba0', 'cov_ba1', 'cov_grav0', 'cov_grav1'):
            cov = d.get('stamp')
            break
    return {
        'dir': os.path.basename(os.path.normpath(run_dir)),
        'fly_ratio': read_fly(console) if console else None,
        'turn_yaw_deg': (geo.get('turn') or {}).get('yaw_change_deg'),
        'out_path_m': (geo.get('out') or {}).get('path_len_m'),
        'back_path_m': (geo.get('back') or {}).get('path_len_m'),
        'gt_start_end_m': geo.get('start_end_dist_m'),
        'peak_absacc_max': round(max(peaks), 3) if peaks else None,
        'max_frame_dv': round(max(frame_dv), 4) if frame_dv else None,
        'loop_end_err_m': loop.get('end_err_m'),
        'loop_max_err_m': loop.get('max_err_m'),
        'lio_path_m': loop.get('lio_path_m'),
        'gt_path_m': loop.get('gt_path_m'),
        'cov_first_sustained': cov,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--a', action='append', default=[])
    ap.add_argument('--b', action='append', default=[])
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    res = {'A': [], 'B': []}
    for grp, dirs in (('A', a.a), ('B', a.b)):
        for d in dirs:
            console = os.path.join(os.path.dirname(os.path.normpath(d)), os.path.basename(os.path.normpath(d)) + '_console.out')
            if not os.path.isfile(console):
                cand = [f for f in os.listdir(os.path.dirname(os.path.normpath(d)))
                        if f.startswith(os.path.basename(os.path.normpath(d))) and f.endswith('console.out')]
                console = os.path.join(os.path.dirname(os.path.normpath(d)), cand[0]) if cand else None
            res[grp].append(summarize(d, console))
    with open(a.out, 'w', encoding='utf-8') as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1)
    for grp in ('A', 'B'):
        print('==', grp)
        for row in res[grp]:
            print('  ', json.dumps(row, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
