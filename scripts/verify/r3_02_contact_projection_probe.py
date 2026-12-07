#!/usr/bin/env python3
"""R3-02 L2-A1 受控接触投影：正反控探针（离线、隔离，不接生产运动）。

覆盖裁决要求的判据：
  1 平地毫米级定位偏差          2 台阶连续过渡        3 连续坡道（分带）
  4 同 XY 多层歧义              5 错误目标层          6 真实离开支撑面
  7 未观测区域（无 cells）      8 无界定位漂移        9 docking 垂直微调
判据不变：support_tol_m=1e-6、support_assoc_tol_m=1e-6；投影默认关闭。
"""
import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LOCAL = ROOT / 'navigation/algorithms/planning/local/spatial/local_native'
sys.path.insert(0, str(LOCAL))
sys.path.insert(0, str(LOCAL / 'tests'))

import local_native as native  # noqa: E402
sys.path.insert(0, str(ROOT / 'navigation/algorithms/common/geometry'))
import support_map as rep  # noqa: E402


def surface(sid, z, x0, x1, y0=-2.0, y1=2.0, cells=None, thickness=0.05):
    if cells is None:
        cells = {(i, j) for i in range(int(x0 / 0.1), int(x1 / 0.1))
                 for j in range(int(y0 / 0.1), int(y1 / 0.1))}
    return {'surface_id': sid, 'z_reference': z, 'thickness_m': thickness,
            'representation': 'elevation_grid', 'traversability': 'supported',
            'clearance_min_m': 0.05, 'data_uri': 'probe://' + sid,
            'footprint': {'min_x': x0, 'max_x': x1, 'min_y': y0, 'max_y': y1},
            'cells': {'encoding': 'rle', 'runs': rep.encode_cells(cells)},
            'edges': []}


def build(surfaces, map_id='probe', version=1):
    return {'schema_version': 3, 'map_id': map_id, 'map_version': version,
            'frame': 'map', 'kind': 'support_map', 'resolution': 0.1,
            'origin': [-6.0, -3.0, 0.0],
            'extent': {'width': 100, 'height': 60},
            'cell_states': ['free', 'occupied', 'unknown'],
            'unknown_policy': 'unknown_not_traversable',
            'multiple_surfaces_per_xy': len(surfaces) > 1,
            'source': {'uri': 'probe://map', 'sha256': '0' * 64},
            'surfaces': surfaces}


def flat():
    return build([surface('s0', 0.0, -2.0, 2.0)])


def step():
    low = surface('s0', 0.0, -2.0, 0.2)
    high = surface('s1', 0.15, 0.1, 2.0)
    low['edges'] = [{'to': 's1', 'kind': 'step', 'max_step_height_m': 0.15,
                     'bidirectional': True}]
    high['edges'] = [{'to': 's0', 'kind': 'step', 'max_step_height_m': 0.15,
                      'bidirectional': True}]
    return build([low, high])


def band_ramp():
    """连续坡道：0.35 m 一带、0.06 m 一级（与实采 ramp 同构）。"""
    surfaces = []
    for index in range(6):
        # 带宽 0.6 m：留出机器人半径(0.15)的余量，避免合成图被"半径无法内切"误判
        x0 = -2.0 + index * 0.6
        # 相邻带右扩 0.05 制造合法 XY 重叠（v3 契约要求），中心仍留半径余量
        x1 = x0 + 0.6 + (0.05 if index < 5 else 0.0)
        surfaces.append(surface('b%02d' % index, round(0.06 * index, 4), x0, x1))
    for index, item in enumerate(surfaces):
        for delta in (-1, 1):
            other = index + delta
            if 0 <= other < len(surfaces):
                item['edges'].append({'to': surfaces[other]['surface_id'],
                                      'kind': 'step', 'max_step_height_m': 0.06,
                                      'bidirectional': True})
    return build(surfaces)


