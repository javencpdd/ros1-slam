#!/usr/bin/env python3
"""lio_t65_robust_summary.py — T-65 Huber 高残差加权 A/B 汇总（只读）。

读取 evidence_robust/{A1,B1,A2,B2,A3,B3}：robust_param、console、analysis、update_probe；
输出逐跑首秒 under/Σgn/effect/残差/加权点数、loop/fly/A③/A④，A/B 统计与判定。
"""
import argparse
import json
import os
import re

import numpy as np


def one(run):
    rob = delta = None
    rp = os.path.join(run, 'robust_param.txt')
    if os.path.isfile(rp):
        txt = open(rp).read()
        m = re.search(r'robust_global=([0-9.]+|true|false)', txt)
        if m:
            v = m.group(1)
            rob = 1.0 if v in ('1', 'true', 'True') else 0.0
        m = re.search(r'delta=([0-9.]+)', txt)
        delta = float(m.group(1)) if m else None
    con = open(os.path.join(run, 'console.out'), encoding='utf-8', errors='replace').read() \
        if os.path.isfile(os.path.join(run, 'console.out')) else ''

    def g(pat):
        m = re.search(pat, con)
        return float(m.group(1)) if m else None
    ana = json.load(open(os.path.join(run, 'analysis', 'update_analysis.json'), encoding='utf-8'))
    w = ana.get('onset_plus1') or {}
    onset = ana.get('gt_onset_005')
    rw_n = 0
    probe = os.path.join(run, 'update_probe.jsonl')
    if os.path.isfile(probe) and onset is not None:
        for line in open(probe, encoding='utf-8', errors='replace'):
            if not line.strip():
                continue
            p = json.loads(line)
            if onset <= p.get('stamp', -1) < onset + 1.0:
                rw_n += int((p.get('gp') or {}).get('rw_n') or 0)
    return {'run': os.path.basename(run.rstrip('/')), 'robust': rob, 'delta': delta,
            'sum_d_yaw': w.get('sum_d_yaw'), 'under': round(-(w.get('sum_d_yaw') or 0.0), 4),
            'sum_gn_step': w.get('sum_gn_step'), 'mean_effect': w.get('mean_effect'),
            'mean_res_abs': w.get('mean_res_abs'), 'rw_n_first1': rw_n,
            'lio_loop': g(r'lio_loop=([-0-9.]+)'), 'fly_ratio': g(r'fly_ratio=([-0-9.]+)'),
            'a3_fail': bool(re.search(r'\[FAIL\]\s*A③', con)), 'a4_fail': bool(re.search(r'\[FAIL\]\s*A④', con)),
            'a3_drift': g(r'A③\(M2-4\): 漂移 ([-0-9.]+)'), 'a4_fly': g(r'A④: 飞点 ([-0-9.]+)'),
            'rtf': g(r'rtf_motion=([-0-9.]+)')}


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
           'stats': {k: stats(k) for k in ('under', 'sum_gn_step', 'mean_effect', 'mean_res_abs',
                                           'rw_n_first1', 'lio_loop', 'fly_ratio', 'rtf')}}
    A, B = res['stats']['under']['A'], res['stats']['under']['B']
    res['decision'] = {
        'under_b_better_than_a': bool(A['mean'] is not None and B['mean'] is not None
                                      and abs(B['mean']) < abs(A['mean'])),
        'b_outside_a_range_lower': bool(A['min'] is not None and B['max'] is not None and B['max'] < A['min']),
        'effect_delta_b_vs_a': (round(float(np.mean([r['mean_effect'] for r in groups['B']]) -
                                           np.mean([r['mean_effect'] for r in groups['A']])), 1)
                                if groups['A'] and groups['B'] else None),
        'rw_n_a': int(sum(r['rw_n_first1'] or 0 for r in groups['A'])),
        'rw_n_b': int(sum(r['rw_n_first1'] or 0 for r in groups['B'])),
    }
    with open(a.out, 'w', encoding='utf-8') as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False, indent=1)[:2500])


if __name__ == '__main__':
    main()