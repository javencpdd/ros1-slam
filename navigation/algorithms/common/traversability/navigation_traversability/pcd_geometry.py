"""Raw PCD geometry extraction for traversability_map/v1.

The extractor keeps per-cell raw elevation statistics before any surface
averaging, so two clouds that collapse to the same mean surface still retain
different step/roughness/coverage information.
"""
import io
import math
import struct
from pathlib import Path

from .map_v1 import MapError, surface_cells


def read_pcd(path):
    raw = Path(path).read_bytes()
    header, position = {}, 0
    while True:
        end = raw.find(b'\n', position)
        if end < 0:
            raise MapError('E_TRAV_OBSERVATION_INVALID', 'PCD header has no DATA line')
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
    fields = header.get('FIELDS', ['x', 'y', 'z'])
    sizes = [int(v) for v in header.get('SIZE', ['4', '4', '4'])]
    types = header.get('TYPE', ['F', 'F', 'F'])
    counts = [int(v) for v in header.get('COUNT', ['1', '1', '1'])]
    if data_type == 'ascii':
        points = []
        for line in raw[position:].decode('ascii', 'ignore').splitlines():
            if not line.strip():
                continue
            parts = line.split()
            if len(parts) < 3:
                continue
            points.append((float(parts[0]), float(parts[1]), float(parts[2])))
        return points[:count]
    if data_type != 'binary':
        raise MapError('E_TRAV_OBSERVATION_INVALID', 'unsupported PCD DATA type: %s' % data_type)
    fmt_map = {'F': 'f', 'U': 'I', 'I': 'i'}
    try:
        import numpy as np
        names, formats, offsets, offset = [], [], [], 0
        for name, size, kind, repeat in zip(fields, sizes, types, counts):
            names.append(name)
            formats.append(np.dtype('<%s%d' % (fmt_map[kind], size)).newbyteorder() if False else
                           ('<f4' if kind == 'F' and size == 4 else
                            '<f8' if kind == 'F' else '<u4' if kind == 'U' else '<i4'))
            offsets.append(offset)
            offset += size * repeat
        table = np.frombuffer(raw, dtype={'names': names, 'formats': formats,
                                          'offsets': offsets, 'itemsize': offset},
                              count=count, offset=position)
        return [(float(row[0]), float(row[1]), float(row[2])) for row in table]
    except Exception:
        pass
    # Pure Python fallback for standard x/y/z float32 binary PCD.
    fmt = '<fff'
    size = struct.calcsize(fmt)
    points = []
    for index in range(count):
        start = position + index * size
        if start + size > len(raw):
            break
        points.append(struct.unpack_from(fmt, raw, start))
    return points


def _cell_center(cell, resolution):
    return ((cell[0] + 0.5) * resolution, (cell[1] + 0.5) * resolution)


def _assign_surface(px, py, pz, surfaces, resolution, band, cell_cache):
    candidates = []
    for surface in surfaces:
        sid = surface['surface_id']
        cells = cell_cache.get(sid)
        if cells is None:
            cells = surface_cells(surface)
            cell_cache[sid] = cells
        if cells is None:
            continue
        ix = math.floor(px / resolution + 1e-9)
        iy = math.floor(py / resolution + 1e-9)
        if (ix, iy) not in cells:
            continue
        dz = abs(pz - float(surface.get('z_reference', 0.0)))
        if dz <= band:
            candidates.append((dz, sid, ix, iy, surface))
    if not candidates:
        return None
    candidates.sort(key=lambda item: (item[0], item[1]))
    return candidates[0][1:]


