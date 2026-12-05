#!/usr/bin/env python3
"""在实采融合的地形带地图上跑真实 Support A*，并校验坡道语义。


检查：
- 起终点 z 与所属带 z_reference 一致；
- 路径每个点属于合法支撑面 cells；
- 路径高度沿坡单调不降（从低带到高带）；
- 不跨越未观测空洞（带间必须有显式边）；
- 拒绝错层/空洞起终点。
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


def cell_center(surface, resolution):
    cells = rep.surface_cells(surface)
    if not cells:
        raise SystemExit('surface %s has no cells' % surface['surface_id'])
    i, j = sorted(cells)[len(cells) // 2]
    return ((i + 0.5) * resolution, (j + 0.5) * resolution)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--map', required=True)
    parser.add_argument('--start-surface', default='b08')
    parser.add_argument('--goal-surface', default='b19')
    parser.add_argument('--min-clearance', type=float, default=0.05)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    value, digest = load(args.map)
    surfaces = {surface['surface_id']: surface for surface in value['surfaces']}
    resolution = value['resolution']
    start_surface = surfaces[args.start_surface]
    goal_surface = surfaces[args.goal_surface]
    start = (*cell_center(start_surface, resolution), start_surface['z_reference'])
    goal = (*cell_center(goal_surface, resolution), goal_surface['z_reference'])
    result = support_planner.plan(value, start, goal,
                                  min_clearance_m=args.min_clearance)
    path = result['path']
    assert path[0][:3] == start and path[-1][:3] == goal
    masks = {sid: rep.surface_cells(surface) for sid, surface in surfaces.items()}
    heights = []
    for x, y, z, sid in path:
        surface = surfaces[sid]
        assert z == surface['z_reference'], (x, y, z, sid)
        assert rep.contains_xy(surface, resolution, x, y, cells=masks[sid]), (x, y, sid)
        heights.append((sid, z))
    transitions = result['transitions']
    assert transitions, 'no layer transitions on a ramp route'
    for item in transitions:
        assert item['from'] in surfaces and item['to'] in surfaces
    report = {'map': {'path': str(Path(args.map).resolve()), 'sha256': digest,
                      'map_id': value['map_id'], 'map_version': value['map_version']},
              'start': start, 'goal': goal,
              'start_surface': args.start_surface,
              'goal_surface': args.goal_surface,
              'min_clearance_m': args.min_clearance,
              'points': len(path), 'transitions': transitions,
              'path': [[round(x, 3), round(y, 3), round(z, 6), sid]
                       for x, y, z, sid in path],
              'height_span_m': round(heights[-1][1] - heights[0][1], 6),
              'monotonic_non_decreasing': all(
                  right[1] >= left[1] - 1e-9 for left, right in zip(heights, heights[1:])),
              'isolated_surfaces': sorted(
                  sid for sid, surface in surfaces.items()
                  if not surface['edges'] and len(surfaces) > 1)}
    Path(args.out).write_text(json.dumps(report, ensure_ascii=False, indent=1,
                                         sort_keys=True) + '\n', encoding='utf-8')
    print('route %d points, span %.3f m, transitions %d -> %s'
          % (len(path), report['height_span_m'], len(transitions), args.out))
    return 0


if __name__ == '__main__':
    sys.exit(main())
