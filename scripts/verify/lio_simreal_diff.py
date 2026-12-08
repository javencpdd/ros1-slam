#!/usr/bin/env python3
"""lio_simreal_diff.py — 仿真/真机 LIO 输入契约差分（纯离线，只读）。

输入：
  仿真：evidence_lio_turn/run*/{imu.jsonl,gt.jsonl,cloud_time.jsonl,cmd.jsonl}
  真机：lio_real_bag_extract.py 的输出（real_meta.json、real_imu_turn.jsonl、
        real_cloud_frames.jsonl、real_cloud_fields.json）
输出：D1–D5 读数 JSON（--out），含每项读数编号 R*，供候选排序表引用。

不重跑仿真、不改任何配置；本脚本只读盘上数据并做数值差分。
用法：
  python3 scripts/verify/lio_simreal_diff.py --sim-dir <run1> --sim-dir <run2> \
      --real-dir <evidence_lio_simreal> --out <readings.json>
  python3 scripts/verify/lio_simreal_diff.py --selftest
"""
import argparse
import json
import math
import os
import sys

import numpy as np

G_VEC = np.array([0.0, 0.0, -9.81])
WINDOW_S = 0.1
TURN_WZ_MIN = 0.2


# ---------- 基础数学 ----------
def quat_to_R(q):
    x, y, z, w = q
    n = x * x + y * y + z * z + w * w
    if n <= 0:
        return np.eye(3)
    s = 2.0 / n
    return np.array([
        [1 - s * (y * y + z * z), s * (x * y - z * w), s * (x * z + y * w)],
        [s * (x * y + z * w), 1 - s * (x * x + z * z), s * (y * z - x * w)],
        [s * (x * z - y * w), s * (y * z + x * w), 1 - s * (x * x + y * y)]])


def rotvec_to_R(w, dt):
    th = float(np.linalg.norm(w)) * dt
    if th < 1e-12:
        return np.eye(3)
    k = w / np.linalg.norm(w)
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + math.sin(th) * K + (1 - math.cos(th)) * (K @ K)


def world_gyro_w(q1, q0, dt):
    x1, y1, z1, w1 = q1
    x0, y0, z0, w0 = q0
    # dq = q1 ⊗ conj(q0)；conj(q0) 的矢量分量取负
    dx = -w1 * x0 + x1 * w0 - y1 * z0 + z1 * y0
    dy = -w1 * y0 + x1 * z0 + y1 * w0 - z1 * x0
    dz = -w1 * z0 - x1 * y0 + y1 * x0 + z1 * w0
    dw = w1 * w0 + x1 * x0 + y1 * y0 + z1 * z0
    if dw < 0:            # q 与 -q 同旋转：取最短路径半球
        dx, dy, dz, dw = -dx, -dy, -dz, -dw
    v = np.array([dx, dy, dz])
    n = np.linalg.norm(v)
    if n < 1e-12 or dt <= 1e-9:
        return None
    ang = 2.0 * math.atan2(n, dw)   # [0, pi]
    return v / n * (ang / dt)


def sg2_accel(pos5, dt):
    return (2 * pos5[0] - pos5[1] - 2 * pos5[2] - pos5[3] + 2 * pos5[4]) / (7.0 * dt * dt)


def angle_between(u, v):
    cu = float(np.clip(np.dot(u, v) / (np.linalg.norm(u) * np.linalg.norm(v) + 1e-12), -1.0, 1.0))
    return math.degrees(math.acos(cu))


# ---------- 数据装载 ----------
def load_jsonl(path):
    rows = []
    with open(path, encoding='utf-8', errors='replace') as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except ValueError:
                continue
    return rows


def sim_series(sim_dir):
    imu = load_jsonl(os.path.join(sim_dir, 'imu.jsonl'))
    gt = load_jsonl(os.path.join(sim_dir, 'gt.jsonl'))
    cmd = load_jsonl(os.path.join(sim_dir, 'cmd.jsonl'))
    cloud = load_jsonl(os.path.join(sim_dir, 'cloud_time.jsonl'))
    imu = sorted(imu, key=lambda r: r['stamp'])
    gt = sorted(gt, key=lambda r: r['stamp'])
    # wall→stamp 映射（imu 自带两列）
    wall = np.array([r['wall'] for r in imu])
    stamp = np.array([r['stamp'] for r in imu])
    turn = [r for r in cmd if r.get('phase') == 'turn']
    if turn and len(wall) > 1:
        lo = float(np.interp(turn[0]['wall'], wall, stamp))
        hi = float(np.interp(turn[-1]['wall'], wall, stamp))
    else:
        lo = hi = None
    return {'imu': imu, 'gt': gt, 'cmd': cmd, 'cloud': cloud, 'turn': (lo, hi)}


