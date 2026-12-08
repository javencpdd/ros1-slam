#!/usr/bin/env python3
"""lio_t58_gate_analysis.py — T-58 门控/淘汰分解汇总（只读）。

读取 update_probe.jsonl 的 `gp` 对象（第六例外）与 T-54 分析 JSON 的 onset，
按 转前3s / 首秒 / +1..+3s 聚合：
  - 每类扫描数：cnt / no_map / plane_rej / valid / stale(+stale_zero)
  - 垂直偏航 GN：h/g → step（valid / stale-old / stale-cur / prej）
  - 方位桶（front/left/back/right，机体系）g 与计数
  - 一致性：effect 与 valid+stale、gn_h 与 h_valid+h_stale
对齐口径沿用 T-52/T-56：yaw = qyaw(Ry(15°)·R)，d_yaw 由四元数复算，不用 JSONL yaw 字段。
用法：python3 lio_t58_gate_analysis.py --run <run> --out <outdir> [--onset T]
"""
import argparse
import json
import math
import os

import numpy as np

PITCH_DEG = 15.0
D2R = math.pi / 180.0


def Ry(deg):
    t = deg * D2R
    return np.array([[math.cos(t), 0.0, math.sin(t)],
                     [0.0, 1.0, 0.0],
                     [-math.sin(t), 0.0, math.cos(t)]])


def q_to_R(q):
    x, y, z, w = q
    n = x * x + y * y + z * z + w * w
    s = 2.0 / (n if n > 0 else 1.0)
    return np.array([[1 - s * (y * y + z * z), s * (x * y - z * w), s * (x * z + y * w)],
                     [s * (x * y + z * w), 1 - s * (x * x + z * z), s * (y * z - x * w)],
                     [s * (x * z - y * w), s * (y * z + x * w), 1 - s * (x * x + y * y)]])


def qyaw(q):
    x, y, z, w = q
    return math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))


def load_jsonl(p):
    return [json.loads(l) for l in open(p, encoding='utf-8', errors='replace') if l.strip()]


