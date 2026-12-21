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



def _plane_slope_deg(by_key, sid, ix, iy, resolution, tolerance=0.02):
    """Fit a local plane to cell means; return slope degrees when planar."""
    samples = []
    for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1),
                   (1, 1), (1, -1), (-1, 1), (-1, -1)):
        item = by_key.get((sid, ix + dx, iy + dy))
        if not item or not item.get('covered'):
            continue
        samples.append((dx * resolution, dy * resolution, float(item['z_mean'])))
    if len(samples) < 3:
        return None
    sxx = sxy = sx = syy = sy = s = sz = sxz = syz = 0.0
    for x, y, z in samples:
        sxx += x * x; sxy += x * y; sx += x
        syy += y * y; sy += y; s += 1.0
        sz += z; sxz += x * z; syz += y * z
    # Solve normal equations for z = a*x + b*y + c; reject degenerate layouts.
    m = [[sxx, sxy, sx, sxz], [sxy, syy, sy, syz], [sx, sy, s, sz]]
    for col in range(3):
        pivot = max(range(col, 3), key=lambda r: abs(m[r][col]))
        if abs(m[pivot][col]) < 1e-12:
            return None
        m[col], m[pivot] = m[pivot], m[col]
        div = m[col][col]
        for j in range(col, 4):
            m[col][j] /= div
        for r in range(3):
            if r == col:
                continue
            factor = m[r][col]
            for j in range(col, 4):
                m[r][j] -= factor * m[col][j]
    a, b, c = m[0][3], m[1][3], m[2][3]
    residual = max(abs(a * x + b * y + c - z) for x, y, z in samples)
    if residual > max(tolerance, 1e-6):
        return None
    return math.degrees(math.atan2(math.hypot(a, b), 1.0))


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

    # Neighbor step/slope from retained cell means.  A stair step is a sharp
    # jump from a flat tread (one side flat) while a continuous slope/curved
    # surface keeps a consistent elevation trend across the local neighborhood;
    # never decide "step" merely because a local plane fit is underdetermined.
    by_key = {(item['surface_id'], item['ix'], item['iy']): item for item in obs_cells}

    def axis_slope(item, sid, ix, iy, dx, dy):
        pos = by_key.get((sid, ix + dx, iy + dy))
        neg = by_key.get((sid, ix - dx, iy - dy))
        pos_cov = bool(pos and pos.get('covered') and not pos.get('unknown'))
        neg_cov = bool(neg and neg.get('covered') and not neg.get('unknown'))
        z0 = float(item['z_mean'])
        if pos_cov and neg_cov:
            d_pos = float(pos['z_mean']) - z0
            d_neg = z0 - float(neg['z_mean'])
            if abs(d_pos) > 1e-9 and abs(d_neg) > 1e-9 and d_pos * d_neg > 0:
                return math.degrees(math.atan2((abs(d_pos) + abs(d_neg)) / 2.0,
                                               resolution))
            return None
        if pos_cov and not neg_cov:
            delta = abs(float(pos['z_mean']) - z0)
            return math.degrees(math.atan2(delta, resolution)) if delta > 1e-9 else None
        if neg_cov and not pos_cov:
            delta = abs(float(neg['z_mean']) - z0)
            return math.degrees(math.atan2(delta, resolution)) if delta > 1e-9 else None
        return None

    for item in obs_cells:
        if not item.get('covered') or item.get('unknown'):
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
        axis_slopes = [value for value in (
            axis_slope(item, sid, ix, iy, 1, 0),
            axis_slope(item, sid, ix, iy, 0, 1),
            _plane_slope_deg(by_key, sid, ix, iy, resolution))
            if value is not None and value > 0.05]
        if axis_slopes:
            # Continuous directional slope (planar or curved) is a slope even
            # when the per-cell rise exceeds the stair split.
            item['step_height_m'] = 0.0
            item['slope_deg'] = round(max(axis_slopes), 6)
            item['step_kind'] = 'slope'
        else:
            item['step_height_m'] = round(max(steps), 6) if steps else None
            flat_evidence = bool(slopes)
            if steps and max(steps) > step_split_m:
                if flat_evidence:
                    item['step_kind'] = 'step'
                    item['slope_deg'] = 0.0
                else:
                    # A jump without a flat tread or continuous trend cannot be
                    # reliably called a step; keep it unknown (fail closed).
                    item['unknown'] = True
                    item['step_kind'] = 'unknown'
                    item['slope_deg'] = None
            elif slopes:
                item['slope_deg'] = round(max(slopes), 6)
            elif steps:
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
