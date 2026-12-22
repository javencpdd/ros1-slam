#!/usr/bin/env python3
"""Build the console map library: preview PNGs + maps.json (read-only).

Sources (all on disk; no ROS):
  registry support maps (two_floor_nav/open.json, nist_stairs support JSON)
  ui/assets/data/worlds/<world>.json  generated world scenes (build_world_scenes.py)
  world_registry.json                 single source for worlds + map bindings

Outputs (served by the console agent, not the docs site):
  subprojects/console/console/ui/assets/data/maps.json
  subprojects/console/console/ui/assets/maps/<map_id>.png

Worlds bound to a support map keep that support map (navigable); every other
registered world gets a read-only reference preview rendered from its scene
geometry (kind=reference_preview, navigable=false, "参考预览，非规划底图").
Old 2D grid / root PCD / regrid / imported-map rules were removed by
T-20261215-06 (PCD face cleared 2026-12-11; data/maps holds no PCD).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
from pathlib import Path
import re
import os
import subprocess

import numpy as np
from PIL import Image, ImageDraw

from world_registry import load_registry, map_bindings

CONSOLE = Path(__file__).resolve().parents[1]
_P3 = CONSOLE.parent
REPO = Path(os.environ.get('ROS1_SLAM_ROOT') or (_P3.parents[1])).resolve()
SIM = (_P3.parent / 'simulation').resolve()
UI = CONSOLE / 'ui'


def rel(path):
    path = Path(path)
    for base in (REPO, SIM, CONSOLE):
        try:
            return str(path.relative_to(base))
        except ValueError:
            pass
    return str(path)
OUT = UI / 'assets/maps'
BASE = (7, 12, 18)


def colour(t):
    """Blue -> cyan -> green -> yellow -> red for t in [0, 1]."""
    t = max(0.0, min(1.0, t))
    stops = [(0.0, (30, 60, 140)), (0.3, (30, 170, 190)), (0.55, (80, 200, 90)),
             (0.78, (230, 200, 60)), (1.0, (230, 80, 60))]
    for (a, ca), (b, cb) in zip(stops, stops[1:]):
        if a <= t <= b:
            f = (t - a) / (b - a)
            return tuple(int(ca[i] + (cb[i] - ca[i]) * f) for i in range(3))
    return stops[-1][1]


def read_pcd(path: Path, max_points=300000):
    header = {}
    with path.open('rb') as stream:
        while True:
            line = stream.readline().decode('ascii', errors='replace').strip()
            if not line or line.startswith('#'):
                continue
            key, *rest = line.split()
            header[key] = rest
            if key == 'DATA':
                break
        data = stream.read()
    fields = header.get('FIELDS', [])
    sizes = [int(v) for v in header.get('SIZE', [])]
    types = header.get('TYPE', [])
    counts = [int(v) for v in header.get('COUNT', ['1'] * len(fields))]
    points = int(header.get('POINTS', ['0'])[0])
    if not ('x' in fields and 'y' in fields and 'z' in fields) or not points:
        return None
    dtype = {'F': 'f', 'I': 'i', 'U': 'u'}
    formats, names, offsets = [], [], []
    off = 0
    for name, size, typ, count in zip(fields, sizes, types, counts):
        code = dtype.get(typ, 'f') + str(size)
        formats.append((code, (count,)) if count > 1 else code)
        names.append(name)
        offsets.append(off)
        off += size * count
    kind = header.get('DATA', [''])[0]
    if kind == 'binary':
        np_dtype = np.dtype({'names': names, 'formats': formats,
                             'offsets': offsets, 'itemsize': off})
        arr = np.frombuffer(data, dtype=np_dtype, count=points)
        xyz = np.column_stack([arr['x'], arr['y'], arr['z']])
    else:
        rows = [line.split() for line in data.decode('ascii', errors='replace').splitlines()
                if line and not line.startswith('#')]
        xyz = np.array([[float(r[i]) for i in (fields.index('x'), fields.index('y'),
                                               fields.index('z'))] for r in rows])
    xyz = np.asarray(xyz, dtype=np.float64)
    xyz = xyz[np.isfinite(xyz).all(axis=1)]
    if len(xyz) > max_points:
        xyz = xyz[::max(1, len(xyz) // max_points)]
    return xyz


def support_preview(path: Path, map_id: str):
    data = json.loads(path.read_text(encoding='utf-8'))
    extent = data.get('extent') or {}
    width, height = int(extent.get('width', 0)), int(extent.get('height', 0))
    res = float(data.get('resolution', 0.0))
    origin = data.get('origin') or [0, 0, 0]
    if not width or not height or not res:
        return None
    surfaces = []
    origin_col = int(round(float(origin[0]) / res))
    origin_row = int(round(float(origin[1]) / res))
    zs = [float(s.get('z_reference', 0) or 0) for s in data.get('surfaces', [])]
    zmin, zmax = min(zs) if zs else 0.0, max(zs) if zs else 0.0
    span = max(zmax - zmin, 1e-6)
    rgb = np.zeros((height, width, 3), dtype=np.uint8)
    rgb[:] = BASE
    for surface in sorted(data.get('surfaces', []), key=lambda s: float(s.get('z_reference', 0) or 0)):
        z = float(surface.get('z_reference', 0) or 0)
        runs = ((surface.get('cells') or {}).get('runs') or [])
        colour_z = colour((z - zmin) / span)
        for run in runs:
            if not (isinstance(run, list) and len(run) >= 3):
                continue
            row = int(run[0]) - origin_row
            col = int(run[1]) - origin_col
            length = int(run[2])
            px = height - 1 - row
            if 0 <= px < height:
                a, b = max(0, col), min(width, col + length)
                if b > a:
                    rgb[px, a:b] = colour_z
        fp = surface.get('footprint')
        if not runs and isinstance(fp, dict):
            # NIST-style support maps carry only footprint bounds; paint the
            # supported rectangle at its z_reference.
            c0 = int(round((float(fp['min_x']) - float(origin[0])) / res))
            c1 = int(round((float(fp['max_x']) - float(origin[0])) / res))
            r0 = int(round((float(fp['min_y']) - float(origin[1])) / res))
            r1 = int(round((float(fp['max_y']) - float(origin[1])) / res))
            for row in range(max(0, r0), min(height, r1)):
                px = height - 1 - row
                a, b = max(0, c0), min(width, c1)
                if b > a:
                    rgb[px, a:b] = colour_z
        surfaces.append({
            'id': surface.get('surface_id'),
            'z': round(z, 4),
            'footprint': surface.get('footprint'),
            'traversability': surface.get('traversability'),
        })
    image = Image.fromarray(rgb)
    OUT.mkdir(parents=True, exist_ok=True)
    preview = OUT / (map_id + '.png')
    image.save(preview, optimize=True)
    pts = []
    for surface in data.get('surfaces', []):
        z = float(surface.get('z_reference', 0) or 0)
        runs = ((surface.get('cells') or {}).get('runs') or [])
        for run in runs:
            if not (isinstance(run, list) and len(run) >= 3):
                continue
            row0, col0, length = int(run[0]), int(run[1]), int(run[2])
            for col in range(col0, col0 + length):
                pts.append([round((col + 0.5) * res, 3),
                            round((row0 + 0.5) * res, 3), round(z, 3)])
        fp = surface.get('footprint')
        if not runs and isinstance(fp, dict):
            c0 = int(round((float(fp['min_x']) - float(origin[0])) / res))
            c1 = int(round((float(fp['max_x']) - float(origin[0])) / res))
            r0 = int(round((float(fp['min_y']) - float(origin[1])) / res))
            r1 = int(round((float(fp['max_y']) - float(origin[1])) / res))
            for row in range(max(0, r0), min(height, r1)):
                for col in range(max(0, c0), min(width, c1)):
                    pts.append([round(float(origin[0]) + (col + 0.5) * res, 3),
                                round(float(origin[1]) + (row + 0.5) * res, 3), round(z, 3)])
    stride = max(1, len(pts) // 8000)
    sample = pts[::stride]
    points_path = OUT / (map_id + '.points.json')
    points_path.write_text(json.dumps({
        'z_range': [round(zmin, 3), round(zmax, 3)], 'points': sample,
    }, separators=(',', ':')) + '\n', encoding='utf-8')
    return {
        'kind': 'support_map',
        'points3d': 'assets/maps/' + points_path.name,
        'preview': 'assets/maps/' + preview.name,
        'width': width,
        'height': height,
        'resolution': res,
        'origin': [round(float(origin[0]), 4), round(float(origin[1]), 4), round(float(origin[2]), 4)],
        'surfaces': surfaces,
        'obstacles': data.get('obstacles', []),
        'frame': data.get('frame'),
        'files': [rel(path)],
    }


def _scene_color(value):
    try:
        return tuple(int(max(0.0, min(1.0, float(v))) * 255) for v in value[:3])
    except (TypeError, ValueError, IndexError):
        return (160, 170, 180)


def scene_preview(world, map_id):
    scene_id = world.get('scene') or world['id']
    scene_file = UI / 'assets' / 'data' / 'worlds' / (scene_id + '.json')
    if not scene_file.exists():
        return None
    scene = json.loads(scene_file.read_text(encoding='utf-8'))
    bounds = scene.get('bounds') or [-1.0, -1.0, 0.0, 1.0, 1.0, 1.0]
    lo, hi = bounds[:3], bounds[3:]
    margin = 0.2
    x0, x1 = float(lo[0]) - margin, float(hi[0]) + margin
    y0, y1 = float(lo[1]) - margin, float(hi[1]) + margin
    span = max(x1 - x0, y1 - y0, 0.2)
    res = max(0.02, span / 700.0)
    width = max(2, int(math.ceil((x1 - x0) / res)))
    height = max(2, int(math.ceil((y1 - y0) / res)))
    image = Image.new('RGB', (width, height), BASE)
    draw = ImageDraw.Draw(image)

    def pt(x, y):
        return ((float(x) - x0) / res, (y1 - float(y)) / res)

    for box in sorted(scene.get('boxes') or [],
                      key=lambda b: (b.get('pose') or [0, 0, 0])[2]):
        size = box.get('size') or [0, 0, 0]
        pose = box.get('pose') or [0, 0, 0, 0, 0, 0]
        yaw = float(pose[5]) if len(pose) > 5 else 0.0
        hx, hy = float(size[0]) / 2.0, float(size[1]) / 2.0
        corners = []
        for dx, dy in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)):
            px = float(pose[0]) + dx * math.cos(yaw) - dy * math.sin(yaw)
            py = float(pose[1]) + dx * math.sin(yaw) + dy * math.cos(yaw)
            corners.append(pt(px, py))
        fill = _scene_color(box.get('color') or [0.5, 0.5, 0.55])
        draw.polygon(corners, fill=fill, outline=(20, 26, 34))
    for mesh in scene.get('meshes') or []:
        vertices = mesh.get('vertices') or []
        faces = mesh.get('faces') or []
        fill = _scene_color(mesh.get('color') or [0.55, 0.6, 0.65])
        for face in faces:
            try:
                poly = [pt(vertices[i][0], vertices[i][1]) for i in face]
            except (IndexError, TypeError, ValueError):
                continue
            if len(poly) >= 3:
                draw.polygon(poly, fill=fill, outline=(20, 26, 34))
    OUT.mkdir(parents=True, exist_ok=True)
    preview = OUT / (map_id + '.png')
    image.save(preview, optimize=True)
    return {
        'kind': 'reference_preview',
        'preview': 'assets/maps/' + preview.name,
        'width': width,
        'height': height,
        'resolution': round(res, 6),
        'origin': [round(x0, 4), round(y0, 4), 0.0],
        'navigable': False,
        'read_only': True,
        'files': [rel(scene_file)],
    }


def maps():
    registry = load_registry()
    bindings = map_bindings(registry)
    found = []
    support_paths = [
        (SIM / 'ws/src/gazebo_sim/scenarios/two_floor_nav/maps/open.json',
         'two_floor_nav', 'two_floor_nav 支撑图（3D）',
         '声明几何支撑图（open.world；不是 demo_two_floor）；3D 全链目标/起点可选用'),
        (REPO / 'data/maps/generated/nist_stairs_120_s020x170_support.json',
         'nist_stairs', 'NIST 楼梯支撑图（3D）',
         'NIST 楼梯支撑图；只读预览'),
    ]
    covered = set()
    for path, map_id, label, notes in support_paths:
        if not path.exists():
            continue
        info = support_preview(path, map_id)
        if not info:
            continue
        entry = {'id': map_id, 'label': label, 'frame': 'map', 'notes': notes,
                 'navigable': True, **info}
        binding = bindings.get(map_id)
        if binding:
            entry['world_id'] = binding['world_id']
            entry['world'] = binding['label']
            covered.add(binding['world_id'])
        else:
            entry['world'] = '—'
            entry['world_id'] = None
        found.append(entry)
    existing_ids = {item['id'] for item in found}
    map_registry_path = REPO / 'data/maps/registry.json'
    try:
        map_registry = json.loads(map_registry_path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        map_registry = {}
    for entry in map_registry.get('maps', []) if isinstance(map_registry, dict) else []:
        if not isinstance(entry, dict) or not entry.get('selfbuilt'):
            continue
        map_id = entry.get('map_id')
        if not isinstance(map_id, str) or not map_id.startswith('selfbuilt_') or map_id in existing_ids:
            continue
        map_path = REPO / str(entry.get('path') or '')
        if not map_path.is_file():
            continue
        info = support_preview(map_path, map_id)
        if not info:
            continue
        found.append({
            'id': map_id,
            'label': '自建地图 · %s（super_lio PCD）' % map_id,
            'frame': 'map',
            'notes': '自建地图（super_lio PCD 离线转换）；仅 x86 仿真导航测试，静态未知不可通行',
            'navigable': True,
            'selfbuilt': True,
            'world_id': None,
            'world': '—',
            **info,
        })
        existing_ids.add(map_id)
    for world in registry.get('worlds', []):
        if world['id'] in covered:
            continue
        map_id = 'ref_' + world['id']
        info = scene_preview(world, map_id)
        if not info:
            continue
        found.append({
            'id': map_id,
            'label': world.get('label', world['id']) + ' · 参考预览',
            'frame': 'map',
            'notes': '参考预览（由世界场景几何生成），非规划底图；只读，不可作导航/目标底图',
            'world_id': world['id'],
            'world': world.get('label', world['id']),
            'navigable': False,
            **info,
        })
    return found


def git_head():
    try:
        return subprocess.check_output(
            ['git', '-C', str(REPO), 'rev-parse', '--short', 'HEAD'],
            text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.SubprocessError):
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', default=str(UI / 'assets/data/maps.json'))
    args = parser.parse_args()
    items = maps()
    payload = {
        'schema': 'nav_maps/v1',
        'generated_at': dt.datetime.now().astimezone().isoformat(timespec='seconds'),
        'git_head': git_head(),
        'maps': items,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print('wrote %s' % out)
    for item in items:
        print('%-22s %-12s %sx%s res=%s' % (item['id'], item['kind'],
                                           item.get('width'), item.get('height'),
                                           item.get('resolution')))


if __name__ == '__main__':
    main()
