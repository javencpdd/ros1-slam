#!/usr/bin/env python3
"""lio_offline_bag_deskew_summary.py — T-20261209-12：离线回放指标、等价性门与 A/B 汇总。

输入：
  --run NAME=DIR   回放跑目录（可重复；需含 update_probe.jsonl、odom/gt/src_odom/cloud_meta.jsonl、
                   console.out，以及 lio_t54_update_analysis.py 产出的 analysis/update_analysis.json）
  --ref DIR        实跑证据目录（evidence_turn_bag/run1：update_probe.jsonl + capture/）
  --out FILE       summary.json
每跑输出 d_yaw_per_scan.csv（逐扫描 d_yaw/effect/残差/gn_step）。

等价性门（基线 DESKEW_EN=1 适用，全部机械判定）：
  E1 odom 帧数 ∈ [290,310]；E2 console 无 "Too few points, skip this scan!"；
  E3 [ mapping ] 行 downsamp 最小值 ≥ 50（≠1）；E4 lio_loop ∈ [10,1000] m；
  E5 首秒欠转 under ∈ [1,3]°；E6 console 出现对应 deskew 实载回执；
  E8 逐帧连续性：odom 最大时戳间隔 ≤ 0.25 s 且 probe seq 无缺号。
E7（逐扫描对照实跑 probe）只作诊断读数，不参与门的通过判定。
"""
import argparse
import csv
import json
import math
import os
import re
import statistics
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lio_t54_update_analysis as T54  # noqa: E402  复用同一对齐/包裹口径

MAPPING_RE = re.compile(r'In num:\s*(\d+)\s+downsamp\s+(\d+)\s+Map grid num:\s*(\d+)\s+effect num\s*:\s*(\d+)')


def load_jsonl(path):
    rows = []
    if not os.path.exists(path):
        return rows
    with open(path, encoding='utf-8') as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def med(xs):
    return round(float(statistics.median(xs)), 4) if xs else None


def probe_series(probe):
    """与 T-54 同口径：Ry(15°) 对齐后逐扫描 d_yaw。"""
    probe = sorted(probe, key=lambda r: r['stamp'])
    if not probe:
        return []
    pre_u = np.unwrap(np.array([T54.qyaw_aligned(r['pre_q']) for r in probe]))
    post_u = np.unwrap(np.array([T54.qyaw_aligned(r['post_q']) for r in probe]))
    out = []
    for k, r in enumerate(probe):
        out.append({
            'stamp': r['stamp'], 'seq': r.get('seq'),
            'd_yaw': math.degrees(T54.wrap_deg(post_u[k] - pre_u[k])),
            'effect': r.get('effect'), 'res_abs_mean': r.get('res_abs_mean'),
            'gn_step_deg': r.get('gn_step_deg'), 'res_n': r.get('res_n'),
        })
    return out


def loop_dist(rows):
    if len(rows) < 2:
        return None
    a, b = rows[0]['p'], rows[-1]['p']
    return round(math.sqrt(sum((a[i] - b[i]) ** 2 for i in range(3))), 4)


def gaps(stamps):
    if len(stamps) < 2:
        return []
    return [round(stamps[i + 1] - stamps[i], 6) for i in range(len(stamps) - 1)]


