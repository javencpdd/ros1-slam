#!/usr/bin/env python3
"""lio_under_locked_recompute.py — T-20261210-01：相位锁定版航向欠转 under_locked 离线复算。

定义（卡面预锁定，2026-12-10，复算前写入 `.ai/tasks/T-20261210-01.md`）：

  t0        = cmd.jsonl 中转向指令段第一条 wz≠0 的**墙钟**，按 imu.jsonl 的 (wall, stamp)
              单调对插值换算到仿真时。capture/meta.json 在 6 跑中均缺失（0 字节/不存在），
              故改用 imu 对；这与 T-54 把 cmd 相位换到仿真时用的是同一映射
              （`lio_t54_update_analysis.py` 的 `np.interp(r['wall'], wall, stamp)`）。
  window    = [t0, t0+1.0] s（仿真时，固定窗、与帧无关）。
  端点插值  yaw_lio(t) = qyaw_aligned(odom.q)（Ry(15°) 对齐；与 T-54 的 LIO 口径一致）
            yaw_gt(t)  = qyaw(gt.q)（原始 yaw；与 T-54 的 gt_yaw 一致）
  under_locked = -sign(wz_cmd) * [ (yaw_lio(t0+1)-yaw_lio(t0)) - (yaw_gt(t0+1)-yaw_gt(t0)) ] （°）
  legacy    = T-54 口径（GT 阈值 onset，onset..+1 s 的 Σ d_yaw），取各跑已归档
              analysis/update_analysis.json 的 onset_plus1.sum_d_yaw（取负）。
  辅助窗    [t0,t0+0.5]、[t0,t0+2.0] 同式，仅报告，不入门。

只读输入：<root>/<run>/capture/{cmd,imu,odom,gt}.jsonl、<root>/<run>/analysis/update_analysis.json。
输出：<out>/<run>.json、<out>/per_run.csv、<out>/summary.json。

预锁定门（写在本脚本外的卡面）：6 跑 under_locked 极差 ≤0.6° 且无单跑超出 [0.4, 2.0]°。
本脚本只报数，不判定；门判定由证据 README/矩阵按卡面规则给出。
"""
import argparse
import csv
import json
import math
import os
import sys

import numpy as np

PITCH_DEG = 15.0


def wrap_deg(a):
    return (a + 180.0) % 360.0 - 180.0


def _Ry(deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]])


def q_to_R(q):
    x, y, z, w = q
    xx, yy, zz = x * x, y * y, z * z
    xy, xz, yz = x * y, x * z, y * z
    wx, wy, wz = w * x, w * y, w * z
    return np.array([
        [1 - 2 * (yy + zz), 2 * (xy - wz), 2 * (xz + wy)],
        [2 * (xy + wz), 1 - 2 * (xx + zz), 2 * (yz - wx)],
        [2 * (xz - wy), 2 * (yz + wx), 1 - 2 * (xx + yy)],
    ])


def qyaw(q):
    R = q_to_R(q)
    return math.atan2(R[1, 0], R[0, 0])


def qyaw_aligned(q):
    R = _Ry(PITCH_DEG) @ q_to_R(q)
    return math.atan2(R[1, 0], R[0, 0])


def load_jsonl(path):
    rows = []
    with open(path, encoding='utf-8') as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def interp_unwrapped(t, stamps, yaws, what):
    """在 unwrap 后的 yaw 序列上做线性插值；t 必须落在序列覆盖范围内。"""
    if t < stamps[0] - 1e-9 or t > stamps[-1] + 1e-9:
        raise SystemExit('%s: t=%.6f 超出序列范围 [%.6f, %.6f]' % (what, t, stamps[0], stamps[-1]))
    return float(np.interp(t, stamps, yaws))