def step_deg(h, g):
    return (-g / h * 57.29577951308232) if h > 1e-12 else 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--analysis', default=None)
    ap.add_argument('--onset', type=float, default=None)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    ana_p = a.analysis or os.path.join(a.run, 'analysis', 'update_analysis.json')
    onset = a.onset
    if onset is None:
        onset = float(json.load(open(ana_p, encoding='utf-8'))['gt_onset_005'])

    probe = load_jsonl(os.path.join(a.run, 'update_probe.jsonl'))
    R15 = Ry(PITCH_DEG)
    scans = []
    for r in probe:
        if 'gp' not in r:
            continue
        R = q_to_R(r['pre_q'])
        yaw0 = math.atan2((R15 @ R)[1, 0], (R15 @ R)[0, 0])
        R = q_to_R(r['post_q'])
        yaw1 = math.atan2((R15 @ R)[1, 0], (R15 @ R)[0, 0])
        d = (yaw1 - yaw0 + math.pi) % (2 * math.pi) - math.pi
        gp = r['gp']
        row = {'stamp': r['stamp'], 'd_yaw_deg': math.degrees(d),
               'effect': r.get('effect'), 'gn_h': r.get('gn_h_yaw'), 'gn_g': r.get('gn_g_yaw'),
               'gn_step_deg': r.get('gn_step_deg')}
        row.update({k: gp.get(k) for k in
                    ('conv', 'cnt', 'no_map', 'plane_rej', 'valid', 'stale', 'stale_zero',
                     'h_valid', 'g_valid', 'h_stale', 'g_stale_old', 'g_stale_cur',
                     'h_prej', 'g_prej')})
        for k in ('bin_acc_n', 'bin_acc_g', 'bin_stale_n', 'bin_stale_g', 'bin_prej_n', 'bin_prej_g'):
            row[k] = gp.get(k)
        scans.append(row)
    scans.sort(key=lambda x: x['stamp'])
    if len(scans) < 5:
        raise SystemExit('INVALID: gp 扫描不足')

    def win(lo, hi):
        return [s for s in scans if lo <= s['stamp'] < hi]

    wins = {'pre3': win(onset - 3.0, onset), 'first1': win(onset, onset + 1.0),
            'next13': win(onset + 1.0, onset + 3.0)}

    def agg(rows):
        def sm(k):
            return float(sum((r.get(k) or 0) for r in rows))
        def sb(k):
            return [int(sum((r.get(k) or [0, 0, 0, 0])[b] for r in rows)) for b in range(4)]
        def sbf(k):
            return [round(float(sum((r.get(k) or [0.0] * 4)[b] for r in rows)), 6) for b in range(4)]
        out = {'n': len(rows),
               'sum_d_yaw': round(sm('d_yaw_deg'), 4),
               'mean_effect': round(sm('effect') / len(rows), 2) if rows else None,
               'mean_cnt': round(sm('cnt') / len(rows), 1) if rows else None,
               'sum_no_map': int(sm('no_map')), 'sum_plane_rej': int(sm('plane_rej')),
               'sum_valid': int(sm('valid')), 'sum_stale': int(sm('stale')),
               'sum_stale_zero': int(sm('stale_zero')),
               'sum_effect': int(sm('effect')),
               'sum_h_valid': sm('h_valid'), 'sum_g_valid': sm('g_valid'),
               'sum_h_stale': sm('h_stale'),
               'sum_g_stale_old': sm('g_stale_old'), 'sum_g_stale_cur': sm('g_stale_cur'),
               'sum_h_prej': sm('h_prej'), 'sum_g_prej': sm('g_prej'),
               'gn_step_valid': round(step_deg(sm('h_valid'), sm('g_valid')), 4),
               'gn_step_stale_old': round(step_deg(sm('h_stale'), sm('g_stale_old')), 4),
               'gn_step_stale_cur': round(step_deg(sm('h_stale'), sm('g_stale_cur')), 4),
               'gn_step_prej': round(step_deg(sm('h_prej'), sm('g_prej')), 4),
               'sum_gn_step': round(sm('gn_step_deg'), 4),
               'stale_share': round(sm('stale') / (sm('valid') + sm('stale')), 4)
               if (sm('valid') + sm('stale')) > 0 else None,
               'stale_zero_share': round(sm('stale_zero') / sm('stale'), 4) if sm('stale') > 0 else None,
               'bin_acc_n': sb('bin_acc_n'), 'bin_acc_g': sbf('bin_acc_g'),
               'bin_stale_n': sb('bin_stale_n'), 'bin_stale_g': sbf('bin_stale_g'),
               'bin_prej_n': sb('bin_prej_n'), 'bin_prej_g': sbf('bin_prej_g')}
        return out

    agg_w = {k: agg(v) for k, v in wins.items()}

    # 一致性与偏差量
    cons = {'effect_minus_valid_stale_max': 0, 'gn_h_minus_hv_hs_max_rel': 0.0}
    for s in scans:
        if s.get('conv'):
            cons['effect_minus_valid_stale_max'] = max(
                cons['effect_minus_valid_stale_max'],
                abs(int(s['effect'] or 0) - int(s['valid'] or 0) - int(s['stale'] or 0)))
        hv = (s.get('h_valid') or 0) + (s.get('h_stale') or 0)
        gh = s.get('gn_h') or 0
        if hv > 1e-9:
            cons['gn_h_minus_hv_hs_max_rel'] = max(
                cons['gn_h_minus_hv_hs_max_rel'], abs(gh - hv) / hv)

    res = {'run': os.path.abspath(a.run), 'onset': round(onset, 4),
           'n_scans_with_gp': len(scans),
           'windows': agg_w, 'consistency': cons}
    with open(os.path.join(a.out, 'gate_analysis.json'), 'w', encoding='utf-8') as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1)

    cols = ['stamp', 'd_yaw_deg', 'effect', 'cnt', 'no_map', 'plane_rej', 'valid', 'stale',
            'stale_zero', 'gn_step_deg', 'gn_step_valid', 'gn_step_stale_old', 'gn_step_stale_cur',
            'gn_step_prej', 'h_valid', 'g_valid', 'h_stale', 'g_stale_old', 'g_stale_cur',
            'h_prej', 'g_prej']
    with open(os.path.join(a.out, 'gate_scans.csv'), 'w', encoding='utf-8', newline='') as fh:
        fh.write(','.join(cols) + '\n')
        for s in scans:
            vals = []
            for k in cols:
                if k == 'gn_step_valid':
                    v = step_deg(s.get('h_valid') or 0, s.get('g_valid') or 0)
                elif k == 'gn_step_stale_old':
                    v = step_deg(s.get('h_stale') or 0, s.get('g_stale_old') or 0)
                elif k == 'gn_step_stale_cur':
                    v = step_deg(s.get('h_stale') or 0, s.get('g_stale_cur') or 0)
                elif k == 'gn_step_prej':
                    v = step_deg(s.get('h_prej') or 0, s.get('g_prej') or 0)
                else:
                    v = s.get(k)
                vals.append('' if v is None else (('%.6f' % v) if isinstance(v, float) else str(v)))
            fh.write(','.join(vals) + '\n')

    print(json.dumps({k: res[k] for k in ('onset', 'n_scans_with_gp', 'consistency')},
                     ensure_ascii=False, indent=1))
    print(json.dumps(agg_w['first1'], ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()