def real_series(real_dir):
    meta = json.load(open(os.path.join(real_dir, 'real_meta.json'), encoding='utf-8'))
    imu = load_jsonl(os.path.join(real_dir, 'real_imu_turn.jsonl'))
    cloud = load_jsonl(os.path.join(real_dir, 'real_cloud_frames.jsonl'))
    odom = load_jsonl(os.path.join(real_dir, 'real_odom_turn.jsonl'))
    return {'meta': meta, 'imu': imu, 'cloud': cloud, 'odom': odom,
            'turn': tuple(meta['turn']['window_s'])}


# ---------- D1 加速度模长 ----------
def d1_acc_norm(sim, real):
    out = {}
    # 仿真：imu.jsonl 未采集 acc；按 sim_adapter 同式（sg2_accel→R^T(a-g)，无噪声/限幅）从 gt 重构
    gt = sim['gt']
    p = np.array([r['p'] for r in gt])
    q = np.array([r['q'] for r in gt])
    t = np.array([r['stamp'] for r in gt])
    acc = []
    for i in range(4, len(gt)):
        dt = float(t[i] - t[i - 1])
        if dt <= 1e-9:
            continue
        aw = sg2_accel(p[i - 4:i + 1], dt)
        ab = quat_to_R(q[i]).T @ (aw - G_VEC)
        acc.append((t[i], float(np.linalg.norm(ab))))
    vals = np.array([v for _, v in acc])
    lo, hi = sim['turn'] if sim['turn'][0] else (0, 0)
    sel = np.array([v for ts, v in acc if lo <= ts <= hi])
    out['sim_reconstructed'] = {
        'source': 'gt.jsonl + sim_adapter 同式重构（捕获不含 acc）',
        'n': int(len(vals)),
        'acc_norm_mean': round(float(vals.mean()), 4) if len(vals) else None,
        'acc_norm_std': round(float(vals.std()), 4) if len(vals) else None,
        'turn_n': int(len(sel)),
        'turn_acc_norm_mean': round(float(sel.mean()), 4) if len(sel) else None,
        'turn_acc_norm_std': round(float(sel.std()), 4) if len(sel) else None,
    }
    out['real'] = {'source': 'real_meta.json / real_imu_turn.jsonl',
                   **{k: real['meta']['imu_stats_all'][k]
                      for k in ('n', 'acc_norm_mean', 'acc_norm_std', 'acc_norm_min', 'acc_norm_max')},
                   'turn_n': real['meta']['imu_stats_turn']['n'],
                   'turn_acc_norm_mean': real['meta']['imu_stats_turn']['acc_norm_mean'],
                   'turn_acc_norm_std': real['meta']['imu_stats_turn']['acc_norm_std'],
                   'unit_note': 'Livox 内置 IMU 以 g 为单位（≈1.03）；仿真以 m/s²（≈9.81）'}
    return out


# ---------- D2 点云 ----------
def d2_cloud(sim, real):
    out = {}
    frames = sim['cloud']
    out['sim'] = {
        'frames': len(frames),
        'points_mean': round(float(np.mean([f['total'] for f in frames])), 1) if frames else None,
        'time_field': frames[0].get('time_field') if frames else None,
        'time_nonzero_total': int(sum(f.get('time_nonzero', 0) for f in frames)),
        'time_max_mean': round(float(np.mean([f.get('time_max', 0.0) for f in frames])), 6) if frames else None,
        'point_step': frames[0].get('point_step') if frames else None,
    }
    cf = real['cloud']
    spans = [f['timestamp']['max'] - f['timestamp']['min'] for f in cf if 'timestamp' in f]
    out['real'] = {
        'frames': len(cf),
        'points_mean': round(float(np.mean([f['n'] for f in cf])), 1) if cf else None,
        'fields': real['meta']['cloud_field_signatures'][0] if real['meta']['cloud_field_signatures'] else None,
        'has_time_field': any('time' in f for f in cf),
        'timestamp_present': all('timestamp' in f for f in cf),
        'timestamp_nonzero_total': int(sum(f['timestamp']['nonzero'] for f in cf if 'timestamp' in f)),
        'timestamp_span_median_s': round(float(np.median(spans)) / 1e9, 6) if spans else None,
        'point_step': cf[0]['point_step'] if cf else None,
    }
    return out


