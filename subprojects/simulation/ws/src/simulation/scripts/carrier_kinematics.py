"""Pure support-aware kinematics for the Gazebo pose-sink carrier."""
import math

import support_cells as rep


def _finite_vector(point):
    return all(isinstance(value, (int, float)) and not isinstance(value, bool)
               and math.isfinite(value) for value in point[:3])


def advance(position, velocity, dt):
    return tuple(position[i] + velocity[i] * dt for i in range(3))


def command_steps(last, now, current, incoming):
    """Split a carrier tick at mux reception times and the 0.5 s watchdog.

    A freshly arrived command must not be applied retroactively to the
    entire preceding tick. The last item reports the current velocity.
    """
    zero = (0., 0., 0.)
    cursor = last
    for stamp, velocity in incoming:
        dt = min(stamp, current[0] + .5) - cursor
        if dt > 0.:
            yield dt, current[1]
        cursor = max(cursor, stamp)
        current = (stamp, velocity)
    dt = min(now, current[0] + .5) - cursor
    if dt > 0.:
        yield dt, current[1]
    if dt <= 0. or now - current[0] > .5:
        yield 0., current[1] if now - current[0] <= .5 else zero


def _candidate_indices(position, resolution):
    axes = []
    for axis in (0, 1):
        axes.append({math.floor((position[axis] + delta) / resolution + 1e-9)
                     for delta in (-1e-9, 0., 1e-9)})
    return {(i, j) for i in axes[0] for j in axes[1]}


def _eligible_supports(position, surfaces, snap_m, resolution=None, body_radius_m=0.):
    choices = []
    use_cells = resolution is not None and math.isfinite(resolution) and resolution > 0.
    for surface in surfaces:
        if surface.get('traversability') != 'supported':
            continue
        dz = abs(position[2] - surface['z_reference'])
        if dz > snap_m:
            continue
        cells = rep.surface_cells(surface) if use_cells else None
        if cells is not None:
            if not (_candidate_indices(position, resolution) & cells):
                continue
        elif not rep.contains_xy(surface, 1., position[0], position[1],
                                 margin=body_radius_m, cells=None):
            continue
        choices.append((dz, surface['z_reference'], surface))
    return choices


def snap_position(position, velocity, surfaces, snap_m, body_radius_m=0., resolution=None):
    if not _finite_vector(position):
        return position
    choices = _eligible_supports(position, surfaces, snap_m, resolution, body_radius_m=body_radius_m)
    if not choices:
        return position
    cell_map = (resolution is not None and
                any(rep.surface_cells(surface) is not None for surface in surfaces))
    lower_neighbor = False
    if cell_map and velocity[2] < -1e-9:
        for surface in surfaces:
            if surface.get('traversability') != 'supported':
                continue
            if surface['z_reference'] >= position[2] - snap_m:
                continue
            cells = rep.surface_cells(surface)
            if cells is not None and rep.contains_xy(
                    surface, resolution, position[0], position[1], cells=cells):
                lower_neighbor = True
                break
    if velocity[2] > 1e-9:
        # 上升转移时优先上一级支撑。cell 地图（two_floor v3）在过渡高度保持连续积分，
        # 避免把 ground footprint 当全图支撑吸回 0；footprint-only 夹具（NIST）仍保留
        # 旧语义：进入上一级足迹前保留下方支撑（625fb51f）。
        upward = [item for item in choices if item[1] >= position[2] - 1e-9]
        if upward:
            choices = upward
        elif cell_map:
            choices = []
    elif velocity[2] < -1e-9:
        if cell_map:
            # 下行跨越相邻支撑 cell 的公共边界时，源 cell 仍可能落在 ±eps 邻域里；
            # 若邻域内已有更低支撑 cell，则继续连续下行，避免被源面吸回而卡在边界。
            if lower_neighbor:
                choices = []
        else:
            downward = [item for item in choices if item[1] <= position[2] + 1e-9]
            if downward:
                choices = downward
    if cell_map and len(choices) > 1 and any(abs(v) > 1e-9 for v in velocity):
        # The epsilon neighbourhood pins travel at an edge. Once there,
        # report the height of the cell containing the moving centre. With
        # overlapping snap bands the preceding tread can still be closer.
        owners = [item for item in choices if rep.surface_cells(item[2])
                  and rep.contains_xy(item[2], resolution, position[0], position[1],
                                      cells=rep.surface_cells(item[2]))]
        if owners:
            choices = owners
    if not choices:
        return position
    return (position[0], position[1],
            min(choices, key=lambda item: (item[0], item[1]))[1])


