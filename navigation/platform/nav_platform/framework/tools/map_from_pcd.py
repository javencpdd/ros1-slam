#!/usr/bin/env python3
"""Turn a faster_lio PCD map into a support_map JSON and an interactive 3D app.

The PCD is expected in the LIO camera_init frame. camera_init→map is **not**
assumed to be identity: the operator must declare `--pcd-frame` /
`--frame-transform`, and `--allow-identity-frame` is the only way to accept the
sim-origin equivalence explicitly. This is an offline mapper, not an online
perception node: the operator maps with keyboard teleop, stops the SLAM node to
flush the PCD, then runs this script and starts app_runner.
"""
from nav_platform import resources
import argparse
import fcntl
import hashlib
import math
import io
import json
import re
import stat
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

import numpy as np

import os as _os
import sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
_PKG_SRC = Path(__file__).resolve().parents[2] / 'src'  # 源码树直跑；安装态由 dist-packages 提供
if _PKG_SRC.is_dir() and str(_PKG_SRC) not in sys.path:
    sys.path.insert(0, str(_PKG_SRC))
from nav_platform.assembly import paths

HERE = Path(__file__).resolve().parent
FRAMEWORK = HERE.parent
ROOT = paths.repo_root(__file__)
PLATFORM = ROOT / 'navigation/platform/nav_platform'
sys.path.insert(0, str((resources.repo_root() / 'navigation/algorithms/common/geometry').resolve()))
sys.path.insert(0, str(PLATFORM / 'regression'))
import gazebo3d_mapping as g3d  # noqa: E402
import support_map as rep  # noqa: E402


def parse_frame_transform(text):
    """`identity` / 空串 ⇒ (0,0,0,0,0)；`x,y,z,yaw_deg[,pitch_deg]` ⇒ (x,y,z,yaw_rad,pitch_rad)。

    4 段旧形态补 pitch=0（向后兼容）；5 段第 5 项为绕 y 轴的 pitch（度，右手系，抬头为正）。
    """
    value = (text or '').strip()
    if not value or value.lower() == 'identity':
        return (0.0, 0.0, 0.0, 0.0, 0.0)
    parts = [part.strip() for part in value.split(',')]
    if len(parts) not in (4, 5):
        raise SystemExit('E_MAP_FRAME_TRANSFORM: 需要 "x,y,z,yaw_deg[,pitch_deg]"，收到 %r' % text)
    try:
        values = [float(part) for part in parts]
    except ValueError:
        raise SystemExit('E_MAP_FRAME_TRANSFORM: 非数值 %r' % text)
    x, y, z, yaw_deg = values[:4]
    pitch_deg = values[4] if len(values) == 5 else 0.0
    return (x, y, z, math.radians(yaw_deg), math.radians(pitch_deg))


def apply_frame_transform(points, transform):
    """p_map = Rz(yaw) · Ry(pitch) · p_camera_init + t；identity 原样返回副本。

    旋转顺序：先绕 y 轴 pitch（Ry），再绕 z 轴 yaw（Rz）。pitch=0 时走与旧实现
    完全相同的公式路径（逐位不变，历史 4 段调用零回归）。
    """
    points = np.asarray(points, dtype=float).reshape(-1, 3)
    x, y, z, yaw, pitch = transform
    if max(abs(x), abs(y), abs(z), abs(yaw), abs(pitch)) < 1e-12:
        return points.copy()
    cos_v, sin_v = math.cos(yaw), math.sin(yaw)
    out = points.copy()
    if abs(pitch) < 1e-12:
        out[:, 0] = cos_v * points[:, 0] - sin_v * points[:, 1] + x
        out[:, 1] = sin_v * points[:, 0] + cos_v * points[:, 1] + y
        out[:, 2] = points[:, 2] + z
        return out
    cos_p, sin_p = math.cos(pitch), math.sin(pitch)
    # Ry(pitch) 先生效
    ax = cos_p * points[:, 0] + sin_p * points[:, 2]
    ay = points[:, 1]
    az = -sin_p * points[:, 0] + cos_p * points[:, 2]
    # 再作用 Rz(yaw)
    out[:, 0] = cos_v * ax - sin_v * ay + x
    out[:, 1] = sin_v * ax + cos_v * ay + y
    out[:, 2] = az + z
    return out