# ---------- D3 陀螺-重力一致性 ----------
def d3_gyro_gravity(t, acc, gyro, lo, hi):
    """按 0.1 s 窗：陀螺积分预期重力方向 vs 加速度给出的重力方向夹角（度）。

    u(t) = normalize(acc(t))；假定 acc≈R^T(a_world-g)，用归一化方向作重力代理。
    """
    if len(t) < 5 or hi is None or hi <= lo:
        return None
    t = np.asarray(t, float)
    acc = np.asarray(acc, float)
    gyro = np.asarray(gyro, float)
    edges = np.arange(lo, hi, WINDOW_S)
    rows = []
    for a, b in zip(edges[:-1], edges[1:]):
        ia = (t >= a) & (t < b)
        if ia.sum() < 2:
            continue
        g = gyro[ia].mean(axis=0)
        u0 = acc[ia][0]
        u1 = acc[ia][-1]
        if np.linalg.norm(u0) < 1e-6 or np.linalg.norm(u1) < 1e-6:
            continue
        Rg = rotvec_to_R(-g, b - a)   # 体系系中重力方向按 -ω dt 旋转
        ang = angle_between(Rg @ u0, u1)
        rows.append((0.5 * (a + b), ang))
    if not rows:
        return None
    vals = np.array([v for _, v in rows])
    return {'n_windows': int(len(vals)),
            'mismatch_deg_median': round(float(np.median(vals)), 3),
            'mismatch_deg_p90': round(float(np.percentile(vals, 90)), 3),
            'mismatch_deg_max': round(float(vals.max()), 3),
            'abs_mismatch_mean': round(float(np.abs(vals).mean()), 3),
            'rows': [(round(ts, 3), round(v, 3)) for ts, v in rows]}


def d3_both(sim, real):
    """仿真：重力项取 GT 姿态 R^T(-G)（acc 的重力分量，无平移加速度污染）；
    真机：raw=acc 直接作重力代理（受平移加速度污染，仅参考）；
          corr=acc*9.81 - R_odom^T a_odom（odom 差分估计平移项后扣除）。"""
    out = {}
    imu = sim['imu']
    t = np.array([r['stamp'] for r in imu])
    gyro = np.array([r['gyro'] for r in imu])
    gt = sim['gt']
    tg = np.array([r['stamp'] for r in gt])
    q = np.array([r['q'] for r in gt])
    grav = []
    for i in range(len(gt)):
        grav.append((tg[i], quat_to_R(q[i]).T @ (-G_VEC)))
    tgr = np.array([x[0] for x in grav])
    gv = np.array([x[1] for x in grav])
    grav_i = np.stack([np.interp(t, tgr, gv[:, k]) for k in range(3)], axis=1)
    lo, hi = sim['turn'] if sim['turn'][0] else (None, None)
    out['sim'] = d3_gyro_gravity(t, grav_i, gyro, lo, hi)
    if out['sim']:
        out['sim']['source'] = 'gyro=imu.jsonl（发布值）；重力项=GT 姿态 R^T(-G) 插值'
        gt_rpy = np.array([r['rpy_deg'] for r in sim['gt'] if lo <= r['stamp'] <= hi]) if lo else np.zeros((0, 3))
        if len(gt_rpy):
            out['sim']['tilt_range_deg'] = [[round(float(gt_rpy[:, k].min()), 3),
                                             round(float(gt_rpy[:, k].max()), 3)] for k in (0, 1)]
            if max(abs(gt_rpy[:, 0]).max(), abs(gt_rpy[:, 1]).max()) < 0.5:
                out['sim']['validity'] = '退化：仿真转向为纯 yaw、pitch/roll≈0 ⇒ 重力方向不随 yaw 变，本指标对 yaw 不敏感'
    # 真机 raw
    rt = np.array([r['stamp'] for r in real['imu']])
    racc = np.array([r['acc'] for r in real['imu']])
    rgyro = np.array([r['gyro'] for r in real['imu']])
    rlo, rhi = real['turn']
    out['real_raw'] = d3_gyro_gravity(rt, racc, rgyro, rlo, rhi)
    if out['real_raw']:
        out['real_raw']['source'] = 'bag /livox/imu：acc 直接作重力代理（平移加速度未扣，污染已登记）'
        out['real_raw']['validity'] = '平移加速度未扣（窗内路径见 D5），本值仅参考'
    # 真机 odom 去平移
    od = real['odom']
    if len(od) >= 7:
        to = np.array([r['stamp'] for r in od])
        po = np.array([r['p'] for r in od])
        qo = np.array([r['q'] for r in od])
        # 5 点 SG 二阶差分
        accw = []
        for i in range(4, len(od)):
            dt = float(to[i] - to[i - 1])
            if dt <= 1e-9:
                continue
            accw.append((to[i], sg2_accel(po[i - 4:i + 1], dt)))
        if accw:
            tao = np.array([x[0] for x in accw])
            aaw = np.array([x[1] for x in accw])
            aw_i = np.stack([np.interp(rt, tao, aaw[:, k]) for k in range(3)], axis=1)
            # odom 姿态插值（四元数线性近似，短窗足够）
            q_i = np.stack([np.interp(rt, to, qo[:, k]) for k in range(4)], axis=1)
            q_i /= np.linalg.norm(q_i, axis=1, keepdims=True) + 1e-12
            R_o = np.array([quat_to_R(qq) for qq in q_i])
            aw_b = np.einsum('nij,nj->ni', np.transpose(R_o, (0, 2, 1)), aw_i)
            u_corr = racc * 9.81 - aw_b
            out['real_corr'] = d3_gyro_gravity(rt, u_corr, rgyro, rlo, rhi)
            if out['real_corr']:
                out['real_corr']['source'] = 'bag acc*9.81 - R_odom^T a_odom（odom 5 点 SG 差分）'
                out['real_corr']['validity'] = 'odom 10 Hz 二阶差分噪声大；与 raw 差可判校是否有效'
    return out


