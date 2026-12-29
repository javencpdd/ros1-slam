"""PCT support-map contract, native worker integration and CPU reference search."""
import copy
import heapq
import math
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
try:
    import navigation_interfaces.validator as contract
    from navigation_geometry import cell_snap, contains_xy, surface_cells
except ModuleNotFoundError:
    _NAV = HERE.parents[4]
    for _cand in (str(_NAV / 'interfaces'), str(_NAV / 'algorithms/common/geometry')):
        if _cand not in sys.path:
            sys.path.insert(0, _cand)
    import navigation_interfaces.validator as contract
    from navigation_geometry import cell_snap, contains_xy, surface_cells

try:
    from navigation_traversability.map_v1 import (  # noqa: E402
        horizontal_envelope, sweep_point_open, verify_view_for_map, verify_route_path,
        MapError)
except ModuleNotFoundError:
    _TRAV = next((p / 'navigation/algorithms/common/traversability'
                  for p in Path(__file__).resolve().parents
                  if (p / 'navigation/algorithms').is_dir()), None)
    if _TRAV is not None:
        sys.path.insert(0, str(_TRAV))
    from navigation_traversability.map_v1 import (  # noqa: E402
        horizontal_envelope, sweep_point_open, verify_view_for_map, verify_route_path,
        MapError)

try:
    import route_contract
except ModuleNotFoundError:
    _CANDS = [str(HERE.parent / 'support'), str(HERE / 'global_planning'),
              os.path.join(str(HERE), os.pardir, 'global_planning')]
    try:
        import rospkg
        _pkg = rospkg.RosPack().get_path('global_planning')
        _CANDS += [_pkg, os.path.join(_pkg, os.pardir, os.pardir, 'lib', 'global_planning')]
    except Exception:  # noqa: BLE001
        pass
    for _cand in _CANDS:
        _cand = os.path.abspath(_cand)
        if os.path.isdir(_cand) and _cand not in sys.path:
            sys.path.append(_cand)
    import route_contract


class PlannerError(Exception):
    def __init__(self, code, detail):
        super().__init__(code + ': ' + detail)
        self.code = code
        self.detail = detail


def _finite(value):
    return (not isinstance(value, bool) and isinstance(value, (int, float))
            and math.isfinite(value))


def _center(ix, iy, resolution):
    return ((ix + 0.5) * resolution, (iy + 0.5) * resolution)


def _surface_grid(surface, resolution, map_resolution, schema):
    if schema == 3 and 'cells' in surface:
        decoded = surface_cells(surface)
        return set(decoded) if decoded else set()
    fp = surface['footprint']
    x0 = int(math.ceil(fp['min_x'] / resolution - 0.5))
    x1 = int(math.ceil(fp['max_x'] / resolution - 0.5)) - 1
    y0 = int(math.ceil(fp['min_y'] / resolution - 0.5))
    y1 = int(math.ceil(fp['max_y'] / resolution - 0.5)) - 1
    return {(ix, iy) for ix in range(x0, x1 + 1) for iy in range(y0, y1 + 1)}


def _intersects_box(a, b, lower, upper):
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


