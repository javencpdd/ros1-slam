#!/usr/bin/env python3
"""从多帧采集 PCD 生成**分层连续支撑源**（map v3），供 Support A* 跨坡使用。

分层：按 z 每 layer_m 一层；每层 surface 的 z_reference 取该层点云 z 中位数，
footprint/cells 取该层真实格子。相邻层加双向 slope 边（层差 <= 1.5*layer_m）。
不做"坡面=平面"假设，也不把未观测格补成 free。
"""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'ws/src/80_algorithm/v8_algorithm/representation'))
sys.path.insert(0, str(ROOT / 'ws/src/navigation/interfaces'))
import support_map as rep  # noqa: E402


def read_ascii_pcd(path):
    points = []
    data = False
    for line in Path(path).read_text(encoding='utf-8').splitlines():
        if not data:
            if line.strip().upper().startswith('DATA'):
                data = line.split()[-1].lower() == 'ascii'
            continue
        parts = line.split()
        if len(parts) >= 3:
            points.append((float(parts[0]), float(parts[1]), float(parts[2])))
    return points


def build(points, map_id, version, resolution, layer_m, bounds, min_cells,
          max_slope_deg, source_uri, source_sha256):
    x_min, x_max, y_min, y_max, z_min, z_max = bounds
    layers = {}
    for x, y, z in points:
        if not (x_min <= x <= x_max and y_min <= y <= y_max and z_min <= z <= z_max):
            continue
        index = int(math.floor((z - z_min) / layer_m))
        layers.setdefault(index, []).append((x, y, z))
    surfaces = []
    for index in sorted(layers):
        samples = layers[index]
        if len(samples) < min_cells:
            continue
        cells = set()
        zs = []
        for x, y, z in samples:
            cells.add((int(math.floor(x / resolution)),
                       int(math.floor(y / resolution))))
            zs.append(z)
        if len(cells) < min_cells:
            continue
        # 用层中心而不是点云中位数：中位数会被坡面相邻层混入的点拉平，
        # 出现两层 z 差 <= EDGE_TOL(0.05) 的"同 z 重叠"；层中心是确定性口径。
        z_ref = round(z_min + (index + 0.5) * layer_m, 6)
        i_values = [cell[0] for cell in cells]
        j_values = [cell[1] for cell in cells]
        footprint = {'min_x': round(min(i_values) * resolution, 6),
                     'max_x': round((max(i_values) + 1) * resolution, 6),
                     'min_y': round(min(j_values) * resolution, 6),
                     'max_y': round((max(j_values) + 1) * resolution, 6)}
        surfaces.append({'surface_id': 'l%02d' % index, 'z_reference': z_ref,
                         'thickness_m': round(float(layer_m), 6),
                         'representation': 'elevation_grid',
                         'traversability': 'supported',
                         'clearance_min_m': round(float(layer_m) * 0.5, 6),
                         'data_uri': 'layer://%d' % index, 'footprint': footprint,
                         'cells': {'encoding': 'rle', 'runs': rep.encode_cells(cells)},
                         'edges': []})
    # 相邻层连边（只连真实相邻层，不跨空层）
    by_index = {int(surface['surface_id'][1:]): surface for surface in surfaces}
    for index, surface in by_index.items():
        for delta in (-1, 1):
            other = by_index.get(index + delta)
            if other is None:
                continue
            if abs(other['z_reference'] - surface['z_reference']) > 1.5 * layer_m:
                continue
            surface['edges'].append({'to': other['surface_id'], 'kind': 'step',
                                     'max_step_height_m': round(
                                         abs(other['z_reference'] - surface['z_reference']) + 1e-6, 6),
                                     'bidirectional': True})
    return {'schema_version': 3, 'map_id': map_id, 'map_version': int(version),
            'frame': 'map', 'kind': 'support_map', 'resolution': float(resolution),
            'origin': [float(x_min), float(y_min), 0.0],
            'extent': {'width': int(round((x_max - x_min) / resolution)),
                       'height': int(round((y_max - y_min) / resolution))},
            'cell_states': ['free', 'occupied', 'unknown'],
            'unknown_policy': 'unknown_not_traversable',
            'multiple_surfaces_per_xy': True,
            # v3 的 obstacles 既非必填、也不能为 null：无动态障碍时整字段省略。
            'surfaces': surfaces,
            'source': {'uri': source_uri, 'sha256': source_sha256}}