# ---------- D4 陀螺时滞（仿真侧；真机无真值） ----------
def d4_gyro_lag(sim):
    """仿真侧：捕获陀螺（Gazebo IMU 插件，frame=rslidar）对 GT 差分真值的尺度/时滞。

    注意：m2 链 sim_adapter 以 --no-imu 运行，/livox/imu 来自 Gazebo IMU 插件，
    不是 sim_adapter.py:257 的中值+LPF 合成链（见 m2_gazebo.launch:46）。
    若真值在转向窗内近似恒速，时滞不可辨识——按读数判 INVALID，不硬报 ms。
    """
    imu = sim['imu']
    ti = np.array([r['stamp'] for r in imu])
    gi = np.array([r['gyro'] for r in imu])
    frames = sorted({r.get('frame') for r in imu})
    gt = sim['gt']
    tg = np.array([r['stamp'] for r in gt])
    q = np.array([r['q'] for r in gt])
    truth = []
    for i in range(1, len(gt)):
        dt = float(tg[i] - tg[i - 1])
        ww = world_gyro_w(q[i], q[i - 1], dt)
        if ww is None:
            continue
        truth.append((tg[i], quat_to_R(q[i]).T @ ww))
    if not truth:
        return None
    tt = np.array([x[0] for x in truth])
    wb = np.array([x[1] for x in truth])
    lo, hi = sim['turn'] if sim['turn'][0] else (None, None)
    if lo is None:
        return None
    mask = (ti >= lo) & (ti <= hi)
    mask_t = (tt >= lo) & (tt <= hi)
    if mask.sum() < 10 or mask_t.sum() < 10:
        return None
    g_pub = np.stack([np.interp(tt[mask_t], ti[mask], gi[mask][:, k]) for k in range(3)], axis=1)
    ref = wb[mask_t]
    # 尺度/均值（z 分量；恒速段最可比）
    ratio = float(np.mean(g_pub[:, 2]) / (np.mean(ref[:, 2]) + 1e-12))
    spread = float(np.percentile(g_pub[:, 2], 90) - np.percentile(g_pub[:, 2], 10))
    ref_spread = float(np.percentile(ref[:, 2], 90) - np.percentile(ref[:, 2], 10))
    corr0 = float(np.corrcoef(g_pub[:, 2], ref[:, 2])[0, 1])
    # 时滞扫描（仅作可辨识性检查）
    a = g_pub[:, 2] - g_pub[:, 2].mean()
    b = ref[:, 2] - ref[:, 2].mean()
    best = (0, -1.0)
    for lag in range(-10, 11):
        if lag >= 0:
            x, y = a[:len(a) - lag], b[lag:]
        else:
            x, y = a[-lag:], b[:len(b) + lag]
        if len(x) < 10:
            continue
        c = float(np.corrcoef(x, y)[0, 1])
        if c > best[1]:
            best = (lag, c)
    identifiable = best[1] >= 0.5 and ref_spread > 0.05
    out = {'source': 'capture /livox/imu（frame=%s，Gazebo IMU 插件；sim_adapter --no-imu）vs GT 差分真值'
                      % ','.join(str(f) for f in frames),
           'n': int(len(ref)),
           'gyro_z_pub_mean': round(float(np.mean(g_pub[:, 2])), 4),
           'gyro_z_truth_mean': round(float(np.mean(ref[:, 2])), 4),
           'gyro_z_scale_ratio': round(ratio, 4),
           'pub_spread_p10p90': round(spread, 4),
           'truth_spread_p10p90': round(ref_spread, 4),
           'corr_zero_lag': round(corr0, 4),
           'lag_scan_best_ms': round(best[0] * 20.0, 1),
           'lag_scan_best_corr': round(best[1], 4),
           'lag_identifiable': bool(identifiable)}
    if identifiable:
        lag_s = best[0] * 0.02
        omega = float(np.linalg.norm(ref, axis=1).mean())
        out['gravity_mismatch_deg_at_lag'] = round(math.degrees(math.asin(min(0.9, omega * abs(lag_s)))), 3)
    else:
        out['status_lag'] = 'INVALID'
        out['reason_lag'] = '转向窗真值近恒速（truth_spread %.4f）或互相关峰值低（%.3f）⇒ 时滞不可辨识；不硬报 ms' % (ref_spread, best[1])
    return out


