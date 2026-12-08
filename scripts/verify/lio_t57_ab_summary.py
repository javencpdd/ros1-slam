#!/usr/bin/env python3
"""lio_t57_ab_summary.py — T-57 esti_plane_threshold A/B 汇总（只读）。

读取 t57_ab/{A1,B1,A2,B2,A3,B3}/ 的 params.txt、console.out 与 analysis/update_analysis.json，
输出每跑首秒 Σd_yaw/Σgn_step、effect、残差、lio_loop/lio_gt_delta、A④ 飞点率、RTF，
并计算 A 组均值/极差与 B 组相对位置（是否越出 A 组区间、是否仅匹配数减少）。
"""
import argparse
import json
import os
import re
import sys

import numpy as np


def one(run):
    p = os.path.join(run, 'params.txt')
    thr = None
    if os.path.isfile(p):
        m = re.search(r'global=([0-9.]+)', open(p).read())
        thr = float(m.group(1)) if m else None
    con = open(os.path.join(run, 'console.out'), encoding='utf-8', errors='replace').read() if os.path.isfile(os.path.join(run, 'console.out')) else ''
    def g(pat):
        m = re.search(pat, con)
        return float(m.group(1)) if m else None
    ana = json.load(open(os.path.join(run, 'analysis', 'update_analysis.json'), encoding='utf-8'))
    w = ana.get('onset_plus1') or {}
    return {
        'run': os.path.basename(run.rstrip('/')),
        'thr_loaded': thr,
        'sum_d_yaw': w.get('sum_d_yaw'), 'sum_gn_step': w.get('sum_gn_step'),
        'mean_effect': w.get('mean_effect'), 'mean_res_abs': w.get('mean_res_abs'),
        'first_abnormal_dt': (ana.get('first_post_abnormal') or {}).get('stamp'),
        'lio_loop': g(r'SMOKE_LIO lio_loop=([-0-9.]+)'),
        'lio_gt_delta': g(r'lio_gt_delta=([-0-9.]+)'),
        'fly_ratio': g(r'fly_ratio=([-0-9.]+)'),
        'a4_fail': bool(re.search(r'\[FAIL\]\s*A④', con)),
        'rtf': g(r'rtf_motion=([-0-9.]+)'),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    rows = []
    for n in ('A1', 'B1', 'A2', 'B2', 'A3', 'B3'):
        d = os.path.join(a.base, n)
        if os.path.isdir(d) and os.path.isfile(os.path.join(d, 'analysis', 'update_analysis.json')):
            rows.append(one(d))
    groups = {'A': [r for r in rows if r['run'].startswith('A')],
              'B': [r for r in rows if r['run'].startswith('B')]}

    def stats(key):
        out = {}
        for gname, rs in groups.items():
            vals = [r[key] for r in rs if r.get(key) is not None]
            out[gname] = {'n': len(vals),
                          'mean': round(float(np.mean(vals)), 4) if vals else None,
                          'min': round(float(np.min(vals)), 4) if vals else None,
                          'max': round(float(np.max(vals)), 4) if vals else None}
        return out

    res = {'rows': rows,
           'stats': {k: stats(k) for k in ('sum_d_yaw', 'sum_gn_step', 'mean_effect',
                                           'mean_res_abs', 'lio_loop', 'lio_gt_delta',
                                           'fly_ratio', 'rtf')}}
    A = res['stats']['sum_d_yaw']['A']
    B = res['stats']['sum_d_yaw']['B']
    res['decision'] = {
        'sum_d_yaw_b_better_than_a': bool(A['mean'] is not None and B['mean'] is not None
                                          and abs(B['mean']) < abs(A['mean'])),
        'b_outside_a_range': bool(A['min'] is not None and B['min'] is not None
                                  and (B['max'] < A['min'] or B['min'] > A['max'])),
        'effect_drop_b_vs_a': (round(float(np.mean([r['mean_effect'] for r in groups['B']]) -
                                          np.mean([r['mean_effect'] for r in groups['A']])), 1)
                               if groups['A'] and groups['B'] else None),
    }
    json.dump(res, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())