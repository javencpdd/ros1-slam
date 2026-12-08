#!/usr/bin/env python3
"""lio_t59_fix_summary.py — T-59 修复 A A/B 汇总（只读）。

读取 evidence_fix_a/{A1,B1,A2,B2,A3,B3}：fix_param.txt/params.txt、console.out、
analysis/update_analysis.json、update_probe.jsonl；输出逐跑首秒 Σd_yaw/Σgn、
effect/残差、stale/cleared、lio_loop/lio_gt_delta/A④/RTF，A/B 统计与判定。
"""
import argparse
import json
import os
import re

import numpy as np


def one(run):
    fix = None
    fp = os.path.join(run, 'fix_param.txt')
    if os.path.isfile(fp):
        m = re.search(r'fix_global=([0-9.]+)', open(fp).read())
        fix = float(m.group(1)) if m else None
    thr = None
    pp = os.path.join(run, 'params.txt')
    if os.path.isfile(pp):
        m = re.search(r'plane_global=([0-9.]+)', open(pp).read())
        thr = float(m.group(1)) if m else None
    con = open(os.path.join(run, 'console.out'), encoding='utf-8', errors='replace').read() \
        if os.path.isfile(os.path.join(run, 'console.out')) else ''

    def g(pat):
        m = re.search(pat, con)
        return float(m.group(1)) if m else None
    ana = json.load(open(os.path.join(run, 'analysis', 'update_analysis.json'), encoding='utf-8'))
    w = ana.get('onset_plus1') or {}
    onset = ana.get('gt_onset_005')
    stale = cleared = 0
    probe = os.path.join(run, 'update_probe.jsonl')
    if os.path.isfile(probe) and onset is not None:
        for line in open(probe, encoding='utf-8', errors='replace'):
            if not line.strip():
                continue
            p = json.loads(line)
            if onset <= p.get('stamp', -1) < onset + 1.0:
                gp = p.get('gp') or {}
                stale += int(gp.get('stale') or 0)
                cleared += int(gp.get('cleared') or 0)
    return {'run': os.path.basename(run.rstrip('/')), 'fix_a': fix, 'plane_thr': thr,
            'sum_d_yaw': w.get('sum_d_yaw'), 'sum_gn_step': w.get('sum_gn_step'),
            'mean_effect': w.get('mean_effect'), 'mean_res_abs': w.get('mean_res_abs'),
            'sum_stale': stale, 'sum_cleared': cleared,
            'lio_loop': g(r'SMOKE_LIO lio_loop=([-0-9.]+)'),
            'lio_gt_delta': g(r'lio_gt_delta=([-0-9.]+)'),
            'fly_ratio': g(r'fly_ratio=([-0-9.]+)'),
            'a4_fail': bool(re.search(r'\[FAIL\]\s*A④', con)),
            'a3_fail': bool(re.search(r'\[FAIL\]\s*A③', con)),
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
           'stats': {k: stats(k) for k in ('sum_d_yaw', 'sum_gn_step', 'mean_effect',
                                           'mean_res_abs', 'sum_stale', 'sum_cleared',
                                           'lio_loop', 'lio_gt_delta', 'fly_ratio', 'rtf')}}
    A, B = res['stats']['sum_d_yaw']['A'], res['stats']['sum_d_yaw']['B']
    res['decision'] = {
        'sum_d_yaw_b_better_than_a': bool(A['mean'] is not None and B['mean'] is not None
                                          and abs(B['mean']) < abs(A['mean'])),
        'b_outside_a_range': bool(A['min'] is not None and B['min'] is not None
                                  and (B['max'] < A['min'] or B['min'] > A['max'])),
        'effect_drop_b_vs_a': (round(float(np.mean([r['mean_effect'] for r in groups['B']]) -
                                          np.mean([r['mean_effect'] for r in groups['A']])), 1)
                               if groups['A'] and groups['B'] else None),
        'stale_a': int(sum(r['sum_stale'] or 0 for r in groups['A'])),
        'stale_b': int(sum(r['sum_stale'] or 0 for r in groups['B'])),
        'cleared_b': int(sum(r['sum_cleared'] or 0 for r in groups['B'])),
    }
    with open(a.out, 'w', encoding='utf-8') as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False, indent=1)[:2000])


if __name__ == '__main__':
    main()