def extract_observation(points, support_map, *, resolution=None, frame=None,
                        observation_id='pcd-observation', source='pcd',
                        stamp=0.0, support_band_m=0.25,
                        overhead_band_m=0.25, step_split_m=0.06,
                        coverage=None, validity=None):
    """Extract raw per-cell terrain observations from PCD points.

    Support points are assigned to support-map surface cells by XY and z band;
    per-cell min/max/mean elevation and intra-cell roughness are retained before
    any surface-level averaging.  Overhead clearance is computed only from
    observed points strictly above the support band; absence remains unknown.
    """
    if support_map.get('kind') != 'support_map':
        raise MapError('E_TRAV_MAP_MISMATCH', 'support_map required')
    resolution = float(resolution if resolution is not None else support_map.get('resolution', 0.0))
    if not math.isfinite(resolution) or resolution <= 0:
        raise MapError('E_TRAV_OBSERVATION_INVALID', 'resolution must be positive')
    frame = frame or support_map.get('frame', 'map')
    surfaces = [s for s in support_map.get('surfaces') or []
                if s.get('traversability') == 'supported']
    cell_cache = {}
    ground, overhead = {}, {}
    for raw in points:
        if len(raw) < 3:
            continue
        px, py, pz = float(raw[0]), float(raw[1]), float(raw[2])
        if not all(math.isfinite(v) for v in (px, py, pz)):
            continue
        assigned = _assign_surface(px, py, pz, surfaces, resolution, support_band_m, cell_cache)
        if assigned is not None:
            sid, ix, iy, _surface = assigned
            ground.setdefault((sid, ix, iy), []).append(pz)
            continue
        # Points above the support band are potential overhead obstacles.
        ix = math.floor(px / resolution + 1e-9)
        iy = math.floor(py / resolution + 1e-9)
        for surface in surfaces:
            sid = surface['surface_id']
            cells = cell_cache.get(sid)
            if cells is None:
                cells = surface_cells(surface)
                cell_cache[sid] = cells
            if cells is None or (ix, iy) not in cells:
                continue
            z_ref = float(surface.get('z_reference', 0.0))
            if pz > z_ref + support_band_m:
                overhead.setdefault((sid, ix, iy), []).append(pz)

    obs_cells = []
    all_keys = set()
    for surface in surfaces:
        sid = surface['surface_id']
        cells = cell_cache.get(sid)
        if cells is None:
            cells = surface_cells(surface)
            cell_cache[sid] = cells
        if cells is None:
            continue
        all_keys.update((sid, ix, iy) for ix, iy in cells)

    # Compute contiguous covered cell runs per surface for support width.
    covered_by_surface = {}
    for key, values in ground.items():
        covered_by_surface.setdefault(key[0], set()).add((key[1], key[2]))

    def run_width(sid, ix, iy):
        cells = covered_by_surface.get(sid, set())
        if not cells:
            return 0.0
        rx = 1
        x = ix - 1
        while (x, iy) in cells:
            rx += 1
            x -= 1
        x = ix + 1
        while (x, iy) in cells:
            rx += 1
            x += 1
        ry = 1
        y = iy - 1
        while (ix, y) in cells:
            ry += 1
            y -= 1
        y = iy + 1
        while (ix, y) in cells:
            ry += 1
            y += 1
        return float(resolution * min(rx, ry))

    for sid, ix, iy in sorted(all_keys):
        values = ground.get((sid, ix, iy))
        surface = next((s for s in surfaces if s['surface_id'] == sid), None)
        if not values:
            obs_cells.append({
                'surface_id': sid, 'ix': int(ix), 'iy': int(iy),
                'covered': False, 'unknown': True, 'point_count': 0,
                'confidence': None, 'source': source, 'method': 'raw_pcd_cell',
            })
            continue
        z_min, z_max = min(values), max(values)
        z_mean = sum(values) / len(values)
        ohz = overhead.get((sid, ix, iy), [])
        overhead_clearance = (min(ohz) - float(surface.get('z_reference', 0.0))) if ohz else None
        obs_cells.append({
            'surface_id': sid, 'ix': int(ix), 'iy': int(iy),
            'covered': True, 'unknown': False, 'point_count': len(values),
            'z_min': round(z_min, 6), 'z_max': round(z_max, 6),
            'z_mean': round(z_mean, 6), 'roughness_m': round(z_max - z_min, 6),
            'overhead_clearance_m': (None if overhead_clearance is None
                                     else round(overhead_clearance, 6)),
            'support_width_m': round(run_width(sid, ix, iy), 6),
            'confidence': 1.0 if len(values) >= 3 else (0.5 if len(values) >= 1 else 0.0),
            'source': source, 'method': 'raw_pcd_cell',
        })

    # Neighbor step/slope from retained cell means (step split keeps stairs
    # from being double-counted as continuous slope).
    by_key = {(item['surface_id'], item['ix'], item['iy']): item for item in obs_cells}
    for item in obs_cells:
        if not item.get('covered'):
            continue
        sid, ix, iy = item['surface_id'], item['ix'], item['iy']
        steps, slopes = [], []
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            other = by_key.get((sid, ix + dx, iy + dy))
            if not other or not other.get('covered'):
                continue
            delta = abs(float(item['z_mean']) - float(other['z_mean']))
            steps.append(delta)
            if delta <= step_split_m:
                slopes.append(math.degrees(math.atan2(delta, resolution)))
        item['step_height_m'] = round(max(steps), 6) if steps else None
        if steps and max(steps) > step_split_m:
            item['step_kind'] = 'step'
        if slopes:
            item['slope_deg'] = round(max(slopes), 6)
        elif steps:
            # Neighbor elevation jump exceeds the step split: classify as a
            # step, not as a continuous slope (a stair riser is not a ramp).
            item['step_kind'] = 'step'
            item['slope_deg'] = 0.0
        else:
            item['slope_deg'] = None

    return {
        'schema': 'terrain_observation/v1',
        'observation_id': observation_id,
        'source': source,
        'frame': frame,
        'map_id': support_map.get('map_id'),
        'map_version': support_map.get('map_version'),
        'resolution': resolution,
        'stamp': stamp,
        'coverage': coverage or {
            'extent_m': [min((x + 0.5) * resolution for _, x, _ in all_keys)
                         if all_keys else 0.0,
                         0.0,
                         max((x + 0.5) * resolution for _, x, _ in all_keys)
                         if all_keys else 0.0,
                         0.0],
            'resolution_m': resolution,
            'covered_cells': len(ground),
            'total_cells': len(all_keys),
            'method': 'raw_pcd_cell',
        },
        'unknown_policy': 'keep_unknown',
        'validity': validity or {'max_age_s': 3600.0},
        'cells': obs_cells,
    }