def parse_console(path):
    info = {'exists': os.path.exists(path)}
    if not info['exists']:
        return info
    n_too_few = n_no_point = n_enabled = n_disabled = 0
    in_num, downsamp, grid, effect = [], [], [], []
    imu_init = False
    with open(path, encoding='utf-8', errors='replace') as fh:
        for line in fh:
            if 'Too few points, skip this scan!' in line:
                n_too_few += 1
            if 'No point, skip this scan!' in line:
                n_no_point += 1
            if 'per-point deskew ENABLED' in line:
                n_enabled += 1
            if 'per-point deskew DISABLED' in line:
                n_disabled += 1
            if 'IMU Initial Done' in line:
                imu_init = True
            m = MAPPING_RE.search(line)
            if m:
                in_num.append(int(m.group(1)))
                downsamp.append(int(m.group(2)))
                grid.append(int(m.group(3)))
                effect.append(int(m.group(4)))
    info.update({
        'too_few_points': n_too_few,
        'no_point_skip': n_no_point,
        'deskew_enabled_receipts': n_enabled,
        'deskew_disabled_receipts': n_disabled,
        'imu_initial_done': imu_init,
        'mapping_lines': len(downsamp),
        'in_num_min': min(in_num) if in_num else None,
        'in_num_med': med(in_num),
        'downsamp_min': min(downsamp) if downsamp else None,
        'downsamp_med': med(downsamp),
        'downsamp_max': max(downsamp) if downsamp else None,
        'effect_num_med': med(effect),
    })
    return info


def match_by_stamp(a_rows, b_rows, tol=1e-3):
    """按 stamp 最近邻匹配，返回 [(a_row, b_row)]。"""
    if not a_rows or not b_rows:
        return []
    bs = np.array([r['stamp'] for r in b_rows])
    pairs = []
    for r in a_rows:
        i = int(np.argmin(np.abs(bs - r['stamp'])))
        if abs(bs[i] - r['stamp']) <= tol:
            pairs.append((r, b_rows[i]))
    return pairs


def compare_probes(run_series, ref_series):
    pairs = match_by_stamp(run_series, ref_series)
    if not pairs:
        return {'n_matched': 0}
    d = [abs(a['d_yaw'] - b['d_yaw']) for a, b in pairs]
    eff_rel = [abs(a['effect'] - b['effect']) / max(abs(b['effect']), 1e-9)
               for a, b in pairs if a['effect'] is not None and b['effect'] is not None]
    res = [abs(a['res_abs_mean'] - b['res_abs_mean'])
           for a, b in pairs if a['res_abs_mean'] is not None and b['res_abs_mean'] is not None]
    return {
        'n_matched': len(pairs),
        'n_run': len(run_series),
        'n_ref': len(ref_series),
        'd_yaw_abs_mean_deg': round(float(np.mean(d)), 5),
        'd_yaw_abs_max_deg': round(float(np.max(d)), 5),
        'effect_rel_mean': round(float(np.mean(eff_rel)), 5) if eff_rel else None,
        'res_abs_mean_delta': round(float(np.mean(res)), 6) if res else None,
    }


def compare_traj(run_odom, ref_odom, tol=0.05):
    pairs = match_by_stamp(run_odom, ref_odom, tol=tol)
    if not pairs:
        return {'n_matched': 0}
    d = [math.sqrt(sum((a['p'][i] - b['p'][i]) ** 2 for i in range(3))) for a, b in pairs]
    return {'n_matched': len(pairs), 'pos_delta_mean_m': round(float(np.mean(d)), 5),
            'pos_delta_max_m': round(float(np.max(d)), 5)}


