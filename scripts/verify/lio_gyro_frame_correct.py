#!/usr/bin/env python3
"""lio_gyro_frame_correct.py — T-47 陀螺比较的坐标口径订正（纯离线，只读）。

问题：/livox/imu 由 Gazebo IMU 插件在 `rslidar` 帧发布，而 `base_link→rslidar`
存在 rpy(0, +pitch, 0)（URDF lidar_pitch_deg=15°）。T-47 直接拿插件 z 分量与
GT（base_link 体轴）比较 ⇒ 少 cos(15°)，呈 −3.2% 假尺度差。

本脚本：
  1. 从 URDF 取 pitch，并以数据（q_gt^{-1}⊗q_imu 的均值）复核方向与角度；
  2. 把发布陀螺旋转到 base_link 帧（v_base = Ry(+pitch) · v_rslidar），
     按原生时间戳积分，与 GT yaw 变化比较 —— 新旧口径并列；
  3. 用合成已知旋转做正反控：正确方向恢复 [0,0,ω]，反向会引入 2·pitch 误差。

用法：
  python3 scripts/verify/lio_gyro_frame_correct.py \
      --sim-dir <run1> --sim-dir <run2> --out <gyro_frame_readings.json>
  python3 scripts/verify/lio_gyro_frame_correct.py --selftest
"""
import argparse
import json
import math
import os
import re
import sys

import numpy as np

URDF = os.path.join('subprojects/simulation/ws/src/gazebo_sim/assets/robots/lite3/urdf/lite3_planar.urdf.xacro')


def qmul(a, b):
    x1, y1, z1, w1 = a
    x2, y2, z2, w2 = b
    return np.array([w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
                     w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
                     w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2,
                     w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2])


def qconj(q):
    return np.array([-q[0], -q[1], -q[2], q[3]])


def quat_angle_axis(q):
    q = q / (np.linalg.norm(q) + 1e-12)
    if q[3] < 0:
        q = -q
    ang = 2.0 * math.atan2(float(np.linalg.norm(q[:3])), float(q[3]))
    axis = q[:3] / (np.linalg.norm(q[:3]) + 1e-12)
    return math.degrees(ang), axis


def Ry(deg):
    t = math.radians(deg)
    return np.array([[math.cos(t), 0.0, math.sin(t)],
                     [0.0, 1.0, 0.0],
                     [-math.sin(t), 0.0, math.cos(t)]])


def yaw_from_q(q):
    x, y, z, w = q
    return math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))


def load_jsonl(path):
    out = []
    with open(path, encoding='utf-8', errors='replace') as fh:
        for line in fh:
            line = line.strip()
            if line:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    pass
    return out


def urdf_pitch(root):
    path = os.path.join(root, URDF)
    txt = open(path, encoding='utf-8').read()
    prop = re.search(r'lidar_pitch_deg"\s+value="([\d.]+)"', txt)
    block = re.search(r'<joint name="base_to_rslidar".*?</joint>', txt, re.S)
    origin = re.search(r'<origin xyz="([^"]+)" rpy="([^"]+)"', block.group(0)) if block else None
    return {'source': URDF,
            'lidar_pitch_deg': float(prop.group(1)) if prop else None,
            'joint_origin_xyz': origin.group(1).split() if origin else None,
            'joint_origin_rpy_expr': origin.group(2) if origin else None}


def sim_series(sim_dir):
    imu = sorted(load_jsonl(os.path.join(sim_dir, 'imu.jsonl')), key=lambda r: r['stamp'])
    gt = sorted(load_jsonl(os.path.join(sim_dir, 'gt.jsonl')), key=lambda r: r['stamp'])
    cmd = load_jsonl(os.path.join(sim_dir, 'cmd.jsonl'))
    wall = np.array([r['wall'] for r in imu])
    stamp = np.array([r['stamp'] for r in imu])
    turn = [r for r in cmd if r.get('phase') == 'turn']
    lo = float(np.interp(turn[0]['wall'], wall, stamp)) if turn else None
    hi = float(np.interp(turn[-1]['wall'], wall, stamp)) if turn else None
    return {'imu': imu, 'gt': gt, 'turn': (lo, hi)}


def mount_from_data(imu, gt):
    tg = np.array([r['stamp'] for r in gt])
    qmats = []
    for r in imu:
        i = int(np.argmin(np.abs(tg - r['stamp'])))
        if abs(tg[i] - r['stamp']) > 0.01:
            continue
        qm = qmul(qconj(np.array(gt[i]['q'])), np.array(r['q']))
        qmats.append(qm)
    if not qmats:
        return None
    qm = np.mean(np.array(qmats), axis=0)
    qm /= np.linalg.norm(qm)
    ang, axis = quat_angle_axis(qm)
    return {'q': [round(float(v), 6) for v in qm], 'angle_deg': round(ang, 3),
            'axis': [round(float(v), 4) for v in axis], 'n': len(qmats)}


