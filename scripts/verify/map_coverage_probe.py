#!/usr/bin/env python3
"""Support-map coverage: real cell area vs footprint area（独立建图质量指标）。

只读：不生成、不登记、不改地图。`--min-coverage` 可把覆盖率变成门（默认只报不判）。
"""
import argparse
import json
import sys
from pathlib import Path


def _cell_count(surface):
    cells = surface.get('cells')
    if isinstance(cells, dict) and cells.get('encoding') == 'rle':
        return sum(int(run[2]) for run in cells.get('runs', []))
    if isinstance(cells, list):
        return len(cells)
    return 0


def coverage(value):
    resolution = float(value['resolution'])
    rows = []
    for surface in value.get('surfaces', []):
        footprint = surface['footprint']
        area = ((footprint['max_x'] - footprint['min_x'])
                * (footprint['max_y'] - footprint['min_y']))
        count = _cell_count(surface)
        cell_area = count * resolution * resolution
        ratio = (cell_area / area) if area > 0 else None
        rows.append({'surface_id': surface.get('surface_id'),
                     'z_reference': surface.get('z_reference'),
                     'cells': count,
                     'footprint_area_m2': round(area, 4),
                     'cell_area_m2': round(cell_area, 4),
                     'coverage': round(ratio, 4) if ratio is not None else None,
                     'edges': len(surface.get('edges', []))})
    return {'map_id': value.get('map_id'), 'map_version': value.get('map_version'),
            'resolution': resolution,
            'surfaces': len(rows), 'obstacles': len(value.get('obstacles', [])),
            'rows': rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('map_json')
    parser.add_argument('--min-coverage', type=float, default=None,
                        help='给定后，任一表面覆盖率低于该值则 rc=1')
    parser.add_argument('--out', default='')
    args = parser.parse_args()
    value = json.loads(Path(args.map_json).read_text(encoding='utf-8'))
    report = coverage(value)
    text = json.dumps(report, ensure_ascii=False, indent=1, sort_keys=True)
    if args.out:
        Path(args.out).write_text(text + '\n', encoding='utf-8')
    print(text)
    if args.min_coverage is not None:
        if any(row['coverage'] is None or row['coverage'] < args.min_coverage
               for row in report['rows']):
            return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
