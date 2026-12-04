#!/usr/bin/env python3
"""同一份原始 Odom 上复算生产/仿真两种 T2，隔离标定差异与 LIO 随机漂移。

输入是 `m2_est_chain_probe.py` 留存的 raw JSONL（逐帧 est/gt/odom）与主 JSON
（T1 现场值）。对每一对 est/gt/odom 分别计算：

    est_profile = T1 ∘ Odom ∘ T2_profile

两个 profile 共用同一个 T1、同一帧 Odom、同一个 GT，所以逐帧差值
`est_prod - est_sim` 只来自 T2；该差值的离散度是 LIO 姿态变化造成的投影，
不是外参差异。各 profile 自己的误差均值差就是标定常量的贡献。

本脚本只读证据，不接运动链，不写任何判据阈值。
"""
import argparse
import hashlib
import json
import math
import os
import platform
import socket
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FRAMEWORK = ROOT / 'navigation/platform/nav_platform/framework'
sys.path.insert(0, str(FRAMEWORK))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import extrinsics as ex  # noqa: E402
import pose_contract as pc  # noqa: E402
from m2_est_chain_probe import (  # noqa: E402
    matmul, pose_to_matrix, stats, transform_point,
)

SCHEMA = 'm2_extrinsic_ab/1'
SIM_MARK = 'sim_zero_body'


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def rot_rpy_deg(roll, pitch, yaw):
    r, p, y = [math.radians(float(v)) for v in (roll, pitch, yaw)]
    cr, sr = math.cos(r), math.sin(r)
    cp, sp = math.cos(p), math.sin(p)
    cy, sy = math.cos(y), math.sin(y)
    return [
        [cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr],
        [sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr],
        [-sp, cp * sr, cp * cr],
    ]


def matrix_from_xyz_rpy_deg(xyz, rpy_deg):
    rot = rot_rpy_deg(*rpy_deg)
    matrix = [[0.0] * 4 for _ in range(4)]
    for row in range(3):
        for col in range(3):
            matrix[row][col] = rot[row][col]
        matrix[row][3] = float(xyz[row])
    matrix[3][3] = 1.0
    return matrix


def t1_from_probe(probe):
    edge = (probe.get('tf_chain') or {}).get('map->camera_init')
    if not isinstance(edge, dict) or 'xyz' not in edge or 'rpy_deg' not in edge:
        raise ValueError('probe lacks map->camera_init xyz/rpy_deg')
    return matrix_from_xyz_rpy_deg(edge['xyz'], edge['rpy_deg'])


def t2_matrices(document):
    if document.get('schema_version') != 1:
        raise ValueError('extrinsics schema_version %r is not the v1 baseline'
                         % document.get('schema_version'))
    base = document['base_from_sensor']
    body = document['body_from_sensor']
    production = pc.body_to_base_from_pair(base['xyz'], base['rpy'],
                                           body['xyz'], body['rpy'])
    sim_zero = pc.body_to_base_from_pair(base['xyz'], base['rpy'],
                                         [0.0, 0.0, 0.0], [0.0, 0.0, 0.0])
    return {
        'production': production,
        SIM_MARK: sim_zero,
    }


