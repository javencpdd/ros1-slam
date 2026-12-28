"""Inspect a single, approximately planar floor. Never inpaint missing support."""
from collections import Counter
import numpy as np

# Offline reconstruction parameters, in metres. Not robot motion limits.
CELL = .15
TILE = 3 * CELL
BAND = .035
HEADROOM = .60
MIN_SAMPLES = 4
SINGLE_RETURN = .12
NEIGHBOUR_M = .035
DENSE_SAMPLES = 12
MAX_GRID_CELLS = 100000


def _tile_medians(xyz):
    # Each tile has one vote, regardless of distance to the scanner.
    keys = np.floor(xyz[:, :2] / TILE).astype(np.int64)
    order = np.lexsort((keys[:, 0], keys[:, 1]))
    starts = np.flatnonzero(np.any(np.diff(keys[order], axis=0), axis=1)) + 1
    return np.asarray([np.median(xyz[g], axis=0)
                       for g in np.split(order, starts) if len(g) >= MIN_SAMPLES])


def align_flat_floor(points, hint, bounds):
    """Fit a low-tilt plane and apply ONE rigid transform to the original cloud."""
    if np.max(np.abs(points[:, :3])) > 10000:
        raise ValueError('坐标超出室内米制范围')
    x, y, z = points[:, :3].T
    left, bottom, right, top = (v * CELL for v in bounds)
    seed = ((x >= left) & (x < right) & (y >= bottom) & (y < top)
            & (np.abs(z - hint) <= .16))
    tiles = _tile_medians(points[seed, :3])
    if len(tiles) < 12:
        raise ValueError('近地样本不足，无法估计平地')
    design = np.column_stack((tiles[:, :2], np.ones(len(tiles))))
    use = np.ones(len(tiles), dtype=bool)
    for limit in (.08, .05, BAND, BAND):
        fit, _, rank, _ = np.linalg.lstsq(design[use], tiles[use, 2], rcond=None)
        if rank != 3:
            raise ValueError('地面样本共线')
        error = np.abs(design @ fit - tiles[:, 2])
        use = error <= limit
        if use.sum() < max(12, .65 * len(tiles)):
            raise ValueError('缺少占主导的单层平地，需另行分区')
    a, b, c = fit
    if np.hypot(a, b) > .06 or abs(c - hint) > .08:
        raise ValueError('地面倾角或基准与给定高度不符')
    normal = np.array([-a, -b, 1.])
    normal /= np.linalg.norm(normal)
    # Right handed basis with x oriented along the projected input x axis.
    lateral = np.cross(normal, [1., 0., 0.])
    lateral /= np.linalg.norm(lateral)
    rotation = np.array([np.cross(lateral, normal), lateral, normal])
    offset = np.array([0., 0., -c * normal[2]])
    points[:, :3] = points[:, :3] @ rotation.T + offset
    return dict(rotation=rotation.tolist(), translation_m=offset.tolist(),
                floor_plane_z=fit.tolist(), tiles=len(tiles), inliers=int(use.sum()),
                residual_p95_m=float(np.percentile(error[use], 95)))


def component_sizes(cells):
    todo = set(cells)
    sizes = []
    while todo:
        stack = [todo.pop()]
        n = 0
        while stack:
            i, j = stack.pop()
            n += 1
            for xy in ((i+1, j), (i-1, j), (i, j+1), (i, j-1)):
                if xy in todo:
                    todo.remove(xy)
                    stack.append(xy)
        sizes.append(n)
    return sorted(sizes, reverse=True)


def _corroborated(xyz, query):
    """Check uncertain returns against all same-side neighbours.

    A return in a vetoed cell can still confirm a thin leg in a neighbouring
    cell. Query heights are below SINGLE_RETURN, so more distant heights can
    be excluded from the index without changing the 3D distance test.
    """
    from itertools import product
    buckets = {}
    offsets = list(product((-1, 0, 1), repeat=3))
    candidates = np.flatnonzero(np.abs(xyz[:, 2]) <= SINGLE_RETURN + NEIGHBOUR_M)
    keys = np.floor(xyz[candidates] / NEIGHBOUR_M).astype(np.int64)
    for k, key in zip(candidates, keys):
        buckets.setdefault(tuple(key), []).append(k)

    def has_neighbour(k):
        point = xyz[k]
        x, y, z = np.floor(point / NEIGHBOUR_M).astype(int).tolist()
        for dx, dy, dz in offsets:
            for other in buckets.get((x+dx, y+dy, z+dz), ()):
                if other != k:
                    delta = point - xyz[other]
                    if delta @ delta <= NEIGHBOUR_M**2:
                        return True
        return False

    return [k for k in np.flatnonzero(query) if has_neighbour(k)]


