"""Planning duty: rolling space-time search on supported layers.

Moved from the legacy local_native engine (R3-02 slice). Creates new local
motion from current state and predicted obstacle volumes; it does not
time-stamp a global route. The tracker lives in tracking.
"""
import heapq
import itertools
import math
import sys
from dataclasses import asdict, replace
from pathlib import Path

try:
    import navigation_interfaces.validator as contract
except ModuleNotFoundError:  # 源码树未安装时回退（仅独立包）
    for _p in Path(__file__).resolve().parents:
        _cand = _p / 'navigation'/ 'navigation'/ 'interfaces'
        if _cand.is_dir():
            sys.path.insert(0, str(_cand))
            break
    import navigation_interfaces.validator as contract

try:
    import robots_capability as capability
    import trajectory_validation as checker
except ModuleNotFoundError:  # 源码树未安装时回退（仅独立包）
    _NAV = next((_p / 'navigation' for _p in Path(__file__).resolve().parents
                 if (_p / 'navigation' / 'algorithms').is_dir()), None)
    sys.path.insert(0, str(_NAV / 'robots' / 'capability'))
    sys.path.insert(0, str(_NAV / 'algorithms' / 'common' / 'trajectory_validation'))
    import robots_capability as capability
    import trajectory_validation as checker

import support_map as rep
try:
    from navigation_traversability.map_v1 import (
        MapError, check_runtime_speed, horizontal_envelope,
        verify_static_obstacle_path, verify_view_for_map)
except ModuleNotFoundError:
    _TRAV = next((_p / 'navigation/algorithms/common/traversability'
                  for _p in Path(__file__).resolve().parents
                  if (_p / 'navigation' / 'algorithms').is_dir()), None)
    if _TRAV is not None:
        sys.path.insert(0, str(_TRAV))
    from navigation_traversability.map_v1 import (
        MapError, check_runtime_speed, horizontal_envelope,
        verify_static_obstacle_path, verify_view_for_map)

from local_motion.base import (
    SUPPORT_TOL_S, Config, LocalError, _ObstacleIndex, _distance, _near_boundary,
    _obstacles, _planned_contact, _steppable_surfaces, _surface_blocks, _swept_hit,
    _xyz, associate, dynamic_margin_extra)


def _point_segment_distance(point, a, b):
    ax, ay = float(a[0]), float(a[1])
    bx, by = float(b[0]), float(b[1])
    px, py = float(point[0]), float(point[1])
    dx, dy = bx - ax, by - ay
    denom = dx * dx + dy * dy
    if denom <= 1e-18:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / denom))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def view_edge_ok(view_index, resolution, source_sid, source_point,
                 target_sid, target_point, radius=0.0):
    """Cross-surface local transitions need a directed passable view edge that
    actually intersects the swept corridor of this segment.

    A passable edge elsewhere in a bounding box is not proof of passage.
    """
    if view_index is None or source_sid == target_sid:
        return True
    def cell(point):
        return (int(math.floor(float(point[0]) / resolution + 1e-9)),
                int(math.floor(float(point[1]) / resolution + 1e-9)))
    source_cell = cell(source_point)
    target_cell = cell(target_point)
    if view_index.edge_passable(source_sid, source_cell,
                                target_sid, target_cell):
        return True
    threshold = max(float(radius), resolution * 0.5) + resolution * 0.70710678
    segment = (source_point, target_point)
    for (from_sid, from_cell, to_sid, to_cell), edge in (
            getattr(view_index, 'edges', {}) or {}).items():
        if (from_sid != source_sid or to_sid != target_sid
                or not edge.get('class') == 'passable' or not edge.get('passable')):
            continue
        fc = ((from_cell[0] + 0.5) * resolution, (from_cell[1] + 0.5) * resolution)
        tc = ((to_cell[0] + 0.5) * resolution, (to_cell[1] + 0.5) * resolution)
        if (_point_segment_distance(fc, *segment) <= threshold
                and _point_segment_distance(tc, *segment) <= threshold):
            return True
    return False


def _profile_limits(robot_profile, config):
    """Do not turn declared/prohibited Lite3 numbers into usable capability."""
    if robot_profile is None:
        return config.max_step_m, config.max_slope_deg
    capability.validated_robot(robot_profile)
    # Envelope/clearance must also be usable; checking only step/slope could
    # otherwise promote an incomplete profile while using a smaller test body.
    clearance = capability.usable(robot_profile['capability']['min_clearance_m'], 'min_clearance_m')
    capability.usable(robot_profile['brake'], 'brake.max_decel_mps2')
    footprint = robot_profile['footprint']
    radius = (footprint['radius_m'] if footprint['type'] == 'circle' else
              max(math.hypot(*p) for p in footprint['points']))
    if config.radius_m + 1e-9 < radius or config.height_m + 1e-9 < footprint['height_m']:
        raise LocalError('E_LOCAL_ENVELOPE', 'experimental envelope does not contain robot profile')
    if config.clearance_m + 1e-9 < clearance:
        raise LocalError('E_LOCAL_ENVELOPE', 'experimental clearance is below robot profile')
    return (capability.usable(robot_profile['capability']['max_step_height_m'], 'max_step_height_m'),
            capability.usable(robot_profile['capability']['max_slope_deg'], 'max_slope_deg'))


