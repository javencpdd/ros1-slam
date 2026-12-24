"""有界 A* 支撑图全局规划设计层（R652）。

图模型（消费 map.v1 support_map，由 representation 生产者构造）：
  节点＝(surface_id, ix, iy)——支撑面足迹内、traversability=supported 的栅格；
  邻接＝面内 8 邻（不出足迹）；**跨面只走显式声明的 edges**（断桥不误连的规划层落点），
  bidirectional=false 的边只可 to 方向通行；桥接＝两足迹最近格对。
预算＝最大展开节点数（超限＝E_PLAN_BUDGET_EXCEEDED，拒绝而非「无路」）；
取消＝每次弹出检查谓词（E_PLAN_CANCELLED）；诊断＝展开数/路径/分段/转层记录
（分段即「切单调段」主路线的规划层供给）。
A4 落点：路径每点落在其分段面的支撑足迹内（正例有支撑且连续安全）；
负例＝目标无面/目标在不可通行面/单向边不可达/预算耗尽/取消——各有理由码不冒充无路。
"""
import heapq
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
try:
    from repo_paths import find
    _GEOMETRY = find('navigation/algorithms/common/geometry')
except ModuleNotFoundError:  # 安装空间：<prefix>/lib/<pkg>，公共 pip 包与 support_map/nav_grid 在 dist-packages
    _GEOMETRY = HERE.parents[1] / 'lib' / 'python3' / 'dist-packages'
sys.path.insert(0, str(_GEOMETRY))
try:
    import navigation_interfaces.validator as contract  # R1-02 独立契约包
except ModuleNotFoundError:  # 构建期安装前的源码树回退（仅独立包）
    for _p in Path(__file__).resolve().parents:
        _cand = _p / 'navigation'/ 'navigation'/ 'interfaces'
        if _cand.is_dir():
            sys.path.insert(0, str(_cand))
            break
    import navigation_interfaces.validator as contract
import support_map as rep  # noqa: E402
from nav_grid import indexing as _grid  # noqa: E402
try:
    from navigation_traversability.map_v1 import (  # noqa: E402
    horizontal_envelope, sweep_point_open, verify_route_path,
    verify_view_for_map, MapError,
)
except ModuleNotFoundError:
    _TRAV = next((p / 'navigation/algorithms/common/traversability' for p in Path(__file__).resolve().parents
                  if (p / 'navigation/algorithms').is_dir()), None)
    if _TRAV is not None:
        sys.path.insert(0, str(_TRAV))
    from navigation_traversability.map_v1 import (  # noqa: E402
        horizontal_envelope, sweep_point_open, verify_route_path,
        verify_view_for_map, MapError,
    )


class PlannerError(Exception):
    def __init__(self, code, detail):
        super().__init__(code + ': ' + detail)
        self.code = code
        self.detail = detail


def _cells(surface, resolution, map_resolution=None):
    """Real RLE cells when the map carries them at this resolution, else the box."""
    payload = surface.get('cells') if isinstance(surface, dict) else None
    if payload and map_resolution is not None and abs(resolution - map_resolution) < 1e-12:
        decoded = rep.decode_cells(payload)
        if decoded:
            return decoded
    footprint = surface['footprint'] if isinstance(surface, dict) else surface
    # 2026-11-18（M4）：cell_center 口径（ceil(v/res - .5) 半格中心），逐字等价。
    x0 = _grid.cell_center(footprint['min_x'], resolution)
    x1 = _grid.cell_center(footprint['max_x'], resolution) - 1
    y0 = _grid.cell_center(footprint['min_y'], resolution)
    y1 = _grid.cell_center(footprint['max_y'], resolution) - 1
    return {(ix, iy) for ix in range(x0, x1 + 1) for iy in range(y0, y1 + 1)}


def _cell_center(ix, iy, resolution):
    return (ix + 0.5) * resolution, (iy + 0.5) * resolution


def _nearest_cell_pair(cells_a, cells_b, cancel=None):
    best, best_d, seen = None, float('inf'), 0
    for ca in cells_a:
        for cb in cells_b:
            seen += 1
            if cancel is not None and seen % 4096 == 0 and cancel():
                raise PlannerError('E_PLAN_CANCELLED', 'portal search cancelled')
            d = math.hypot(ca[0] - cb[0], ca[1] - cb[1])
            if d < best_d:
                best, best_d = (ca, cb), d
    return best


