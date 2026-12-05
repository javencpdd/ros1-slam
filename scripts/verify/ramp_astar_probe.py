#!/usr/bin/env python3
"""在实采融合的坡道支撑图上跑真实 Support A*，并出正控 + 跨层/越界负控。

正控判据（逐点、可判伪）：
  · 每个路径点的 z 等于所属面 z_reference；
  · 每个路径点落在该面真实 cells 内；
  · 段序列从起始面连续走到目标面（相邻转层，不跳段）。
负控：起终点跨层 / 越界一律 E_PLAN_GOAL_INVALID。
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'navigation/algorithms/planning/global/lite3_global_planning'))
sys.path.insert(0, str(ROOT / 'ws/src/80_algorithm/v8_algorithm/representation'))
import support_planner  # noqa: E402
import support_map as rep  # noqa: E402


def load(path):
    body = Path(path).read_bytes()
    return json.loads(body), hashlib.sha256(body).hexdigest()


def centre(surface, resolution):
    cells = sorted(rep.surface_cells(surface))
    if not cells:
        raise SystemExit('surface %s has no cells' % surface['surface_id'])
    i, j = cells[len(cells) // 2]
    return ((i + 0.5) * resolution, (j + 0.5) * resolution, surface['z_reference'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--map', required=True)
    parser.add_argument('--start-surface', default='b05')
    parser.add_argument('--goal-surface', default='b19')
    parser.add_argument('--min-clearance', type=float, default=0.05)
    parser.add_argument('--out', required=True)
    parser.add_argument('--negatives-out', required=True)
    args = parser.parse_args()

    value, digest = load(args.map)
    resolution = value['resolution']
    by_id = {s['surface_id']: s for s in value['surfaces']}
    start_surface = by_id[args.start_surface]
    goal_surface = by_id[args.goal_surface]
    start = centre(start_surface, resolution)
    goal = centre(goal_surface, resolution)

    result = support_planner.plan(value, start, goal, min_clearance_m=args.min_clearance)
    path = result['path']
    checks = []
    for x, y, z, sid in path:
        surface = by_id[sid]
        checks.append({'sid': sid,
                       'z_ok': abs(z - surface['z_reference']) < 1e-9,
                       'in_cells': rep.contains_xy(surface, resolution, x, y)})
    sequence = [c['sid'] for c in checks]
    contiguous = all(
        abs(int(sequence[i][1:]) - int(sequence[i + 1][1:])) <= 1
        for i in range(len(sequence) - 1))
    report = {
        'map': {'path': args.map, 'sha256': digest,
                'map_id': value['map_id'], 'map_version': value['map_version'],
                'surfaces': len(value['surfaces']),
                'source_uri': (value.get('source') or {}).get('uri'),
                'source_sha256': (value.get('source') or {}).get('sha256')},
        'start': [round(v, 4) for v in start],
        'goal': [round(v, 4) for v in goal],
        'min_clearance_m': args.min_clearance,
        'points': len(path),
        'transitions': result['transitions'],
        'height_span_m': round(goal[2] - start[2], 6),
        'all_z_match': all(c['z_ok'] for c in checks),
        'all_in_cells': all(c['in_cells'] for c in checks),
        'sequence_contiguous': contiguous,
        'surface_sequence': sequence,
        'path': [[round(x, 3), round(y, 3), round(z, 6), sid] for x, y, z, sid in path],
    }
    Path(args.out).write_text(json.dumps(report, ensure_ascii=False, indent=1, sort_keys=True)
                              + '\n', encoding='utf-8')

    cases = {
        'start_cross_layer_+0.30': ((start[0], start[1], start[2] + 0.30), goal),
        'goal_cross_layer_+0.25': (start, (goal[0], goal[1], goal[2] + 0.25)),
        'start_outside_cells': ((-20.0, -20.0, start[2]), goal),
        'goal_outside_cells': (start, (20.0, 20.0, goal[2])),
    }
    negatives = {}
    for name, (s, g) in cases.items():
        try:
            support_planner.plan(value, s, g, min_clearance_m=args.min_clearance)
            negatives[name] = {'ok': True, 'error': None}
        except support_planner.PlannerError as error:
            negatives[name] = {'ok': False, 'error': error.code,
                               'detail': str(error.detail)[:100]}
    Path(args.negatives_out).write_text(
        json.dumps(negatives, ensure_ascii=False, indent=1, sort_keys=True) + '\n',
        encoding='utf-8')
    print('route %d points span %.4f transitions %d z_ok %s cells_ok %s contiguous %s'
          % (len(path), report['height_span_m'], len(result['transitions']),
             report['all_z_match'], report['all_in_cells'], contiguous))
    return 0


if __name__ == '__main__':
    sys.exit(main())