def run_metrics(name, run_dir, ref):
    m = {'run': name, 'dir': os.path.abspath(run_dir)}
    meta_path = os.path.join(run_dir, 'meta.json')
    meta = json.load(open(meta_path, encoding='utf-8')) if os.path.exists(meta_path) else {}
    probe = load_jsonl(os.path.join(run_dir, 'update_probe.jsonl'))
    odom = sorted(load_jsonl(os.path.join(run_dir, 'odom.jsonl')), key=lambda r: r['stamp'])
    gt = sorted(load_jsonl(os.path.join(run_dir, 'gt.jsonl')), key=lambda r: r['stamp'])
    src_odom = sorted(load_jsonl(os.path.join(run_dir, 'src_odom.jsonl')), key=lambda r: r['stamp'])
    cloud = sorted(load_jsonl(os.path.join(run_dir, 'cloud_meta.jsonl')), key=lambda r: r['stamp'])
    ana_path = os.path.join(run_dir, 'analysis', 'update_analysis.json')
    ana = json.load(open(ana_path, encoding='utf-8')) if os.path.exists(ana_path) else {}

    series = probe_series(probe)
    with open(os.path.join(run_dir, 'd_yaw_per_scan.csv'), 'w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=['stamp', 'seq', 'd_yaw', 'effect', 'res_abs_mean',
                                           'gn_step_deg', 'res_n'], extrasaction='ignore',
                           lineterminator='\n')
        w.writeheader()
        for r in series:
            w.writerow(r)

    og = gaps([r['stamp'] for r in odom])
    seqs = [r.get('seq') for r in probe if r.get('seq') is not None]
    seq_missing = int(sum(1 for i in range(1, len(seqs)) if seqs[i] - seqs[i - 1] != 1))
    lio_loop = loop_dist(odom)
    gt_loop = loop_dist(gt)
    op1 = ana.get('onset_plus1') or {}
    under = round(-op1['sum_d_yaw'], 3) if op1.get('sum_d_yaw') is not None else None
    m.update({
        'backend': meta.get('backend'),
        'deskew_en': meta.get('deskew_en'),
        'counts': {'probe': len(probe), 'odom': len(odom), 'gt': len(gt),
                   'src_odom': len(src_odom), 'cloud': len(cloud)},
        'continuity': {'odom_gap_max_s': max(og) if og else None,
                       'odom_gap_med_s': med(og),
                       'probe_seq_missing': seq_missing,
                       'probe_stamp_gap_max_s': max(gaps([r['stamp'] for r in probe])) if len(probe) > 1 else None},
        'loop': {'lio_loop_m': lio_loop, 'gt_loop_m': gt_loop,
                 'lio_gt_delta_m': round(lio_loop - gt_loop, 4) if (lio_loop is not None and gt_loop is not None) else None,
                 # 诊断（不入 E4）：回放轨迹是否贴合 GT 回环（发散未复现时为真）。
                 'lio_loop_close_to_gt': bool(lio_loop is not None and gt_loop is not None
                                              and abs(lio_loop - gt_loop) <= 0.5),
                 'src_lio_loop_m': loop_dist(src_odom)},
        'cloud': {'n_points_min': min((r['n_points'] for r in cloud), default=None),
                  'n_points_med': med([r['n_points'] for r in cloud]),
                  'n_points_max': max((r['n_points'] for r in cloud), default=None)},
        'update': {'onset': ana.get('gt_onset_005'), 'turn_cmd': ana.get('turn_cmd'),
                   'under_deg': under,
                   'sum_d_yaw_deg': op1.get('sum_d_yaw'),
                   'sum_gn_step_deg': op1.get('sum_gn_step'),
                   'mean_effect': op1.get('mean_effect'),
                   'mean_res_abs': op1.get('mean_res_abs'),
                   'n_frames': op1.get('n'),
                   'first_post_abnormal': (ana.get('first_post_abnormal') or {}).get('stamp'),
                   'phase_boundaries': ana.get('phase_boundaries')},
        'console': parse_console(os.path.join(run_dir, 'console.out')),
    })

    deskew_on = bool(meta['deskew_en']) if 'deskew_en' in meta else name.upper().startswith('A')
    con = m['console']
    gate = {
        'E1_odom_frames_290_310': bool(m['counts']['odom'] and 290 <= m['counts']['odom'] <= 310),
        'E2_no_too_few_points': bool(con.get('exists') and con.get('too_few_points') == 0),
        'E3_downsamp_ge_50': bool(con.get('downsamp_min') is not None and con['downsamp_min'] >= 50),
        'E4_lio_loop_10_1000m': bool(lio_loop is not None and 10.0 <= lio_loop <= 1000.0),
        'E5_under_1_3deg': bool(under is not None and 1.0 <= under <= 3.0),
        'E6_deskew_receipt': bool(con.get('deskew_enabled_receipts', 0) >= 1 if deskew_on
                                  else con.get('deskew_disabled_receipts', 0) >= 1),
        'E8_continuity': bool(m['continuity']['odom_gap_max_s'] is not None
                              and m['continuity']['odom_gap_max_s'] <= 0.25
                              and seq_missing == 0),
    }
    if meta.get('backend') == 'gen':
        # 原装安装代际二进制没有 DESKEW_EN 回执（补丁只在仓外副本），E6 不适用。
        gate['E6_deskew_receipt'] = None
    m['gate'] = gate
    m['gate_all_pass'] = all(v is not False for v in gate.values())

    if ref.get('series'):
        m['equivalence_vs_ref'] = {
            'probe': compare_probes(series, ref['series']),
            'traj_vs_src_odom': compare_traj(odom, src_odom),
        }
        p = m['equivalence_vs_ref']['probe']
        m['E7_diag_close'] = bool(p.get('n_matched', 0) >= 0.95 * max(1, len(series))
                                  and (p.get('d_yaw_abs_mean_deg') or 9) <= 0.05
                                  and (p.get('effect_rel_mean') or 9) <= 0.05
                                  and (p.get('res_abs_mean_delta') or 9) <= 0.005)
    return m, series