def resolve_pcd_frame(points, pcd_frame, transform_text, allow_identity,
                      registering=True):
    """把 PCD 显式变到 map 系并返回 (points, frame_meta)。

    ★不再假设"仿真从原点启动 ⇒ camera_init == map"★：identity 必须由
    `--allow-identity-frame` 显式接受；否则要求 `--frame-transform` 或
    `--pcd-frame map`，缺声明时拒绝生成/登记资产。
    """
    if pcd_frame == 'map':
        if parse_frame_transform(transform_text) != (0.0, 0.0, 0.0, 0.0, 0.0):
            raise SystemExit('E_MAP_FRAME_CONFLICT: --pcd-frame map 时不允许再给变换')
        return points.copy(), {'source_frame': 'map', 'target_frame': 'map',
                               'transform': [0.0, 0.0, 0.0, 0.0, 0.0],
                               'transform_source': 'none'}
    transform = parse_frame_transform(transform_text)
    identity = max(abs(v) for v in transform) < 1e-12
    if identity and registering and not allow_identity:
        raise SystemExit(
            'E_MAP_FRAME_UNDECLARED: 拒绝把 camera_init 静默当作 map —— '
            '请给 --frame-transform x,y,z,yaw_deg[,pitch_deg]，或 --pcd-frame map；'
            '只有操作者确认仿真原点等价时才加 --allow-identity-frame')
    if identity:
        source = 'explicit_identity' if allow_identity else 'default_identity'
    else:
        source = 'declared'
    meta = {'source_frame': 'camera_init', 'target_frame': 'map',
            'transform': [round(v, 6) for v in transform],
            'transform_source': source}
    return apply_frame_transform(points, transform), meta


def frame_uri_text(meta):
    """把坐标声明编码进 source.uri：map.v1 的 source 是 additionalProperties=false，
    不新增字段、不静默改公共契约。T= 依次编码 x,y,z,yaw_rad,pitch_rad（5 个量）。"""
    parts = ['frame=%s>%s' % (meta['source_frame'], meta['target_frame']),
             'T=%s' % ','.join('%.6g' % v for v in meta['transform']),
             'src=%s' % meta['transform_source']]
    if meta.get('declaration_sha256'):
        parts.append('decl=%s' % meta['declaration_sha256'])
    return ';'.join(parts)


def read_pcd(path):
    raw = Path(path).read_bytes()
    header, position = {}, 0
    while True:
        end = raw.find(b'\n', position)
        if end < 0:
            raise ValueError('PCD header has no DATA line')
        line = raw[position:end].decode('ascii', 'ignore').strip()
        position = end + 1
        if not line or line.startswith('#'):
            continue
        parts = line.split()
        if parts[0].upper() == 'DATA':
            data_type = parts[1].lower()
            break
        header[parts[0].upper()] = parts[1:]
    count = int(header['POINTS'][0])
    fields = header['FIELDS']
    sizes = [int(value) for value in header['SIZE']]
    types = header['TYPE']
    counts = [int(value) for value in header['COUNT']]
    if data_type == 'ascii':
        table = np.loadtxt(io.BytesIO(raw[position:]), usecols=(0, 1, 2), ndmin=2)
        return np.asarray(table, dtype=float)
    if data_type != 'binary':
        raise ValueError('unsupported PCD DATA type: ' + data_type)
    formats = {'F': '<f4', 'U': '<u4', 'I': '<i4'}
    names, formats_list, offsets, offset = [], [], [], 0
    for name, size, kind, repeat in zip(fields, sizes, types, counts):
        names.append(name)
        formats_list.append(formats[kind] if size == 4 else ('<f8' if kind == 'F' else '<u8'))
        offsets.append(offset)
        offset += size * repeat
    dtype = np.dtype({'names': names, 'formats': formats_list,
                      'offsets': offsets, 'itemsize': offset})
    table = np.frombuffer(raw[position:position + count * dtype.itemsize],
                          dtype=dtype, count=count)
    return np.column_stack([table['x'], table['y'], table['z']]).astype(float)


def prepare(points, voxel, drop_self, z_min, z_max, x_min, x_max, y_min, y_max,
            nist_profile=False):
    points = np.asarray(points, dtype=float).reshape(-1, 3)
    finite = np.isfinite(points).all(axis=1)
    points = points[finite]
    if x_min is not None:
        points = points[points[:, 0] >= x_min]
    if x_max is not None:
        points = points[points[:, 0] <= x_max]
    if y_min is not None:
        points = points[points[:, 1] >= y_min]
    if y_max is not None:
        points = points[points[:, 1] <= y_max]
    if z_min is not None:
        points = points[points[:, 2] >= z_min]
    if z_max is not None:
        points = points[points[:, 2] <= z_max]
    if nist_profile:
        # NIST stair geometry: keep the front ground strip and the stair treads;
        # drop ground-plane points underneath the staircase.
        x, y, z = points[:, 0], points[:, 1], points[:, 2]
        region = ((np.abs(x) <= 1.1) & (y >= -3.2) & (y <= 1.7)
                  & (z >= -0.15) & (z <= 1.05))
        ground = z < 0.08
        ground &= y <= -1.7
        stairs = z >= 0.08
        stairs &= (np.abs(x) <= 1.15) & (y >= -1.7) & (y <= 1.15)
        points = points[region & (ground | stairs)]
    if drop_self:
        inside = ((np.abs(points[:, 0]) <= 0.35) & (np.abs(points[:, 1]) <= 0.35)
                  & (points[:, 2] >= -0.20) & (points[:, 2] <= 0.50))
        points = points[~inside]
    return g3d.voxel_downsample(points, voxel)