def rasterize(xyz, legacy_keep, bounds):
    """Absolute cell indices, with support, obstacle and unknown mutually exclusive."""
    x0, y0, x1, y1 = bounds
    width, size = x1 - x0, (x1 - x0) * (y1 - y0)
    if width <= 0 or y1 <= y0 or size > MAX_GRID_CELLS:
        raise ValueError('栅格边界不合法或区域过大')
    indices = np.floor(xyz[:, :2] / CELL + 1e-9).astype(np.int64)
    i, j = indices.T
    inside = (i >= x0) & (i < x1) & (j >= y0) & (j < y1)
    ids = (j[inside] - y0) * width + i[inside] - x0
    z = xyz[inside, 2]
    near = np.abs(z) <= BAND
    above = (z > BAND) & (z <= HEADROOM)
    bins = ids[near]

    def histogram(mask):
        return np.bincount(ids[mask], minlength=size)

    # Repeated scans of one spot do not establish support across a cell.
    halves = np.floor(xyz[inside, :2][near] * (2 / CELL) + 1e-9).astype(np.int64) % 2
    quadrants = np.bincount(4*bins + 2*halves[:, 1] + halves[:, 0],
                            minlength=4*size).reshape(size, 4)
    spread = (quadrants > 0).sum(axis=1)
    raw = quadrants.sum(axis=1)
    old = histogram(near & legacy_keep[inside])
    blocked = histogram(above)
    below = histogram(z < -BAND)
    # Sparse near-plane scatter occurs even on dense, level returns. A lone
    # low outlier is discounted only with broad, dense floor observations.
    # Keep its count in the audit. Coherent evidence always vetoes.
    dense = (raw >= DENSE_SAMPLES) & (spread >= 3)
    def confirmed_cells(mask, counts):
        veto = (counts >= 4) | (histogram(mask & (np.abs(z) >= SINGLE_RETURN)) > 0)
        side_ids = ids[mask]
        hits = _corroborated(xyz[inside][mask], ~veto[side_ids])
        veto[side_ids[hits]] = True
        return veto

    raised = confirmed_cells(above, blocked)
    lower = confirmed_cells(z < -BAND, below)
    count = np.maximum(raw, 1)
    mean = np.bincount(bins, weights=z[near], minlength=size) / count
    variance = np.bincount(bins, weights=z[near]**2, minlength=size) / count - mean**2
    rows, support, obstacles = [], set(), set()
    reasons = Counter()
    for idx in range(size):
        cell = (x0 + idx % width, y0 + idx // width)
        if raised[idx]:
            status = 'obstacle'
            obstacles.add(cell)
        elif lower[idx]:
            status = 'lower_return'
        elif (blocked[idx] or below[idx]) and not dense[idx]:
            status = 'conflict'
        elif raw[idx] == 0:
            status = 'unobserved'
        elif raw[idx] < MIN_SAMPLES or spread[idx] < 2:
            status = 'sparse'
        else:
            status = 'support'
            support.add(cell)
        reasons[status] += 1
        rows.append([*cell, status, int(raw[idx]), int(old[idx]), int(blocked[idx]),
                     int(below[idx]), round(float(mean[idx]), 6) if raw[idx] else None,
                     round(max(0., float(variance[idx])), 9) if raw[idx] else None])
    if not support:
        raise ValueError('没有足够的实测支撑格')
    stats = dict(support=len(support), obstacle=len(obstacles),
                 unknown=size-len(support)-len(obstacles), reasons=dict(reasons),
                 observed_floor=int((raw > 0).sum()), legacy_floor=int((old > 0).sum()),
                 outside_points=int((~inside).sum()), components_4=component_sizes(support))
    return support, obstacles, dict(summary=stats, bounds_ij=list(bounds), cell_m=CELL,
                                    ground_band_m=BAND, obstacle_top_m=HEADROOM,
                                    min_samples=MIN_SAMPLES, min_quadrants=2,
                                    single_return_m=SINGLE_RETURN, neighbour_m=NEIGHBOUR_M,
                                    neighbour_policy='all_same_side',
                                    dense_samples=DENSE_SAMPLES,
                                    columns=['i', 'j', 'status', 'ground', 'legacy_ground',
                                             'obstacle', 'below', 'mean_m', 'variance_m2'],
                                    cells=rows)