def arm_stats(runs):
    keys = {'under_deg': lambda r: r['update']['under_deg'],
            'sum_gn_step_deg': lambda r: r['update']['sum_gn_step_deg'],
            'mean_effect': lambda r: r['update']['mean_effect'],
            'mean_res_abs': lambda r: r['update']['mean_res_abs'],
            'lio_loop_m': lambda r: r['loop']['lio_loop_m']}
    out = {'n': len(runs), 'runs': [r['run'] for r in runs]}
    for k, f in keys.items():
        vals = [f(r) for r in runs if f(r) is not None]
        out[k] = {'mean': round(float(np.mean(vals)), 4) if vals else None,
                  'min': round(float(np.min(vals)), 4) if vals else None,
                  'max': round(float(np.max(vals)), 4) if vals else None,
                  'values': vals}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', action='append', required=True, help='NAME=DIR')
    ap.add_argument('--ref', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()

    ref_probe = load_jsonl(os.path.join(a.ref, 'update_probe.jsonl'))
    ref = {'dir': os.path.abspath(a.ref), 'series': probe_series(ref_probe)}

    runs = {}
    for spec in a.run:
        name, _, d = spec.partition('=')
        m, _ = run_metrics(name, d, ref)
        runs[name] = m

    arms = {'A': arm_stats([r for n, r in runs.items() if n.upper().startswith('A')]),
            'B': arm_stats([r for n, r in runs.items() if n.upper().startswith('B')])}
    verdict = {}
    ua, ub = arms['A']['under_deg']['mean'], arms['B']['under_deg']['mean']
    if ua and ub:
        verdict['under_ratio_B_over_A'] = round(ub / ua, 4)
        verdict['under_reduction_pct'] = round((1.0 - ub / ua) * 100.0, 2)
        verdict['under_drop_ge_50pct'] = bool(ub / ua <= 0.5)
    base = [r for n, r in runs.items() if n.upper().startswith('A')]
    verdict['baseline_runs'] = [r['run'] for r in base]
    verdict['baseline_gate_all_pass'] = all(r['gate_all_pass'] for r in base) if base else False
    la, lb = arms['A']['lio_loop_m']['mean'], arms['B']['lio_loop_m']['mean']
    if la is not None and lb is not None:
        verdict['lio_loop_A_mean_m'] = la
        verdict['lio_loop_B_mean_m'] = lb
        verdict['traj_not_worse_lio_loop'] = bool(lb <= la * 1.05)

    result = {'ref': ref['dir'], 'runs': runs, 'arms': arms, 'verdict_inputs': verdict}
    with open(a.out, 'w', encoding='utf-8') as fh:
        json.dump(result, fh, ensure_ascii=False, indent=1)
        fh.write('\n')
    print(json.dumps({'verdict_inputs': verdict,
                      'gates': {n: r['gate'] for n, r in runs.items()}}, ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
