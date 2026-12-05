#!/usr/bin/env python3
"""真实采集多层地图的同 XY 查询与支撑关联验证（只读）。

输入：support_map JSON（须含真实 cells）。输出：层清单、clearance_profile、
不同 point_z 的 support_diagnosis，以及地图/来源身份。
不判断机器人可通行；通行评估归 R3-05。
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for entry in ('ws/src/80_algorithm/v8_algorithm/representation',
              'navigation/maps/navigation_maps_service',
              'navigation/algorithms/common/geometry',
              'navigation/interfaces'):
    sys.path.insert(0, str(ROOT / entry))

import map_service as svc  # noqa: E402
import support_map as rep  # noqa: E402


def build_report(map_path, x, y, point_zs, tolerance):
    value = json.loads(Path(map_path).read_text(encoding='utf-8'))
    service = svc.MapService(value['map_id'])
    version = service.publish(value)
    profile = service.clearance_profile(x, y)
    layers = service.query(x, y, profile[0][0])['layers'] if profile else []
    rows = []
    for point_z in point_zs:
        diagnosis = rep.support_diagnosis(
            [{'surface_id': layer['surface_id'], 'z_reference': layer['z']}
             for layer in layers], point_z, tolerance=tolerance)
        rows.append({'point_z': point_z, 'diagnosis': diagnosis})
    return {'asset_kind': value.get('source', {}).get('uri', '').split('?')[0],
            'map': {'map_id': value['map_id'], 'map_version': version,
                    'frame': value.get('frame'),
                    'content_digest': service.history[-1][1],
                    'source_sha256': (value.get('source') or {}).get('sha256')},
            'surface_count': len(value.get('surfaces', [])),
            'xy': [x, y],
            'clearance_profile': [[z, clearance] for z, clearance in profile],
            'layers': layers,
            'queries': rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('map_json')
    parser.add_argument('--x', type=float, default=0.0)
    parser.add_argument('--y', type=float, default=-1.0)
    parser.add_argument('--z', type=float, action='append')
    parser.add_argument('--tolerance', type=float, default=0.05)
    parser.add_argument('--out', default='')
    args = parser.parse_args()
    report = build_report(args.map_json, args.x, args.y,
                          args.z or [0.2, 0.6], args.tolerance)
    text = json.dumps(report, ensure_ascii=False, indent=1, sort_keys=True)
    if args.out:
        Path(args.out).write_text(text + '\n', encoding='utf-8')
    print(text)
    return 0


if __name__ == '__main__':
    sys.exit(main())
