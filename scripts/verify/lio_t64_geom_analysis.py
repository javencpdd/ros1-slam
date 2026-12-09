#!/usr/bin/env python3
"""lio_t64_geom_analysis.py — T-64 有效对应几何桶汇总（只读）。

读取 update_probe.jsonl 的 gp.range_*/inc_*/res_*（各 4 桶 n/h/g），
按 转前3s / 首秒 / +1..+3s 聚合，输出各桶 GN 步长 -g/h*57.3 与计数；
并检查每帧 4 桶 n 之和 = valid（分桶完整性）。
桶定义见 note/04 第八例外。
用法：python3 lio_t64_geom_analysis.py --run <run> --out <dir>
"""
import argparse
import json
import os

import numpy as np

D2R = 57.29577951308232
BUCKETS = {
    'range_n': ['<2', '2-4', '4-8', '>8'],
    'inc_n': ['<0.2', '0.2-0.5', '0.5-0.8', '>0.8'],
    'res_n': ['<0.02', '0.02-0.05', '0.05-0.1', '>0.1'],
}


def load(p):
    return [json.loads(l) for l in open(p, encoding='utf-8', errors='replace') if l.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ana = json.load(open(os.path.join(a.run, 'analysis', 'update_analysis.json'), encoding='utf-8'))
    onset = float(ana['gt_onset_005'])
    rows = [r for r in load(os.path.join(a.run, 'update_probe.jsonl')) if 'gp' in r]
    rows.sort(key=lambda r: r['stamp'])

    def win(lo, hi):
        return [r for r in rows if lo <= r['stamp'] < hi]

    wins = {'pre3': win(onset - 3.0, onset), 'first1': win(onset, onset + 1.0),
            'next13': win(onset + 1.0, onset + 3.0)}

    def agg(rs):
        out = {'n_scans': len(rs), 'sum_d_yaw': round(sum(r.get('d_yaw_deg', 0.0) for r in rs), 4),
               'sum_valid': int(sum((r['gp'].get('valid') or 0) for r in rs))}
        for key, labels in BUCKETS.items():
            base = key[:-2]  # range/inc/res
            n = np.zeros(4, dtype=np.int64)
            h = np.zeros(4)
            g = np.zeros(4)
            for r in rs:
                gp = r['gp']
                n += np.array(gp.get(base + '_n') or [0] * 4, dtype=np.int64)
                h += np.array(gp.get(base + '_h') or [0.0] * 4, dtype=np.float64)
                g += np.array(gp.get(base + '_g') or [0.0] * 4, dtype=np.float64)
            steps = [round(float(-g[i] / h[i] * D2R), 4) if h[i] > 1e-12 else 0.0 for i in range(4)]
            out[base] = {'labels': labels, 'n': n.tolist(), 'h': [round(float(x), 3) for x in h],
                         'g': [round(float(x), 3) for x in g], 'step_deg': steps,
                         'n_sum_check': int(n.sum())}
        return out

    res = {'run': os.path.abspath(a.run), 'onset': round(onset, 4),
           'windows': {k: agg(v) for k, v in wins.items()}}
    # 分桶完整性：每帧 4 桶 n 之和应等于 valid
    bad = 0
    for r in rows:
        gp = r['gp']
        for base in ('range', 'inc', 'res'):
            s = sum(gp.get(base + '_n') or [0] * 4)
            if s != (gp.get('valid') or 0):
                bad += 1
                break
    res['bucket_sum_mismatch_frames'] = bad
    with open(os.path.join(a.out, 'geom_analysis.json'), 'w', encoding='utf-8') as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False, indent=1)[:4000])


if __name__ == '__main__':
    main()