def d4_both(sim, real):
    out = {'sim': d4_gyro_lag(sim),
           'real': {'status': 'N/A',
                    'reason': '真机 bag 无外部真值；Livox 原始 IMU 无合成滤波链，时滞项不适用'}}
    return out


# ---------- D5 转向形态 ----------
def d5_turn_shape(sim, real):
    out = {}
    lo, hi = sim['turn'] if sim['turn'][0] else (None, None)
    if lo:
        cmd = [r for r in sim['cmd'] if r.get('phase') == 'turn']
        gt = [r for r in sim['gt'] if lo <= r['stamp'] <= hi]
        rpy = np.array([r['rpy_deg'] for r in gt]) if gt else np.zeros((0, 3))
        out['sim'] = {
            'turn_duration_s': round(hi - lo, 3),
            'wz_cmd_mean': round(float(np.mean([r['wz'] for r in cmd])), 4) if cmd else None,
            'vx_cmd_mean': round(float(np.mean([r['vx'] for r in cmd])), 4) if cmd else None,
            'rpy_range_deg': [[round(float(rpy[:, k].min()), 2), round(float(rpy[:, k].max()), 2)]
                              for k in range(3)] if len(rpy) else None,
        }
    meta = real['meta']
    od = real['odom']
    p = np.array([r['p'] for r in od])
    path = float(np.linalg.norm(np.diff(p, axis=0), axis=1).sum()) if len(p) > 1 else 0.0
    sp = (np.linalg.norm(np.diff(p, axis=0), axis=1) / np.maximum(np.diff(np.array([r['stamp'] for r in od])), 1e-6)) if len(p) > 1 else np.zeros(1)
    out['real'] = {
        'turn_window_s': [round(meta['turn']['window_s'][0], 3), round(meta['turn']['window_s'][1], 3)],
        'turn_duration_s': round(meta['turn']['window_s'][1] - meta['turn']['window_s'][0], 3),
        'yaw_rate_peak_rps': meta['turn']['peak_rate_rps'],
        'rpy_range_deg': meta['odom_turn'].get('rpy_range_deg'),
        'path_len_in_window_m': round(path, 3),
        'speed_median_p90_max_mps': [round(float(np.median(sp)), 3),
                                     round(float(np.percentile(sp, 90)), 3),
                                     round(float(sp.max()), 3)],
        'gyro_z_mean_turn': meta['imu_stats_turn']['gyro_z_mean'],
        'gyro_norm_max_turn': meta['imu_stats_turn']['gyro_norm_max'],
    }
    return out