def run_one(root, run, legacy_from_analysis=True):
    cap = os.path.join(root, run, 'capture')
    cmd = load_jsonl(os.path.join(cap, 'cmd.jsonl'))
    imu = sorted(load_jsonl(os.path.join(cap, 'imu.jsonl')), key=lambda r: r['wall'])
    odom = sorted(load_jsonl(os.path.join(cap, 'odom.jsonl')), key=lambda r: r['stamp'])
    gt = sorted(load_jsonl(os.path.join(cap, 'gt.jsonl')), key=lambda r: r['stamp'])

    wall = np.array([r['wall'] for r in imu], dtype=float)
    stamp = np.array([r['stamp'] for r in imu], dtype=float)

    turn = [r for r in cmd if abs(float(r['wz'])) > 0.0]
    if not turn:
        raise SystemExit('%s: cmd 无 wz 非零段' % run)
    cmd0 = turn[0]
    t0 = float(np.interp(float(cmd0['wall']), wall, stamp))
    wz = float(cmd0['wz'])
    sgn = 1.0 if wz > 0 else -1.0

    ts_odom = np.array([r['stamp'] for r in odom], dtype=float)
    ts_gt = np.array([r['stamp'] for r in gt], dtype=float)
    yaw_lio = np.unwrap(np.array([qyaw_aligned(r['q']) for r in odom]))
    yaw_lio_raw = np.unwrap(np.array([qyaw(r['q']) for r in odom]))
    yaw_gt = np.unwrap(np.array([qyaw(r['q']) for r in gt]))

    def at(seq_t, seq_y, t):
        return interp_unwrapped(t, seq_t, seq_y, run)

    def locked(window):
        t1 = t0 + window
        d_lio = at(ts_odom, yaw_lio, t1) - at(ts_odom, yaw_lio, t0)
        d_gt = at(ts_gt, yaw_gt, t1) - at(ts_gt, yaw_gt, t0)
        return {
            'window_s': window,
            't_end': round(t1, 6),
            'yaw_lio_start_deg': round(math.degrees(at(ts_odom, yaw_lio, t0)), 6),
            'yaw_lio_end_deg': round(math.degrees(at(ts_odom, yaw_lio, t1)), 6),
            'yaw_gt_start_deg': round(math.degrees(at(ts_gt, yaw_gt, t0)), 6),
            'yaw_gt_end_deg': round(math.degrees(at(ts_gt, yaw_gt, t1)), 6),
            'delta_lio_deg': round(math.degrees(d_lio), 6),
            'delta_gt_deg': round(math.degrees(d_gt), 6),
            'under_locked_deg': round(-sgn * math.degrees(d_lio - d_gt), 6),
        }

    main = locked(1.0)
    aux_half = locked(0.5)
    aux_two = locked(2.0)
    # 敏感度：LIO 用原始 qyaw（不做 Ry15 投影），仅报告
    t1 = t0 + 1.0
    d_lio_raw = at(ts_odom, yaw_lio_raw, t1) - at(ts_odom, yaw_lio_raw, t0)
    d_gt = at(ts_gt, yaw_gt, t1) - at(ts_gt, yaw_gt, t0)
    under_raw_lio = -sgn * math.degrees(d_lio_raw - d_gt)

    legacy = None
    if legacy_from_analysis:
        ana = os.path.join(root, run, 'analysis', 'update_analysis.json')
        if os.path.exists(ana):
            d = json.load(open(ana, encoding='utf-8'))
            op = d.get('onset_plus1') or {}
            if op.get('sum_d_yaw') is not None:
                legacy = {'under_legacy_deg': round(-op['sum_d_yaw'], 6),
                          'legacy_onset': d.get('gt_onset_005'),
                          'legacy_n': op.get('n')}

    return {
        'run': run,
        't0_sim': round(t0, 6),
        't0_cmd_wall': round(float(cmd0['wall']), 6),
        'wz_cmd': wz,
        'sign': sgn,
        'wall_to_sim': {'source': 'imu.jsonl (wall,stamp) 单调对线性插值；capture/meta.json 缺失',
                        'imu_pairs': int(len(imu)),
                        'wall_first': round(float(wall[0]), 6),
                        'stamp_first': round(float(stamp[0]), 6),
                        'wall_last': round(float(wall[-1]), 6),
                        'stamp_last': round(float(stamp[-1]), 6)},
        'locked_main': main,
        'locked_aux_0p5': aux_half,
        'locked_aux_2p0': aux_two,
        'under_locked_rawlio_sensitivity_deg': round(under_raw_lio, 6),
        'legacy': legacy,
        'n_odom': len(odom),
        'n_gt': len(gt),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', required=True, help='evidence_baseline_clean 目录（含 r1_*/、r2_*/）')
    ap.add_argument('--runs', default='r1_1,r1_2,r1_3,r2_1,r2_2,r2_3')
    ap.add_argument('--out', required=True)
    a = ap.parse_args()

    runs = [x.strip() for x in a.runs.split(',') if x.strip()]
    os.makedirs(a.out, exist_ok=True)
    rows = []
    for run in runs:
        rec = run_one(a.root, run)
        with open(os.path.join(a.out, run + '.json'), 'w', encoding='utf-8') as fh:
            json.dump(rec, fh, ensure_ascii=False, indent=1)
            fh.write('\n')
        rows.append(rec)

    with open(os.path.join(a.out, 'per_run.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh, lineterminator='\n')
        w.writerow(['run', 't0_sim', 't0_cmd_wall', 'wz_cmd', 'under_locked_deg',
                    'delta_lio_deg', 'delta_gt_deg', 'under_locked_rawlio_deg',
                    'aux_0p5_deg', 'aux_2p0_deg', 'under_legacy_deg', 'legacy_onset', 'legacy_n'])
        for r in rows:
            m = r['locked_main']
            lg = r.get('legacy') or {}
            w.writerow([r['run'], r['t0_sim'], r['t0_cmd_wall'], r['wz_cmd'],
                        m['under_locked_deg'], m['delta_lio_deg'], m['delta_gt_deg'],
                        r['under_locked_rawlio_sensitivity_deg'],
                        r['locked_aux_0p5']['under_locked_deg'], r['locked_aux_2p0']['under_locked_deg'],
                        lg.get('under_legacy_deg'), lg.get('legacy_onset'), lg.get('legacy_n')])

    def stat(key):
        v = [key(r) for r in rows]
        if any(x is None for x in v):
            return None
        return {'min': round(min(v), 6), 'max': round(max(v), 6),
                'range': round(max(v) - min(v), 6),
                'mean': round(sum(v) / len(v), 6), 'values': v}

    ul = stat(lambda r: r['locked_main']['under_locked_deg'])
    lg = stat(lambda r: (r.get('legacy') or {}).get('under_legacy_deg'))
    summary = {
        'card': 'T-20261210-01',
        'definition_version': 'under_locked/v1 (2026-12-10)',
        'root': os.path.abspath(a.root),
        'runs': runs,
        'under_locked': ul,
        'under_locked_rawlio_sensitivity': stat(lambda r: r['under_locked_rawlio_sensitivity_deg']),
        'under_legacy': lg,
        'aux_0p5': stat(lambda r: r['locked_aux_0p5']['under_locked_deg']),
        'aux_2p0': stat(lambda r: r['locked_aux_2p0']['under_locked_deg']),
        'prelocked_gate': {
            'range_le_0p6': bool(ul and ul['range'] <= 0.6),
            'all_in_0p4_2p0': bool(ul and all(0.4 <= x <= 2.0 for x in ul['values'])),
        },
        'note': '只报数不判定；门判定按卡面预锁定规则由证据 README/矩阵给出。',
    }
    with open(os.path.join(a.out, 'summary.json'), 'w', encoding='utf-8') as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=1)
        fh.write('\n')
    print(json.dumps({'under_locked': ul, 'under_legacy': lg,
                      'gate': summary['prelocked_gate']}, ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())