def _nearest_pairs(cells_a, cells_b, cancel=None):
    shared = cells_a & cells_b
    if shared:
        return [(cell, cell) for cell in sorted(shared)]
    adjacent = []
    for x, y in sorted(cells_a):
        if cancel is not None and cancel():
            raise PlannerError('E_PLAN_CANCELLED', 'tomogram portal cancelled')
        for other in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if other in cells_b:
                adjacent.append(((x, y), other))
    if adjacent:
        return sorted(adjacent)
    best, distance = [], float('inf')
    for a in sorted(cells_a):
        for b in sorted(cells_b):
            squared = (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2
            if squared < distance:
                best, distance = [(a, b)], squared
            elif squared == distance:
                best.append((a, b))
    return best


def build_tomogram(mapping, resolution=None):
    """Build a per-XY layered tomogram from a support_map v1/v2/v3 object."""
    try:
        contract.validate('map', mapping, allow_obstacles=True)
    except contract.ContractError as error:
        raise PlannerError('E_PLAN_MAP_INVALID', '%s: %s' % (error.code, error.detail))
    if mapping.get('kind') != 'support_map':
        raise PlannerError('E_PLAN_MAP_KIND', 'a spatial planner requires a support map')
    schema = mapping['schema_version']
    map_resolution = mapping['resolution']
    resolution = map_resolution if resolution is None else resolution
    if not _finite(resolution) or resolution <= 0:
        raise PlannerError('E_PLAN_INPUT', 'resolution must be finite and positive')
    if schema == 3 and abs(resolution - map_resolution) >= 1e-12 and any(
            'cells' in s for s in mapping['surfaces']):
        raise PlannerError('E_PLAN_INPUT', 'cannot resample a map/v3 support cell mask')
    layers, columns = {}, {}
    for surface in mapping['surfaces']:
        sid = surface['surface_id']
        cells = _surface_grid(surface, resolution, map_resolution, schema)
        layers[sid] = {'surface': surface, 'z': float(surface['z_reference']),
                       'cells': cells, 'traversability': surface['traversability']}
        for cell in cells:
            columns.setdefault(cell, []).append(sid)
    for cell in columns:
        columns[cell].sort(key=lambda sid: layers[sid]['z'])
    return {
        'map': mapping, 'schema': schema, 'resolution': resolution,
        'frame': mapping.get('frame', 'map'), 'layers': layers, 'columns': columns,
        'stats': {
            'layer_count': len(layers),
            'column_count': len(columns),
            'cell_count': sum(len(v['cells']) for v in layers.values()),
            'max_layers_per_column': max((len(v) for v in columns.values()), default=0),
        },
    }


def plan(mapping, start, goal, budget=20000, cancel=None, resolution=None,
         min_clearance_m=None, robot_radius_m=None, robot_height_m=None,
         goal_surface_id=None, start_surface_id=None, transition_cost=0.1,
         traversability_map=None, _body_sweep=False, *, engine=None):
    """Plan on a layered tomogram.  Returns a dict with path/transitions/diagnostics."""
    if engine is None:
        # Standalone tests and historical replay can use the dependency-free implementation.
        engine = os.environ.get('NAV_PCT_ENGINE', 'native' if Path('/opt/pct-native').is_dir() else 'cpu')
    if engine not in ('native', 'cpu'):
        raise PlannerError('E_PLAN_INPUT', 'unknown PCT engine')
    if isinstance(budget, bool) or not isinstance(budget, int) or budget <= 0:
        raise PlannerError('E_PLAN_INPUT', 'budget must be a positive integer')
    if not _finite(transition_cost) or transition_cost < 0:
        raise PlannerError('E_PLAN_INPUT', 'transition_cost must be finite and nonnegative')
    for label, point in (('start', start), ('goal', goal)):
        if (not isinstance(point, (tuple, list)) or len(point) != 3
                or any(not _finite(v) for v in point)):
            raise PlannerError('E_PLAN_INPUT', '%s must contain three finite numbers' % label)
    if min_clearance_m is not None and (not _finite(min_clearance_m) or min_clearance_m < 0):
        raise PlannerError('E_PLAN_INPUT', 'min_clearance_m must be finite and nonnegative')
    tomogram = build_tomogram(mapping, resolution)
    mapping = tomogram['map']
    view_index = None
    if traversability_map is not None:
        try:
            view_index = verify_view_for_map(traversability_map, mapping)
        except MapError as error:
            raise PlannerError(error.code, str(error))
    schema = tomogram['schema']
    resolution = tomogram['resolution']
    layers = tomogram['layers']
    columns = tomogram['columns']
    surfaces = {s['surface_id']: s for s in mapping['surfaces']}
    obstacles = mapping.get('obstacles', [])
    for name, number in (('robot_radius_m', robot_radius_m), ('robot_height_m', robot_height_m)):
        if number is None:
            if obstacles:
                raise PlannerError('E_PLAN_INPUT', '%s is required for obstacle checks' % name)
            continue
        if (not _finite(number) or number < 0
                or (name == 'robot_height_m' and number == 0)):
            raise PlannerError('E_PLAN_INPUT', '%s must be explicit, finite and %s' %
                               (name, 'positive' if name == 'robot_height_m' else 'nonnegative'))

    if view_index is not None and obstacles:
        # robot_radius_m already includes the global planner's clearance.
        try:
            envelope = horizontal_envelope(traversability_map)
        except MapError as error:
            raise PlannerError(error.code, str(error))
        robot_radius_m = max(robot_radius_m, envelope.obstacle_radius_m)

    # Inflated obstacle AABBs are invariant for this plan call; precompute them
    # once instead of rebuilding lower/upper lists on every edge check.
    inflated_obstacles = tuple(
        ((obstacle['min'][0] - robot_radius_m,
          obstacle['min'][1] - robot_radius_m,
          obstacle['min'][2] - robot_height_m),
         (obstacle['max'][0] + robot_radius_m,
          obstacle['max'][1] + robot_radius_m,
          obstacle['max'][2] - 1e-9))
        for obstacle in obstacles)
    # Surface footprints are likewise fixed for this plan call. Keep compact
    # tuples so the hot neighbor loop avoids dictionary/attribute lookups.
    surface_boxes = tuple(
        (surface['surface_id'], surface['footprint']['min_x'],
         surface['footprint']['max_x'], surface['footprint']['min_y'],
         surface['footprint']['max_y'], float(surface['z_reference']))
        for surface in mapping['surfaces'])
    clearance_margin = None if min_clearance_m is None else float(min_clearance_m)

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
        if clearance_margin is None:
            return True
        for _sid, min_x, max_x, min_y, max_y, surface_z in surface_boxes:
            height = surface_z - z
            if not (1e-9 < height < clearance_margin - 1e-9):
                continue
            lower = (min_x, min_y, surface_z - clearance_margin + 1e-9)
            upper = (max_x, max_y, surface_z - 1e-9)
            if _intersects_box(a, b, lower, upper):
                return False
        return True

    def portal_has_clearance(a, b, source, target):
        if clearance_margin is None or clearance_margin <= 2e-9:
            return True
        for sid, min_x, max_x, min_y, max_y, z in surface_boxes:
            if sid in (source, target):
                continue
            lower = (min_x, min_y, z - clearance_margin + 1e-9)
            upper = (max_x, max_y, z - 1e-9)
            if _intersects_box(a, b, lower, upper):
                return False
        return True

    measured = {sid: layer['cells'] if schema == 3 and 'cells' in layer['surface'] else None
                for sid, layer in layers.items()}

    def resolve(point, label, surface_id=None):
        px, py, pz = point
        candidates = []
        for sid, layer in layers.items():
            surface = layer['surface']
            if layer['traversability'] != 'supported':
                continue
            if not contains_xy(surface, resolution, px, py, cells=measured.get(sid)):
                continue
            dz = abs(layer['z'] - pz)
            if schema == 3 and dz > 0.10 + 1e-9:
                continue
            candidates.append((dz, sid, surface))
        if not candidates:
            raise PlannerError('E_PLAN_GOAL_INVALID', '%s is not on any supported surface' % label)
        if surface_id is not None:
            matches = [item for item in candidates if item[1] == surface_id]
            if not matches:
                raise PlannerError('E_PLAN_GOAL_INVALID',
                                   '%s surface_hint %s not in footprint' % (label, surface_id))
            return matches[0]
        if schema == 3 and label == 'goal':
            nearest = min(item[0] for item in candidates)
            matches = [item for item in candidates if abs(item[0] - nearest) <= 1e-6]
            if len(matches) != 1:
                raise PlannerError('E_PLAN_GOAL_INVALID',
                                   'goal support is ambiguous; supply a surface hint')
            return matches[0]
        near = [item for item in candidates if item[0] <= 0.10 + 1e-9] or candidates
        below = [item for item in near if item[2]['z_reference'] <= pz + 1e-6]
        if below:
            return max(below, key=lambda item: item[2]['z_reference'])
        return min(near, key=lambda item: item[0])

    start_surface = resolve(start, 'start', start_surface_id)
    goal_surface = resolve(goal, 'goal', goal_surface_id)
    for label, point, item in (('start', start, start_surface), ('goal', goal, goal_surface)):
        support_point = (float(point[0]), float(point[1]), float(item[2]['z_reference']))
        if not obstacle_free(support_point, support_point):
            raise PlannerError('E_PLAN_OBSTACLE', '%s envelope intersects an obstacle' % label)
        if not has_clearance(support_point[0], support_point[1], support_point[2]):
            raise PlannerError('E_PLAN_CLEARANCE',
                               '%s clearance < %.6g m' % (label, min_clearance_m))

    raw_cells = {sid: set(layer['cells']) for sid, layer in layers.items()}
    cells = {}
    for sid, layer in layers.items():
        if layer['traversability'] != 'supported':
            continue
        kept = set()
        for cell in layer['cells']:
            x, y = _center(cell[0], cell[1], resolution)
            z = layer['z']
            if not has_clearance(x, y, z):
                continue
            if obstacles and not obstacle_free((x, y, z), (x, y, z)):
                continue
            kept.add(cell)
        cells[sid] = kept
    sweep_radius = 0.0
    if view_index is not None:
        sweep_radius = horizontal_envelope(
            traversability_map, body_radius_m=float(robot_radius_m or 0.0)).body_radius_m
        protected = set()
        if _body_sweep:
            for surface, point in ((start_surface, start), (goal_surface, goal)):
                sid = surface[1] if isinstance(surface, tuple) else surface['surface_id']
                for cell in cells.get(sid, ()):
                    x, y = _center(cell[0], cell[1], resolution)
                    if (abs(x - point[0]) <= resolution + 1e-9
                            and abs(y - point[1]) <= resolution + 1e-9):
                        protected.add((sid, cell))
        for sid in list(cells):
            z_reference = float(surfaces[sid]['z_reference'])
            kept = set()
            for cell in cells[sid]:
                if _body_sweep:
                    if (sid, cell) in protected:
                        kept.add(cell)
                        continue
                    x, y = _center(cell[0], cell[1], resolution)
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

    def node_of(point, item):
        sid, surface = item[1], item[2]
        if view_index is not None:
            vx, vy = cell_snap(point[0], resolution), cell_snap(point[1], resolution)
            if not view_index.cell_passable(sid, vx, vy):
                raise PlannerError('E_TRAV_VIEW_BLOCKED',
                                   'endpoint cell is blocked/unknown in traversability view')
        if not cells.get(sid):
            raise PlannerError('E_PLAN_NO_ROUTE', 'surface %s has no traversable tomogram cell' % sid)
        if schema == 3 and 'cells' in surface:
            ix, iy = cell_snap(point[0], resolution), cell_snap(point[1], resolution)
            cell = (ix, iy)
            support_point = (float(point[0]), float(point[1]), float(surface['z_reference']))
            center = (*_center(ix, iy, resolution), float(surface['z_reference']))
            if (cell not in cells[sid] or not obstacle_free(support_point, center)
                    or not segment_has_clearance(support_point, center, center[2])):
                raise PlannerError('E_PLAN_NO_ROUTE', 'no safe tomogram cell connector for endpoint')
            if view_index is not None and not view_index.cell_passable(sid, ix, iy):
                raise PlannerError('E_TRAV_VIEW_BLOCKED',
                                   'endpoint cell is blocked/unknown in traversability view')
            return sid, ix, iy
        support_point = (float(point[0]), float(point[1]), float(surface['z_reference']))
        candidates = []
        for cell in cells[sid]:
            center = (*_center(cell[0], cell[1], resolution), float(surface['z_reference']))
            if (obstacle_free(support_point, center)
                    and segment_has_clearance(support_point, center, center[2])
                    and abs(center[0] - point[0]) <= resolution + 1e-9
                    and abs(center[1] - point[1]) <= resolution + 1e-9):
                candidates.append(cell)
        if not candidates:
            raise PlannerError('E_PLAN_NO_ROUTE', 'no safe tomogram cell connector for endpoint')
        ix, iy = min(candidates, key=lambda cell: (math.dist(support_point,
                                                             (*_center(cell[0], cell[1], resolution),
                                                              support_point[2])), cell))
        if view_index is not None and not view_index.cell_passable(sid, ix, iy):
            raise PlannerError('E_TRAV_VIEW_BLOCKED',
                               'endpoint cell is blocked/unknown in traversability view')
        return sid, ix, iy

    start_node = node_of(start, start_surface)
    goal_node = node_of(goal, goal_surface)

    def xyz(node):
        sid, ix, iy = node
        x, y = _center(ix, iy, resolution)
        return x, y, layers[sid]['z']

    bridges, bridge_kind = {}, {}
    for sid, layer in layers.items():
        if layer['traversability'] != 'supported':
            continue
        for edge in layer['surface'].get('edges', []):
            other = edge.get('to')
            if other not in cells or sid not in cells or not cells[sid] or not cells[other]:
                continue
            kind = edge.get('kind', 'step')
            pairs = _nearest_pairs(raw_cells.get(sid, cells[sid]), raw_cells.get(other, cells[other]),
                                   cancel=cancel)
            for pair in pairs:
                if pair[0] not in cells[sid] or pair[1] not in cells[other]:
                    continue
                a, b = xyz((sid, *pair[0])), xyz((other, *pair[1]))
                if not obstacle_free(a, b) or not portal_has_clearance(a, b, sid, other):
                    continue
                if view_index is not None and not view_index.edge_passable(
                        sid, pair[0], other, pair[1]):
                    continue
                if kind == 'slope':
                    limit = edge.get('max_slope_deg')
                    if not _finite(limit):
                        continue
                    rise = abs(b[2] - a[2])
                    run = math.hypot(b[0] - a[0], b[1] - a[1])
                    if math.degrees(math.atan2(rise, run)) > float(limit) + 1e-9:
                        continue
                elif kind == 'step':
                    limit = edge.get('max_step_height_m')
                    if _finite(limit) and abs(b[2] - a[2]) > float(limit) + 1e-9:
                        continue
                source, target = (sid, *pair[0]), (other, *pair[1])
                bridges.setdefault(source, set()).add(target)
                bridge_kind[(source, target)] = kind
                if edge.get('bidirectional') and (
                        view_index is None or view_index.edge_passable(
                            other, pair[1], sid, pair[0])):
                    bridges.setdefault(target, set()).add(source)
                    bridge_kind[(target, source)] = kind

    def neighbors(node):
        sid, ix, iy = node
        out = []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if dx == dy == 0:
                    continue
                nxt = (sid, ix + dx, iy + dy)
                if (ix + dx, iy + dy) not in cells[sid]:
                    continue
                if dx and dy and ((ix + dx, iy) not in cells[sid]
                                  or (ix, iy + dy) not in cells[sid]):
                    continue
                a, b = xyz(node), xyz(nxt)
                if obstacle_free(a, b) and segment_has_clearance(a, b, a[2]):
                    out.append((nxt, math.dist(a, b)))
        for nxt in sorted(bridges.get(node, ())):
            a, b = xyz(node), xyz(nxt)
            out.append((nxt, math.dist(a, b) + transition_cost))
        return out

    def cpu_search():
        goal_xyz = xyz(goal_node)
        open_heap = [(math.dist(xyz(start_node), goal_xyz), 0.0, start_node)]
        came, g_score = {}, {start_node: 0.0}
        expansions = 0
        while open_heap:
            if cancel is not None and cancel():
                raise PlannerError('E_PLAN_CANCELLED', 'tomogram search cancelled at expansion %d' % expansions)
            _, g, node = heapq.heappop(open_heap)
            if node == goal_node:
                chain = []
                cur = node
                while cur is not None:
                    chain.append(cur)
                    cur = came.get(cur)
                chain.reverse()
                return chain, expansions
            expansions += 1
            if expansions > budget:
                raise PlannerError('E_PLAN_BUDGET_EXCEEDED',
                                   'expanded %d over budget %d' % (expansions, budget))
            for nxt, step in neighbors(node):
                ng = g + step
                if ng < g_score.get(nxt, float('inf')) - 1e-12:
                    g_score[nxt] = ng
                    came[nxt] = node
                    heapq.heappush(open_heap, (ng + math.dist(xyz(nxt), goal_xyz), ng, nxt))
        raise PlannerError('E_PLAN_NO_ROUTE',
                           'no PCT tomogram route from %s to %s (expanded %d)' %
                           (start_node, goal_node, expansions))

    proposal = None
    if engine == 'native':
        import pct_native
        chain, expansions, metrics, proposal = pct_native.search(
            layers, cells, bridges, start_node, goal_node, resolution, min_clearance_m,
            budget, transition_cost, cancel, neighbors)
        tomogram['stats'].update(metrics)
    else:
        chain, expansions = cpu_search()
        tomogram['stats']['engine'] = 'cpu'
    path = []
    for index, item in enumerate(chain):
        sid, ix, iy = item
        if index == 0:
            x, y, z = float(start[0]), float(start[1]), layers[sid]['z']
        elif index == len(chain) - 1:
            x, y, z = float(goal[0]), float(goal[1]), layers[sid]['z']
        else:
            x, y, z = xyz(item)
        path.append((x, y, z, sid))
    if engine == 'native':
        if len(chain) == 1 and tuple(start[:2]) != tuple(goal[:2]):
            path.append((*map(float, goal[:2]), layers[goal_node[0]]['z'], goal_node[0]))
        def valid_segments(points):
            for a, b in zip(points, points[1:]):
                if not obstacle_free(a[:3], b[:3]):
                    return False
                if a[3] == b[3]:
                    if not segment_has_clearance(a[:3], b[:3], a[2]):
                        return False
                elif not portal_has_clearance(a[:3], b[:3], a[3], b[3]):
                    return False
            return True

        optimized = pct_native.optimized_path(proposal, chain, path, resolution)
        if optimized and valid_segments(optimized):
            path = optimized
            tomogram['stats']['path_source'] = 'pct_gpmp'
        elif valid_segments(path):
            tomogram['stats']['path_source'] = 'pct_astar'
        else:
            raise PlannerError('E_PLAN_NO_ROUTE', 'unsafe PCT endpoint connector')
        if cancel and cancel():
            raise PlannerError('E_PLAN_CANCELLED', 'PCT output cancelled')
    edge_kinds = {}
    for sid, layer in layers.items():
        for edge in layer['surface'].get('edges', []):
            edge_kinds.setdefault((sid, edge.get('to')), edge.get('kind', 'step'))
    transitions = []
    for index in range(1, len(path)):
        if path[index][3] != path[index - 1][3]:
            key = (path[index - 1][3], path[index][3])
            transitions.append({'from_index': index - 1, 'to_index': index,
                                'from_surface': key[0], 'to_surface': key[1],
                                'kind': edge_kinds.get(key, 'terrain')})
    length = sum(math.dist(a[:3], b[:3]) for a, b in zip(path, path[1:]))
    result = {
        'ok': True, 'backend': 'pct', 'path': path, 'transitions': transitions,
        'expansions': expansions, 'length': round(length, 6),
        'map_id': mapping.get('map_id'), 'map_version': mapping.get('map_version'),
        'frame': tomogram['frame'], 'resolution': resolution,
        'tomogram': tomogram['stats'],
        'policy': {'min_clearance_m': min_clearance_m,
                   'robot_radius_m': robot_radius_m,
                   'robot_height_m': robot_height_m,
                   'obstacle_count': len(obstacles)},
    }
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
                            mapping, start, goal, budget=budget, cancel=cancel,
                            resolution=resolution, min_clearance_m=min_clearance_m,
                            robot_radius_m=robot_radius_m, robot_height_m=robot_height_m,
                            goal_surface_id=goal_surface_id,
                            start_surface_id=start_surface_id,
                            transition_cost=transition_cost,
                            traversability_map=traversability_map, _body_sweep=True, engine=engine)
                    except PlannerError:
                        if engine == 'native':
                            raise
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