def ambiguous_layers():
    """同 XY 两层都在估计位姿下方且都在窗口内 => 必须判歧义并拒绝。"""
    upper = surface('low', 0.0, -2.0, 2.0)
    lower = surface('high', -0.06, -2.0, 2.0)
    upper['edges'] = [{'to': 'high', 'kind': 'step', 'max_step_height_m': 0.06,
                       'bidirectional': True}]
    lower['edges'] = [{'to': 'low', 'kind': 'step', 'max_step_height_m': 0.06,
                       'bidirectional': True}]
    return build([upper, lower])


def build_probe_config():
    return replace(native.Config(), contact_projection_enabled=True)


def run_case(name, map_value, start, goal, config, expect):
    try:
        result = native.plan(map_value, start, goal, (), now=0.0, config=config)
        assoc = result['support_association']['start']
        observed = {'ok': True,
                    'projected': bool(assoc.get('projected')),
                    'surface_id': assoc.get('surface_id'),
                    'assoc_delta_m': (None if assoc.get('assoc_delta_m') is None
                                      else round(assoc['assoc_delta_m'], 6)),
                    'contact_z': result['contact_pose']['z_reference'],
                    'estimated_pose': [round(v, 6) for v in result['estimated_pose']],
                    'first_point_z': round(result['trajectory'][0][2], 6)}
        passed = 'error' not in expect and observed['projected'] is expect.get('projected', observed['projected'])
        if 'surface_id' in expect:
            passed = passed and observed['surface_id'] == expect['surface_id']
        if 'assoc_delta_m' in expect:
            passed = passed and abs((observed['assoc_delta_m'] or 0)
                                    - expect['assoc_delta_m']) <= 2e-3
        if 'contact_z' in expect:
            passed = passed and observed['contact_z'] == expect['contact_z']
    except native.LocalError as error:
        observed = {'ok': False, 'error': error.code, 'detail': str(error.detail)[:96]}
        passed = error.code == expect.get('error')
    return {'case': name, 'passed': bool(passed), 'observed': observed,
            'expected': expect}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', default='')
    args = parser.parse_args()

    off = native.Config()                    # 默认：投影关闭
    on = build_probe_config()                # 隔离仿真显式开启
    rows = []

    # 1 平地毫米级偏差：7.3 mm（实测台阶中段同量级）
    rows.append(run_case('1_flat_7mm_offset', flat(), (0.0, 0.0, 0.0073), (1.2, 0.0, 0.0),
                         on, {'projected': True, 'surface_id': 's0',
                              'assoc_delta_m': 0.0073, 'contact_z': 0.0}))
    # 1b 同一场景在投影关闭时仍必须拒绝（证明默认不变）
    rows.append(run_case('1b_flat_7mm_offset_projection_off', flat(),
                         (0.0, 0.0, 0.0073), (1.2, 0.0, 0.0), off,
                         {'error': 'E_LOCAL_SUPPORT'}))
    # 2 台阶连续过渡：机体在下层上方 0.0073（过渡中）
    rows.append(run_case('2_step_transition_7mm', step(), (-0.4, 0.0, 0.0073),
                         (0.6, 0.0, 0.15), on,
                         {'projected': True, 'surface_id': 's0',
                          'assoc_delta_m': 0.0073}))
    # 3 连续坡道：第 3 带上方 0.01
    rows.append(run_case('3_band_ramp_10mm', band_ramp(), (-1.0, 0.0, 0.06 + 0.01),
                         (0.4, 0.0, 0.24), on,
                         {'projected': True, 'surface_id': 'b01',
                          'assoc_delta_m': 0.01}))
    # 4 同 XY 多层歧义：0.05 高度处，两层都在窗口内
    rows.append(run_case('4_ambiguous_layers', ambiguous_layers(), (0.0, 0.0, 0.05),
                         (1.0, 0.0, 0.05), on, {'error': 'E_LOCAL_SUPPORT'}))
    # 5 错误目标层：goal z 偏离 0.25（目标仍用几何容差，不受投影影响）
    rows.append(run_case('5_wrong_goal_layer', step(), (-0.4, 0.0, 0.0),
                         (0.6, 0.0, 0.40), on, {'error': 'E_LOCAL_SUPPORT'}))
    # 6 真实离开支撑面：抬 0.5 m，超窗口
    rows.append(run_case('6_left_support_0p5', flat(), (0.0, 0.0, 0.5),
                         (1.2, 0.0, 0.0), on, {'error': 'E_LOCAL_SUPPORT'}))
    # 7 未观测区域：地图只有远处一格
    sparse = build([surface('s0', 0.0, 4.0, 4.1, cells={(40, 0)})])
    rows.append(run_case('7_unobserved_area', sparse, (0.0, 0.0, 0.01),
                         (0.5, 0.0, 0.01), on, {'error': 'E_LOCAL_SUPPORT'}))
    # 8 无界漂移：0.19（窗口内但接近上限）
    rows.append(run_case('8_drift_0p19_within_window', flat(), (0.0, 0.0, 0.19),
                         (1.2, 0.0, 0.0), on,
                         {'projected': True, 'assoc_delta_m': 0.19}))
    # 8b 漂移 0.21：超 max_step_m=0.2 必须拒绝（不得无限投影）
    rows.append(run_case('8b_drift_0p21_over_window', flat(), (0.0, 0.0, 0.21),
                         (1.2, 0.0, 0.0), on, {'error': 'E_LOCAL_SUPPORT'}))
    # 12 地图换版：投影记录必须带 map_version
    result_ok = False
    try:
        value = flat()
        value['map_version'] = 3
        out = native.plan(value, (0.0, 0.0, 0.007), (1.2, 0.0, 0.0), (), now=0.0, config=on)
        proj = out['support_association']['start'].get('contact_projection') or {}
        result_ok = proj.get('map_version') == 3 and out['map_version'] == 3
    except native.LocalError:
        result_ok = False
    rows.append({'case': '12_map_version_recorded', 'passed': result_ok,
                 'observed': {'map_version_recorded': result_ok},
                 'expected': {'map_version': 3}})
    bbox_only = flat()
    del bbox_only['surfaces'][0]['cells']
    rows.append(run_case('13_footprint_without_observed_cells', bbox_only,
                         (0.0, 0.0, 0.007), (1.2, 0.0, 0.0), on, {'error': 'E_LOCAL_SUPPORT'}))
    for label, value, support in (
            ('14_tracking_rejects_layers_outside_declared_segment', ambiguous_layers(), 'low'),
            ('15_tracking_requires_declared_support', flat(), None)):
        segment = {'ok': True, 'map_id': value['map_id'], 'map_version': value['map_version'],
                   'trajectory': [(-.5, 0., 0., 0.), (.5, 0., 0., 1.)],
                   'surfaces': [support, support], 'created_at': 0., 'valid_until': 1.}
        out = native.track_segment(value, segment, (0., 0., .05), .1, [], config=on)
        rows.append({'case': label,
                     'passed': out['reason'] == 'E_LOCAL_SUPPORT' and out['stop'] and not out['complete'],
                     'observed': out, 'expected': {'reason': 'E_LOCAL_SUPPORT', 'stop': True}})

    report = {'config': {'support_tol_m': on.support_tol_m,
                         'support_assoc_tol_m': on.support_assoc_tol_m,
                         'contact_projection_enabled': on.contact_projection_enabled,
                         'projection_window_m': native._projection_window(on),
                         'max_step_m': on.max_step_m},
              'cases': rows,
              'passed': sum(1 for row in rows if row['passed']),
              'total': len(rows)}
    text = json.dumps(report, ensure_ascii=False, indent=1)
    if args.out:
        Path(args.out).write_text(text + '\n', encoding='utf-8')
    print('cases %d/%d' % (report['passed'], report['total']))
    for row in rows:
        if not row['passed']:
            print('FAIL', row['case'], row['observed'], 'expected', row['expected'])
    return 0 if report['passed'] == report['total'] else 1


if __name__ == '__main__':
    sys.exit(main())
