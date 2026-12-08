#!/usr/bin/env python3
"""lio_est_gt_align.py — 固定运动前对齐的 EST(/Odometry) vs GT 全段误差复算。

要点：
  - GT 是 base_link 位姿；Faster-LIO 输出 body(=IMU=rslidar) 位姿。按 URDF 外参
    base_to_rslidar: t=(0,0,0.34), rpy=(0,+15°,0) 把 GT 转到 body 再比。
  - 对齐只在**运动开始前**的窗内做一次：yaw 偏移取窗内均值，平移取窗内残差均值；
    随后整段沿用同一刚体变换，不再重对齐。
  - 误差分解：GT 航向系下的纵向/横向 + 垂向 + 航向。
  - 时间轴：相位边界（cmd 流）、GT 实际转动起（yaw rate 阈值）、首持续偏差（阈值+3 帧）。
用法：
  python3 lio_est_gt_align.py --run <run dir> --out <json> [--yaw-rate-thr 0.2] [--err-thr 0.05]
"""
import argparse
import json
import math
import os
import sys

import numpy as np

T_BASE_RS = np.array([0.0, 0.0, 0.34])          # rslidar 在 base 系的位置（URDF）
PITCH_DEG = 15.0                                  # base_to_rslidar rpy(0,+15,0)
# ★camera_init 不是重力对齐系★：m2_mapping.launch 的 map→camera_init 静态锚点 pitch=0.2618(15°)，
# 语义是"LIO 世界原点=首帧机体（rslidar）位姿"。比较 EST 与 GT 必须先把 camera_init 按 15° pitch
# 转到 map/世界，否则水平位移会在 z 上出现 tan15°≈0.268 的伪漂移（A/B 两组的 1.27 m/4.85 m 即此）。


def Ry(deg):
    t = math.radians(deg)
    return np.array([[math.cos(t), 0.0, math.sin(t)],
                     [0.0, 1.0, 0.0],
                     [-math.sin(t), 0.0, math.cos(t)]])


def qyaw(q):
    x, y, z, w = q
    return math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))


def q_to_R(q):
    x, y, z, w = q
    n = x * x + y * y + z * z + w * w
    s = 2.0 / (n if n > 0 else 1.0)
    return np.array([[1 - s * (y * y + z * z), s * (x * y - z * w), s * (x * z + y * w)],
                     [s * (x * y + z * w), 1 - s * (x * x + z * z), s * (y * z - x * w)],
                     [s * (x * z - y * w), s * (y * z + x * w), 1 - s * (x * x + y * y)]])


def load_jsonl(path):
    return [json.loads(l) for l in open(path, encoding='utf-8', errors='replace') if l.strip()]


def wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--yaw-rate-thr', type=float, default=0.2)
    ap.add_argument('--err-thr', type=float, default=0.05)
    ap.add_argument('--align-pre-s', type=float, default=2.0, help='对齐窗：运动起点前 N 秒至起点前 0.1 s')
    a = ap.parse_args()

    run = a.run
    odom = sorted(load_jsonl(os.path.join(run, 'odom.jsonl')), key=lambda r: r['stamp'])
    gt = sorted(load_jsonl(os.path.join(run, 'gt.jsonl')), key=lambda r: r['stamp'])
    cmd = load_jsonl(os.path.join(run, 'cmd.jsonl'))
    meta = json.load(open(os.path.join(run, 'meta.json'), encoding='utf-8'))
    imu = sorted(load_jsonl(os.path.join(run, 'imu.jsonl')), key=lambda r: r['stamp'])
    if len(odom) < 10 or len(gt) < 10:
        raise SystemExit('INVALID: odom/gt 不足')

    # 相位边界（cmd wall→imu stamp 映射）
    wall = np.array([r['wall'] for r in imu])
    stamp = np.array([r['stamp'] for r in imu])
    phases = []
    prev = None
    for r in cmd:
        if r['phase'] != prev:
            phases.append((r['phase'], float(np.interp(r['wall'], wall, stamp))))
            prev = r['phase']
    out_t = next((t for nm, t in phases if nm == 'out'), None)
    turn_t = next((t for nm, t in phases if nm == 'turn'), None)
    # 纯直行模式（无 turn）：从 cmd 流找运动后首个 ≥0.5 s 的零速窗，其起点为停车指令时刻
    stop_t = None
    if out_t is not None and turn_t is None:
        rows = [(float(np.interp(r['wall'], wall, stamp)), r['vx'], r['wz']) for r in cmd
                if float(np.interp(r['wall'], wall, stamp)) >= out_t]
        k = 0
        for j in range(len(rows)):
            if abs(rows[j][1]) < 0.05 and abs(rows[j][2]) < 0.05:
                k += 1
                if k >= 10:
                    stop_t = rows[j - 9][0]
                    break
            else:
                k = 0

    # GT → body（rslidar）位姿
    R_brs = Ry(PITCH_DEG)
    tg = np.array([r['stamp'] for r in gt])
    pg = np.array([r['p'] for r in gt])
    qg = np.array([r['q'] for r in gt])
    Rg = np.array([q_to_R(q) for q in qg])
    pb = pg + np.einsum('nij,j->ni', Rg, T_BASE_RS)
    Rb = np.einsum('nij,jk->nik', Rg, R_brs)
    yaw_b = np.unwrap(np.array([math.atan2(R[1, 0], R[0, 0]) for R in Rb]))

    to = np.array([r['stamp'] for r in odom])
    po = np.array([r['p'] for r in odom])
    yaw_o = np.unwrap(np.array([qyaw(r['q']) for r in odom]))

    # 对齐窗（运动开始前）
    if out_t is None:
        raise SystemExit('INVALID: 无 out 相位')
    al_lo, al_hi = out_t - a.align_pre_s, out_t - 0.1
    m_al = (to >= al_lo) & (to <= al_hi)
    if m_al.sum() < 3:
        # 探针晚启时退化为首个运动前样本
        m_al = to < out_t
    if m_al.sum() < 1:
        raise SystemExit('INVALID: 无运动前样本')
    # EST: camera_init→body；先按锚点 pitch 转到 map 世界，再估 yaw 偏移
    Ro = np.array([q_to_R(r['q']) for r in odom])
    R_map_ci = Ry(PITCH_DEG)
    Rw_e0 = np.einsum('ij,njk->nik', R_map_ci, Ro)
    yaw_e0 = np.array([math.atan2(R[1, 0], R[0, 0]) for R in Rw_e0])
    yb_al = np.interp(to[m_al], tg, yaw_b)
    yaw_off = float(np.mean([wrap(v) for v in (yb_al - yaw_e0[m_al])]))
    Rz = np.array([[math.cos(yaw_off), -math.sin(yaw_off), 0.0],
                   [math.sin(yaw_off), math.cos(yaw_off), 0.0], [0.0, 0.0, 1.0]])
    R_align = Rz @ R_map_ci
    pb_i = np.stack([np.interp(to, tg, pb[:, k]) for k in range(3)], axis=1)
    t_off = np.mean(pb_i[m_al] - np.einsum('ij,nj->ni', R_align, po[m_al]), axis=0)

    def est_aligned(i):
        return R_align @ po[i] + t_off

    pb_i = np.stack([np.interp(to, tg, pb[:, k]) for k in range(3)], axis=1)
    yaw_b_i = np.interp(to, tg, yaw_b)
    err = np.array([est_aligned(i) - pb_i[i] for i in range(len(to))])
    ez = err[:, 2]
    elon = np.array([err[i, 0] * math.cos(yaw_b_i[i]) + err[i, 1] * math.sin(yaw_b_i[i]) for i in range(len(to))])
    elat = np.array([-err[i, 0] * math.sin(yaw_b_i[i]) + err[i, 1] * math.cos(yaw_b_i[i]) for i in range(len(to))])
    eyaw = np.array([wrap(yaw_e0[i] + yaw_off - yaw_b_i[i]) for i in range(len(to))])
    enorm = np.linalg.norm(err, axis=1)

    # 基线（对齐窗内）MAD 仅作噪声参考；首持续偏差用固定 0.10/0.15 m（连续 2 帧，odom 10 Hz）
    base = enorm[m_al]
    med = float(np.median(base))
    mad = float(np.median(np.abs(base - med))) * 1.4826
    start_i = int(np.searchsorted(to, out_t))

    def first_above(thr2, sig):
        r = 0
        for i in range(start_i, len(to)):
            if enorm[i] > thr2:
                r += 1
                if r >= sig:
                    return float(to[i - sig + 1])
            else:
                r = 0
        return None

    first010 = first_above(0.10, 2)
    first015 = first_above(0.15, 2)
    first010_5 = first_above(0.10, 5)
    first015_5 = first_above(0.15, 5)
    straight_m = (to >= out_t) & (to <= (turn_t if turn_t else out_t + 5.0))
    straight_max = float(enorm[straight_m].max()) if straight_m.any() else None

    # 相对位移差（运动起点为基准，GT 航向系；与纯直行单程误差同式）
    i0 = start_i
    rel_err = np.array([(R_align @ (po[i] - po[i0])) - (pb_i[i] - pb_i[i0]) for i in range(len(to))])
    rel_lon = np.array([rel_err[i, 0] * math.cos(yaw_b_i[i]) + rel_err[i, 1] * math.sin(yaw_b_i[i]) for i in range(len(to))])
    rel_lat = np.array([-rel_err[i, 0] * math.sin(yaw_b_i[i]) + rel_err[i, 1] * math.cos(yaw_b_i[i]) for i in range(len(to))])

    # GT 实际转动起：yaw rate > 阈值（GT body yaw），加 0.02 s 中心差分
    yaw_rate = np.gradient(yaw_b, tg)
    turn_gt = None
    if turn_t is not None:
        for i, t in enumerate(tg):
            if t >= turn_t - 2.0 and abs(yaw_rate[i]) > a.yaw_rate_thr:
                turn_gt = float(t)
                break

    def at(t):
        if t is None:
            return None
        i = int(np.argmin(np.abs(to - t)))
        return {'stamp': round(float(to[i]), 3),
                'lon_m': round(float(elon[i]), 4), 'lat_m': round(float(elat[i]), 4),
                'vert_m': round(float(ez[i]), 4), 'yaw_deg': round(math.degrees(eyaw[i]), 3),
                'norm_m': round(float(enorm[i]), 4)}

    # 采样点
    samples = {}
    if out_t is not None:
        samples['motion_start'] = at(out_t)
        if turn_t is not None:
            samples['steady_straight'] = at(0.5 * (out_t + turn_t))
            samples['deceleration'] = at(turn_t + 0.3)
    if out_t is not None:
        samples['straight_plus1s'] = at(out_t + 1.0)
        samples['straight_plus2s'] = at(out_t + 2.0)
        if turn_t is not None:
            samples['pre_turn'] = at(turn_t - 0.5)
    samples['actual_turn_start'] = at(turn_gt)

    rel_norm = np.linalg.norm(rel_err, axis=1)

    def rel_at(t):
        if t is None:
            return None
        i = int(np.argmin(np.abs(to - t)))
        return {'stamp': round(float(to[i]), 3),
                'lon_m': round(float(rel_lon[i]), 4), 'lat_m': round(float(rel_lat[i]), 4),
                'vert_m': round(float(rel_err[i, 2]), 4),
                'norm_m': round(float(rel_norm[i]), 4)}

    straight = None
    if stop_t is not None:
        i_stop = int(np.argmin(np.abs(to - stop_t)))
        gi_out = int(np.argmin(np.abs(tg - out_t)))
        gi_stop = int(np.argmin(np.abs(tg - stop_t)))
        gt_travel = float(np.hypot(*(pg[gi_stop, :2] - pg[gi_out, :2])))
        gt_yaw_chg = math.degrees(wrap(yaw_b[gi_stop] - yaw_b[gi_out]))
        gt_stop_t = None
        for j, t in enumerate(tg):
            if t < stop_t:
                continue
            m = (tg >= t) & (tg <= t + 2.0)
            seg = pg[m, :2]
            if len(seg) and np.max(np.hypot(seg[:, 0] - seg[0, 0], seg[:, 1] - seg[0, 1])) <= 0.01:
                gt_stop_t = float(t)
                break
        wz_max = max([abs(r['wz']) for r in cmd
                      if float(np.interp(r['wall'], wall, stamp)) >= out_t] or [0.0])
        hold_m = (tg >= stop_t + 5.0)
        hold_disp = (float(np.max(np.hypot(pg[hold_m, 0] - pg[hold_m, 0][0],
                                           pg[hold_m, 1] - pg[hold_m, 1][0])))
                     if hold_m.any() else None)
        samples['approach_stop'] = at(stop_t - 0.3)
        samples['post_stop_0p5'] = rel_at(stop_t + 0.5)
        samples['post_stop_5'] = rel_at(stop_t + 5.0)
        samples['post_stop_12'] = rel_at(stop_t + 12.0)
        straight = {'stop_cmd_stamp': round(stop_t, 3),
                    'stop_cmd_to_gt_stop_s': (round(gt_stop_t - stop_t, 3) if gt_stop_t else None),
                    'gt_travel_m': round(gt_travel, 4),
                    'gt_yaw_change_deg': round(gt_yaw_chg, 4),
                    'gt_stop_stamp': round(gt_stop_t, 3) if gt_stop_t else None,
                    'hold_gt_max_disp_m': round(hold_disp, 5) if hold_disp is not None else None,
                    'cmd_wz_max_after_out': round(float(wz_max), 5),
                    'rel_at_stop': rel_at(stop_t + 0.5),
                    'rel_end': rel_at(float(to[-1])),
                    'rel_max_m': round(float(rel_norm[start_i:].max()), 4),
                    'est_gt_max_norm_m': round(float(enorm[start_i:].max()), 4)}

    res = {
        'run': os.path.abspath(run),
        'extrinsics': {'t_base_rslidar': T_BASE_RS.tolist(), 'pitch_deg': PITCH_DEG,
                       'source': 'lite3_planar.urdf.xacro base_to_rslidar'},
        'align_window': [round(float(al_lo), 3), round(float(al_hi), 3)],
        'align_n': int(m_al.sum()),
        'yaw_offset_deg': round(math.degrees(yaw_off), 4),
        't_offset': [round(float(x), 4) for x in t_off],
        'baseline_mad_m': round(mad, 5),
        'dev_thresholds_m': [0.10, 0.15],
        'dev_sustain_frames': 2,
        'first_above_0p10_after_motion': round(first010, 3) if first010 else None,
        'first_above_0p15_after_motion': round(first015, 3) if first015 else None,
        'first_above_0p10_5frames': round(first010_5, 3) if first010_5 else None,
        'first_above_0p15_5frames': round(first015_5, 3) if first015_5 else None,
        'straight_phase_max_norm_m': round(straight_max, 4) if straight_max is not None else None,
        'rel_disp_at_turn_cmd': ({'lon_m': round(float(rel_lon[int(np.searchsorted(to, turn_t))]), 4),
                                  'lat_m': round(float(rel_lat[int(np.searchsorted(to, turn_t))]), 4),
                                  'vert_m': round(float(rel_err[int(np.searchsorted(to, turn_t)), 2]), 4)}
                                 if turn_t else None),
        'turn_cmd_stamp': round(float(turn_t), 3) if turn_t else None,
        'gt_turn_start_stamp': round(turn_gt, 3) if turn_gt else None,
        'sampling': {'odom_dt_median_s': round(float(np.median(np.diff(to))), 4),
                     'gt_dt_median_s': round(float(np.median(np.diff(tg))), 4),
                     'imu_dt_median_s': round(float(np.median([b['stamp'] - a2['stamp'] for a2, b in zip(imu[:-1], imu[1:])])), 4)},
        'phase_boundaries': [(nm, round(t, 3)) for nm, t in phases],
        'samples': samples,
        'straight': straight,
    }
    with open(a.out, 'w', encoding='utf-8') as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False, indent=1)[:1600])
    return 0


if __name__ == '__main__':
    sys.exit(main())