# ---------- 自检 ----------
def selftest():
    ok = True
    # 构造绕 x 轴变角速旋转（正弦）：时滞才可被识别
    dt = 0.005
    T = 2.0
    t = np.arange(0, T, dt)
    R = np.eye(3)
    acc, gyro = [], []
    for tt in t:
        w = np.array([0.5 + 0.4 * math.sin(2 * math.pi * tt / 0.5), 0.0, 0.0])
        R = R @ rotvec_to_R(w, dt)   # 世界→体系：R^T g
        acc.append(R.T @ np.array([0.0, 0.0, 9.81]))
        gyro.append(w)
    acc = np.array(acc)
    gyro = np.array(gyro)
    clean = d3_gyro_gravity(t, acc, gyro, t[0], t[-1])
    # 注入 50 ms 时滞（gyro 延后）
    lag_n = int(0.05 / dt)
    gyro_lag = np.vstack([np.repeat(gyro[:1], lag_n, axis=0), gyro[:-lag_n]])
    lagged = d3_gyro_gravity(t, acc, gyro_lag, t[0], t[-1])
    c1 = clean and clean['mismatch_deg_p90'] < 0.5
    c2 = lagged and lagged['mismatch_deg_p90'] > 3.0 * clean['mismatch_deg_p90']
    print('[%s] 平滑旋转 D3 p90=%.3f° (<0.5)' % ('PASS' if c1 else 'FAIL',
                                               clean['mismatch_deg_p90'] if clean else -1))
    print('[%s] 注入 50ms 时滞后 D3 p90=%.3f° (>3×平滑)' % ('PASS' if c2 else 'FAIL',
                                                       lagged['mismatch_deg_p90'] if lagged else -1))
    # world_gyro_w 正控：已知绕 z 匀角速旋转，应回 [0,0,omega]
    om = 0.7
    qs = [(0.0, 0.0, math.sin(0.5 * om * 0.02 * k), math.cos(0.5 * om * 0.02 * k)) for k in range(10)]
    w = world_gyro_w(qs[5], qs[4], 0.02)
    c3 = w is not None and abs(w[2] - om) < 1e-6 and abs(w[0]) < 1e-9
    print('[%s] world_gyro_w 正控 w=%s' % ('PASS' if c3 else 'FAIL', None if w is None else np.round(w, 6)))
    ok = ok and c1 and c2 and c3
    print('SELFTEST', 'PASS' if ok else 'FAIL')
    return 0 if ok else 1


