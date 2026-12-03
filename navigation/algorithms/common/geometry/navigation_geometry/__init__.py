"""Shared geometry for support-map coverage and trajectory checks."""
import math

__all__ = ['EPS', 'cell_snap', 'contains_xy', 'decode_cells', 'encode_cells', 'surface_cells']

EPS = 1e-9  # Existing absolute-grid boundary convention.


def cell_snap(x, res, eps=EPS):
    """绝对索引，商加 epsilon 再 floor。

    冻结自 representation/support_map.py:157 `math.floor(x / resolution + 1e-9)`。
    x=0.3, res=0.1 → 3。epsilon 吸收「x=k*res 的浮点商是 (k-ε)」这一类误差，
    使世界坐标恰为格边界时判给右格（左闭右开约定）。
    """
    return math.floor(x / res + eps)


def encode_cells(cells):
    """Occupied (i, j) cells -> row-major run-length runs [[j, i0, count], ...].

    Indices are absolute grid indices: cell (i, j) spans
    [i*resolution, (i+1)*resolution) in map coordinates.
    """
    rows = {}
    for i, j in cells:
        rows.setdefault(int(j), []).append(int(i))
    runs = []
    for j in sorted(rows):
        xs = sorted(set(rows[j]))
        start = previous = xs[0]
        for x in xs[1:]:
            if x == previous + 1:
                previous = x
                continue
            runs.append([j, start, previous - start + 1])
            start = previous = x
        runs.append([j, start, previous - start + 1])
    return runs


def decode_cells(payload):
    """Runs payload -> set of (i, j). Empty/None -> None (bbox fallback)."""
    if not payload or not payload.get('runs'):
        return None
    cells = set()
    for j, start, count in payload['runs']:
        for i in range(start, start + count):
            cells.add((int(i), int(j)))
    return cells


def surface_cells(surface):
    """Decoded cell set attached to a surface, or None when it carries none."""
    return decode_cells(surface.get('cells'))


def contains_xy(surface, resolution, x, y, margin=0.0, cells=None):
    """Is (x, y) inside the surface, shrunk by ``margin`` metres?

    With a real cell set (map v3) the answer is the pose's own cell: the set
    already excludes floor that was never observed (under furniture), so the
    body-radius margin is not applied again -- collision margins belong to the
    obstacle layer, not to support membership.
    Cell-less maps use the historical footprint. A negative margin expands
    the covered area by distance from the nearest observed cell.
    """
    box = surface['footprint']
    if cells is None:
        return (box['min_x'] + margin - 1e-9 <= x <= box['max_x'] - margin + 1e-9
                and box['min_y'] + margin - 1e-9 <= y <= box['max_y'] - margin + 1e-9)
    if margin >= 0:
        # 2026-11-18（M3）：cell_snap 口径（商 +1e-9 再 floor），ε 逐字来自本处历史实现；
        # 调用面横跨 planner/validator/local_planner 三子系统，行为必须零变化。
        return (cell_snap(x, resolution),
                cell_snap(y, resolution)) in cells
    padding = -margin
    i0 = cell_snap(x - padding, resolution)
    i1 = cell_snap(x + padding, resolution)
    j0 = cell_snap(y - padding, resolution)
    j1 = cell_snap(y + padding, resolution)
    for i in range(i0, i1 + 1):
        for j in range(j0, j1 + 1):
            if (i, j) not in cells:
                continue
            dx = max(i * resolution - x, 0.0, x - (i + 1) * resolution)
            dy = max(j * resolution - y, 0.0, y - (j + 1) * resolution)
            if math.hypot(dx, dy) <= padding:
                return True
    return False