def _blocked(point, obstacles, margin, body_height=0.44):
    """XY margin test against boxes that overlap the body, not the whole box list.

    High tabletops/shelves and ceiling fixtures must not veto a floor cell; only
    boxes whose z span crosses [floor, floor + body_height] do.
    """
    for obstacle in obstacles or []:
        lo, hi = obstacle['min'], obstacle['max']
        if hi[2] <= point[2] + 0.02 or lo[2] >= point[2] + body_height:
            continue
        if (lo[0] - margin <= point[0] <= hi[0] + margin
                and lo[1] - margin <= point[1] <= hi[1] + margin):
            return True
    return False


def choose_start_goal(surface, start_xy=None, obstacles=None, margin=0.55,
                      resolution=None, max_goal_m=4.0, goal_xy=None):
    box = surface['footprint']
    z = surface['z_reference']
    start = None
    cells = rep.surface_cells(surface) or set()
    if cells and resolution:
        from collections import deque
        free = {}
        for i, j in cells:
            x, y = (i + 0.5) * resolution, (j + 0.5) * resolution
            if not _blocked((x, y, z), obstacles or [], margin):
                free[(i, j)] = (x, y)
        target = start_xy
        if target is None:
            target = ((0.0, 0.0)
                      if box['min_x'] <= 0.0 <= box['max_x']
                      and box['min_y'] <= 0.0 <= box['max_y']
                      else ((box['min_x'] + box['max_x']) / 2.0,
                            (box['min_y'] + box['max_y']) / 2.0))
        if free:
            # Operator-given start: snap to the nearest real floor cell (no
            # obstacle margin) so the task start matches the live pose; the
            # margin only steers the goal choice.
            if start_xy is not None:
                start_cell = min(cells, key=lambda cell: (
                    (cell[0] + 0.5) * resolution - target[0]) ** 2
                    + ((cell[1] + 0.5) * resolution - target[1]) ** 2)
                if goal_xy is not None:
                    goal_cell = min(free or cells, key=lambda cell: (
                        (cell[0] + 0.5) * resolution - goal_xy[0]) ** 2
                        + ((cell[1] + 0.5) * resolution - goal_xy[1]) ** 2)
                    sx, sy = (start_cell[0] + 0.5) * resolution, (start_cell[1] + 0.5) * resolution
                    return (sx, sy, z), ((goal_cell[0] + 0.5) * resolution,
                                         (goal_cell[1] + 0.5) * resolution, z)
                sx0, sy0 = (start_cell[0] + 0.5) * resolution, (start_cell[1] + 0.5) * resolution
                # Live pose: pick the farthest margin-free floor cell the
                # operator can sanity-check. The planner still validates it;
                # connectivity BFS over sparse real cells fragments too easily.
                options = [(math.hypot(x - sx0, y - sy0), cell)
                           for cell, (x, y) in free.items()
                           if math.hypot(x - sx0, y - sy0) <= max_goal_m]
                if options:
                    _, goal_cell = max(options)
                    start = (sx0, sy0, z)
                    return start, ((goal_cell[0] + 0.5) * resolution,
                                   (goal_cell[1] + 0.5) * resolution, z)
            else:
                start_cell = min(free, key=lambda cell: (free[cell][0] - target[0]) ** 2
                                 + (free[cell][1] - target[1]) ** 2)
            reachable = set(free) | {start_cell}
            seen = {start_cell}
            queue = deque([start_cell])
            while queue:
                i, j = queue.popleft()
                for step in ((1, 0), (-1, 0), (0, 1), (0, -1),
                             (1, 1), (1, -1), (-1, 1), (-1, -1)):
                    nxt = (i + step[0], j + step[1])
                    if nxt in reachable and nxt not in seen:
                        seen.add(nxt)
                        queue.append(nxt)
            sx, sy = (start_cell[0] + 0.5) * resolution, (start_cell[1] + 0.5) * resolution
            candidates = [cell for cell in seen if cell in free
                          and math.hypot(free[cell][0] - sx, free[cell][1] - sy) <= max_goal_m]
            goal_cell = (max(candidates, key=lambda cell: math.hypot(
                free[cell][0] - sx, free[cell][1] - sy)) if candidates else start_cell)
            start = (sx, sy, z)
            goal = ((goal_cell[0] + 0.5) * resolution,
                    (goal_cell[1] + 0.5) * resolution, z)
            return start, goal
    if start_xy is not None:
        start = (float(start_xy[0]), float(start_xy[1]), z)
    elif box['min_x'] <= 0.0 <= box['max_x'] and box['min_y'] <= 0.0 <= box['max_y']:
        start = (0.0, 0.0, z)
    else:
        start = ((box['min_x'] + box['max_x']) / 2.0,
                 (box['min_y'] + box['max_y']) / 2.0, z)
    candidates = [
        (box['min_x'] + 0.4, start[1], z), (box['max_x'] - 0.4, start[1], z),
        (start[0], box['min_y'] + 0.4, z), (start[0], box['max_y'] - 0.4, z),
        ((box['min_x'] + box['max_x']) / 2.0, (box['min_y'] + box['max_y']) / 2.0, z),
    ]
    inside = [point for point in candidates if box['min_x'] <= point[0] <= box['max_x']
              and box['min_y'] <= point[1] <= box['max_y']]
    goal = max(inside, key=lambda point: (point[0] - start[0]) ** 2
               + (point[1] - start[1]) ** 2) if inside else start
    distance = math.hypot(goal[0] - start[0], goal[1] - start[1])
    if distance > 4.0:
        scale = 4.0 / distance
        goal = (start[0] + (goal[0] - start[0]) * scale,
                start[1] + (goal[1] - start[1]) * scale, z)
    if obstacles and _blocked(goal, obstacles, margin):
        steps = 40
        for index in range(steps + 1):
            ratio = 1.0 - index / float(steps)
            candidate = (start[0] + (goal[0] - start[0]) * ratio,
                         start[1] + (goal[1] - start[1]) * ratio, z)
            if not _blocked(candidate, obstacles, margin):
                goal = candidate
                break
    return start, goal