def build_band(points, map_id, version, resolution, band_m, bounds, min_cells,
               source_uri, source_sha256):
    """地形带：每 XY 格取最低点，再沿 x 分带；带内 z 取中位数。

    只把"脚下最低面"当支撑，避免把墙/天花板切成假层；相邻带 z 差 > EDGE_TOL
    时把足迹各外扩 0.05 m 造成合法重叠（map v3 要求 multiple_surfaces_per_xy）。
    """
    x_min, x_max, y_min, y_max, z_min, z_max = bounds
    lowest = {}
    for x, y, z in points:
        if not (x_min <= x <= x_max and y_min <= y <= y_max and z_min <= z <= z_max):
            continue
        key = (int(math.floor(x / resolution)), int(math.floor(y / resolution)))
        if key not in lowest or z < lowest[key]:
            lowest[key] = z
    bands = {}
    for (i, j), z in lowest.items():
        band = int(math.floor(((i + 0.5) * resolution - x_min) / band_m))
        bands.setdefault(band, []).append((i, j, z))
    surfaces = []
    for band in sorted(bands):
        items = bands[band]
        if len(items) < min_cells:
            continue
        cells = {(i, j) for i, j, _ in items}
        zs = sorted(z for _, _, z in items)
        z_ref = round(zs[len(zs) // 2], 6)
        i_values = [cell[0] for cell in cells]
        j_values = [cell[1] for cell in cells]
        surfaces.append({'surface_id': 'b%02d' % band, 'z_reference': z_ref,
                         'thickness_m': 0.05, 'representation': 'elevation_grid',
                         'traversability': 'supported', 'clearance_min_m': 0.05,
                         'data_uri': 'band://%d' % band,
                         'footprint': {
                             'min_x': round(min(i_values) * resolution, 6),
                             'max_x': round((max(i_values) + 1) * resolution, 6),
                             'min_y': round(min(j_values) * resolution, 6),
                             'max_y': round((max(j_values) + 1) * resolution, 6)},
                         'cells': {'encoding': 'rle', 'runs': rep.encode_cells(cells)},
                         'edges': []})
    by_id = {surface['surface_id']: surface for surface in surfaces}

    def gap(left, right):
        dx = max(0.0, max(left['min_x'], right['min_x']) - min(left['max_x'], right['max_x']))
        dy = max(0.0, max(left['min_y'], right['min_y']) - min(left['max_y'], right['max_y']))
        return max(dx, dy)

    present = [band for band in sorted(bands) if ('b%02d' % band) in by_id]
    for position, band in enumerate(present):
        surface = by_id['b%02d' % band]
        for delta in (-1, 1):
            neighbour = position + delta
            if not 0 <= neighbour < len(present):
                continue
            other = by_id['b%02d' % present[neighbour]]
            # ★只连真正相邻的带★：2.1 m 空洞若靠"编号相邻"硬连，就是虚构连通。
            if gap(surface['footprint'], other['footprint']) > 0.15:
                continue
            drop = abs(other['z_reference'] - surface['z_reference'])
            # ★边必须连通所有相邻带★：drop<=EDGE_TOL 时仍要加边，只是不外扩足迹，
            # 否则契约会报 unreachable（之前正是漏了这条）。
            surface['edges'].append({'to': other['surface_id'], 'kind': 'step',
                                     'max_step_height_m': round(max(drop, 1e-6) + 1e-6, 6),
                                     'bidirectional': True})
            if drop > 0.05 and delta > 0:
                # 只向右外扩 0.05 m：与下一带左边缘重叠即可满足 multiple_surfaces_per_xy；
                # 双向外扩会让隔带也重叠，触发 E_MAP_ML_SAME_Z。
                surface['footprint']['max_x'] = round(surface['footprint']['max_x'] + 0.05, 6)
    # 只保留最大连通块：连不到主链的带（跨空洞）直接丢弃，不留"孤立面"充数。
    if surfaces:
        adjacency = {surface['surface_id']: {edge['to'] for edge in surface['edges']}
                     for surface in surfaces}
        for sid, links in list(adjacency.items()):
            for other in list(links):
                adjacency.setdefault(other, set()).add(sid)
        best = set()
        for sid in adjacency:
            component = set()
            stack = [sid]
            while stack:
                current = stack.pop()
                if current in component:
                    continue
                component.add(current)
                stack.extend(adjacency.get(current, set()) - component)
            if len(component) > len(best):
                best = component
        surfaces = [surface for surface in surfaces
                    if surface['surface_id'] in best]
    return {'schema_version': 3, 'map_id': map_id, 'map_version': int(version),
            'frame': 'map', 'kind': 'support_map', 'resolution': float(resolution),
            'origin': [float(x_min), float(y_min), 0.0],
            'extent': {'width': int(round((x_max - x_min) / resolution)),
                       'height': int(round((y_max - y_min) / resolution))},
            'cell_states': ['free', 'occupied', 'unknown'],
            'unknown_policy': 'unknown_not_traversable',
            'multiple_surfaces_per_xy': True,
            'surfaces': surfaces,
            'source': {'uri': source_uri, 'sha256': source_sha256}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pcd', nargs='+', required=True,
                        help='一个或多个 PCD；多份必须已在同一 world/map 系')
    parser.add_argument('--map-id', default='ramp_scan10')
    parser.add_argument('--version', type=int, default=2)
    parser.add_argument('--resolution', type=float, default=0.1)
    parser.add_argument('--layer-m', type=float, default=0.08)
    parser.add_argument('--min-cells', type=int, default=12)
    parser.add_argument('--max-slope-deg', type=float, default=45.0)
    parser.add_argument('--x-min', type=float, default=-6.0)
    parser.add_argument('--x-max', type=float, default=2.0)
    parser.add_argument('--y-min', type=float, default=-3.0)
    parser.add_argument('--y-max', type=float, default=3.0)
    parser.add_argument('--z-min', type=float, default=-0.2)
    parser.add_argument('--z-max', type=float, default=1.2)
    parser.add_argument('--mode', choices=('layer', 'band'), default='band',
                        help='layer=按 z 切片（会含墙/天花板）；band=每格最低点再沿 x 分带')
    parser.add_argument('--band-m', type=float, default=0.35)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    pcds = [Path(item) for item in args.pcd]
    points = []
    for pcd in pcds:
        points.extend(read_ascii_pcd(pcd))
    bounds = (args.x_min, args.x_max, args.y_min, args.y_max, args.z_min, args.z_max)
    # ★source 必须记录全部输入★：只写第一份 PCD 会让"多位置融合"不可追溯。
    per_pcd = [(pcd.name, hashlib.sha256(pcd.read_bytes()).hexdigest()) for pcd in pcds]
    digest = hashlib.sha256('|'.join(sha for _name, sha in per_pcd).encode()).hexdigest()
    if args.mode == 'band':
        uri = 'pcd+%s?mode=band;band=%.3f;sources=%s' % (
            '+'.join(name for name, _sha in per_pcd), args.band_m,
            ','.join('%s@%s' % (name, sha[:12]) for name, sha in per_pcd))
        value = build_band(points, args.map_id, args.version, args.resolution,
                           args.band_m, bounds, args.min_cells, uri, digest)
    else:
        uri = 'pcd+%s?mode=layer;layers=%.3f;sources=%s' % (
            '+'.join(name for name, _sha in per_pcd), args.layer_m,
            ','.join('%s@%s' % (name, sha[:12]) for name, sha in per_pcd))
        value = build(points, args.map_id, args.version, args.resolution, args.layer_m,
                      bounds, args.min_cells, args.max_slope_deg, uri, digest)
    import navigation_interfaces.validator as contract
    contract.validate('map', value)
    text = json.dumps(value, ensure_ascii=False, sort_keys=True)
    Path(args.out).write_text(text + '\n', encoding='utf-8')
    print('points %d surfaces %d -> %s'
          % (len(points), len(value['surfaces']), args.out))
    return 0


if __name__ == '__main__':
    sys.exit(main())