def gyro_compare(sim, pitch_deg):
    imu, gt, (lo, hi) = sim['imu'], sim['gt'], sim['turn']
    if lo is None:
        return None
    sel = [r for r in imu if lo <= r['stamp'] <= hi]
    t = np.array([r['stamp'] for r in sel])
    w = np.array([r['gyro'] for r in sel])
    R = Ry(pitch_deg)
    wb = w @ R.T                      # v_base = Ry(pitch) · v_rslidar
    # GT yaw：unwrap 后在原生窗边界插值（避免 50 Hz 边界量化误差）
    tg = np.array([r['stamp'] for r in gt])
    yaw = np.unwrap([yaw_from_q(r['q']) for r in gt])
    gt_dyaw = float(np.interp(hi, tg, yaw) - np.interp(lo, tg, yaw))
    def integ(comp, tt):
        return float(np.trapz(comp, tt))
    old_int = integ(w[:, 2], t)          # rslidar z（旧口径）
    new_int = integ(wb[:, 2], t)         # base z（新口径）
    # 内部窗（去两端各 0.5 s，仅稳态段）
    mi = (t >= lo + 0.5) & (t <= hi - 0.5)
    ti = t[mi]
    gt_dyaw_i = float(np.interp(ti[-1], tg, yaw) - np.interp(ti[0], tg, yaw)) if len(ti) > 1 else 0.0
    old_i = integ(w[mi, 2], ti)
    new_i = integ(wb[mi, 2], ti)
    return {
        'window': [round(lo, 3), round(hi, 3)], 'n': int(len(t)),
        'gt_dyaw_deg': round(math.degrees(gt_dyaw), 4),
        'old_rslidar_z': {
            'mean_rps': round(float(w[:, 2].mean()), 4),
            'int_deg': round(math.degrees(old_int), 4),
            'residual_pct': round((old_int / gt_dyaw - 1.0) * 100.0, 3) if gt_dyaw else None,
        },
        'new_base': {
            'mean_rps': round(float(wb[:, 2].mean()), 4),
            'int_deg': round(math.degrees(new_int), 4),
            'residual_pct': round((new_int / gt_dyaw - 1.0) * 100.0, 3) if gt_dyaw else None,
            'mean_x_rps': round(float(wb[:, 0].mean()), 5),
            'mean_y_rps': round(float(wb[:, 1].mean()), 5),
        },
        'interior': {
            'window': [round(float(ti[0]), 3), round(float(ti[-1]), 3)] if len(ti) > 1 else None,
            'gt_dyaw_deg': round(math.degrees(gt_dyaw_i), 4),
            'old_residual_pct': round((old_i / gt_dyaw_i - 1.0) * 100.0, 3) if gt_dyaw_i else None,
            'new_residual_pct': round((new_i / gt_dyaw_i - 1.0) * 100.0, 3) if gt_dyaw_i else None,
        },
        'published_rslidar_mean': [round(float(v), 4) for v in w.mean(axis=0)],
    }


def selftest():
    ok = True
    pitch = 15.0
    w = np.array([0.0, 0.0, 0.6])   # base 纯 yaw
    w_rs = Ry(-pitch) @ w            # 投影到 rslidar
    back = Ry(pitch) @ w_rs
    good = np.allclose(back, w, atol=1e-12)
    wrong = Ry(-pitch) @ w_rs        # 反方向
    err = math.degrees(math.acos(np.clip(np.dot(back, wrong) / (np.linalg.norm(back) * np.linalg.norm(wrong)), -1, 1)))
    c1 = good and abs(back[0]) < 1e-12 and abs(back[2] - 0.6) < 1e-12
    c2 = err > 2 * pitch - 1e-6
    print('[%s] 正方向恢复 base=[%.6f %.6f %.6f]' % ('PASS' if c1 else 'FAIL', *back))
    print('[%s] 反方向误差 %.3f° (>2·pitch)' % ('PASS' if c2 else 'FAIL', err))
    # 四元数安装角正控
    q = [0.0, math.sin(math.radians(pitch) / 2), 0.0, math.cos(math.radians(pitch) / 2)]
    ang, axis = quat_angle_axis(np.array(q))
    c3 = abs(ang - pitch) < 1e-6 and abs(abs(axis[1]) - 1.0) < 1e-9
    print('[%s] quat_angle_axis 正控 %.3f° axis=%s' % ('PASS' if c3 else 'FAIL', ang, np.round(axis, 6)))
    ok = ok and c1 and c2 and c3
    print('SELFTEST', 'PASS' if ok else 'FAIL')
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--sim-dir', action='append', default=[])
    ap.add_argument('--out')
    ap.add_argument('--selftest', action='store_true')
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.sim_dir or not a.out:
        ap.error('需要 --sim-dir（可多次）与 --out')
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    urdf = urdf_pitch(root)
    pitch = urdf['lidar_pitch_deg']
    res = {'urdf': urdf, 'runs': {}}
    for sd in a.sim_dir:
        name = os.path.basename(os.path.normpath(sd))
        sim = sim_series(sd)
        mount = mount_from_data(sim['imu'], sim['gt'])
        res['runs'][name] = {'mount_from_data': mount,
                             'compare': gyro_compare(sim, pitch)}
        if mount:
            res['runs'][name]['mount_vs_urdf_deg'] = round(
                mount['angle_deg'] - pitch, 3)
    with open(a.out, 'w', encoding='utf-8') as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1)
    print('readings ->', a.out)
    print(json.dumps({k: {'old': v['compare']['old_rslidar_z']['residual_pct'],
                          'new': v['compare']['new_base']['residual_pct'],
                          'mount_deg': v['mount_from_data']['angle_deg'] if v['mount_from_data'] else None}
                      for k, v in res['runs'].items()}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())