def reference_route(result, mapping, identity, revision=1, frame=None):
    identity = route_contract.reference_identity(identity, 'path')
    if type(revision) is not int or revision < 1:
        raise route_contract.RouteError('E_REFERENCE_REVISION',
                                        'route revision must be a positive integer')
    if (identity['map_id'], identity['map_version']) != (
            mapping.get('map_id'), mapping.get('map_version')):
        raise route_contract.RouteError('E_REFERENCE_MAP', 'request map does not match')
    path = result['path']
    if path[0][:3] == path[-1][:3] and path[0][3] == path[-1][3]:
        return {'identity': identity, 'outcome': 'ALREADY_AT_GOAL'}
    route = {
        'schema_version': 1,
        'backend': 'pct',
        'map': {'map_id': mapping['map_id'], 'map_version': mapping['map_version']},
        'capability': {'robot_id': identity['robot_id'],
                       'capability_version': identity['capability_version']},
        'path': [{'xyz': [float(v) for v in point[:3]], 'surface_id': point[3]}
                 for point in path],
        'transitions': [
            {'from_index': item['from_index'], 'to_index': item['to_index'],
             'from_surface': item['from_surface'], 'to_surface': item['to_surface'],
             'kind': ('terrain' if item['kind'] == 'flat'
                      and item['from_surface'] != item['to_surface'] else item['kind'])}
            for item in result.get('transitions', [])],
        'cost_decomposition': {'distance_m': result.get('length'),
                               'time_s': None, 'risk_expected_m': None,
                               'risk_known': False},
    }
    if result.get('traversability'):
        trav = result['traversability']
        route['traversability'] = {
            'schema': trav.get('schema'), 'view_id': trav.get('view_id'),
            'content_sha256': trav.get('content_sha256'),
            'capability_version': trav.get('capability_version')}
    route_contract.validate_route(route)
    route.update(type_id=route_contract.ROUTE_TYPE_ID, identity=identity,
                 frame=frame or mapping.get('frame', 'map'),
                 route_id=identity['request_id'], revision=revision)
    route_contract.validate_reference_route(route)
    return route