def _nearest_cell_pairs(cells_a, cells_b, cancel=None):
    """All equally near portals on the declared, unfiltered surfaces.

    Occupancy must not move a portal to a more distant pair and thereby create
    a new bridge across a blocked region. Keeping ties permits a safe portal
    alongside a box instead of depending on set iteration order.
    """
    shared = cells_a & cells_b
    if shared:
        return [(cell, cell) for cell in sorted(shared)]
    # A shared cell has distance zero. For disjoint sets, unit-grid neighbors
    # are the shortest possible portals; only wider gaps need the full search.
    adjacent = []
    for index, (x, y) in enumerate(cells_a):
        if cancel is not None and index % 4096 == 0 and cancel():
            raise PlannerError('E_PLAN_CANCELLED', 'portal search cancelled')
        for other in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if other in cells_b:
                adjacent.append(((x, y), other))
    if adjacent:
        return sorted(adjacent)

    best, distance, seen = [], float('inf'), 0
    for a in sorted(cells_a):
        for b in sorted(cells_b):
            seen += 1
            if cancel is not None and seen % 4096 == 0 and cancel():
                raise PlannerError('E_PLAN_CANCELLED', 'portal search cancelled')
            squared = (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2
            if squared < distance:
                best, distance = [(a, b)], squared
            elif squared == distance:
                best.append((a, b))
    return best


def _intersects_box(a, b, lower, upper):
    """Closed 3D segment/AABB intersection, including tangency (no sampling)."""
    lo, hi = 0.0, 1.0
    for axis in range(3):
        delta = b[axis] - a[axis]
        if abs(delta) <= 1e-12:
            if not lower[axis] <= a[axis] <= upper[axis]:
                return False
        else:
            near, far = sorted(((lower[axis] - a[axis]) / delta,
                                (upper[axis] - a[axis]) / delta))
            lo, hi = max(lo, near), min(hi, far)
            if lo > hi:
                return False
    return True


def plan(value, start, goal, budget=20000, cancel=None, resolution=None,
         min_clearance_m=None, robot_radius_m=None, robot_height_m=None,
         goal_surface_id=None, start_surface_id=None, traversability_map=None,
         _body_sweep=False):
    """start/goal＝(x, y, z)；多层面同 XY 时按 z 最近面消歧。返回路径与诊断。"""
    try:
        contract.validate('map', value, allow_obstacles=True)
    except contract.ContractError as error:
        raise PlannerError('E_PLAN_MAP_INVALID', '%s: %s' % (error.code, error.detail))
    if value['kind'] != 'support_map':
        raise PlannerError('E_PLAN_MAP_KIND', 'a spatial planner requires a support map')
    view_index = None
    if traversability_map is not None:
        try:
            view_index = verify_view_for_map(traversability_map, value)
        except MapError as error:
            raise PlannerError(error.code, str(error))
    schema = value['schema_version']
    map_resolution = value['resolution']
    resolution = map_resolution if resolution is None else resolution
    surfaces = {s['surface_id']: s for s in value['surfaces']}
    obstacles = value.get('obstacles', [])
    for name, number in (('robot_radius_m', robot_radius_m), ('robot_height_m', robot_height_m)):
        if number is None and not obstacles:
            continue
        if (isinstance(number, bool) or not isinstance(number, (int, float))
                or not math.isfinite(number) or number < 0
                or (name == 'robot_height_m' and number == 0)):
            raise PlannerError('E_PLAN_INPUT', '%s must be explicit, finite and %s' %
                               (name, 'positive' if name == 'robot_height_m' else 'nonnegative'))
    if (isinstance(resolution, bool) or not isinstance(resolution, (int, float))
            or not math.isfinite(resolution) or resolution <= 0):
        raise PlannerError('E_PLAN_INPUT', 'resolution must be finite and positive')
    if schema == 3 and abs(resolution - map_resolution) >= 1e-12 and any(
            'cells' in surface for surface in surfaces.values()):
        raise PlannerError('E_PLAN_INPUT', 'cannot resample a map/v3 support cell mask')
    for label, point in (('start', start), ('goal', goal)):
        if (not isinstance(point, (tuple, list)) or len(point) != 3
                or any(isinstance(n, bool) or not isinstance(n, (int, float))
                       or not math.isfinite(n) for n in point)):
            raise PlannerError('E_PLAN_INPUT', '%s must contain three finite numbers' % label)

    if view_index is not None and obstacles:
        # robot_radius_m already includes the global planner's clearance.
        try:
            envelope = horizontal_envelope(traversability_map)
        except MapError as error:
            raise PlannerError(error.code, str(error))
        robot_radius_m = max(robot_radius_m, envelope.obstacle_radius_m)

    # Inflated obstacle AABBs and surface footprints are invariant for this
    # plan call; precompute compact tuples for the hot edge-expansion loop.
    inflated_obstacles = tuple(
        ((obstacle['min'][0] - robot_radius_m,
          obstacle['min'][1] - robot_radius_m,
          obstacle['min'][2] - robot_height_m),
         (obstacle['max'][0] + robot_radius_m,
          obstacle['max'][1] + robot_radius_m, obstacle['max'][2] - 1e-9))
        for obstacle in obstacles)
    surface_boxes = tuple(
        (surface['surface_id'], surface['footprint']['min_x'],
         surface['footprint']['max_x'], surface['footprint']['min_y'],
         surface['footprint']['max_y'], float(surface['z_reference']))
        for surface in value['surfaces'])

    obstacle_buckets = None
    obstacle_cell = 2.0
    if len(inflated_obstacles) >= 8:
        obstacle_buckets = {}
        for index, (lower, upper) in enumerate(inflated_obstacles):
            cx0 = int(math.floor(lower[0] / obstacle_cell))
            cx1 = int(math.floor(upper[0] / obstacle_cell))
            cy0 = int(math.floor(lower[1] / obstacle_cell))
            cy1 = int(math.floor(upper[1] / obstacle_cell))
            for cx in range(cx0, cx1 + 1):
                for cy in range(cy0, cy1 + 1):
                    obstacle_buckets.setdefault((cx, cy), []).append(index)

    def obstacle_free(a, b):
        # Conservative square enclosing the circular XY footprint, extruded
        # from support z through robot_height_m. Touching an obstacle's top
        # from above is support contact, not penetration; sides/top are closed.
        if obstacle_buckets is None:
            for lower, upper in inflated_obstacles:
                if _intersects_box(a, b, lower, upper):
                    return False
            return True
        cx0 = int(math.floor(min(a[0], b[0]) / obstacle_cell))
        cx1 = int(math.floor(max(a[0], b[0]) / obstacle_cell))
        cy0 = int(math.floor(min(a[1], b[1]) / obstacle_cell))
        cy1 = int(math.floor(max(a[1], b[1]) / obstacle_cell))
        seen = set()
        for cx in range(cx0, cx1 + 1):
            for cy in range(cy0, cy1 + 1):
                for index in obstacle_buckets.get((cx, cy), ()):
                    if index in seen:
                        continue
                    seen.add(index)
                    lower, upper = inflated_obstacles[index]
                    if _intersects_box(a, b, lower, upper):
                        return False
        return True

    def xyz(sid, cell):
        return (*_cell_center(*cell, resolution), surfaces[sid]['z_reference'])
    if min_clearance_m is not None and (
            isinstance(min_clearance_m, bool) or not isinstance(min_clearance_m, (int, float))
            or not math.isfinite(min_clearance_m) or min_clearance_m < 0):
        raise PlannerError('E_PLAN_INPUT', 'min_clearance_m must be finite and nonnegative')
    clearance_margin = None if min_clearance_m is None else float(min_clearance_m)

    def has_clearance(x, y, z):
        if clearance_margin is None:
            return True
        for _sid, min_x, max_x, min_y, max_y, surface_z in surface_boxes:
            if (surface_z > z + 1e-9
                    and min_x <= x <= max_x and min_y <= y <= max_y
                    and surface_z - z < clearance_margin - 1e-9):
                return False
        return True

    def segment_has_clearance(a, b, z):
        """面内边也核验连续线段，防止细低顶落在两个栅格中心之间。"""
        if clearance_margin is None:
            return True
        for _sid, min_x, max_x, min_y, max_y, surface_z in surface_boxes:
            height = surface_z - z
            if not (1e-9 < height < clearance_margin - 1e-9):
                continue
            lo, hi = 0.0, 1.0
            for axis, lower, upper in ((0, min_x, max_x), (1, min_y, max_y)):
                delta = b[axis] - a[axis]
                if abs(delta) <= 1e-12:
                    if not lower <= a[axis] <= upper:
                        lo, hi = 1.0, 0.0
                        break
                else:
                    near, far = sorted(((lower - a[axis]) / delta,
                                        (upper - a[axis]) / delta))
                    lo, hi = max(lo, near), min(hi, far)
            if lo <= hi:
                return False
        return True

    def portal_has_clearance(a, b, source, target):
        if clearance_margin is None or clearance_margin <= 2e-9:
            return True
        for sid, min_x, max_x, min_y, max_y, z in surface_boxes:
            if sid in (source, target):
                continue  # Contact with the two supports belongs to the declared portal.
            lower = min_x, min_y, z - clearance_margin + 1e-9
            upper = max_x, max_y, z - 1e-9
            if _intersects_box(a, b, lower, upper):
                return False
        return True

    measured_cells = {
        sid: rep.surface_cells(surface) or set() for sid, surface in surfaces.items()
        if schema == 3 and 'cells' in surface
    }

    def resolve(point, label, surface_id=None):
        px, py, pz = point
        candidates = [(abs(s['z_reference'] - pz), s) for sid, s in surfaces.items()
                      if s['traversability'] == 'supported'
                      and rep.contains_xy(s, map_resolution, px, py,
                                          cells=measured_cells[sid] if sid in measured_cells
                                          else rep.surface_cells(s))]
        if not candidates:
            raise PlannerError('E_PLAN_GOAL_INVALID', '%s 不在任何支撑面足迹内' % label)
        if schema == 3:
            # Keep the existing association window. For measured maps an empty
            # height window is unknown; do not project onto a different floor.
            candidates = [item for item in candidates if item[0] <= 0.10 + 1e-9]
            if not candidates:
                raise PlannerError('E_PLAN_GOAL_INVALID',
                                   '%s height has no measured support within 0.10 m' % label)
        if surface_id is not None:
            matches = [item for item in candidates if item[1]['surface_id'] == surface_id]
            if not matches:
                raise PlannerError('E_PLAN_GOAL_INVALID',
                                   '%s surface_hint %s 不在足迹内' % (label, surface_id))
            return matches[0][1]
        if schema == 3 and label == 'goal':
            nearest = min(item[0] for item in candidates)
            matches = [s for distance, s in candidates if abs(distance - nearest) <= 1e-6]
            if len(matches) != 1:
                raise PlannerError('E_PLAN_GOAL_INVALID', 'goal support is ambiguous; supply a surface hint')
            return matches[0]
        return rep.select_support([item[1] for item in candidates], pz, tolerance=0.10)

    start_surface = resolve(start, 'start', start_surface_id)
    goal_surface = resolve(goal, 'goal', goal_surface_id)

    for label, point, surface in (('start', start, start_surface), ('goal', goal, goal_surface)):
        support_point = (point[0], point[1], surface['z_reference'])
        if not obstacle_free(support_point, support_point):
            raise PlannerError('E_PLAN_OBSTACLE', '%s envelope intersects an obstacle' % label)
        if not has_clearance(point[0], point[1], surface['z_reference']):
            raise PlannerError('E_PLAN_CLEARANCE', '%s clearance < %.6g m' % (label, min_clearance_m))

    consumed = [0]

    def check_cancel(marker):
        consumed[0] += 1
        if cancel is not None and consumed[0] % 128 == 0 and cancel():
            raise PlannerError('E_PLAN_CANCELLED', '取消（%s）' % marker)

    cells = {}
    for sid, surface in surfaces.items():
        if surface['traversability'] == 'supported':
            cells[sid] = (measured_cells[sid] if sid in measured_cells
                          else _cells(surface, resolution, map_resolution))
    # Keep geometry before masking: occupancy never invents a longer portal.
    geometry_cells = cells
    if min_clearance_m is not None:
        filtered = {}
        for sid, layer in cells.items():
            kept = set()
            for ix, iy in layer:
                check_cancel('clearance')
                if has_clearance(*_cell_center(ix, iy, resolution),
                                 surfaces[sid]['z_reference']):
                    kept.add((ix, iy))
            filtered[sid] = kept
        cells = filtered
    if obstacles:
        filtered = {}
        for sid, layer in cells.items():
            kept = set()
            for cell in layer:
                check_cancel('obstacle')
                if obstacle_free(xyz(sid, cell), xyz(sid, cell)):
                    kept.add(cell)
            filtered[sid] = kept
        cells = filtered
    sweep_radius = 0.0
    if view_index is not None:
        sweep_radius = horizontal_envelope(
            traversability_map, body_radius_m=float(robot_radius_m or 0.0)).body_radius_m
        protected = set()
        if _body_sweep:
            for surface, point in ((start_surface, start), (goal_surface, goal)):
                sid = surface['surface_id']
                for cell in cells.get(sid, ()):
                    x, y = _cell_center(cell[0], cell[1], resolution)
                    if (abs(x - point[0]) <= resolution + 1e-9
                            and abs(y - point[1]) <= resolution + 1e-9):
                        protected.add((sid, cell))
        for sid in list(cells):
            z_reference = float(surfaces[sid]['z_reference'])
            kept = set()
            for cell in cells[sid]:
                if _body_sweep:
                    check_cancel('body_sweep')
                    if (sid, cell) in protected:
                        kept.add(cell)
                        continue
                    x, y = _cell_center(cell[0], cell[1], resolution)
                    if not (view_index.cell_passable(sid, cell[0], cell[1])
                            and sweep_point_open(
                                traversability_map, view_index, (x, y, z_reference),
                                resolution, sweep_radius, sid=sid,
                                exempt_cells=view_index.static_box_cells)):
                        continue
                elif not view_index.cell_passable(sid, cell[0], cell[1]):
                    continue
                kept.add(cell)
            cells[sid] = kept

    def node_of(point, surface):
        sid = surface['surface_id']
        if schema == 3 and 'cells' in surface:
            # A connector must stay in the measured endpoint cell. Moving to
            # another cell could cross an unobserved corner or a thin obstacle.
            ix, iy = (_grid.cell_snap(axis, resolution) for axis in point[:2])
            cell = ix, iy
            support_point = (*point[:2], surface['z_reference'])
            center = xyz(sid, cell)
            if view_index is not None and not view_index.cell_passable(sid, ix, iy):
                raise PlannerError('E_TRAV_VIEW_BLOCKED',
                                   'endpoint cell is blocked/unknown in traversability view')
            if (cell not in cells[sid] or not obstacle_free(support_point, center)
                    or not segment_has_clearance(support_point, center, center[2])):
                raise PlannerError('E_PLAN_NO_ROUTE', 'no safe measured cell connector for endpoint')
            return sid, ix, iy
        if schema >= 2:
            support_point = (point[0], point[1], surface['z_reference'])
            # Do not snap a free endpoint through a thin box into another cell.
            candidates = []
            for cell in cells[sid]:
                check_cancel('endpoint')
                if (abs(xyz(sid, cell)[0] - point[0]) <= resolution + 1e-9
                        and abs(xyz(sid, cell)[1] - point[1]) <= resolution + 1e-9
                        and obstacle_free(support_point, xyz(sid, cell))
                        and segment_has_clearance(support_point, xyz(sid, cell),
                                                  surface['z_reference'])):
                    candidates.append(cell)
            if not candidates:
                raise PlannerError('E_PLAN_NO_ROUTE', 'no safe grid connector for endpoint')
            ix, iy = min(candidates, key=lambda cell: (math.dist(support_point, xyz(sid, cell)), cell))
            if view_index is not None and not view_index.cell_passable(sid, ix, iy):
                raise PlannerError('E_TRAV_VIEW_BLOCKED',
                                   'endpoint cell is blocked/unknown in traversability view')
            return sid, ix, iy
        # 2026-11-18（M4）：cell_floor 口径（绝对索引、无 epsilon），逐字等价。
        ix = _grid.cell_floor(point[0], resolution)
        iy = _grid.cell_floor(point[1], resolution)
        if (ix, iy) not in cells[surface['surface_id']]:
            # 2026-11-18（M4）：cell_clamp_edge 口径（ceil 收边），逐字等价。
            ix = min(max(ix, _grid.cell_clamp_edge(surface['footprint']['min_x'], resolution)),
                     _grid.cell_clamp_edge(surface['footprint']['max_x'], resolution) - 1)
            iy = min(max(iy, _grid.cell_clamp_edge(surface['footprint']['min_y'], resolution)),
                     _grid.cell_clamp_edge(surface['footprint']['max_y'], resolution) - 1)
        if (ix, iy) not in cells[surface['surface_id']]:
            raise PlannerError('E_PLAN_CLEARANCE', 'endpoint cell has insufficient clearance')
        if view_index is not None and not view_index.cell_passable(surface['surface_id'], ix, iy):
            raise PlannerError('E_TRAV_VIEW_BLOCKED', 'endpoint cell is blocked/unknown in traversability view')
        return (surface['surface_id'], ix, iy)

    start_node = node_of(start, start_surface)
    goal_node = node_of(goal, goal_surface)

    # 跨面桥：显式 edges → 最近格对（双向按声明）
    bridges = {}
    for sid, s in surfaces.items():
        if s['traversability'] != 'supported':
            continue
        for edge in s['edges']:
            check_cancel('bridge')
            other = edge['to']
            if other not in cells or sid not in cells or not cells[sid] or not cells[other]:
                continue
            pairs = (_nearest_cell_pairs(geometry_cells[sid], geometry_cells[other],
                                         cancel=cancel)
                     if schema >= 2 else
                     [_nearest_cell_pair(cells[sid], cells[other], cancel=cancel)])
            for pair in pairs:
                check_cancel('portal')
                if pair[0] not in cells[sid] or pair[1] not in cells[other]:
                    continue
                a, b = xyz(sid, pair[0]), xyz(other, pair[1])
                if not obstacle_free(a, b):
                    continue
                if view_index is not None and not view_index.edge_passable(
                        sid, pair[0], other, pair[1]):
                    continue
                if schema == 3:
                    if not portal_has_clearance(a, b, sid, other):
                        continue
                    if edge['kind'] == 'slope':
                        rise = abs(b[2] - a[2])
                        run = math.dist(a[:2], b[:2])
                        if math.degrees(math.atan2(rise, run)) > edge['max_slope_deg'] + 1e-9:
                            continue
                source = sid, *pair[0]
                target = other, *pair[1]
                bridges.setdefault(source, set()).add(target)
                if edge['bidirectional'] and (
                        view_index is None or view_index.edge_passable(
                            other, pair[1], sid, pair[0])):
                    bridges.setdefault(target, set()).add(source)

    def neighbors(node):
        sid, ix, iy = node
        out = []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if dx == dy == 0:
                    continue
                nxt = (ix + dx, iy + dy)
                if (sid in measured_cells and dx and dy
                        and ((ix + dx, iy) not in cells[sid]
                             or (ix, iy + dy) not in cells[sid])):
                    continue
                if (nxt in cells[sid]
                        and obstacle_free(xyz(sid, (ix, iy)), xyz(sid, nxt))
                        and segment_has_clearance(_cell_center(ix, iy, resolution),
                                                  _cell_center(*nxt, resolution),
                                                  surfaces[sid]['z_reference'])):
                    out.append((sid, nxt[0], nxt[1]))
        out.extend(sorted(bridges.get(node, ())))
        return out

    gx, gy = goal_node[1], goal_node[2]

    def h(node):
        return math.hypot(node[1] - gx, node[2] - gy) * resolution

    open_heap = [(h(start_node), 0.0, start_node)]
    came, g_score = {}, {start_node: 0.0}
    expansions = 0
    while open_heap:
        if cancel is not None and cancel():
            raise PlannerError('E_PLAN_CANCELLED', '展开 %d 节点后取消' % expansions)
        _, g, node = heapq.heappop(open_heap)
        if node == goal_node:
            result = _result(node, came, surfaces, resolution, expansions,
                             exact=schema >= 2)
            if schema >= 2:
                first = (start[0], start[1], start_surface['z_reference'], start_surface['surface_id'])
                last = (goal[0], goal[1], goal_surface['z_reference'], goal_surface['surface_id'])
                if result['path'][0] != first:
                    result['path'].insert(0, first)
                    result['segments'][0]['cells'] += 1
                if result['path'][-1] != last:
                    result['path'].append(last)
                    result['segments'][-1]['cells'] += 1
                result['length'] = round(sum(math.dist(a[:2], b[:2]) for a, b in
                                             zip(result['path'], result['path'][1:]))
                                         + .1 * len(result['transitions']), 6)
                result['policy'] = {'obstacle_schema': 'map/v%d' % schema,
                                    'robot_radius_m': robot_radius_m,
                                    'robot_height_m': robot_height_m,
                                    'obstacle_count': len(obstacles)}
            if min_clearance_m is not None:
                result.setdefault('policy', {})['min_clearance_m'] = min_clearance_m
            if traversability_map is not None:
                try:
                    verify_route_path(traversability_map, result['path'], resolution)
                except MapError as error:
                    raise PlannerError(error.code, str(error))
                if sweep_radius > 0:
                    try:
                        verify_route_path(
                            traversability_map, result['path'], resolution,
                            radius=sweep_radius, exempt_cells=view_index.static_box_cells)
                    except MapError as error:
                        if not _body_sweep:
                            try:
                                safe = plan(
                                    value, start, goal, budget=budget, cancel=cancel,
                                    resolution=resolution, min_clearance_m=min_clearance_m,
                                    robot_radius_m=robot_radius_m, robot_height_m=robot_height_m,
                                    goal_surface_id=goal_surface_id,
                                    start_surface_id=start_surface_id,
                                    traversability_map=traversability_map, _body_sweep=True)
                            except PlannerError:
                                pass
                            else:
                                safe['body_sweep_reroute'] = True
                                return safe
                        else:
                            raise PlannerError(error.code, str(error))
                result['traversability'] = {
                    'schema': traversability_map.get('schema'),
                    'view_id': traversability_map.get('view_id'),
                    'content_sha256': traversability_map.get('content_sha256'),
                    'capability_version': (traversability_map.get('capability') or {}).get('capability_version'),
                }
            return result
        expansions += 1
        if expansions > budget:
            raise PlannerError('E_PLAN_BUDGET_EXCEEDED',
                               '展开 %d 超预算 %d（拒绝，非无路）' % (expansions, budget))
        for nxt in neighbors(node):
            step = math.hypot(nxt[1] - node[1], nxt[2] - node[2]) * resolution
            if nxt[0] != node[0]:
                step += 0.1  # 转层固定附加成本（显式边）
            ng = g + step
            if ng < g_score.get(nxt, float('inf')) - 1e-12:
                g_score[nxt] = ng
                came[nxt] = node
                heapq.heappush(open_heap, (ng + h(nxt), ng, nxt))
    raise PlannerError('E_PLAN_NO_ROUTE',
                       '起点 %s 到目标 %s 无路（展开 %d）' % (start_node, goal_node, expansions))


def _result(node, came, surfaces, resolution, expansions, exact=False):
    chain = []
    while node is not None:
        chain.append(node)
        node = came.get(node)
    chain.reverse()
    path, segments, transitions = [], [], []
    for sid, ix, iy in chain:
        x, y = _cell_center(ix, iy, resolution)
        path.append((x if exact else round(x, 6), y if exact else round(y, 6),
                     surfaces[sid]['z_reference'], sid))
    run = [chain[0]]
    for prev, nxt in zip(chain, chain[1:]):
        if nxt[0] != prev[0]:
            segments.append({'surface': prev[0], 'cells': len(run)})
            transitions.append({'from': prev[0], 'to': nxt[0]})
            run = [nxt]
        else:
            run.append(nxt)
    segments.append({'surface': chain[-1][0], 'cells': len(run)})
    length = sum(math.hypot(b[1] - a[1], b[2] - a[2]) * resolution
                 for a, b in zip(chain, chain[1:])) + 0.1 * len(transitions)
    return {'ok': True, 'path': path, 'segments': segments, 'transitions': transitions,
            'expansions': expansions, 'length': round(length, 6)}
