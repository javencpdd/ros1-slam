#!/usr/bin/env python3
"""R3-02 归因探针：平地跟踪时轨迹/命令是否产生 z 爬升。

背景：`test_execution.ExecutionTests` 的 3 ERROR + 多处 FAIL 报
`E_LOCAL_SUPPORT: start requires a matching z support | z=0.0073 z_tol=1e-06`。
本探针只观测、不判定，用来区分"测试夹具漂移"与"跟踪器真的往 z 爬"。
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LOCAL = ROOT / 'navigation/algorithms/planning/local/spatial/local_native'
sys.path.insert(0, str(LOCAL))
sys.path.insert(0, str(LOCAL / 'tests'))

import local_native as native  # noqa: E402
sys.path.insert(0, str(ROOT / 'navigation/algorithms/common/geometry'))
import support_map as rep  # noqa: E402


def fixture_map():
    """直接用测试模块的 flat()/layers()，保证与失败用例同构。"""
    from test_local_native import flat, layers
    return {'flat': flat(), 'layers': layers()}


def flat_map():
    """与 test_execution.flat() 同构的平地地图（保留作对照）。"""
    return {
        'schema_version': 3, 'map_id': 'probe_flat', 'map_version': 1,
        'frame': 'map', 'kind': 'support_map', 'resolution': 0.1,
        'origin': [-2.0, -2.0, 0.0],
        'extent': {'width': 40, 'height': 40},
        'cell_states': ['free', 'occupied', 'unknown'],
        'unknown_policy': 'unknown_not_traversable',
        'multiple_surfaces_per_xy': False,
        'source': {'uri': 'probe://flat', 'sha256': '0' * 64},
        'surfaces': [{
            'surface_id': 's0', 'z_reference': 0.0, 'thickness_m': 0.05,
            'representation': 'elevation_grid', 'traversability': 'supported',
            'clearance_min_m': 0.05, 'data_uri': 'probe://flat',
            'footprint': {'min_x': -2.0, 'min_y': -2.0, 'max_x': 2.0, 'max_y': 2.0},
            'cells': {'encoding': 'rle',
                      'runs': rep.encode_cells(
                          {(i, j) for i in range(-20, 20) for j in range(-20, 20)})},
            'edges': [],
        }],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ticks', type=int, default=400)
    parser.add_argument('--scenario', choices=('flat', 'step'), default='flat')
    parser.add_argument('--out', default='')
    args = parser.parse_args()

    maps = fixture_map()
    if args.scenario == 'step':
        from dataclasses import replace
        value = maps['layers']
        config = replace(native.Config(), tick_s=1.2, validity_s=2.0)
        start, goal = (-0.4, 0.0, 0.0), (0.6, 0.0, 0.15)
        obstacles = []
    else:
        value = maps['flat']
        config = native.Config()
        start, goal = (0.0, 0.0, 0.0), (1.2, 0.0, 0.0)
        obstacles = [{'min': [0.6, 0.8, -0.05], 'max': [1.0, 1.2, 0.8],
                      'velocity': [0.0, -0.4, 0.0]}]
    actual, command, active = start, (0.0, 0.0, 0.0), None
    samples = []
    failure = None
    for tick in range(args.ticks):
        stamp = tick * 0.01
        if tick % 5 == 0:
            if active is None:
                try:
                    active = native.plan(value, actual, goal, obstacles,
                                         now=stamp, config=config)
                except native.LocalError as error:
                    failure = {'tick': tick, 'z': round(actual[2], 6),
                               'error': error.code, 'detail': str(error.detail)[:120]}
                    break
            out = native.track_segment(value, active, actual, stamp, obstacles,
                                       config, previous_velocity=command)
            command = out['velocity']
            if out['complete'] or out['reason'].startswith('E_LOCAL_'):
                active = None
        actual = tuple(actual[i] + 0.01 * command[i] for i in range(3))
        if tick % 25 == 0:
            samples.append({'tick': tick, 'x': round(actual[0], 4),
                            'z': round(actual[2], 6), 'vz': round(command[2], 6)})
    report = {'config': {'support_tol_m': config.support_tol_m,
                         'support_assoc_tol_m': config.support_assoc_tol_m},
              'samples': samples, 'failure': failure,
              'final_z': round(actual[2], 6)}
    text = json.dumps(report, ensure_ascii=False, indent=1)
    if args.out:
        Path(args.out).write_text(text + '\n', encoding='utf-8')
    print(text)
    return 0


if __name__ == '__main__':
    sys.exit(main())
