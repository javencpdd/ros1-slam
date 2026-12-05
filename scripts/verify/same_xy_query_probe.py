#!/usr/bin/env python3
"""同 XY 异层查询探针：真实两层夹具 + MapService + support_diagnosis。

只读：不写地图、不登记。夹具是 `two_level_boxes` 契约资产（非采集数据），
报告里如实写 `asset_kind`，不冒充真实采集地图。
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

DEFAULT_MAP = ROOT / 'navigation/platform/nav_platform/contracts/fixtures/map_ml_two_surfaces.json'


def report(map_path, x, y, point_zs, tolerance):
    value = json.loads(Path(map_path).read_text(encoding='utf-8'))
    service = svc.MapService(value['map_id'])
    version = service.publish(value)
    profile = service.clearance_profile(x, y)
    exact = service.query(x, y, min(z for z, _ in profile))
    rows = []
    for point_z in point_zs:
        diagnosis = rep.support_diagnosis(
            [{'surface_id': layer['surface_id'], 'z_reference': layer['z']}
             for layer in exact['layers']], point_z, tolerance=tolerance)
        rows.append({'point_z': point_z, 'diagnosis': diagnosis})
    return {'asset_kind': 'contract_fixture',
            'map_path': str(Path(map_path).resolve()),
            'map': {'map_id': value['map_id'], 'map_version': version,
                    'content_digest': service.history[-1][1],
                    'source_sha256': (value.get('source') or {}).get('sha256')},
            'xy': [x, y],
            'clearance_profile': [[z, clearance] for z, clearance in profile],
            'exact_layer_query': {'surface_id': exact['surface_id'],
                                  'supported': exact['supported'],
                                  'layers': exact['layers']},
            'queries': rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--map', default=str(DEFAULT_MAP))
    parser.add_argument('--x', type=float, default=3.0)
    parser.add_argument('--y', type=float, default=2.0)
    parser.add_argument('--z', type=float, action='append',
                        help='可多次给；默认 0.05 与 0.62')
    parser.add_argument('--tolerance', type=float, default=0.1)
    parser.add_argument('--out', default='')
    args = parser.parse_args()
    point_zs = args.z or [0.05, 0.62]
    value = report(args.map, args.x, args.y, point_zs, args.tolerance)
    text = json.dumps(value, ensure_ascii=False, indent=1, sort_keys=True)
    if args.out:
        Path(args.out).write_text(text + '\n', encoding='utf-8')
    print(text)
    return 0


if __name__ == '__main__':
    sys.exit(main())