def plan_request(map_value, start, goal, budget=20000, cancel=None,
                 min_clearance_m=None, robot_radius_m=None, robot_height_m=None,
                 goal_surface_id=None, start_surface_id=None, traversability_map=None, *, engine=None):
    return plan(map_value, tuple(start), tuple(goal), budget=budget, cancel=cancel,
                min_clearance_m=min_clearance_m, robot_radius_m=robot_radius_m,
                robot_height_m=robot_height_m, goal_surface_id=goal_surface_id,
                start_surface_id=start_surface_id, traversability_map=traversability_map, engine=engine)


def plan_with_reference(request, identity, revision=1, cancel=None, *, clock=None,
                        default_validity_s=None, engine=None):
    identity = route_contract.reference_identity(identity, 'path')
    mapping = request['map']
    if mapping.get('schema_version') not in (2, 3):
        raise route_contract.RouteError('E_REFERENCE_MAP',
                                        'exact-endpoint SupportMap v2/v3 required')
    if (identity['map_id'], identity['map_version']) != (
            mapping['map_id'], mapping['map_version']):
        raise route_contract.RouteError('E_REFERENCE_MAP', 'request does not match loaded map')
    deadline = None
    observed_at = identity['created_at']
    if 'deadline_s' in identity or default_validity_s is not None:
        validity = identity.get('deadline_s', default_validity_s)
        if not _finite(validity) or validity <= 0:
            raise route_contract.RouteError('E_REFERENCE_CLOCK', 'invalid validity interval')
        deadline = observed_at + validity
        if not callable(clock) or not math.isfinite(deadline):
            raise route_contract.RouteError('E_REFERENCE_CLOCK',
                                            'finite deadline needs a clock')

    def cancelled():
        if cancel is not None and cancel():
            return True
        if deadline is not None:
            nonlocal observed_at
            moment = clock()
            if (isinstance(moment, bool) or not _finite(moment)
                    or moment < observed_at):
                raise route_contract.RouteError('E_REFERENCE_CLOCK',
                                                'invalid or backwards source clock')
            observed_at = moment
            if observed_at >= deadline:
                raise route_contract.RouteError('E_REFERENCE_EXPIRED',
                                                'planning deadline elapsed')
        return False

    if deadline is not None:
        cancelled()
    result = plan_request(mapping, request['start'], request['goal'],
                          budget=request.get('budget', 20000),
                          cancel=cancelled if deadline is not None else cancel,
                          min_clearance_m=request.get('min_clearance_m'),
                          robot_radius_m=request.get('robot_radius_m'),
                          robot_height_m=request.get('robot_height_m'),
                          goal_surface_id=request.get('goal_surface_id'),
                          start_surface_id=request.get('start_surface_id'),
                          traversability_map=request.get('traversability_map'), engine=engine)
    if cancelled():
        raise PlannerError('E_PLAN_CANCELLED', 'reference cancelled')
    out = reference_route(result, mapping, identity, revision)
    if deadline is not None and 'outcome' not in out:
        out['validity'] = {'valid_from': observed_at, 'valid_until': deadline}
        route_contract.validate_reference_route(out)
    return result, out


def plan_reference(request, identity, revision=1, cancel=None, *, clock=None,
                   default_validity_s=None, engine=None):
    return plan_with_reference(request, identity, revision, cancel, clock=clock,
                               default_validity_s=default_validity_s, engine=engine)[1]