def plan(map_value, start, goal, obstacles=(), now=0.0, config=None,
         robot_profile=None, cancel=None, traversability_map=None, sim_descent=False):
    """Return a newly searched finite 3D trajectory or an explicit refusal.

    A trajectory has absolute timestamps, map id/version, valid_until, layer
    identities and a stationary terminal segment. A partial horizon must make
    geometric progress; a trapped robot is refused, not returned as success.
    """
    if sim_descent and robot_profile is not None:
        raise LocalError('E_LOCAL_INPUT', 'simulated descent is unavailable with a robot profile')
    config = config or Config()
    config.validate()
    start, goal = _xyz(start, 'start'), _xyz(goal, 'goal')
    if isinstance(now, bool) or not isinstance(now, (int, float)) or not math.isfinite(now):
        raise LocalError('E_LOCAL_INPUT', 'now must be finite numeric')
    try:
        contract.validate('map', map_value, allow_obstacles=True)
        max_step, max_slope = _profile_limits(robot_profile, config)
    except (contract.ContractError, capability.CapabilityError) as error:
        raise LocalError(getattr(error, 'code', 'E_LOCAL_MAP'), str(error))
    view_index = None
    static_cells = frozenset()
    if traversability_map is not None:
        try:
            view_index = verify_view_for_map(traversability_map, map_value)
        except MapError as error:
            raise LocalError(error.code, str(error))
        limits = (traversability_map.get('capability') or {}).get('limits') or {}
        try:
            max_step = min(max_step, float(limits['max_step_height_m']))
            max_slope = min(max_slope, float(limits['max_slope_deg']))
            envelope = horizontal_envelope(traversability_map, body_radius_m=config.radius_m,
                                           lateral_margin_m=config.clearance_m)
            height = max(config.height_m, float(limits['height_m']))
            static_cells = view_index.static_box_cells
        except (KeyError, TypeError, ValueError):
            raise LocalError('E_TRAV_VIEW_INVALID', 'view lacks resolved limits')
        try:
            check_runtime_speed(traversability_map, config.max_speed_mps)
        except MapError as error:
            raise LocalError(error.code, str(error))
        config = replace(config, max_step_m=max_step, max_slope_deg=max_slope,
                         radius_m=envelope.body_radius_m, height_m=height,
                         clearance_m=envelope.lateral_margin_m)
    if not isinstance(obstacles, (list, tuple)):
        raise LocalError('E_LOCAL_INPUT', 'obstacles must be a list of box predictions')
    static_boxes = list(map_value.get('obstacles') or [])
    static_moving = _obstacles(static_boxes)
    dynamic_moving = _obstacles(list(obstacles))
    moving = static_moving + dynamic_moving
    static_index = _ObstacleIndex(static_moving) if static_moving else None

    def hit(a, b):
        if static_index is not None and any(
                _swept_hit(a, b, obstacle, config)
                for obstacle in static_index.query(
                    a, b, config.radius_m + config.clearance_m)):
            return True
        if not dynamic_moving:
            return False
        # Tracking can execute a short grid edge faster than one search
        # tick. Reserve its reaction/braking distance at the permitted
        # speed, and check both nominal and earliest arrival. A stationary
        # wait retains its full duration with the zero-speed margin.
        length = _distance(a, b)
        moving_edge = length > 1e-9
        margin = dynamic_margin_extra(config, config.max_speed_mps if moving_edge else 0.)
        earliest = (*b[:3], a[3] + length / config.max_speed_mps)
        return any(_swept_hit(a, b, obstacle, config, margin)
                   or (moving_edge and earliest[3] < b[3]
                       and _swept_hit(a, earliest, obstacle, config, margin))
                   for obstacle in dynamic_moving)
    surfaces = {s['surface_id']: s for s in map_value['surfaces']
                if s['traversability'] == 'supported'}
    if view_index is not None:
        allowed_surfaces = {layer.get('surface_id') for layer in
                            (traversability_map.get('layers') or [])}
        surfaces = {sid: surface for sid, surface in surfaces.items()
                    if sid in allowed_surfaces}

    def _view_cell(point):
        res = map_value['resolution']
        return (int(math.floor(point[0] / res + 1e-9)),
                int(math.floor(point[1] / res + 1e-9)))

    def view_allows(sid, point):
        if view_index is None:
            return True
        surface = surfaces.get(sid)
        if surface is None:
            return False
        ix, iy = _view_cell(point)
        return view_index.cell_passable(sid, ix, iy)

    view_adjacent = {}
    if view_index is not None:
        view_adjacent = {sid: set(items)
                         for sid, items in (getattr(view_index, 'neighbors', {}) or {}).items()}

    def view_sweep_allows(sid, point, extra_neighbors=()):
        """Every view cell touched by the body circle must be covered passably.

        Missing RLE cells, holes, cells of an unknown/blocked layer and areas
        outside the view domain fail closed.  At a declared transition the
        overlap may be covered by an adjacent passable surface (e.g. the next
        stair tread). Only static box rasterization may be deferred to the
        exact endpoint and segment checks. Unknown terrain always rejects.
        """
        if view_index is None:
            return True
        if sid not in surfaces:
            return False
        res = map_value['resolution']
        radius = max(config.radius_m, 0.0)
        x0 = int(math.floor((point[0] - radius) / res + 1e-9))
        x1 = int(math.floor((point[0] + radius) / res + 1e-9))
        y0 = int(math.floor((point[1] - radius) / res + 1e-9))
        y1 = int(math.floor((point[1] + radius) / res + 1e-9))
        neighbors = set(view_adjacent.get(sid, set()))
        neighbors.update(extra_neighbors)
        for ix in range(x0, x1 + 1):
            for iy in range(y0, y1 + 1):
                dx = max(ix * res - point[0], 0.0, point[0] - (ix + 1) * res)
                dy = max(iy * res - point[1], 0.0, point[1] - (iy + 1) * res)
                if math.hypot(dx, dy) > radius + 1e-9:
                    continue
                row = view_index.cell(sid, ix, iy)
                if row is not None:
                    if (sid, ix, iy) not in static_cells and not view_index.cell_passable(sid, ix, iy):
                        return False
                    continue
                covered = False
                for other in neighbors:
                    other_row = view_index.cell(other, ix, iy)
                    if other_row is None:
                        continue
                    if (other, ix, iy) not in static_cells and not view_index.cell_passable(other, ix, iy):
                        return False
                    covered = True
                if not covered:
                    return False
        return True

    def view_segment_allows(source_sid, source_point, target_sid, target_point):
        if view_index is None:
            return True
        res = map_value['resolution']
        if source_sid != target_sid and not view_edge_ok(
                view_index, res, source_sid, source_point,
                target_sid, target_point, radius=config.radius_m):
            return False
        length = math.dist(tuple(source_point[:3]), tuple(target_point[:3]))
        steps = max(1, int(math.ceil(length / (res * 0.5))))
        surfaces_to_check = (source_sid,) if source_sid == target_sid else (
            source_sid, target_sid)
        for k in range(steps + 1):
            t = k / steps
            sample = tuple(source_point[i] + (target_point[i] - source_point[i]) * t
                           for i in range(3))
            owners = surfaces_to_check
            if sim_descent and source_point[2] > target_point[2] and source_sid != target_sid:
                # At each sample the tread under the centre owns the sweep.
                # On shared support check both. A gap in coverage still fails.
                owners = [sid for sid in surfaces_to_check if inside(surfaces[sid], sample)]
                if not owners:
                    return False
            for sid in owners:
                extra = ()
                if source_sid != target_sid:
                    extra = (target_sid,) if sid == source_sid else (source_sid,)
                if not view_sweep_allows(sid, sample, extra_neighbors=extra):
                    return False
        return True

    required_ceiling = max(config.height_m, config.clearance_m)

    # A goal inside an inflated static obstacle can only be approached by
    # partial progress and then refused at close range; refuse it first.
    # Moving obstacles are left to the time-aware search, since a goal covered
    # now may clear before arrival.
    for lo, hi, velocity, epoch, active_from, active_until in moving:
        if any(abs(v) > 0 for v in velocity) or not active_from <= now <= active_until:
            continue
        shift = [velocity[i] * (now - epoch) for i in range(3)]
        lower = [lo[0] + shift[0] - config.radius_m - config.clearance_m,
                 lo[1] + shift[1] - config.radius_m - config.clearance_m,
                 lo[2] + shift[2] - config.height_m]
        upper = [hi[0] + shift[0] + config.radius_m + config.clearance_m,
                 hi[1] + shift[1] + config.radius_m + config.clearance_m,
                 hi[2] + shift[2]]
        if all(lower[i] - 1e-9 <= goal[i] <= upper[i] + 1e-9 for i in range(3)):
            raise LocalError('E_LOCAL_NO_ROUTE', 'goal lies inside an inflated obstacle volume')

    map_resolution = map_value['resolution']
    cell_sets = {sid: rep.surface_cells(surface) for sid, surface in surfaces.items()}

    def inside(surface, point, margin=0.0):
        return rep.contains_xy(surface, map_resolution, point[0], point[1],
                               margin, cells=cell_sets.get(surface['surface_id']))

    def safe_ceiling(point, current_sid=None):
        padding = config.radius_m + config.clearance_m
        steppable = (_steppable_surfaces(surfaces, current_sid, max_step, max_slope, config.radius_m)
                     if current_sid is not None else set())
        tol = config.support_tol_m
        # ★"我站在哪张面上"由**关联结果**决定，不再用 support_tol_m 重判★（2026-11-29 实测）：
        # 原来这里要求 |point.z - z_ref| <= 1e-6 才算"当前面"，而实测起点 z=-0.00076，
        # 于是**地面自己被当成头顶的天花板**（z_ref - thickness - z < required_ceiling 成立），
        # 报 E_LOCAL_CLEARANCE: start is below a low ceiling。
        # 面归属已由 associate() 用 support_assoc_tol_m 判定过，这里再按几何容差重判属重复判定，
        # 且容差口径不一致。只认 surface_id 身份；其它面的净空判据**一字未改**。
        return not any(not (s['surface_id'] == current_sid)
                       and not (s['surface_id'] in steppable and _near_boundary(s, point, padding))
                       and inside(s, point, margin=-padding)
                       and point[2] + tol < s['z_reference']
                       and s['z_reference'] - s.get('thickness_m', 0.) - point[2] < required_ceiling
                       for s in map_value['surfaces'])

    def resolve(point, label):
        # ★起点是**估计位姿**，用 support_assoc_tol_m 关联；目标是标称路径点，仍用几何容差
        #   support_tol_m★（2026-11-27 裁决：两类容差分离，几何/碰撞/净空判据一律不动）。
        tol = config.support_assoc_tol_m if label == 'start' else config.support_tol_m
        info = associate(map_value, point, config, tol=tol, surfaces=surfaces, cell_sets=cell_sets)
        chosen = surfaces[info['surface_id']] if info['valid'] else None
        projection = None
        if chosen is None and label == 'start' and not info['ambiguous']:
            # R3-02 L2-A1：受控投影（默认关闭）。只把**规划接触点**投到合法支撑，
            # 估计位姿不覆盖；窗口=已治理 max_step_m；歧义/未知/超窗一律拒绝。
            projection = _planned_contact(map_value, point, config, surfaces, cell_sets)
            if projection is not None:
                chosen = surfaces[projection['surface_id']]
        if chosen is None:
            raise LocalError('E_LOCAL_SUPPORT',
                             '%s requires a matching z support | z=%s z_tol=%.6g 候选=%d 歧义=%s 地图=%s'
                             % (label, round(point[2], 4), tol,
                                len(info['candidates']), info['ambiguous'], info['map_version']))
        if not safe_ceiling(point, chosen['surface_id']):
            raise LocalError('E_LOCAL_CLEARANCE', label + ' is below a low ceiling')
        if projection is not None:
            info.update(valid=True, surface_id=projection['surface_id'],
                        z_reference=projection['z_reference'],
                        residual_z=projection['assoc_delta_m'],
                        assoc_delta_m=projection['assoc_delta_m'],
                        projected=True, contact_projection=projection)
        return chosen['surface_id'], info

    first_sid, start_assoc = resolve(start, 'start')
    goal_sid, goal_assoc = resolve(goal, 'goal')
    if view_index is not None:
        for label, sid, point in (('start', first_sid, start), ('goal', goal_sid, goal)):
            if not view_allows(sid, point) or not view_sweep_allows(sid, point):
                raise LocalError('E_TRAV_VIEW_BLOCKED', label + ' cell/sweep blocked or unknown')
            try:
                verify_static_obstacle_path(traversability_map, map_value, [point],
                                            map_resolution, view_index=view_index,
                                            radius=envelope.obstacle_radius_m)
            except MapError as error:
                raise LocalError(error.code, label + ' ' + error.detail)
    # ★轨迹从**规划接触点**起步，不是原始估计位姿★（2026-11-29 实测）：
    # 实测 start z=-0.00076 时会报 E_LOCAL_CHECKER —— checker 的 z_tol 是几何容差 1e-6，
    # 而轨迹首点直接沿用原始 start 的 z，差 0.76 mm 就判"不在支撑面上"。
    # 起点已由 associate() 关联到 first_sid，其 z_reference 就是允许的接触高度；
    # 只把 z 投影到该平面（xy 不动），原始估计位姿仍原样保存在 estimated_pose。
    # 投影量受 support_assoc_tol_m 约束（默认 1e-6，M2 验收 0.01），不是任意平移。
    estimated_pose = start
    # ★仅当受控投影生效时，搜索起点也用投影后的规划接触点★（R4-01C）：
    # A* 链的 first 节点若用原始估计 z（M2 实测量级 0.11 m），到同面首个格点
    # （z_reference）的欧氏步长会超过 max_speed*tick，链一开始就无邻居并报
    # E_LOCAL_NO_ROUTE。受控投影已把规划接触点限定在支撑面上，链与轨迹应同口径。
    # 投影默认关闭；未投影时 search_start 仍为原始估计位姿，dock 垂直修正语义不变。
    search_start = start
    if start_assoc.get('projected'):
        search_start = (start[0], start[1], float(surfaces[first_sid]['z_reference'])) + tuple(start[3:])
    # ★只把**轨迹首点**投到关联平面，不动 search start★（2026-11-29 实测两轮）：
    # 改 start 会把 dock 的垂直修正抹掉（11 项 execution 测试失败，已回退）；
    # 而 checker 的 z_tol 是几何容差 1e-6，首点沿用原始 z（实测 -0.00076）会判"不在支撑面"。
    # 折中：搜索仍从真实位姿出发（保留 z 修正能力），只是在输出轨迹时把首点 z 归到
    # first_sid 的 z_reference（xy 不动、投影量受 support_assoc_tol_m 约束）。

    allowed = {}
    for sid, surface in surfaces.items():
        for edge in surface['edges']:
            if edge['to'] in surfaces:
                allowed[sid, edge['to']] = edge
                if edge['bidirectional']:
                    allowed[edge['to'], sid] = edge
    # Explicit topological impossibility is distinguished from a blocked horizon.
    reachable = {first_sid}
    while True:
        expanded = reachable | {b for a, b in allowed if a in reachable}
        if expanded == reachable:
            break
        reachable = expanded
    if goal_sid not in reachable:
        raise LocalError('E_LOCAL_NO_ROUTE', 'goal support is unreachable by directed edges')

    first = (first_sid, 0, 0)
    last = (goal_sid, 'goal', 'goal')
    # Anchor the lattice to the map frame: a pose-anchored lattice can strand a
    # replan between two feasible transfer points of a narrow step.
    grid_x = map_value['origin'][0] + round(
        (start[0] - map_value['origin'][0]) / config.resolution) * config.resolution
    grid_y = map_value['origin'][1] + round(
        (start[1] - map_value['origin'][1]) / config.resolution) * config.resolution
    reach_cells = int(math.ceil(config.max_speed_mps * config.tick_s / config.resolution))
    offsets = [(dx, dy) for dx in range(-reach_cells, reach_cells + 1)
               for dy in range(-reach_cells, reach_cells + 1)]

    def static_collision(a, b, source, target):
        # Explicit support-edge transfers are authorized contact transitions,
        # not a permission to cross any unrelated slab. Same-surface motion
        # must clear every overlying slab along the complete swept body, except
        # the next tread of a declared step/slope edge (the stair approach).
        contact_transfer = source != target and (source, target) in allowed
        steppable = _steppable_surfaces(surfaces, source, max_step, max_slope,
                                        config.radius_m)
        for surface in map_value['surfaces']:
            if contact_transfer and surface['surface_id'] in (source, target):
                continue
            if surface['surface_id'] == source == target:
                # ★脚下支撑面不是障碍物★（2026-11-29 实测）：面归属由 associate() 用
                # support_assoc_tol_m 判定，这里再用 1e-6 几何容差重判"面是否在我脚下"，
                # 0.1 mm 估计噪声就会让 m0 被当成头顶板 ⇒ A* 全候选被拒 E_LOCAL_NO_ROUTE。
                # 与 safe_ceiling 的修复同构：只认 surface_id；其它面的净空/碰撞判据不动。
                continue
            if (surface['surface_id'] in steppable and surface['surface_id'] != source
                    and _near_boundary(surface, b, required_ceiling)):
                continue
            top = surface['z_reference']
            if top <= min(a[2], b[2]) + SUPPORT_TOL_S:
                continue
            if _surface_blocks(map_value, surface, a, b, config, required_ceiling,
                               cells=cell_sets.get(surface['surface_id'])):
                return True
        return False

    def xyz(node):
        if node == first:
            return search_start
        if node == last:
            return goal
        return (grid_x + node[1] * config.resolution,
                grid_y + node[2] * config.resolution, surfaces[node[0]]['z_reference'])

    def neighbors(node):
        if node == last:
            return [last]
        sid, ix, iy = node
        candidates = [(sid, ix + dx, iy + dy) for dx, dy in offsets]
        for source, target in sorted(allowed):
            if source == sid:
                candidates.extend((target, ix + dx, iy + dy) for dx, dy in offsets)
        if goal_sid == sid or (sid, goal_sid) in allowed:
            candidates.append(last)
        point = xyz(node)
        accepted = []
        for other in candidates:
            dest = xyz(other)
            dist = _distance(point, dest)
            if dist > config.max_speed_mps * config.tick_s + 1e-9:
                continue
            if not inside(surfaces[other[0]], dest, margin=config.radius_m) or not safe_ceiling(dest, other[0]):
                continue
            target_sid = goal_sid if other is last else other[0]
            if other is not last and not view_allows(target_sid, dest):
                continue
            if not view_segment_allows(sid, point, target_sid, dest):
                continue
            if target_sid != sid:
                edge = allowed[sid, target_sid]
                dz, dxy = abs(dest[2] - point[2]), math.hypot(dest[0] - point[0], dest[1] - point[1])
                if edge['kind'] == 'step' and dz > min(max_step, edge['max_step_height_m']) + 1e-9:
                    continue
                if edge['kind'] == 'slope' and (dxy <= 1e-9 or math.degrees(math.atan2(dz, dxy))
                                                > min(max_slope, edge['max_slope_deg']) + 1e-9):
                    continue
            accepted.append(other)
        return accepted

    ticks = int(math.floor(config.horizon_s / config.tick_s)) - 1
    serial = itertools.count()
    initial = (first, 0)
    frontier = [(_distance(search_start, goal) / config.max_speed_mps, next(serial), initial)]
    parents, costs = {}, {initial: 0.0}
    expansions, terminal, best = 0, None, None
    best_score = float('inf')
    start_distance = _distance(search_start, goal)
    while frontier:
        if cancel is not None and cancel():
            raise LocalError('E_LOCAL_CANCELLED', 'cancelled before candidate acceptance')
        _priority, _sequence, state = heapq.heappop(frontier)
        node, tick = state
        expansions += 1
        if expansions > config.max_expansions:
            raise LocalError('E_LOCAL_BUDGET', 'space-time expansion budget exhausted')
        point, stamp = xyz(node), now + tick * config.tick_s
        hold = (*point, stamp + config.tick_s)
        can_hold = not hit((*point, stamp), hold)
        remaining = _distance(point, goal)
        # A nearby goal on another support layer is not an arrival: the robot
        # still has to traverse the declared step/slope edge first.
        if (can_hold and remaining <= config.goal_tolerance_m
                and (node == last or node[0] == goal_sid)):
            terminal = state
            break
        if tick == ticks:
            # Progress must be real in xyz, not just a sequence of waits.
            score = remaining + 0.01 * costs[state]
            if can_hold and remaining < start_distance - 0.5 * config.resolution and score < best_score:
                best, best_score = state, score
            continue
        for other in neighbors(node):
            nxt = (other, tick + 1)
            dest = xyz(other)
            a, b = (*point, stamp), (*dest, stamp + config.tick_s)
            if static_collision(a, b, node[0], other[0]) or hit(a, b):
                continue
            ng = costs[state] + config.tick_s + 0.05 * _distance(point, dest)
            if ng >= costs.get(nxt, float('inf')) - 1e-12:
                continue
            costs[nxt], parents[nxt] = ng, state
            priority = ng + _distance(dest, goal) / config.max_speed_mps
            heapq.heappush(frontier, (priority, next(serial), nxt))
    terminal = terminal or best
    if terminal is None:
        raise LocalError('E_LOCAL_NO_ROUTE', 'no collision-free, supported progress within horizon')
    chain = []
    cursor = terminal
    while cursor is not None:
        chain.append(cursor)
        cursor = parents.get(cursor)
    chain.reverse()
    points = [(*xyz(node), now + tick * config.tick_s) for node, tick in chain]
    # If the local horizon cannot reach the goal and a static obstacle blocks
    # the direct goal line, stop now instead of driving up to the obstacle and
    # refusing at centimetre range.  A detour that actually reaches the goal is
    # unaffected; moving obstacles remain the time-aware search's job.
    if _distance(points[-1], goal) > config.goal_tolerance_m:
        last = points[-1]
        for lo, hi, velocity, epoch, active_from, active_until in moving:
            if any(abs(v) > 0 for v in velocity) or not active_from <= now <= active_until:
                continue
            if not _swept_hit((*start, now), (*goal, now + 1.),
                              (lo, hi, velocity, epoch, active_from, active_until), config):
                continue
            # Project the blocker onto the goal-line axis and its lateral
            # perpendicular; only a plan still inside the blocker's lateral
            # span and short of its front is a head-on refusal.
            dx, dy = goal[0] - start[0], goal[1] - start[1]
            if abs(dy) >= abs(dx):
                lateral, forward = 0, 1
            else:
                lateral, forward = 1, 0
            pad_x = config.radius_m + config.clearance_m
            inside_lateral = (lo[lateral] - pad_x - 1e-9 <= last[lateral]
                              <= hi[lateral] + pad_x + 1e-9)
            if goal[forward] >= start[forward]:
                before_front = last[forward] < hi[forward] + pad_x
            else:
                before_front = last[forward] > lo[forward] - pad_x
            if inside_lateral and before_front:
                raise LocalError('E_LOCAL_NO_ROUTE',
                                 'static obstacle blocks the direct goal line')
    # A terminal hold makes stale command cutoff explicit and permits decel
    # checking. Keep it just inside the horizon: a full tick can exceed the
    # checker's time budget through floating-point roundoff at some start times.
    hold_s = max(1e-6, min(config.tick_s, config.horizon_s - (points[-1][3] - now)) - 1e-6)
    points.append((*points[-1][:3], points[-1][3] + hold_s))
    # ★校验用首点 z 投影（R2-06 补齐；输出轨迹仍保留原始估计位姿）★
    # xyz(first) 返回原始估计位姿；严格几何容差 1e-6 下 0.15 mm 的 LIO z 噪声
    # 会让首点被判 E_TRAJ_UNSUPPORTED。resolve() 已用 support_assoc_tol_m 关联过面，
    # 这里只给 checker 的首点 z 投影到该面的 z_reference：xy 不动、搜索起点不动、
    # 输出轨迹/estimated_pose 仍保留原始值（终端 roundoff 测试钉住这一点）。
    # 不能用放宽 checker z_tol 的办法替代：那会把脚下地面当成 0 净空顶棚，
    # 且会让"低屋顶必须拒绝"的负控失去判据。
    first_z = surfaces[first_sid]['z_reference']
    # 首点容差：严格关联时用 support_assoc_tol_m；经**受控投影**成立时，
    # 只允许到实际投影量为止（不是把关联容差放宽到整条轨迹）。
    first_tol = config.support_assoc_tol_m
    if start_assoc.get('projected'):
        first_tol = max(first_tol, abs(float(start_assoc.get('assoc_delta_m') or 0.)))
    if abs(points[0][2] - first_z) > first_tol + 1e-12:
        raise LocalError('E_LOCAL_SUPPORT',
                         'first point z deviates beyond support association tolerance')
    check_points = list(points)
    # 单点轨迹（目标在容忍内）会把起点复制成 hold 点；它们与首点同 xy，
    # 必须同口径投影，否则 index=1 的复制点仍带原始 z 被判无支撑。
    same_start = [(i, p) for i, p in enumerate(check_points)
                  if abs(p[0] - points[0][0]) <= 1e-9 and abs(p[1] - points[0][1]) <= 1e-9]
    for index, _ in same_start:
        check_points[index] = (points[index][0], points[index][1], first_z, points[index][3])
    layers = [state[0][0] for state in chain] + [chain[-1][0][0]]
    step_indices = {i for i in range(1, len(chain))
                    if chain[i][0][0] != chain[i - 1][0][0]}
    if view_index is not None:
        for i in range(1, len(chain)):
            if not view_segment_allows(chain[i - 1][0][0], xyz(chain[i - 1][0]),
                                       chain[i][0][0], xyz(chain[i][0])):
                raise LocalError('E_TRAV_VIEW_BLOCKED',
                                 'trajectory segment %d crosses non-passable view area' % i)
    try:
        verdict = checker.check(map_value, check_points, z_tol=config.support_tol_m,
                                min_clearance=required_ceiling,
                                max_step=config.max_speed_mps * config.tick_s + 1e-9,
                                time_budget=config.horizon_s, expected_map_version=map_value['map_version'],
                                max_step_height=config.max_step_m,
                                robot_radius=config.radius_m, robot_height=config.height_m,
                                max_slope_deg=config.max_slope_deg)
    except checker.CheckerError as error:
        raise LocalError('E_LOCAL_CHECKER', str(error))
    if not verdict['ok']:
        # ★首点是**估计位姿**，其 z 误差属估计噪声，不是轨迹几何错误★（2026-11-29 实测）：
        # 实测首点 z 比支撑面低 0.76mm，严格容差 1e-6 直接判整段不可用。
        # 但**不能**把首点归一到平面（会抹掉 dock 的垂直修正，execution 测试因此变红），
        # 也不能全局放宽 checker。折中：只有当**所有**违规都是首点的"不支持"时，
        # 才用 support_assoc_tol_m 复跑一次；其余任何违规一律照旧拒绝。
        violations = tuple(verdict.get('violations') or ())
        first_only = bool(violations) and all(
            (len(v) >= 2 and v[0] == 'E_TRAJ_UNSUPPORTED' and v[1] == 0) for v in violations)
        if first_only and config.support_assoc_tol_m > config.support_tol_m:
            relaxed = checker.check(map_value, check_points,
                                    z_tol=config.support_assoc_tol_m,
                                    min_clearance=required_ceiling,
                                    max_step=config.max_speed_mps * config.tick_s + 1e-9,
                                    time_budget=config.horizon_s,
                                    expected_map_version=map_value['map_version'],
                                    max_step_height=config.max_step_m,
                                    robot_radius=config.radius_m, robot_height=config.height_m,
                                    max_slope_deg=config.max_slope_deg)
            if relaxed['ok']:
                verdict = relaxed
                verdict['first_point_assoc_tol'] = config.support_assoc_tol_m
        if not verdict['ok']:
            raise LocalError('E_LOCAL_CHECKER', repr(verdict['violations']))
    if view_index is not None:
        # Terminal same-view verification on the final emitted points (including
        # the terminal hold sample), using the identical sweep/path rules.
        for i in range(1, len(chain)):
            if not view_segment_allows(chain[i - 1][0][0], xyz(chain[i - 1][0]),
                                       chain[i][0][0], xyz(chain[i][0])):
                raise LocalError('E_TRAV_VIEW_BLOCKED',
                                 'terminal trajectory segment %d crosses blocked view' % i)
        for index, point in enumerate(points):
            node = chain[min(index, len(chain) - 1)][0]
            if not view_sweep_allows(node[0], point[:3]):
                raise LocalError('E_TRAV_VIEW_BLOCKED',
                                 'terminal trajectory point %d sweep is blocked/unknown' % index)
    if traversability_map is not None:
        try:
            limits = (traversability_map.get('capability') or {}).get('limits') or {}
            verify_static_obstacle_path(traversability_map, map_value, points, map_resolution,
                                        radius=envelope.obstacle_radius_m, view_index=view_index)
            violations = checker.check_kinematics_limits(
                points, max_step, max_slope,
                float((limits.get('brake') or {})['max_decel_mps2']),
                step_indices=step_indices)
        except (capability.CapabilityError, KeyError, TypeError, ValueError) as error:
            code = getattr(error, 'code', 'E_TRAV_VIEW_INVALID')
            raise LocalError(code, str(error))
        if violations:
            raise LocalError('E_LOCAL_KINEMATICS', repr(violations))
    elif robot_profile is not None:
        try:
            violations = checker.check_kinematics(points, robot_profile)
        except capability.CapabilityError as error:
            raise LocalError(error.code, str(error))
        if violations:
            raise LocalError('E_LOCAL_KINEMATICS', repr(violations))
    # ★契约分层（2026-11-27）★：把"估计位姿 / 关联结果 / 规划接触点 / 不确定度 / 轨迹"
    # 分开表达。接触点只用于规划层与日志，**不覆盖** estimated_pose；
    # 轨迹、碰撞、净空、制动仍按原几何判据计算，未因关联而放宽。
    start_valid = bool(start_assoc.get('valid'))
    contact_z = start_assoc.get('z_reference', start[2]) if start_valid else start[2]
    contact_pose = (start[0], start[1], contact_z)
    first_pt = points[0][:3] if points else None
    result = {'ok': True, 'reason': 'arrived' if _distance(points[-1], goal) <= config.goal_tolerance_m else 'horizon',
            'estimated_pose': estimated_pose,
            'support_association': {'start': start_assoc, 'goal': goal_assoc},
            'contact_pose': {'xyz': contact_pose,
                             'z_reference': contact_z,
                             'surface_id': start_assoc.get('surface_id') if start_valid else None,
                             'source': 'support_association' if start_valid else 'estimated_pose'},
            'pose_uncertainty': {'support_assoc_tol_m': config.support_assoc_tol_m,
                                 'support_tol_m': config.support_tol_m},
            'trajectory_first_matches_contact': bool(
                first_pt is not None
                and abs(first_pt[0] - contact_pose[0]) <= 1e-9
                and abs(first_pt[1] - contact_pose[1]) <= 1e-9
                and abs(first_pt[2] - contact_pose[2]) <= 1e-6),
            'trajectory': points, 'surfaces': layers, 'map_id': map_value['map_id'],
            'map_version': map_value['map_version'], 'created_at': float(now),
            'valid_until': float(now) + min(config.validity_s, points[-1][3] - now),
            'expansions': expansions, 'checker': verdict, 'config': asdict(config),
            'capability_domain': 'validated_robot_profile' if robot_profile else 'experimental_kinematic_carrier'}
    if traversability_map is not None:
        result['traversability'] = {
            'schema': traversability_map.get('schema'),
            'view_id': traversability_map.get('view_id'),
            'content_sha256': traversability_map.get('content_sha256'),
            'capability_version': (traversability_map.get('capability') or {}).get('capability_version'),
        }
    return result