def _cell_run_limit(position, velocity, cells, resolution):
    """Movement limit walking contiguous runs inside one combined cell set.

    Returns (limit_dt, edge_clamped_position), or None when no axis moves or
    no candidate cell is inside the set.
    """
    indices = [index for index in _candidate_indices(position, resolution)
               if index in cells]
    clamped = list(position)
    if not indices:
        return None
    limits = []
    for index in indices:
        bounds = []
        for axis in (0, 1):
            speed = velocity[axis]
            if abs(speed) <= 1e-15:
                continue
            step = 1 if speed > 0. else -1
            edge_index = index[axis]
            while True:
                probe = list(index)
                probe[axis] = edge_index + step
                if (probe[0], probe[1]) not in cells:
                    break
                edge_index = probe[axis]
            boundary = ((edge_index + 1) if step > 0 else edge_index) * resolution
            travel = (boundary - position[axis]) / speed
            if travel >= -1e-9:
                bounds.append(max(0., travel))
                if travel < 0.:
                    clamped[axis] = boundary
        if bounds:
            limits.append(min(bounds))
    return (min(limits), tuple(clamped)) if limits else None


def _footprint_run_limit(position, velocity, surface, body_radius_m=0.):
    clamped = list(position)
    footprint = surface['footprint']
    bounds = []
    for axis, (lo, hi) in enumerate(((footprint['min_x'] + body_radius_m,
                                      footprint['max_x'] - body_radius_m),
                                     (footprint['min_y'] + body_radius_m,
                                      footprint['max_y'] - body_radius_m))):
        speed = velocity[axis]
        if abs(speed) <= 1e-15:
            continue
        boundary = hi if speed > 0. else lo
        travel = (boundary - position[axis]) / speed
        if travel >= -1e-9:
            bounds.append(max(0., travel))
            if travel < 0.:
                clamped[axis] = boundary
    return (min(bounds), tuple(clamped)) if bounds else None


def _movement_limit(position, velocity, surface, resolution):
    """Return (limit_dt, edge_clamped_position) for this support, or None."""
    use_cells = resolution is not None and math.isfinite(resolution) and resolution > 0.
    cells = rep.surface_cells(surface) if use_cells else None
    if cells is not None:
        return _cell_run_limit(position, velocity, cells, resolution)
    return _footprint_run_limit(position, velocity, surface)


def _support_union_limit(position, velocity, supports, resolution, body_radius_m=0.):
    """Limit against the union of same-height eligible supports.

    Contiguous cells of any eligible (same-height, supported) surface form one
    traversable run: the carrier may walk across same-height surface seams
    (e.g. upper floor onto the top stair tread), while a true edge — no
    same-height cell from any support — still pins the carrier at the boundary.
    """
    use_cells = resolution is not None and math.isfinite(resolution) and resolution > 0.
    combined = set()
    has_cells = False
    for surface in supports:
        cells = rep.surface_cells(surface) if use_cells else None
        if cells is not None:
            combined |= cells
            has_cells = True
    limits = []
    if has_cells:
        limit = _cell_run_limit(position, velocity, combined, resolution)
        if limit is not None:
            limits.append(limit)
    for surface in supports:
        cells = rep.surface_cells(surface) if use_cells else None
        if cells is None:
            limit = _footprint_run_limit(position, velocity, surface, body_radius_m)
            if limit is not None:
                limits.append(limit)
    return max(limits, key=lambda item: item[0]) if limits else None


def piecewise_advance(position, velocity, dt, surfaces, resolution=None, snap_m=.03,
                      z_transfer_speed=1e-9, body_radius_m=0.):
    """Advance horizontally only while the same-height support continues.

    A nonzero vertical command is an explicit stair transfer and may cross the
    XY boundary.  With zero vertical speed, the carrier never integrates past
    the current v3 cell run / footprint edge; contiguous cells remain one run.
    """
    if not _finite_vector(position):
        return position
    if (not isinstance(dt, (int, float)) or isinstance(dt, bool) or not math.isfinite(dt)
            or not _finite_vector(velocity)):
        return position
    if dt <= 0. or all(abs(value) <= 1e-15 for value in velocity):
        return position
    if abs(velocity[2]) > z_transfer_speed:
        return advance(position, velocity, dt)
    supports = _eligible_supports(position, surfaces, snap_m, resolution, body_radius_m)
    union = _support_union_limit(position, velocity,
                                 [surface for _, _, surface in supports],
                                 resolution, body_radius_m)
    if union is None:
        return advance(position, velocity, dt)
    limit, clamped = union
    if limit <= 0.:
        return clamped
    return advance(position, velocity, min(dt, limit))