# ---------- 静态契约读数（只读源码/配置） ----------
def static_readings(sims, real):
    import re
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    launch = os.path.join(root, 'subprojects/simulation/ws/src/lite3_gazebo_sim/launch/m2_gazebo.launch')
    mapping = os.path.join(root, 'subprojects/simulation/ws/src/lite3_gazebo_sim/launch/m2_mapping.launch')
    yaml_p = os.path.join(root, 'navigation/algorithms/mapping/lite3_slam/config/faster_lio_outdoor.yaml')
    out = {}
    def read(p):
        try:
            return open(p, encoding='utf-8').read()
        except OSError:
            return ''
    launch_txt = read(launch)
    map_txt = read(mapping)
    yaml_txt = read(yaml_p)
    out['S1_sim_adapter'] = {
        'source': 'm2_gazebo.launch:46',
        'args_no_imu': '--no-imu' in launch_txt,
        'imu_frames_in_capture': sorted({r.get('frame') for sim in sims for r in sim['imu']}),
        'note': 'sim_adapter 不发布 IMU；/livox/imu 由 Gazebo IMU 插件（livox_mid360_plugin 同 URDF 的 gazebo_ros_imu_sensor）发布',
    }
    m = re.search(r'sim_extrinsic_zero" default="(true|false)"', map_txt)
    out['S2_extrinsics'] = {
        'sim_extrinsic_zero_default': m.group(1) if m else None,
        'sim_est_en_param_false': 'mapping/extrinsic_est_en" value="false"' in map_txt,
        'prod_extrinsic_T': re.search(r'extrinsic_T:\s*\[([^\]]+)\]', yaml_txt).group(1).strip() if re.search(r'extrinsic_T:', yaml_txt) else None,
        'prod_extrinsic_R_identity': bool(re.search(r'extrinsic_R:\s*\[1\.0, 0\.0, 0\.0, 0\.0, 1\.0, 0\.0, 0\.0, 0\.0, 1\.0\]', yaml_txt)),
        'prod_est_en': 'extrinsic_est_en: true' in yaml_txt,
        'source': 'm2_mapping.launch:21-25 / faster_lio_outdoor.yaml:22-24',
    }
    sim0 = sims[0] if sims else None
    if sim0:
        t = np.array([r['stamp'] for r in sim0['imu']])
        dur = float(t[-1] - t[0]) if len(t) > 1 else 0.0
        out['S3_rates'] = {
            'sim_imu_hz': round(len(t) / dur, 2) if dur > 0 else None,
            'sim_cloud_hz': round(len(sim0['cloud']) / dur, 2) if dur > 0 else None,
            'real_imu_hz': round(real['meta']['counts']['imu'] / real['meta']['duration_s'], 2),
            'real_cloud_hz': round(real['meta']['counts']['cloud'] / real['meta']['duration_s'], 2),
        }
    out['S4_frames'] = {
        'sim_imu_frame': sorted({r.get('frame') for sim in sims for r in sim['imu']}),
        'sim_cloud_frames': sorted({f.get('frame') for sim in sims for f in sim['cloud']}),
        'real_imu_frame': real['meta']['imu_frames'],
        'real_cloud_frame': real['cloud'][0].get('frame') if real['cloud'] else None,
    }
    return out


# ---------- 主流程 ----------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--sim-dir', action='append', default=[])
    ap.add_argument('--real-dir')
    ap.add_argument('--out')
    ap.add_argument('--selftest', action='store_true')
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.sim_dir or not a.real_dir or not a.out:
        ap.error('需要 --sim-dir（可多次）、--real-dir、--out')

    real = real_series(a.real_dir)
    readings = {'real_dir': os.path.abspath(a.real_dir), 'sim_dirs': [], 'D': {}}
    sims = []
    for sd in a.sim_dir:
        sim = sim_series(sd)
        sims.append((sd, sim))
        readings['sim_dirs'].append(os.path.basename(os.path.normpath(sd)))

    per_sim = {}
    for sd, sim in sims:
        name = os.path.basename(os.path.normpath(sd))
        per_sim[name] = {
            'D1': {'sim': d1_acc_norm(sim, real)['sim_reconstructed']},
            'D2': d2_cloud(sim, real)['sim'],
            'D3': d3_both(sim, real)['sim'],
            'D4': d4_gyro_lag(sim),
            'D5': d5_turn_shape(sim, real)['sim'],
        }
    readings['D']['sim'] = per_sim
    readings['D']['real'] = {
        'D1': d1_acc_norm(sims[0][1], real)['real'],
        'D2': d2_cloud(sims[0][1], real)['real'],
        'D3_raw': d3_both(sims[0][1], real).get('real_raw'),
        'D3_corr': d3_both(sims[0][1], real).get('real_corr'),
        'D4': d4_both(sims[0][1], real)['real'],
        'D5': d5_turn_shape(sims[0][1], real)['real'],
    }
    # 读数编号
    ids = {}
    n = 0
    for name in readings['D']['sim']:
        for d in ('D1', 'D2', 'D3', 'D4', 'D5'):
            val = readings['D']['sim'][name][d]
            if val is None:
                continue
            n += 1
            ids['R%d' % n] = '%s/%s' % (name, d)
    for d, val in readings['D']['real'].items():
        if val is not None:
            n += 1
            ids['R%d' % n] = 'real/%s' % d
    readings['S'] = static_readings([sim for _, sim in sims], real)
    for k in readings['S']:
        n += 1
        ids['R%d' % n] = 'static/%s' % k
    readings['reading_ids'] = ids
    with open(a.out, 'w', encoding='utf-8') as fh:
        json.dump(readings, fh, ensure_ascii=False, indent=1)
    print('readings ->', a.out)
    print(json.dumps({'reading_ids': ids}, ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())