def load_raw(path):
    odom, gt, est, pairs = {}, {}, {}, []
    with open(path, 'r', encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            kind = row.get('kind')
            if kind == 'odom':
                odom[row['stamp']] = row
            elif kind == 'gt':
                gt[row['stamp']] = row
            elif kind == 'est':
                est[row['stamp']] = row['pos']
            elif kind == 'pair' and row.get('odom_stamp') is not None:
                pairs.append(row)
    return odom, gt, est, pairs


def ab(probe, odom, gt, pairs, t2s, est):
    t1 = t1_from_probe(probe)
    errors = {name: {'dx': [], 'dy': [], 'dz': [], 'dxy': [], 'norm': []}
              for name in t2s}
    deltas = {'dx': [], 'dy': [], 'dz': [], 'norm': []}
    invariant = []
    matched = 0
    names = list(t2s)
    for pair in pairs:
        odom_row = odom.get(pair['odom_stamp'])
        gt_row = gt.get(pair['gt_stamp'])
        if odom_row is None or gt_row is None:
            continue
        matched += 1
        odom_matrix = pose_to_matrix(odom_row['pos'], odom_row['quat'])
        predicted = {}
        for name, t2 in t2s.items():
            matrix = matmul(matmul(t1, odom_matrix), pose_to_matrix(t2[:3], t2[3:]))
            predicted[name] = transform_point(matrix, (0.0, 0.0, 0.0))
            err = [predicted[name][i] - float(gt_row['pos'][i]) for i in range(3)]
            bucket = errors[name]
            bucket['dx'].append(err[0])
            bucket['dy'].append(err[1])
            bucket['dz'].append(err[2])
            bucket['dxy'].append(math.hypot(err[0], err[1]))
            bucket['norm'].append(math.sqrt(sum(v * v for v in err)))
        delta = [predicted[names[0]][i] - predicted[names[1]][i] for i in range(3)]
        deltas['dx'].append(delta[0])
        deltas['dy'].append(delta[1])
        deltas['dz'].append(delta[2])
        deltas['norm'].append(math.sqrt(sum(v * v for v in delta)))
        invariant.append((pair['est_stamp'], predicted[names[0]]))
    residual = []
    for stamp, predicted in invariant:
        if stamp in est:
            residual.append(math.sqrt(sum((est[stamp][i] - predicted[i]) ** 2
                                          for i in range(3))))
    report = {
        'schema': SCHEMA,
        'profiles': {
            name: {'t2_body_to_base_xyz': list(t2[:3]),
                   't2_body_to_base_rpy': list(pc.rpy_from_quat(t2[3:]))}
            for name, t2 in t2s.items()
        },
        'pairs': {'input': len(pairs), 'matched': matched},
        'per_profile_error': {
            name: {axis: stats(values) for axis, values in bucket.items()}
            for name, bucket in errors.items()
        },
        'paired_delta_first_minus_second': {
            'first': names[0], 'second': names[1],
            'axes': {axis: stats(values) for axis, values in deltas.items()},
        },
        'invariant_against_first_profile': {
            'n': len(residual),
            'resid_norm_max': round(max(residual, default=0.0), 6),
            'resid_norm_mean': round(sum(residual) / len(residual), 6) if residual else None,
        },
    }
    if matched == 0:
        report['verdict'] = 'INVALID'
        report['reason'] = 'no paired est/gt/odom rows'
    elif not residual:
        report['verdict'] = 'INVALID'
        report['reason'] = 'raw file lacks est rows for paired stamps'
    elif max(residual) > 1e-3:
        report['verdict'] = 'FAIL'
        report['reason'] = 'recomputed first profile disagrees with measured EST'
    else:
        report['verdict'] = 'PASS'
    return report


def identity(args, probe_path, raw_path):
    return {
        'script': os.path.abspath(__file__),
        'script_sha256': sha256_file(__file__),
        'argv': list(sys.argv),
        'cwd': os.getcwd(),
        'host': socket.gethostname(),
        'user': os.environ.get('USER', ''),
        'python': sys.version.split()[0],
        'platform': platform.platform(),
        'probe': os.path.abspath(probe_path),
        'probe_sha256': sha256_file(probe_path),
        'raw': os.path.abspath(raw_path),
        'raw_sha256': sha256_file(raw_path),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--probe', required=True)
    parser.add_argument('--raw', required=True)
    parser.add_argument('--extrinsics', required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    with open(args.probe, 'r', encoding='utf-8') as stream:
        probe = json.load(stream)
    with open(args.extrinsics, 'r', encoding='utf-8') as stream:
        document = json.load(stream)
    odom, gt, est, pairs = load_raw(args.raw)
    report = ab(probe, odom, gt, pairs, t2_matrices(document), est)
    report['identities'] = {
        'ab': identity(args, args.probe, args.raw),
        'probe': probe.get('identity'),
    }
    report['inputs'] = {
        'probe_sha256': sha256_file(args.probe),
        'raw_sha256': sha256_file(args.raw),
        'extrinsics': os.path.abspath(args.extrinsics),
        'extrinsics_sha256': sha256_file(args.extrinsics),
        'calibration_id': document['calibration_id'],
    }
    rendered = json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False)
    with open(args.out, 'w', encoding='utf-8') as stream:
        stream.write(rendered + '\n')
    print(rendered)


if __name__ == '__main__':
    main()