def reachable_demo_goal(mapping, start, goal, surface_id):
    """Pick a reachable default at the self-built simulator's planning envelope."""
    sys.path.insert(0, str(ROOT / 'navigation/algorithms/planning/global/3d/support'))
    import support_planner

    for step in range(10, 0, -1):
        candidate = tuple(a + (b - a) * step / 10.0 for a, b in zip(start, goal))
        if math.dist(start, candidate) < 0.4:
            break
        try:
            support_planner.plan(mapping, start, candidate, budget=50000,
                                 min_clearance_m=0.55, robot_radius_m=0.35, robot_height_m=0.50,
                                 goal_surface_id=surface_id)
            return candidate
        except support_planner.PlannerError as error:
            if error.code not in ('E_PLAN_NO_ROUTE', 'E_PLAN_GOAL_INVALID',
                                  'E_PLAN_CLEARANCE', 'E_PLAN_OBSTACLE'):
                raise SystemExit(str(error)) from error
    raise SystemExit('E_PLAN_NO_ROUTE: no reachable default goal along the captured support surface')


def navigation_app(map_id, version, task_path, world, model_path,
                   world_launch='', simulation_declaration=''):
    app = {
        'schema': 'navigation_app/v1',
        'execution_mode': 'simulation', 'robot_id': 'generic_sim',
        'name': '%s_3d' % map_id,
        'graph': 'navigation/platform/nav_platform/framework/fixtures/graphs/graph_3d_gazebo_app_mapped.yaml',
        'map': {'id': map_id, 'version': version},
        'task': str(task_path.relative_to(ROOT)),
        'localization': {'source': 'carrier'},
        'carrier': {
            'backend': 'gazebo', 'model_name': 'app_carrier', 'center_z': 0.1,
            'snap_m': 0.03, 'spawn': True,
            'world': world, 'model_path': model_path,
        },
        'visualization': {'markers': True, 'rviz': False},
        'global': {'budget': 20000, 'min_clearance_m': 0.4},
    }
    if world_launch:
        app['carrier']['world_launch'] = world_launch
    if simulation_declaration:
        app['carrier']['simulation_declaration'] = simulation_declaration
    return app


@contextmanager
def checked_map_outputs(paths, register_key=None):
    """Share Console's registry lock before writing any CLI map asset."""
    registry_path = ROOT / 'data/maps/registry.json'
    lock_path = registry_path.with_suffix('.lock')
    destinations = {path.resolve() for path in paths}
    if len(destinations) != len(paths) or destinations & {registry_path.resolve(), lock_path.resolve()}:
        raise SystemExit('E_MAP_OUTPUT: conflicting map output paths')
    with lock_path.open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        registry = (json.loads(registry_path.read_text(encoding='utf-8'))
                    if registry_path.exists() or register_key else {'maps': []})
        for entry in registry['maps']:
            if not entry.get('selfbuilt'):
                continue
            map_path = ROOT / entry['path']
            legacy_app = map_path.with_name(map_path.stem + '_app.yaml')
            assets = {map_path.resolve(), legacy_app.resolve()}
            assets.update((ROOT / entry[key]).resolve() for key in ('task', 'bt_app') if entry.get(key))
            if register_key == (entry['map_id'], int(entry['version'])) or destinations & assets:
                raise SystemExit('E_MAP_ASSET_PROTECTED: Console map %s@%s' %
                                 (entry['map_id'], entry['version']))
        yield registry


def write_json_atomic(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.pcd-output-', dir=path.parent) as temp:
        staged = Path(temp) / path.name
        staged.write_text(json.dumps(value, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
        if path.is_file():
            staged.chmod(stat.S_IMODE(path.stat().st_mode))
        staged.replace(path)


def update_registry(registry, map_id, version, map_path, sha, surfaces, label):
    entries = [entry for entry in registry['maps']
               if not (entry['map_id'] == map_id and int(entry['version']) == version)]
    entries.append({
        'map_id': map_id, 'version': version,
        'path': str(map_path.relative_to(ROOT)), 'frame': 'map',
        'surfaces': surfaces, 'sha256': sha, 'label': label,
    })
    registry['maps'] = entries
    write_json_atomic(ROOT / 'data/maps/registry.json', registry)


def resolve_step_cell_overlap(mapping, max_rise):
    """Keep the upper observation where adjacent measured step masks overlap."""
    resolution = float(mapping['resolution'])
    surfaces = {surface['surface_id']: surface for surface in mapping['surfaces']}
    cells = {sid: rep.surface_cells(surface) for sid, surface in surfaces.items()}
    removed = 0
    for sid, surface in surfaces.items():
        if not cells[sid] or surface.get('traversability') != 'supported':
            continue
        retained = cells[sid].copy()
        overlapping_steps = []
        for edge in surface['edges']:
            other_id = edge['to']
            other = surfaces[other_id]
            rise = other['z_reference'] - surface['z_reference']
            if (edge['kind'] == 'step' and 0.0 < rise <= max_rise + 1e-9
                    and other.get('traversability') == 'supported' and cells[other_id]
                    and cells[sid].intersection(cells[other_id])):
                retained.difference_update(cells[other_id])
                overlapping_steps.append(cells[other_id])
        if not retained or retained == cells[sid]:
            continue
        # Cropping the common cells must leave a shared border at the step.
        neighbors = {(x + dx, y + dy) for x, y in retained
                     for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))}
        if any(neighbors.isdisjoint(step) for step in overlapping_steps):
            continue
        removed += len(cells[sid]) - len(retained)
        xs, ys = zip(*retained)
        surface['cells'] = {'encoding': 'rle', 'runs': rep.encode_cells(retained)}
        surface['footprint'] = {'min_x': min(xs) * resolution, 'max_x': (max(xs) + 1) * resolution,
                                'min_y': min(ys) * resolution, 'max_y': (max(ys) + 1) * resolution}
    return removed


def fill_start_platform(value, x, y, radius, resolution):
    """在 (x, y) 周围补一块 support 平台，返回新增的格子数。

    为什么必须补：雷达有正下方盲区，建图起点那一片永远没有点云（实测 mapped_m1.pcd 在
    |x|<=0.35 & |y|<=0.35 内点数为 0），于是 support map 留一个半径约 0.4 m 的洞。
    机器人从建图起点重启时，局部规划器会因为「start requires a matching z support」
    直接拒绝规划（E_LOCAL_SUPPORT），这不是参数能调好的 —— 地图必须承认「起点站得住」。

    只补半径内、且落在该面 footprint 里的格子；面之外的区域一概不动。
    选 z_reference 最低的面（地面），避免把平台挂到桌面或台阶面上。
    """
    if not value.get('surfaces'):
        return None
    surface = min(value['surfaces'], key=lambda item: item.get('z_reference', 0.0))
    cells = rep.surface_cells(surface)
    if cells is None:
        cells = set()
    box = surface['footprint']
    i0 = int(math.floor((x - radius) / resolution))
    i1 = int(math.floor((x + radius) / resolution))
    j0 = int(math.floor((y - radius) / resolution))
    j1 = int(math.floor((y + radius) / resolution))
    added = 0
    for i in range(i0, i1 + 1):
        for j in range(j0, j1 + 1):
            cx = (i + 0.5) * resolution
            cy = (j + 0.5) * resolution
            if not (box['min_x'] <= cx <= box['max_x'] and box['min_y'] <= cy <= box['max_y']):
                continue
            if (i, j) not in cells:
                cells.add((i, j))
                added += 1
    surface['cells'] = {'encoding': 'rle', 'runs': rep.encode_cells(cells)}
    return added


def fill_surface_gaps(value, radius_m):
    """Morphologically close each support surface's cell set (disk radius in meters).

    Lidar ground returns sample rings with gaps that can disconnect sparse
    self-built floors; closing fills internal gaps up to 2*radius without
    growing the outer boundary. Returns total cells added.
    """
    resolution = float(value.get('resolution') or 0.0)
    if resolution <= 0 or radius_m <= 0:
        return 0
    cells_radius = int(math.ceil(float(radius_m) / resolution - 1e-9))
    if cells_radius <= 0:
        return 0
    disk = [(di, dj) for di in range(-cells_radius, cells_radius + 1)
            for dj in range(-cells_radius, cells_radius + 1)
            if di * di + dj * dj <= cells_radius * cells_radius]
    total = 0
    for surface in value.get('surfaces') or []:
        if surface.get('traversability') != 'supported':
            continue
        cells = set(rep.surface_cells(surface) or [])
        if not cells:
            continue
        dilated = {(i + di, j + dj) for i, j in cells for di, dj in disk}
        closed = {(i, j) for i, j in dilated
                  if all((i + di, j + dj) in dilated for di, dj in disk)}
        added = closed - cells
        if not added:
            continue
        surface['cells'] = {'encoding': 'rle', 'runs': rep.encode_cells(closed)}
        surface['footprint'] = {
            'min_x': min(i for i, _ in closed) * resolution,
            'min_y': min(j for _, j in closed) * resolution,
            'max_x': (max(i for i, _ in closed) + 1) * resolution,
            'max_y': (max(j for _, j in closed) + 1) * resolution,
        }
        total += len(added)
    return total


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pcd', default='')
    parser.add_argument('--pcd-frame', choices=('camera_init', 'map'),
                        default='camera_init',
                        help='PCD 所在坐标系；camera_init 需配 --frame-transform 或 --allow-identity-frame')
    parser.add_argument('--frame-transform', default='',
                        help='camera_init→map 变换 "x,y,z,yaw_deg[,pitch_deg]"（pitch 默认 0）；identity 需 --allow-identity-frame')
    parser.add_argument('--allow-identity-frame', action='store_true',
                        help='显式接受 camera_init 与 map 等价（仅限操作者确认原点一致）')
    parser.add_argument('--frame-declaration', default='',
                        help='坐标系声明文件路径；其 sha256 记入 source')
    parser.add_argument('--map-id', default='mapped_m1')
    parser.add_argument('--version', type=int, default=1)
    parser.add_argument('--resolution', type=float, default=0.10)
    parser.add_argument('--voxel', type=float, default=0.03)
    parser.add_argument('--z-min', type=float, default=None)
    parser.add_argument('--z-max', type=float, default=None)
    parser.add_argument('--x-min', type=float, default=None)
    parser.add_argument('--x-max', type=float, default=None)
    parser.add_argument('--y-min', type=float, default=None)
    parser.add_argument('--y-max', type=float, default=None)
    parser.add_argument('--drop-self', action='store_true', default=True)
    parser.add_argument('--nist-profile', action='store_true',
                        help='keep only NIST front ground and stair treads')
    parser.add_argument('--min-horizontal', type=float, default=0.8)
    parser.add_argument('--min-side', type=float, default=0.20)
    parser.add_argument('--min-area', type=float, default=0.30)
    parser.add_argument('--xy-gap', type=float, default=0.10)
    parser.add_argument('--max-z-step', type=float, default=0.25)
    parser.add_argument('--resolve-step-overlap', action='store_true',
                        help='resolve overlapping measured cells on declared step transitions')
    parser.add_argument('--z-quantize', type=float, default=0.0,
                        help='quantize z to this step before surface extraction; '
                             'real lidar z noise needs it, synthetic clouds do not')
    parser.add_argument('--surface-z-min', type=float, default=-0.06,
                        help='support band lower bound (default tuned for synthetic scenes)')
    parser.add_argument('--surface-z-max', type=float, default=1.05,
                        help='support band upper bound (default tuned for synthetic scenes)')
    parser.add_argument('--min-cells', type=int, default=4,
                        help='minimum connected cells per surface (coarse cells need fewer)')
    parser.add_argument('--goal-margin', type=float, default=0.55,
                        help='clearance from obstacle boxes when picking start/goal')
    parser.add_argument('--goal-max', type=float, default=4.0,
                        help='maximum straight-line start->goal distance for the generated task')
    parser.add_argument('--require-routable-task', action='store_true',
                        help='validate the generated goal using the x86 self-built app envelope')
    parser.add_argument('--obstacle-min-z', type=float, default=None,
                        help='turn rejected surfaces at or above this z into obstacle boxes '
                             '(real scenes: furniture tops must not become ceilings)')
    parser.add_argument('--obstacle-mode', choices=('none', 'surfaces', 'full', 'both'),
                        default='surfaces',
                        help='surfaces=refined rejected surfaces; full=full-cloud layer '
                             '(walls included); both=union')
    parser.add_argument('--obstacle-cell', type=float, default=0.20,
                        help='full-cloud obstacle XY cell size')
    parser.add_argument('--obstacle-min-points', type=int, default=5)
    parser.add_argument('--obstacle-band', default='',
                        help='full-cloud obstacle z band lo,hi (default: surface_z_min+0.10, surface_z_max+1.45)')
    parser.add_argument('--obstacle-band-m', type=float, default=0.40,
                        help='full-cloud vertical layer thickness')
    parser.add_argument('--z-align', action='store_true',
                        help='shift every surface/obstacle so the lowest support is z=0')
    parser.add_argument('--absorb-near-floor', type=float, default=0.0,
                        help='merge supports this close above the floor into the floor surface')
    parser.add_argument('--map', default='', help='existing map JSON for --task-only')
    parser.add_argument('--task-only', action='store_true',
                        help='write a task for an existing map (start from --start-x/--start-y)')
    parser.add_argument('--out', default='')
    parser.add_argument('--register', action='store_true')
    parser.add_argument('--write-app', action='store_true')
    parser.add_argument('--world', default='')
    parser.add_argument('--world-launch', default='',
                        help='simulation world launch path (provided by the simulation project)')
    parser.add_argument('--simulation-declaration', default='',
                        help='simulation backend declaration path (provided by the simulation project)')
    parser.add_argument('--model-path', default='data/maps/worlds')
    parser.add_argument('--start-x', type=float, default=None)
    parser.add_argument('--start-y', type=float, default=None)
    parser.add_argument('--fill-start', default=None, metavar='X,Y',
                        help='在该点周围补一块 support 平台（雷达正下方盲区导致起点无点云时用）')
    parser.add_argument('--fill-radius', type=float, default=0.60,
                        help='补平台的半径（米），默认 0.60')
    parser.add_argument('--fill-gap-radius', type=float, default=0.0,
                        help='对每个支撑面做形态学闭运算填空隙的半径（米，0=关闭）')
    parser.add_argument('--goal-x', type=float, default=None)
    parser.add_argument('--goal-y', type=float, default=None)
    args = parser.parse_args()
    if not re.fullmatch(r'[a-z0-9_]+', args.map_id):
        raise SystemExit('map_id must be [a-z0-9_]+')
    if args.task_only:
        if not args.map:
            raise SystemExit('--task-only needs --map')
        map_path = Path(args.map).resolve()
        value = json.loads(map_path.read_text(encoding='utf-8'))
        largest = max(value['surfaces'],
                      key=lambda surface: (surface['footprint']['max_x'] - surface['footprint']['min_x'])
                      * (surface['footprint']['max_y'] - surface['footprint']['min_y']))
        start_xy = ((args.start_x, args.start_y)
                    if args.start_x is not None and args.start_y is not None else None)
        goal_xy = ((args.goal_x, args.goal_y)
                   if args.goal_x is not None and args.goal_y is not None else None)
        start, goal = choose_start_goal(largest, start_xy, obstacles=value.get('obstacles'),
                                        margin=args.goal_margin,
                                        resolution=value['resolution'],
                                        max_goal_m=args.goal_max, goal_xy=goal_xy)
        out = Path(args.out or (map_path.with_name(
            '%s_v%d_live_task.json' % (args.map_id, args.version))))
        task = {
            'schema_version': 1, 'task_id': '%s_v%d_live' % (args.map_id, args.version),
            'map': {'map_id': args.map_id, 'map_version': args.version}, 'frame': 'map',
            'goal_reference': 'support_surface',
            'start': {'xyz': list(start), 'yaw': 0},
            'goal': {'xyz': list(goal), 'yaw': 0,
                     'tolerance': {'position_m': 0.15, 'yaw_rad': 0.1, 'source': 'operator'},
                     'surface_hint': largest['surface_id'],
                     'surface_disambiguation': 'explicit_hint'},
            'timeout': {'budget_s': 120, 'harness_deadline_s': 180, 'source': 'operator'},
        }
        with checked_map_outputs((out,)):
            write_json_atomic(out, task)
        print(json.dumps({'ok': True, 'task': str(out), 'start': start, 'goal': goal},
                         ensure_ascii=False, indent=1))
        return
    if not args.pcd:
        raise SystemExit('--pcd is required unless --task-only')
    pcd_path = Path(args.pcd).resolve()
    points = read_pcd(pcd_path)
    points, frame_meta = resolve_pcd_frame(
        points, args.pcd_frame, args.frame_transform,
        args.allow_identity_frame, registering=True)
    if args.frame_declaration:
        declaration = Path(args.frame_declaration).resolve()
        if not declaration.is_file():
            raise SystemExit('E_MAP_FRAME_DECLARATION: %s' % declaration)
        frame_meta['declaration'] = str(declaration)
        frame_meta['declaration_sha256'] = hashlib.sha256(
            declaration.read_bytes()).hexdigest()
    points = prepare(points, args.voxel, args.drop_self, args.z_min, args.z_max,
                     args.x_min, args.x_max, args.y_min, args.y_max,
                     nist_profile=args.nist_profile)
    if not len(points):
        raise SystemExit('no points after filtering')
    horizontal, info = g3d.filter_horizontal(points, threshold=args.min_horizontal)
    if not len(horizontal):
        raise SystemExit('no horizontal points after normal filter')
    if args.z_quantize > 0:
        # elevation.extract_surfaces groups cells by exact z_mean equality; real lidar
        # z noise makes every cell unique, so quantize after the normal filter.
        horizontal = horizontal.copy()
        horizontal[:, 2] = np.round(horizontal[:, 2] / args.z_quantize) * args.z_quantize
        info['z_quantize'] = args.z_quantize
    band = None
    if args.obstacle_band:
        parts = [float(item) for item in args.obstacle_band.split(',')]
        if len(parts) != 2 or parts[0] >= parts[1]:
            raise SystemExit('--obstacle-band must be "lo,hi" with lo < hi')
        band = (parts[0], parts[1])
    source = {'uri': ('pcd://%s?points=%d&voxel=%.3f&horizontal=%.2f&obstacles=%s&z_align=%d&%s%s'
                      % (pcd_path.name, len(points), args.voxel, args.min_horizontal,
                         args.obstacle_mode, int(args.z_align), frame_uri_text(frame_meta),
                         ('&fill_gap=%.3f' % args.fill_gap_radius)
                         if args.fill_gap_radius > 0 else '')),
              'sha256': hashlib.sha256(pcd_path.read_bytes()).hexdigest()}
    if args.resolve_step_overlap:
        if not math.isfinite(args.max_z_step) or args.max_z_step <= 0:
            raise SystemExit('--resolve-step-overlap requires a positive finite --max-z-step')
        if args.fill_start or args.fill_gap_radius > 0:
            raise SystemExit('--resolve-step-overlap requires measured cells without fill')
        source['uri'] += '&step_overlap=resolved'
    value, build = g3d.build_map_from_points(
        horizontal, resolution=args.resolution, map_id=args.map_id,
        map_version=args.version, source=source, min_side=args.min_side,
        min_area=args.min_area, min_cells=args.min_cells,
        z_merge=0.05 + (1e-9 if args.resolve_step_overlap else 0.0),
        xy_gap=args.xy_gap, max_z_step=args.max_z_step,
        surface_z_min=args.surface_z_min, surface_z_max=args.surface_z_max,
        obstacle_min_z=args.obstacle_min_z,
        obstacle_mode=args.obstacle_mode, full_points=points,
        obstacle_cell=args.obstacle_cell, obstacle_min_points=args.obstacle_min_points,
        obstacle_band=band, obstacle_band_m=args.obstacle_band_m,
        z_align=args.z_align, absorb_near_floor_m=args.absorb_near_floor)
    if args.resolve_step_overlap:
        build['overlapping_step_cells_removed'] = resolve_step_cell_overlap(value, args.max_z_step)
    out = Path(args.out) if args.out else (
        ROOT / 'data/maps/generated' / ('%s_v%d.json' % (args.map_id, args.version)))
    out = out.resolve()
    if args.fill_start:
        try:
            fill_x, fill_y = [float(v) for v in str(args.fill_start).split(',')]
        except ValueError:
            raise SystemExit('--fill-start 需要形如 X,Y 的两个数')
        filled = fill_start_platform(value, fill_x, fill_y, args.fill_radius, args.resolution)
        print('[fill-start] (%s, %s) r=%s added_cells=%s'
              % (fill_x, fill_y, args.fill_radius, filled), file=sys.stderr)
    if args.fill_gap_radius > 0:
        gap_added = fill_surface_gaps(value, args.fill_gap_radius)
        print('[fill-gaps] radius=%s added_cells=%s' % (args.fill_gap_radius, gap_added),
              file=sys.stderr)
    largest = max(value['surfaces'],
                  key=lambda surface: (surface['footprint']['max_x'] - surface['footprint']['min_x'])
                  * (surface['footprint']['max_y'] - surface['footprint']['min_y']))
    start_xy = (args.start_x, args.start_y) if args.start_x is not None and args.start_y is not None else None
    start, goal = choose_start_goal(largest, start_xy, obstacles=value.get('obstacles'),
                                     margin=args.goal_margin, resolution=args.resolution,
                                     max_goal_m=args.goal_max)
    if args.require_routable_task:
        goal = reachable_demo_goal(value, start, goal, largest['surface_id'])
    task_path = out.with_name('%s_v%d_task.json' % (args.map_id, args.version))
    task = {
        'schema_version': 1, 'task_id': '%s_v%d' % (args.map_id, args.version),
        'map': {'map_id': args.map_id, 'map_version': args.version}, 'frame': 'map',
        'goal_reference': 'support_surface',
        'start': {'xyz': list(start), 'yaw': 0},
        'goal': {'xyz': list(goal), 'yaw': 0,
                 'tolerance': {'position_m': 0.15, 'yaw_rad': 0.1, 'source': 'operator'},
                 'surface_hint': largest['surface_id'],
                 'surface_disambiguation': 'explicit_hint'},
        'timeout': {'budget_s': 120, 'harness_deadline_s': 180, 'source': 'operator'},
    }
    app_path = out.with_name('%s_v%d_app.yaml' % (args.map_id, args.version))
    app = navigation_app(args.map_id, args.version, task_path, args.world, args.model_path,
                         args.world_launch, args.simulation_declaration)
    register_key = (args.map_id, args.version) if args.register else None
    with checked_map_outputs((out, task_path, app_path), register_key) as registry:
        write_json_atomic(out, value)
        sha = hashlib.sha256(out.read_bytes()).hexdigest()
        write_json_atomic(task_path, task)
        write_json_atomic(app_path, app)
        if args.register:
            update_registry(registry, args.map_id, args.version, out, sha, len(value['surfaces']),
                            'mapped from %s' % pcd_path.name)
    print(json.dumps({
        'ok': True, 'map': str(out), 'sha256': sha, 'surfaces': len(value['surfaces']),
        'start': start, 'goal': goal, 'app': str(app_path), 'task': str(task_path),
        'points': len(points), 'horizontal': len(horizontal), 'build': build,
        'normal_filter': info,
    }, ensure_ascii=False, indent=1))
    print('NEXT: python3 -B %s --app %s --execute --interactive --rviz'
          % (FRAMEWORK / 'nodes/app_runner.py', app_path))


if __name__ == '__main__':
    main()
