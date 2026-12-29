#!/usr/bin/env python3
"""Adapter: SCAN local planner <-> nav_platform local role contract.

Consumes the platform's map pose/cloud/goal topics and exposes SCAN's
reference-path + closed-loop controller through /nav/local/* topics. It only
translates messages; planning and tracking remain in scan_planner.
"""
import hashlib
import json
import math
import types
import threading
import time

try:
    import numpy as _np
except Exception:  # pragma: no cover - optional fast path
    _np = None


def quat_matrix(x, y, z, w):
    n = math.sqrt(x * x + y * y + z * z + w * w) or 1.0
    x, y, z, w = x / n, y / n, z / n, w / n
    return (
        (1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)),
        (2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)),
        (2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)),
    )


def transform_points(points, translation, rotation):
    tx, ty, tz = translation
    r = quat_matrix(*rotation)
    out = []
    for x, y, z in points:
        out.append((r[0][0] * x + r[0][1] * y + r[0][2] * z + tx,
                    r[1][0] * x + r[1][1] * y + r[1][2] * z + ty,
                    r[2][0] * x + r[2][1] * y + r[2][2] * z + tz))
    return out


def _sample_interval(low, high, spacing):
    """Evenly sample a closed interval with no gap larger than spacing."""
    low, high, spacing = float(low), float(high), float(spacing)
    if not all(math.isfinite(value) for value in (low, high, spacing)) or spacing <= 0.0:
        return []
    if high < low:
        return []
    count = max(1, int(math.ceil((high - low) / spacing)))
    if count == 1:
        return [low]
    return [low + (high - low) * index / count for index in range(count + 1)]


def static_obstacle_surface_points(mapping, center_xyz, max_range=5.0, spacing=0.10,
                                   z_range=None):
    """Rasterize nearby support-map obstacle boxes as SCAN input points.

    SCAN's occupancy grid only consumes point clouds. The adapter separately
    validates trajectories against exact support-map boxes, so forward the
    same static geometry to SCAN as sampled box surfaces as well. This keeps
    its B-spline optimizer informed during both initial and later replans.
    """
    if not isinstance(mapping, dict) or not isinstance(center_xyz, (list, tuple)) \
            or len(center_xyz) < 3:
        return []
    try:
        cx, cy = float(center_xyz[0]), float(center_xyz[1])
        radius, spacing = float(max_range), float(spacing)
    except (TypeError, ValueError, OverflowError):
        return []
    if not all(math.isfinite(value) for value in (cx, cy, radius, spacing)) \
            or radius <= 0.0 or spacing <= 0.0:
        return []

    points = set()
    for obstacle in mapping.get('obstacles') or []:
        try:
            lo = tuple(float(value) for value in obstacle['min'][:3])
            hi = tuple(float(value) for value in obstacle['max'][:3])
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
        if len(lo) != 3 or len(hi) != 3 or not all(
                math.isfinite(value) for value in lo + hi):
            continue
        x0, x1 = max(lo[0], cx - radius), min(hi[0], cx + radius)
        y0, y1 = max(lo[1], cy - radius), min(hi[1], cy + radius)
        if x1 < x0 or y1 < y0:
            continue
        xs = _sample_interval(x0, x1, spacing)
        ys = _sample_interval(y0, y1, spacing)
        z0, z1 = lo[2], hi[2]
        if z_range is not None:
            try:
                z0 = max(z0, float(z_range[0]))
                z1 = min(z1, float(z_range[1]))
            except (TypeError, ValueError, IndexError, OverflowError):
                continue
        if z1 < z0:
            continue
        zs = _sample_interval(z0, z1, spacing)
        for z in zs:
            for y in ys:
                points.add((x0, y, z))
                if x1 > x0:
                    points.add((x1, y, z))
            for x in xs:
                points.add((x, y0, z))
                if y1 > y0:
                    points.add((x, y1, z))
        for x in xs:
            for y in ys:
                points.add((x, y, z0))
                if z1 > z0:
                    points.add((x, y, z1))
    return sorted(points)


def fixture_route_error(route, mapping, robot):
    cap, source = route.get('capability') or {}, route.get('map') or {}
    if cap.get('robot_id') != robot or cap.get('capability_version') != 'selfbuilt_gazebo_kinematic_v1':
        return 'E_TRAV_POLICY_MISMATCH'
    if not mapping or any(source.get(k) != mapping.get(k) for k in ('map_id', 'map_version')):
        return 'E_TRAV_MAP_MISMATCH'
    return None


def brake_margin(speed, reaction_s=0.10, decel=1.0):
    if speed is None or not math.isfinite(speed):
        return 0.30
    return min(0.30, abs(speed)*reaction_s + speed*speed/(2.0*decel))


def swept_blocked(start, end, boxes, radius, height, speed):
    """Segment vs. inflated world boxes. This is a final command guard, independent of the spline."""
    reach = radius + brake_margin(speed)
    for box in boxes:
        first, last = 0., 1.
        for i in range(3):
            lo = box['min'][i] - (reach if i < 2 else height)
            hi = box['max'][i] + (reach if i < 2 else 0.)
            delta = end[i] - start[i]
            if abs(delta) < 1e-10:
                if not lo <= start[i] <= hi:
                    break
                continue
            a, b = (lo-start[i])/delta, (hi-start[i])/delta
            first, last = max(first, min(a, b)), min(last, max(a, b))
            if first > last:
                break
        else:
            return True
    return False


def near_returns(points, position):
    """Map-aligned HDL returns before downsampling. Keep the P4 body-height band."""
    x, y, z = position
    out = []
    for u, v, h in points:
        if (.15 <= h-z <= .60 and .35 < math.hypot(u-x, v-y) <= 1.5):
            # A single visible face is enough, even if it cannot form a cluster.
            out.append({'min': (u, v, z-.1), 'max': (u, v, h)})
    return out


def moving_boxes(boxes, now, mapping, max_age=None):
    """Translate the Gazebo fixture's map-frame predictions to the current instant."""
    if not isinstance(boxes, list):
        raise ValueError('invalid obstacle heartbeat')
    result = []
    for box in boxes:
        ref = box['map']
        if any(ref[key] != mapping[key] for key in ('map_id', 'map_version')):
            raise ValueError('fixture map mismatch')
        delta = now - float(box['stamp'])
        if (not math.isfinite(delta) or delta < -.5 or
                (max_age is not None and (delta > max_age or not
                 float(box.get('active_from', now)) <= now <= float(box.get('active_until', now))))):
            raise ValueError('bad prediction stamp')
        moved = {k: [float(box[k][i])+float(box['velocity'][i])*delta
                     for i in range(3)] for k in ('min', 'max')}
        if not all(math.isfinite(v) for corner in moved.values() for v in corner) or any(
                a > b for a,b in zip(moved['min'], moved['max'])):
            raise ValueError('invalid box')
        result.append(moved)
    return result


def yaw_from_quat(x, y, z, w):
    return math.atan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z))


def rotate_xy(vx, vy, yaw):
    c, s = math.cos(yaw), math.sin(yaw)
    return c * vx - s * vy, s * vx + c * vy


def command_velocity(vx, vy, yaw, arrived, localization_ok, cancelled=False,
                     route_ok=True):
    if arrived or cancelled or not localization_ok or not route_ok:
        return 0.0, 0.0
    return rotate_xy(vx, vy, yaw)


def straight_reference(start, goal, step=0.25):
    dx, dy, dz = goal[0] - start[0], goal[1] - start[1], goal[2] - start[2]
    distance = math.sqrt(dx * dx + dy * dy + dz * dz)
    count = max(2, int(distance / max(0.05, step)) + 1)
    return [(start[0] + dx * k / (count - 1),
             start[1] + dy * k / (count - 1),
             start[2] + dz * k / (count - 1)) for k in range(count)]


def _distance_xy(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _distance_xyz(a, b):
    return math.sqrt(sum((a[i] - b[i]) ** 2 for i in range(3)))


def reference_points(path_points, pose_xyz, goal_xyz):
    """Clip the stored global path to the active local goal.

    A missing or degenerate global path is an explicit routing error: never
    synthesize a straight-line reference.  The caller latches the miss and
    publishes zero command until a real global path arrives.
    """
    if pose_xyz is None or goal_xyz is None:
        return []
    points = [tuple(point[:3]) for point in (path_points or []) if len(point) >= 3]
    if len(points) < 2:
        return []
    start = min(range(len(points)), key=lambda i: _distance_xyz(points[i], pose_xyz))
    goal_index = min(range(start, len(points)),
                     key=lambda i: _distance_xyz(points[i], goal_xyz))
    out = [tuple(pose_xyz)]
    for point in points[start:goal_index + 1]:
        if _distance_xyz(point, out[-1]) > 1e-6:
            out.append(point)
    if _distance_xyz(tuple(goal_xyz), out[-1]) > 1e-6:
        out.append(tuple(goal_xyz))
    if len(out) < 2:
        return []
    return out

def reference_route_slice(route_points, pose_xyz, goal_xyz, view=None,
                          resolution=None, view_index=None):
    """Clip a Route slice like reference_points while preserving route surface ids."""
    if pose_xyz is None or goal_xyz is None:
        return []
    points = [tuple(point) for point in (route_points or []) if len(point) >= 3]
    if len(points) < 2:
        return []
    start = min(range(len(points)), key=lambda i: _distance_xyz(points[i][:3], pose_xyz))
    goal_index = min(range(start, len(points)),
                     key=lambda i: _distance_xyz(points[i][:3], goal_xyz))
    if view is not None and resolution:
        try:
            res = float(resolution)
            if (not math.isfinite(res) or res <= 0.0) or view_index is None:
                map_v1, _live = _load_view_module()
                view_index = view_index if view_index is not None else map_v1.ViewIndex(view)
            if not math.isfinite(res) or res <= 0.0:
                raise ValueError('bad resolution')
        except Exception:  # noqa: BLE001
            view_index = None
            res = 0.0
        if view_index is not None:
            def matching(points_index, xyz):
                if len(points[points_index]) < 4:
                    return True
                ix = int(math.floor(float(xyz[0]) / res + 1e-9))
                iy = int(math.floor(float(xyz[1]) / res + 1e-9))
                return view_index.cell(points[points_index][3], ix, iy) is not None

            if not matching(start, pose_xyz):
                candidates = [index for index in range(max(0, start - 2),
                                                       min(len(points), start + 3))
                              if matching(index, pose_xyz)]
                if candidates:
                    start = min(candidates, key=lambda index: _distance_xy(points[index], pose_xyz))
                    goal_index = min(range(start, len(points)),
                                     key=lambda i: _distance_xyz(points[i][:3], goal_xyz))
            if not matching(goal_index, goal_xyz):
                candidates = [index for index in range(max(start, goal_index - 2),
                                                       min(len(points), goal_index + 3))
                              if matching(index, goal_xyz)]
                if candidates:
                    goal_index = min(candidates, key=lambda index: _distance_xy(points[index], goal_xyz))
    start_sid = points[start][3] if len(points[start]) >= 4 and isinstance(points[start][3], str) else None
    goal_sid = points[goal_index][3] if len(points[goal_index]) >= 4 and isinstance(points[goal_index][3], str) else None
    start_point = tuple(pose_xyz) + ((start_sid,) if start_sid is not None else ())
    goal_point = tuple(goal_xyz) + ((goal_sid,) if goal_sid is not None else ())
    out = [start_point]
    for point in points[start:goal_index + 1]:
        if _distance_xyz(point[:3], out[-1][:3]) > 1e-6:
            out.append(point)
    if _distance_xyz(tuple(goal_xyz), out[-1][:3]) > 1e-6:
        out.append(goal_point)
    if len(out) < 2:
        return []
    return out


BSPLINE_END_GRACE_S = 2.0
BSPLINE_SETTLE_MAX_S = 12.0
BSPLINE_SETTLE_GOAL_TOL_M = 0.40
BSPLINE_SETTLE_MAX_DIST_M = 3.0
BSPLINE_SETTLE_MIN_PROGRESS_M = 0.2
# Keep the raw-spline support check below one adjacent stair rise (0.11 m on
# the two-floor maps) while still allowing spline smoothing near transitions.
BSPLINE_SUPPORT_Z_TOL_M = 0.10
BSPLINE_ROUTE_START_WINDOW_POINTS = 24


def bspline_route_slice(route_points, points, pose_xyz, goal_xyz, body_height=None):
    """Route slice covering the actual B-spline start, including points behind pose.

    SCAN keeps publishing the current horizon while the carrier advances.  The
    first spline samples can therefore sit behind the live pose; slicing from
    the pose alone would assign them to the next stair surface.  Anchor the
    slice to the spline start within a local route window around the pose.
    """
    nodes = [tuple(point) for point in (route_points or [])
             if isinstance(point, (list, tuple)) and len(point) >= 4]
    if len(nodes) < 2 or not points or pose_xyz is None or goal_xyz is None:
        return []
    try:
        pose_index = min(range(len(nodes)),
                         key=lambda index: _distance_xyz(nodes[index][:3], pose_xyz))
        first = points[0]
        bx, by, bz = float(first[0]), float(first[1]), float(first[2])
        lift = float(body_height or 0.0)
    except (TypeError, ValueError, IndexError):
        return []
    lower = max(0, pose_index - BSPLINE_ROUTE_START_WINDOW_POINTS)
    upper = min(len(nodes), pose_index + BSPLINE_ROUTE_START_WINDOW_POINTS + 1)

    def score(index):
        node = nodes[index]
        try:
            xy = math.hypot(float(node[0]) - bx, float(node[1]) - by)
            z_reference = float(node[2])
        except (TypeError, ValueError, IndexError):
            return (float('inf'), abs(index - pose_index))
        vertical = min(abs(bz - z_reference), abs(bz - (z_reference + lift)))
        return (xy * xy + vertical * vertical, abs(index - pose_index))

    start_index = min(range(lower, upper), key=score)
    # A terminal horizon may start closer to the last node than the
    # penultimate one. Keep the final support segment for projection even
    # when both nearest indices coincide. Never fabricate a new surface.
    # Grid centre and exact goal can differ only by floating-point roundoff.
    while start_index > 0 and _distance_xyz(nodes[start_index][:3], goal_xyz) <= 1e-6:
        start_index -= 1
    return reference_route_slice(route_points, nodes[start_index][:3], goal_xyz)


def view_sweep_radius(view):
    """Conservative body envelope radius from the bound capability view."""
    cap = (view or {}).get('capability') or {}
    limits = cap.get('limits') or {}
    conditions = limits.get('conditions') or {}
    try:
        radius = float(limits.get('circumscribed_radius_m', 0.0) or 0.0)
    except (TypeError, ValueError):
        return 0.0
    return max(0.0, radius)


def view_body_height(view):
    """Planner body-height reference implied by the bound capability view."""
    cap = (view or {}).get('capability') or {}
    limits = cap.get('limits') or {}
    footprint = limits.get('footprint') or {}
    value = limits.get('height_m')
    if value is None:
        value = footprint.get('height_m')
    try:
        height = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(height) or height <= 0.0:
        return None
    return height


def project_points_to_route(view, route_slice, points, resolution, view_index=None):
    """Bind XY samples to support layers by monotonic projection onto the route.

    SCAN's B-spline is generated in 3D with a body-height z offset, and spline
    smoothing makes z continuous across discrete stair steps.  The numeric z of
    each sample therefore cannot identify its support layer.  Project XY onto
    the active route in order, assign the route's declared surface id, and keep
    the original XY so obstacle, unknown-cell and body-sweep checks stay strict.
    """
    try:
        res = float(resolution)
    except (TypeError, ValueError):
        return None
    if isinstance(resolution, bool) or not math.isfinite(res) or res <= 0.0:
        return None
    nodes = []
    for point in route_slice or []:
        if (not isinstance(point, (list, tuple)) or len(point) < 4
                or not isinstance(point[3], str)
                or not all(isinstance(v, (int, float)) and not isinstance(v, bool)
                           and math.isfinite(float(v)) for v in point[:3])):
            return None
        nodes.append((float(point[0]), float(point[1]), float(point[2]), point[3]))
    if len(nodes) < 2:
        return None
    layer_z = {layer.get('surface_id'): float(layer.get('z_reference', 0.0) or 0.0)
               for layer in (view or {}).get('layers') or []}
    if view_index is None:
        try:
            map_v1, _live = _load_view_module()
            view_index = map_v1.ViewIndex(view)
        except Exception:  # noqa: BLE001
            view_index = None
    projected = []
    previous = 0.0
    for point in points or []:
        if (not isinstance(point, (list, tuple)) or len(point) < 2
                or not all(isinstance(v, (int, float)) and not isinstance(v, bool)
                           and math.isfinite(float(v)) for v in point[:2])):
            return None
        px, py = float(point[0]), float(point[1])
        best = None
        for index, (a, b) in enumerate(zip(nodes, nodes[1:])):
            dx, dy = b[0] - a[0], b[1] - a[1]
            denom = dx * dx + dy * dy
            if denom <= 1e-18:
                t = 0.0
            else:
                t = ((px - a[0]) * dx + (py - a[1]) * dy) / denom
                t = min(1.0, max(0.0, t))
            progress = float(index) + t
            if progress + 1e-9 < previous:
                # At the last segment the spline can settle a few
                # millimetres backwards. Keep the same surface assignment and
                # progress, but pass actual XY to every obstacle/support check.
                # Bound drift from the high-water mark, not sample-to-sample.
                if (index != len(nodes) - 2 or a[3] != b[3] or denom <= 1e-18
                        or (previous - progress) * math.sqrt(denom) > min(.005, .05 * res)):
                    continue
                progress = previous
                t = previous - index
            qx, qy = a[0] + t * dx, a[1] + t * dy
            distance = math.hypot(px - qx, py - qy)
            candidate = (distance, progress, index, t)
            if best is None or candidate < best:
                best = candidate
        if best is None:
            return None
        _distance, progress, index, t = best
        a, b = nodes[index], nodes[index + 1]
        if a[3] == b[3]:
            sid = a[3]
        else:
            sid = a[3] if t <= 0.5 else b[3]
        if view_index is not None:
            ix = int(math.floor(px / res + 1e-9))
            iy = int(math.floor(py / res + 1e-9))
            if view_index.cell(sid, ix, iy) is None:
                # The route polyline crosses a portal between cell centres;
                # original XY can sit just inside the next/previous cell while
                # t still maps to the wrong side.  Only switch when the current
                # layer has no cell there, so stacked passable layers keep the
                # route-declared support and blocked/unknown cells still fail.
                nearby = [nodes[position][3]
                          for position in range(max(0, index - 1),
                                                min(len(nodes), index + 3))]
                # A short predicted command or spline can cross a declared
                # portal into a neighbouring passable surface even when the
                # global route stays on the original layer.  Fall back to view
                # neighbours only after the route-local surfaces, and let the
                # caller's directed-edge and live-edge checks validate it.
                for neighbor_sid in sorted(view_index.neighbors.get(sid, ())):
                    if neighbor_sid not in nearby:
                        nearby.append(neighbor_sid)
                height = view_body_height(view) or 0.0
                candidates = []
                for order, candidate_sid in enumerate(nearby):
                    if candidate_sid == sid:
                        continue
                    row = view_index.cell(candidate_sid, ix, iy)
                    if row is None:
                        continue
                    support_z = layer_z.get(candidate_sid, float(point[2]))
                    vertical = min(abs(float(point[2]) - support_z),
                                   abs(float(point[2]) - (support_z + height)))
                    passable = (row.get('class') == 'passable'
                                and bool(row.get('passable')))
                    candidates.append((0 if passable else 1, vertical, order,
                                       candidate_sid))
                if candidates:
                    sid = min(candidates)[3]
        z_reference = layer_z.get(sid)
        if z_reference is None:
            z_reference = a[2] + (b[2] - a[2]) * t
        projected.append((px, py, float(z_reference), sid))
        previous = progress
    return projected


def bspline_support_height_error(view, route_slice, points):
    """Validate raw spline z against the active route's vertical envelope.

    Cubic smoothing can begin lifting toward the next stair layer before its
    XY centreline crosses the portal.  A per-point layer window therefore
    rejects legitimate transition anticipation.  The route slice still bounds
    the allowed heights, so a single-layer route keeps a tight envelope and
    unrelated high layers remain rejected.
    """
    layer_z = {layer.get('surface_id'): float(layer.get('z_reference', 0.0) or 0.0)
               for layer in (view or {}).get('layers') or []}
    heights = []
    for point in route_slice or []:
        if not isinstance(point, (list, tuple)) or len(point) < 3:
            continue
        sid = point[3] if len(point) >= 4 and isinstance(point[3], str) else None
        value = layer_z.get(sid, point[2])
        try:
            value = float(value)
        except (TypeError, ValueError):
            continue
        if math.isfinite(value):
            heights.append(value)
    if not heights:
        return 'E_LOCAL_ACTUAL_SUPPORT'
    body_height = view_body_height(view) or 0.0
    lower = min(heights) - BSPLINE_SUPPORT_Z_TOL_M
    upper = max(heights) + body_height + BSPLINE_SUPPORT_Z_TOL_M
    for sample in points or []:
        try:
            raw_z = float(sample[2])
        except (TypeError, ValueError, IndexError):
            return 'E_LOCAL_ACTUAL_SUPPORT'
        if raw_z < lower or raw_z > upper:
            return 'E_LOCAL_ACTUAL_SUPPORT'
    return None


def project_command_path(view, route_points, pose_xyz, goal_xyz, points, resolution,
                         view_index=None):
    """Densify a short predicted command and bind each sample to the route layer."""
    route_slice = reference_route_slice(
        route_points, pose_xyz, goal_xyz, view=view, resolution=resolution,
        view_index=view_index)
    if len(route_slice) < 2 or not points:
        return None
    try:
        res = float(resolution)
    except (TypeError, ValueError):
        return None
    if isinstance(resolution, bool) or not math.isfinite(res) or res <= 0.0:
        return None
    step = max(1e-4, res * 0.1)
    dense = []
    for a, b in zip(points, points[1:]):
        length = math.hypot(float(b[0]) - float(a[0]), float(b[1]) - float(a[1]))
        count = max(1, int(math.ceil(length / step)))
        for index in range(count):
            ratio = index / float(count)
            dense.append((float(a[0]) + (float(b[0]) - float(a[0])) * ratio,
                          float(a[1]) + (float(b[1]) - float(a[1])) * ratio,
                          float(a[2]) + (float(b[2]) - float(a[2])) * ratio))
    dense.append(tuple(float(v) for v in points[-1][:3]))
    return project_points_to_route(view, route_slice, dense, resolution, view_index=view_index)


def _de_boor_xyz(t, ctrl, knots, degree=None):
    n = len(ctrl)
    if n == 0 or len(knots) < 3:
        return None
    p = len(knots) - n - 1 if degree is None else degree
    if isinstance(p, bool) or not isinstance(p, int):
        return None
    if p < 1 or n < p + 1 or len(knots) != n + p + 1:
        return None
    lo, hi = knots[p], knots[n]
    if hi <= lo or not (lo - 1e-9 <= t <= hi + 1e-9):
        return None
    if t >= hi - 1e-12:
        i = n - 1
    else:
        i = p
        while i < n - 1 and not (knots[i] <= t < knots[i + 1]):
            i += 1
    d = [[float(ctrl[i - p + j][0]), float(ctrl[i - p + j][1]),
          float(ctrl[i - p + j][2] if len(ctrl[i - p + j]) > 2 else 0.0)]
         for j in range(p + 1)]
    for r in range(1, p + 1):
        for j in range(p, r - 1, -1):
            left, right = knots[i - p + j], knots[i + 1 + j - r]
            den = right - left
            a = 0.0 if abs(den) < 1e-12 else (t - left) / den
            a = min(max(a, 0.0), 1.0)
            d[j] = [(1 - a) * d[j - 1][k] + a * d[j][k] for k in range(3)]
    return tuple(d[p])


def _bspline_layout(traj):
    try:
        ctrl = [(q.x, q.y, q.z) for q in traj.pos_pts]
        knots = [float(k) for k in traj.knots]
        p = traj.order
    except (AttributeError, TypeError, ValueError):
        return None
    if isinstance(p, bool) or not isinstance(p, int):
        return None
    n = len(ctrl)
    if p < 1 or n < p + 1 or len(knots) != n + p + 1:
        return None
    lo, hi = knots[p], knots[n]
    if not (math.isfinite(lo) and math.isfinite(hi)) or hi <= lo:
        return None
    return ctrl, knots, p, lo, hi


def sample_bspline_xyz(traj, samples=120):
    """Sample a scan_planner/Bspline using its declared degree exactly."""
    layout = _bspline_layout(traj)
    if layout is None:
        return []
    ctrl, knots, p, lo, hi = layout
    count = max(2, int(samples))
    step = (hi - lo) / (count - 1)
    out = []
    for k in range(count):
        point = _de_boor_xyz(lo + step * k, ctrl, knots, degree=p)
        if point is None:
            return []
        out.append(point)
    return out


def bspline_duration(traj):
    layout = _bspline_layout(traj)
    if layout is None:
        return 0.0
    _ctrl, _knots, _p, lo, hi = layout
    return max(0.0, hi - lo)


_TASK_IDENTITY_FIELDS = (
    'request_id', 'task_id', 'mission_id', 'session_id', 'goal_seq',
    'execution_generation', 'robot_id', 'capability_version', 'map_id',
    'map_version', 'reference_type', 'created_at', 'sender')


def task_payload_identity(payload):
    if not isinstance(payload, dict):
        return None
    ref = payload.get('reference_identity')
    if isinstance(ref, dict):
        return ref
    return payload


def task_identity_matches(route_identity, payload):
    if not isinstance(route_identity, dict):
        return False
    ref = task_payload_identity(payload)
    if not isinstance(ref, dict):
        return False
    for field in _TASK_IDENTITY_FIELDS:
        if field not in route_identity:
            continue
        if field not in ref:
            return False
        left, right = route_identity[field], ref[field]
        if field in ('goal_seq', 'execution_generation', 'map_version'):
            try:
                if int(left) != int(right):
                    return False
            except (TypeError, ValueError):
                return False
        elif left != right:
            return False
    return True


def _bool_param(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in ('1', 'true', 'yes', 'on')
    return bool(value)


LIVE_DIAGNOSTIC_FIELDS = (
    'live_evaluation', 'live_runtime', 'live_wall_at', 'live_wall_lease',
    'live_compute_pending', 'live_seen_ready', 'live_evaluation_ms',
    'live_evaluate_calls', 'live_reused', 'live_last_error',
    'live_last_error_detail')


def _live_subreason(evaluation, runtime, now, runtime_error):
    if not isinstance(evaluation, dict):
        return 'no_evaluation'
    if runtime_error == 'E_TRAV_LIVE_HOLD' and evaluation.get('status') != 'ready':
        return str(evaluation.get('reason') or 'not_ready')
    if isinstance(runtime, dict):
        if runtime.get('fault_reason'):
            return str(runtime['fault_reason'])
        for key in ('stale', 'packet_lost', 'clock_regressed'):
            if runtime.get(key) is True:
                return key
        validity = runtime.get('validity')
        stamp = runtime.get('source_stamp')
        if isinstance(validity, dict) and 'max_age_s' in validity \
                and isinstance(stamp, (int, float)) and not isinstance(stamp, bool) \
                and isinstance(now, (int, float)) and not isinstance(now, bool) \
                and math.isfinite(float(stamp)) and math.isfinite(float(now)):
            age = float(now) - float(stamp)
            if age > float(validity.get('max_age_s') or 0.0) + 1e-9:
                return 'observation_expired'
            if age < -0.5:
                return 'observation_from_future'
    reason = evaluation.get('reason')
    if reason and reason not in ('ready', 'ok'):
        return str(reason)
    if runtime_error:
        return str(runtime_error)
    return 'ok'


def live_diagnostics(shared, view, require_live, now=None, wall_now=None):
    """Return structured live-observation readiness diagnostics for status/trace."""
    shared = shared if isinstance(shared, dict) else {}
    evaluation = shared.get('live_evaluation')
    runtime = shared.get('live_runtime')
    if wall_now is None:
        wall_now = time.monotonic()
    runtime_error = None
    if require_live:
        try:
            from navigation_traversability.live import live_runtime_error
        except ModuleNotFoundError:
            runtime_error = 'E_TRAV_LIVE_MISSING'
        else:
            lease = shared.get('live_wall_lease')
            if not (isinstance(lease, (int, float)) and not isinstance(lease, bool)
                    and math.isfinite(float(lease)) and float(lease) > 0):
                lease = None
            runtime_error = live_runtime_error(
                view, evaluation, runtime, now, wall_now, wall_lease=lease)
    ready = bool(
        require_live and view is not None and isinstance(evaluation, dict)
        and evaluation.get('status') == 'ready' and runtime_error is None)
    subreason = _live_subreason(evaluation, runtime, now, runtime_error)
    if not require_live:
        subreason = 'not_configured'
    elif runtime_error is None and not ready:
        subreason = 'not_ready'
    heartbeat_seq = runtime.get('heartbeat_seq') if isinstance(runtime, dict) else None
    if heartbeat_seq is None and isinstance(evaluation, dict):
        heartbeat_seq = evaluation.get('heartbeat_seq')
    return {
        'configured': bool(require_live),
        'ready': ready,
        'error': runtime_error,
        'subreason': subreason,
        'evaluation_status': evaluation.get('status') if isinstance(evaluation, dict) else None,
        'evaluation_reason': evaluation.get('reason') if isinstance(evaluation, dict) else None,
        'heartbeat_seq': heartbeat_seq,
        'source_stamp': runtime.get('source_stamp') if isinstance(runtime, dict) else None,
        'evaluated_at': (runtime.get('evaluated_at') if isinstance(runtime, dict)
                         else (evaluation.get('evaluated_at')
                               if isinstance(evaluation, dict) else None)),
        'evaluation_wall_at': (runtime.get('evaluation_wall_at')
                               if isinstance(runtime, dict) else None),
        'evaluation_ms': shared.get('live_evaluation_ms'),
        'evaluate_calls': shared.get('live_evaluate_calls'),
        'reused': shared.get('live_reused'),
        'seen_ready': bool(shared.get('live_seen_ready', False)),
        'fault_reason': runtime.get('fault_reason') if isinstance(runtime, dict) else None,
        'stale': bool(runtime.get('stale')) if isinstance(runtime, dict) else False,
        'packet_lost': bool(runtime.get('packet_lost')) if isinstance(runtime, dict) else False,
        'clock_regressed': (bool(runtime.get('clock_regressed'))
                            if isinstance(runtime, dict) else False),
        'last_error': shared.get('live_last_error'),
        'last_error_detail': shared.get('live_last_error_detail'),
        'pending': bool(shared.get('live_compute_pending')),
    }


def _load_view_module():
    try:
        from navigation_traversability import map_v1, live
        return map_v1, live
    except ModuleNotFoundError:
        pass
    import sys
    from pathlib import Path
    for parent in Path(__file__).resolve().parents:
        cand = parent / 'navigation/algorithms/common/traversability'
        if cand.is_dir():
            sys.path.insert(0, str(cand))
            break
    from navigation_traversability import map_v1, live
    return map_v1, live


def runtime_speed_error(view, speed):
    try:
        map_v1, _ = _load_view_module()
        map_v1.check_runtime_speed(view, speed)
        return None
    except Exception as error:  # noqa: BLE001
        return getattr(error, 'code', 'E_TRAV_BRAKE_BOUNDARY')


def _load_route_contract():
    try:
        import route_contract
        return route_contract
    except ModuleNotFoundError:
        pass
    import sys
    from pathlib import Path
    try:
        from repo_paths import find
        sys.path.insert(0, str(find('navigation/algorithms/planning/global/3d/support')))
    except Exception:  # noqa: BLE001
        for parent in Path(__file__).resolve().parents:
            cand = parent / 'navigation/algorithms/planning/global/3d/support'
            if cand.is_dir():
                sys.path.insert(0, str(cand))
                break
    import route_contract
    return route_contract


def command_speed_error(view, speed, max_vel=None):
    if max_vel is not None and speed > float(max_vel) + 1e-9:
        return 'E_TRAV_BRAKE_BOUNDARY'
    if view is not None:
        return runtime_speed_error(view, speed)
    return None


def view_path_error(view, points, resolution, view_index=None, radius=0.0,
                    mapping=None, exempt_cells=None):
    """Return a stable error code when the route points/segments/edges are invalid.

    When the exact support map is available, continuous body sweep is also
    checked against its static obstacle boxes; raster-only obstacle cells can
    be exempted after that exact check so grid boundary padding is not double
    inflated.
    """
    try:
        map_v1, _ = _load_view_module()
        map_v1.verify_route_path(view, points, resolution, view_index=view_index,
                                 radius=radius, exempt_cells=exempt_cells)
        if mapping is not None:
            map_v1.verify_static_obstacle_path(
                view, mapping, points, resolution,
                radius=max(radius, map_v1.horizontal_envelope(view).obstacle_radius_m),
                view_index=view_index)
        return None
    except Exception as error:  # noqa: BLE001
        code = getattr(error, 'code', 'E_TRAV_VIEW_BLOCKED')
        try:
            import rospy
            rospy.logwarn_throttle(1.0, 'scan_local_bridge view gate: %s: %s',
                                   code, error)
        except Exception:  # noqa: BLE001
            pass
        return code


def _point_cells(view, points, resolution, evaluation=None, view_index=None):
    map_v1, _ = _load_view_module()
    index = view_index if view_index is not None else map_v1.ViewIndex(view)
    cells = []
    for point in points or []:
        if not isinstance(point, (list, tuple)) or len(point) < 3:
            return None
        candidates = map_v1.point_candidates(view, point, resolution, view_index=index)
        if not candidates:
            return None
        chosen = candidates[0]
        for key in candidates:
            if evaluation is not None:
                row = (evaluation.get('cells') or {}).get(key)
                if row and row.get('passable'):
                    chosen = key
                    break
            elif index.cell_passable(*key):
                chosen = key
                break
        cells.append(chosen)
    return cells


def live_path_error(view, evaluation, points, resolution, view_index=None, now=None,
                    validated=False, radius=0.0, mapping=None, exempt_cells=None):
    """Re-evaluate continuous reference/actual points and body sweep against live."""
    try:
        map_v1, live = _load_view_module()
        live.verify_live_route_path(view, evaluation, points, resolution,
                                    radius=radius, view_index=view_index, now=now,
                                    validated=validated, exempt_cells=exempt_cells)
        if mapping is not None:
            map_v1.verify_static_obstacle_path(
                view, mapping, points, resolution,
                radius=max(radius, map_v1.horizontal_envelope(view).obstacle_radius_m),
                view_index=view_index)
        return None
    except Exception as error:  # noqa: BLE001
        code = getattr(error, 'code', 'E_TRAV_LIVE_HOLD')
        try:
            import rospy
            rospy.logwarn_throttle(1.0, 'scan_local_bridge live gate: %s: %s',
                                   code, error)
        except Exception:  # noqa: BLE001
            pass
        return code


def _live_geometry_key(raw):
    """Stable fingerprint of live observation geometry (ignores heartbeat stamp)."""
    if not isinstance(raw, dict):
        return None
    payload = {
        'observation_id': raw.get('observation_id'),
        'frame': raw.get('frame'),
        'map_id': raw.get('map_id'),
        'map_version': raw.get('map_version'),
        'unknown_policy': raw.get('unknown_policy'),
        'cells': raw.get('cells'),
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(',', ':'),
                         ensure_ascii=False).encode('utf-8')
    return hashlib.sha256(encoded).hexdigest()


def _plain_value(value):
    if isinstance(value, (list, tuple)):
        return [_plain_value(item) for item in value]
    if isinstance(value, dict):
        return {str(key): _plain_value(item) for key, item in value.items()}
    return value


def _geometry_digest_payload(value):
    try:
        encoded = json.dumps(_plain_value(value), sort_keys=True,
                             separators=(',', ':'), ensure_ascii=False,
                             allow_nan=False).encode('utf-8')
    except (TypeError, ValueError):
        return None
    return hashlib.sha256(encoded).hexdigest()


def _route_geometry_digest(points, view=None):
    if not isinstance(points, (list, tuple)) or not points:
        return None
    payload = {'points': points}
    if isinstance(view, dict):
        payload['view_id'] = view.get('view_id')
        payload['content_sha256'] = view.get('content_sha256')
        payload['capability_version'] = ((view.get('capability') or {})
                                         .get('capability_version'))
    return _geometry_digest_payload(payload)


def _slice_geometry_digest(slices_list, view=None):
    if not isinstance(slices_list, (list, tuple)) or not slices_list:
        return None
    payload = {'slices': slices_list}
    if isinstance(view, dict):
        payload['view_id'] = view.get('view_id')
        payload['content_sha256'] = view.get('content_sha256')
        payload['capability_version'] = ((view.get('capability') or {})
                                         .get('capability_version'))
    return _geometry_digest_payload(payload)


def _live_eval_key(evaluation, geometry_key):
    if not isinstance(evaluation, dict):
        return None
    return (evaluation.get('observation_id'),
            evaluation.get('view_id'),
            evaluation.get('content_sha256'),
            geometry_key if geometry_key is not None else
            (evaluation.get('observation_stamp'),
             evaluation.get('evaluated_at')),
            evaluation.get('publisher_generation'),
            evaluation.get('snapshot_version'))


def main():
    import rospy
    from geometry_msgs.msg import PoseStamped, Twist, TwistStamped
    from nav_msgs.msg import Odometry, Path
    from sensor_msgs.msg import PointCloud2
    from sensor_msgs import point_cloud2
    from std_msgs.msg import Bool, String
    from scan_planner.msg import BoundSpline, BoundCommand
    from tf2_ros import Buffer, TransformListener
    try:
        from tf2_ros import TransformException
    except ImportError:
        from tf2_py import TransformException

    rospy.init_node('scan_local_bridge')
    frame = str(rospy.get_param('~frame', 'map'))
    pose_topic = rospy.get_param('~pose_in_topic', '/nav/local/pose')
    cloud_topic = rospy.get_param('~cloud_in_topic', '/cloud_registered')
    goal_topic = rospy.get_param('~goal_in_topic', '/nav/local/goal')
    localization_topic = rospy.get_param('~localization_topic', '/nav/local/localization_ok')
    global_path_topic = rospy.get_param('~global_path_topic', '/nav/3d/global/path')
    route_topic = str(rospy.get_param('~route_topic', '/nav/local/route') or '/nav/local/route')
    goal_task_topic = str(rospy.get_param('~goal_task_topic', '/nav/local/goal_task') or '/nav/local/goal_task')
    bspline_topic = '/scan_local/bound_spline'
    max_input_age = float(rospy.get_param('~input_max_age_s', 1.0))
    if not (math.isfinite(max_input_age) and max_input_age > 0.0):
        raise ValueError('input_max_age_s must be positive')
    try:
        command_predict_s = float(rospy.get_param('~command_predict_s', 0.5))
    except (TypeError, ValueError):
        command_predict_s = 0.5
    if not (math.isfinite(command_predict_s) and command_predict_s > 0.0):
        command_predict_s = 0.5
    try:
        tracking_deviation_max_m = float(
            rospy.get_param('~tracking_deviation_max_m', 0.35))
    except (TypeError, ValueError):
        tracking_deviation_max_m = 0.35
    if not (math.isfinite(tracking_deviation_max_m)
            and tracking_deviation_max_m > 0.0):
        tracking_deviation_max_m = 0.35
    odom_topic = rospy.get_param('~odom_topic', '/scan_local/odom')
    cloud_out_topic = rospy.get_param('~cloud_out_topic', '/scan_local/cloud_world')
    scan_goal_topic = rospy.get_param('~scan_goal_topic', '/scan_planner/goal')
    initial_path_topic = rospy.get_param('~initial_path_topic', '/initial_path')
    scan_cmd_topic = '/scan_local/bound_command'
    local_cmd_topic = str(rospy.get_param('~local_cmd_topic', '/nav/local/cmd_vel_3d') or '/nav/local/cmd_vel_3d')
    local_twist_topic = str(rospy.get_param('~local_twist_topic', '/cmd_vel_raw') or '')
    local_trajectory_topic = rospy.get_param('~local_trajectory_topic', '/nav/local/trajectory')
    local_status_topic = rospy.get_param('~local_status_topic', '/nav/local/status')
    arrived_topic = rospy.get_param('~arrived_topic', '/robot/scan/arrived')
    cancel_topic = rospy.get_param('~cancel_topic', '/nav/local/cancel')
    cancel_ack_topic = rospy.get_param('~cancel_ack_topic', '/nav/local/cancel_ack')
    domain = rospy.get_param('~execution_domain', 'simulation')
    robot = domain == 'real_robot'
    if domain not in ('simulation', 'real_robot'):
        raise ValueError('unknown SCAN execution domain')
    if robot and (rospy.get_param('/use_sim_time', False)
                  or not _bool_param(rospy.get_param('~gait_hold_enable', False))
                  or local_twist_topic != '/cmd_vel_raw'):
        raise ValueError('robot SCAN requires the real clock, gait hold and chassis mux')
    sim_boxes = _bool_param(rospy.get_param('~sim_box_cloud', False))
    if sim_boxes and (rospy.get_param('~execution_domain', '') != 'simulation'
                      or not rospy.get_param('/use_sim_time', False)):
        raise ValueError('box cloud is restricted to Gazebo simulation')
    p4_gate = _bool_param(rospy.get_param('~path_task_mode', False))
    body_height = float(rospy.get_param('~body_height', .436))
    guard_radius = max(.30, float(rospy.get_param('~double_cylinder_radius', .30)))
    if not all(math.isfinite(v) and v > 0 for v in (body_height, guard_radius)):
        raise ValueError('invalid SCAN envelope')
    cloud_stride = max(1, int(rospy.get_param('~cloud_stride', 3)))
    cloud_period = float(rospy.get_param('~cloud_period_s', 0.25))
    map_topic = str(rospy.get_param('~map_topic', '/nav_support_map') or '/nav_support_map')
    traversability_view = None
    view_index = None
    max_vel = None
    view_path = str(rospy.get_param('~traversability_view_json', '') or '')
    require_view = _bool_param(rospy.get_param('~require_traversability_view', False))
    require_live = _bool_param(rospy.get_param('~require_live_terrain', False))
    if (view_path or require_view) and not require_live:
        raise ValueError('traversability_view requires require_live_terrain=true')
    if view_path or require_view:
        if not view_path:
            raise ValueError('require_traversability_view requires traversability_view_json')
        if str(rospy.get_param('~execution_domain', 'simulation')) != 'simulation':
            raise ValueError('traversability view is simulation-only')
        map_v1, _live = _load_view_module()
        traversability_view = map_v1.load_preflight_view(
            view_path,
            profile_path=str(rospy.get_param('~traversability_profile_json', '') or '') or None,
            policy_path=str(rospy.get_param('~traversability_policy_json', '') or '') or None,
            scenario=str(rospy.get_param('~traversability_scenario', '') or '') or None,
            execution_domain='simulation',
            target=str(rospy.get_param('~traversability_target', 'x86_sim')))
        try:
            max_vel = float(rospy.get_param('~max_vel', 0.4))
        except (TypeError, ValueError):
            raise ValueError('E_TRAV_BRAKE_BOUNDARY: invalid max_vel')
        speed_error = runtime_speed_error(traversability_view, max_vel)
        if speed_error:
            raise ValueError(speed_error + ': runtime speed %.3f exceeds view brake margin' % max_vel)
        view_index = map_v1.ViewIndex(traversability_view)

    odom_pub = rospy.Publisher(odom_topic, Odometry, queue_size=20)
    cloud_pub = rospy.Publisher(cloud_out_topic, PointCloud2, queue_size=2)
    scan_goal_pub = rospy.Publisher(scan_goal_topic, PoseStamped, queue_size=5)
    initial_path_pub = rospy.Publisher(initial_path_topic, Path, queue_size=2, latch=True)
    cmd_pub = rospy.Publisher(local_cmd_topic, TwistStamped, queue_size=20)
    goal_command_pub = (rospy.Publisher('/p4/bound_command', BoundCommand, queue_size=4)
                        if p4_gate else None)
    twist_pub = (rospy.Publisher(local_twist_topic, Twist, queue_size=20)
                 if local_twist_topic else None)
    trajectory_pub = rospy.Publisher(local_trajectory_topic, String, queue_size=5)
    status_pub = rospy.Publisher(local_status_topic, String, queue_size=20)
    cancel_ack_pub = rospy.Publisher(cancel_ack_topic, String, queue_size=5)

    from scan_path_gate import Match, map_key
    route_robot = str(rospy.get_param('~route_robot_id', '') or '')
    if route_robot and (not sim_boxes or traversability_view is not None or p4_gate):
        raise ValueError('map-bound route is only for the private Gazebo fixture')
    route_mode = bool(route_robot or traversability_view is not None)
    atomic = Match(require_bt=False) if not route_mode and not p4_gate else None
    lock = threading.RLock()
    state = {
        'pose': None,
        'goal': None,
        'path': None,
        'arrived': False,
        'cancelled': False,
        'localization_ok': False,
        'last_cloud': 0.0,
        'route_error': None,
        'view_map_ok': traversability_view is None,
        'view_index': view_index,
        'resolution': None,
        'live_evaluation': None,
        'live_runtime': None,
        'live_job_epoch': 0,
        'live_compute_pending': False,
        'live_geometry_key': None,
        'route_live_cache': None,
        'slice_check_cache': None,
        'live_seen_ready': False,
        'live_wall_at': -1e100,
        'live_wall_lease': 0.0,
        'live_evaluation_ms': None,
        'live_evaluate_calls': None,
        'live_reused': None,
        'live_last_error': None,
        'live_last_error_detail': None,
        'mapping': None,
        'obstacle_exempt_cells': frozenset(),
        'bspline_points': None,
        'bspline_control_points': None,
        'bspline_knots': None,
        'bspline_order': None,
        'bspline_at': -1e100,
        'bspline_ros_at': -1e100,
        'bspline_identity': None,
        'bspline_traj_id': None,
        'bspline_seen': False,
        'bspline_start': None,
        'reference_stamp': None,
        'last_reference': rospy.Time(0),
        'reference_goal': None,
        'reference_route': None,
        'bound_curve': None,
        'map_barrier': rospy.Time(0),
        'bspline_duration': 0.0,
        'bspline_check_cache': None,
        'command_check_cache': None,
        'route': None,
        'route_points': None,
        'route_identity': None,
        'route_revision': None,
        'revoked_goal_seq': -1,
        'stop_latched': False,
        'stop_reason': None,
        'atomic_mode': robot,
        'returns': [],
        'boxes_at': -1e100,
        'boxes': [],
        'pose_at': -1e100,
        'cloud_at': -1e100,
        'localization_at': -1e100,
        'pose_ros_at': -1e100,
        'cloud_ros_at': -1e100,
        'localization_ros_at': -1e100,
        'pose_source_stamp': None,
        'cloud_source_stamp': None,
        'pose_invalid': False,
        'cloud_invalid': False,
        'task_identity': None,
        'task_goal_seq': 0,
    }
    sweep_radius = view_sweep_radius(traversability_view)
    live_module = None
    live_feed = None
    if robot:
        # Reuse the installed chassis handshake. Real graphs must have tracking.
        import importlib.util
        from pathlib import Path as FilePath
        spec = importlib.util.spec_from_file_location(
            'gait_switch', FilePath(__file__).resolve().parents[1] / 'tracking/gait_switch.py')
        gait_switch = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gait_switch)
        gait_hold = gait_switch.GaitSwitchHold(
            settle_s=rospy.get_param('~gait_hold_settle_s'),
            timeout_s=rospy.get_param('~gait_hold_timeout_s'),
            status_stale_s=rospy.get_param('~chassis_status_stale_s'))
        robot_limit = float(rospy.get_param('~max_vel'))
        stale_limit = float(rospy.get_param('~chassis_status_stale_s'))
        if not math.isfinite(robot_limit) or robot_limit <= 0:
            raise ValueError('invalid SCAN speed cap')
        state.update(desired=None, gait=None, gait_at=None)

        def on_gait(msg):
            with lock:
                state['desired'] = msg.data.strip() or None

        def on_chassis(msg):
            try:
                status = json.loads(msg.data)
                gait = status.get('gait')
                if not isinstance(gait, str) or not gait.strip():
                    raise ValueError('invalid gait')
                if status.get('speed') is not None and not math.isfinite(status['speed']):
                    raise ValueError('invalid speed')
            except (ValueError, TypeError, AttributeError):
                gait = None
            with lock:
                state.update(gait=gait, gait_at=time.monotonic() if gait else None)

        rospy.Subscriber(rospy.get_param('~gait_desired_topic'), String, on_gait, queue_size=1)
        rospy.Subscriber(rospy.get_param('~chassis_status_topic'), String, on_chassis, queue_size=1)

    live_feed_lock = threading.RLock()
    if require_live:
        _, live_module = _load_view_module()
        live_feed = live_module.LiveObservationFeed(traversability_view)
    if traversability_view is not None:
        state['resolution'] = float(((traversability_view.get('source') or {})
                                    .get('support_map') or {}).get('resolution') or 0.0) or None
    tf_buffer = Buffer()
    TransformListener(tf_buffer)

    def pose_xyz():
        pose = state['pose']
        if pose is None:
            return None
        p = pose.pose.position
        return (p.x, p.y, p.z)

    def _emit_command(out, goal=None, sample=None):
        # Keep /p4/scan_cmd observable. Only the private goal-bound envelope
        # may reach the P4 gate, including while a new goal is in flight.
        if goal_command_pub is not None:
            bound = BoundCommand()
            bound.stamp = out.header.stamp
            if goal is not None and sample is not None:
                bound.reference_stamp = goal.header.stamp
                bound.trajectory_start = sample.trajectory_start
                bound.traj_id = sample.traj_id
                bound.twist = out.twist
            goal_command_pub.publish(bound)
        cmd_pub.publish(out)

    def _publish_zero():
        zero = TwistStamped()
        zero.header.frame_id = frame
        zero.header.stamp = rospy.Time.now()
        _emit_command(zero)
        if twist_pub is not None:
            twist_pub.publish(Twist())

    def _publish_status(stop, reason, **extra):
        payload = {'stop': stop, 'reason': reason, 'map_version': 1}
        payload.update(extra)
        try:
            with lock:
                shared = {key: state.get(key) for key in LIVE_DIAGNOSTIC_FIELDS}
                route = state.get('route')
                identity = state.get('route_identity')
                if route and identity:
                    revision = state['route_revision']
                    payload.update(mission_id=identity['goal_seq'], latched=state['stop_latched'],
                                   reference=dict(identity=identity, route_id=route['route_id'],
                                                  revision=revision, path_revision=revision))
            payload['live'] = live_diagnostics(
                shared, traversability_view, require_live,
                now=rospy.get_time(), wall_now=time.monotonic())
        except Exception as error:  # noqa: BLE001
            payload['live'] = {'ready': False, 'error': 'diagnostics_failed',
                               'subreason': 'diagnostics_failed', 'detail': str(error)}
        status_pub.publish(String(data=json.dumps(payload, ensure_ascii=False)))

    def _latch_route_error(code):
        with lock:
            state['route_error'] = code
            state['live_compute_pending'] = False
            state['live_job_epoch'] = int(state.get('live_job_epoch', 0)) + 1
        _publish_zero()
        _publish_status(True, code)

    def _map_not_ready():
        return not state.get('view_map_ok') or not state.get('resolution')

    def _safety_context():
        with lock:
            return state.get('mapping'), state.get('obstacle_exempt_cells') or frozenset()

    def _live_missing_transient(code):
        if code == 'E_TRAV_LIVE_HOLD':
            return not state.get('live_seen_ready')
        if code in ('E_LOCAL_ACTUAL_TRAJECTORY', 'E_LOCAL_ACTUAL_IDENTITY'):
            return not state.get('bspline_seen')
        return False

    def _live_wall_expired(wall_now):
        lease = float(state.get('live_wall_lease') or max_input_age)
        return wall_now - float(state.get('live_wall_at', -1e100)) > lease + 0.5

    def _bspline_error(now, wall_now):
        with lock:
            points = state.get('bspline_points')
            received = float(state.get('bspline_at', -1e100))
            start = state.get('bspline_start')
            duration = float(state.get('bspline_duration') or 0.0)
            identity = state.get('bspline_identity')
            route_identity = state.get('route_identity')
            route_revision = state.get('route_revision')
            evaluation = state.get('live_evaluation') if require_live else None
            live_geometry_key = state.get('live_geometry_key')
            traj_id = state.get('bspline_traj_id')
        if not points:
            return 'E_LOCAL_ACTUAL_TRAJECTORY'
        if (not isinstance(start, (int, float)) or duration <= 0.0
                or now < float(start) - 0.5):
            return 'E_LOCAL_ACTUAL_TRAJECTORY'
        overdue = (now > float(start) + duration + BSPLINE_END_GRACE_S
                   or wall_now - received > duration + BSPLINE_END_GRACE_S)
        if (now > float(start) + duration + BSPLINE_SETTLE_MAX_S
                or wall_now - received > duration + BSPLINE_SETTLE_MAX_S):
            return 'E_LOCAL_ACTUAL_TRAJECTORY'
        if overdue:
            # closed_loop_controller keeps converging to the last endpoint
            # after nominal duration (including in-place heading freezes). Only
            # allow that bounded settling near the final goal, not a generic
            # stale trajectory far from it.
            with lock:
                goal_msg = state.get('goal')
                pose_msg = state.get('pose')
            try:
                gx = float(goal_msg.pose.position.x)
                gy = float(goal_msg.pose.position.y)
                px = float(pose_msg.pose.position.x)
                py = float(pose_msg.pose.position.y)
                ex = float(points[-1][0])
                ey = float(points[-1][1])
            except (AttributeError, TypeError, ValueError, IndexError):
                return 'E_LOCAL_ACTUAL_TRAJECTORY'
            pose_dist = math.hypot(px - ex, py - ey)
            start_dist = math.hypot(float(points[0][0]) - ex,
                                    float(points[0][1]) - ey)
            if (math.hypot(ex - gx, ey - gy) > BSPLINE_SETTLE_GOAL_TOL_M
                    or pose_dist > BSPLINE_SETTLE_MAX_DIST_M
                    or start_dist - pose_dist < BSPLINE_SETTLE_MIN_PROGRESS_M):
                return 'E_LOCAL_ACTUAL_TRAJECTORY'
        if not isinstance(identity, dict) or identity != (route_identity or {}):
            return 'E_LOCAL_ACTUAL_IDENTITY'
        # Support-layer and tracking-deviation checks are independent of the
        # geometry cache and run on every control tick.
        with lock:
            route_points = list(state.get('route_points') or [])
            pose_msg = state.get('pose')
            goal_msg = state.get('goal')
            resolution = state.get('resolution')
        if pose_msg is None or goal_msg is None or not route_points or not resolution:
            return 'E_LOCAL_ACTUAL_SUPPORT'
        p = pose_msg.pose.position
        g = goal_msg.pose.position
        route_slice = bspline_route_slice(
            route_points, points,
            (float(p.x), float(p.y), float(p.z)),
            (float(g.x), float(g.y), float(g.z)),
            body_height=view_body_height(traversability_view))
        projected_points = project_points_to_route(
            traversability_view, route_slice, points, resolution,
            view_index=state.get('view_index'))
        if not projected_points:
            return 'E_LOCAL_ACTUAL_SUPPORT'
        height_error = bspline_support_height_error(
            traversability_view, route_slice, points)
        if height_error:
            return height_error
        if pose_msg is not None and duration > 0.0:
            elapsed = max(0.0, min(float(duration), float(now) - float(start)))
            ratio = elapsed / float(duration) * (len(points) - 1)
            low = min(len(points) - 2, int(math.floor(ratio)))
            alpha = ratio - low
            expected_x = (1.0 - alpha) * float(points[low][0]) + alpha * float(points[low + 1][0])
            expected_y = (1.0 - alpha) * float(points[low][1]) + alpha * float(points[low + 1][1])
            px = float(pose_msg.pose.position.x)
            py = float(pose_msg.pose.position.y)
            if math.hypot(px - expected_x, py - expected_y) > tracking_deviation_max_m:
                return 'E_LOCAL_TRACKING_DEVIATION'
        eval_key = None
        if require_live:
            if not isinstance(evaluation, dict) or evaluation.get('status') != 'ready':
                return 'E_TRAV_LIVE_HOLD'
            eval_key = _live_eval_key(evaluation, live_geometry_key)
        points_key = _geometry_digest_payload({'points': points})
        projected_key = _geometry_digest_payload({'points': projected_points})
        cache_key = (points_key, projected_key, route_revision, start, duration,
                     tuple(sorted((identity or {}).items())),
                     eval_key, resolution, sweep_radius)
        with lock:
            cached = state.get('bspline_check_cache')
            if (points_key is not None and projected_key is not None and cached is not None
                    and cached.get('key') == cache_key):
                return cached.get('error')
        mapping, exempt = _safety_context()
        error = view_path_error(traversability_view, projected_points, resolution,
                                view_index=state.get('view_index'),
                                radius=sweep_radius, mapping=mapping,
                                exempt_cells=exempt)
        if not error and require_live:
            error = live_path_error(traversability_view, evaluation, projected_points,
                                    resolution, view_index=state.get('view_index'),
                                    now=now, validated=True, radius=sweep_radius,
                                    mapping=mapping, exempt_cells=exempt)
        if error:
            try:
                rospy.logwarn_throttle(
                    1.0, 'scan_bridge bspline gate: %s traj_id=%s points=%d first=%s last=%s',
                    error, traj_id, len(projected_points), projected_points[0],
                    projected_points[-1])
            except Exception:  # noqa: BLE001
                pass
        with lock:
            if points_key is not None and projected_key is not None:
                state['bspline_check_cache'] = {'key': cache_key, 'error': error}
        return error

    def _clear_live_pending():
        with lock:
            if live_worker is not None and getattr(
                    live_job_context, 'token', None) is None:
                return
            if _live_job_current():
                state['live_compute_pending'] = False

    gate_context = threading.local()

    def _transient_hold(code):
        # Pending compute temporarily withholds motion without latching the
        # stop or bumping live_job_epoch, so the in-flight worker can finish.
        _publish_zero()
        _publish_status(True, code)

    def _pending_gate(gate):
        if gate == 'E_TRAV_LIVE_HOLD' and getattr(gate_context, 'pending', False):
            _transient_hold(gate)
            return True
        return False

    def _block(code, cancel_live=True):
        if live_worker is not None and not _live_job_current():
            return
        with lock:
            if live_worker is not None and not _live_job_current():
                return
            if cancel_live:
                state['live_compute_pending'] = False
                state['live_job_epoch'] = int(state.get('live_job_epoch', 0)) + 1
        _publish_zero()
        _publish_status(True, code)

    def _hold(code):
        if live_worker is not None and not _live_job_current():
            return
        with lock:
            if live_worker is not None and not _live_job_current():
                return
            ident = state.get('route_identity') or {}
            seq = int(ident.get('goal_seq') or state.get('task_goal_seq') or 0)
            state['stop_latched'] = True
            state['stop_reason'] = code
            state['route_error'] = code
            state['live_compute_pending'] = False
            state['revoked_goal_seq'] = max(int(state.get('revoked_goal_seq', -1)), seq)
            state['live_job_epoch'] = int(state.get('live_job_epoch', 0)) + 1
        _publish_zero()
        _publish_status(True, code)

    def _stored_points():
        with lock:
            route_points = state.get('route_points')
            stored = state.get('path')
        if traversability_view is not None:
            return list(route_points or [])
        points = []
        if stored is not None and len(stored.poses) >= 2:
            for item in stored.poses:
                sp = item.pose.position
                points.append((sp.x, sp.y, sp.z))
        return points

    def _path_slices(pose_msg, goal_msg, route_points):
        """Return only the active clipped slice; full route is checked on admission."""
        if pose_msg is None:
            with lock:
                pose_msg = state.get('pose')
        if pose_msg is None or goal_msg is None or not route_points:
            return []
        p = pose_msg.pose.position
        g = goal_msg.pose.position
        clipped = reference_route_slice(
            route_points, (p.x, p.y, p.z), (g.x, g.y, g.z),
            view=traversability_view, resolution=state.get('resolution'),
            view_index=state.get('view_index'))
        return [clipped] if clipped else []

    def _inputs_fresh(now_wall, now_ros=None):
        with lock:
            pose_at = state['pose_at']
            cloud_at = state['cloud_at']
            loc_at = state['localization_at']
            pose_ros_at = state['pose_ros_at']
            cloud_ros_at = state['cloud_ros_at']
            loc_ros_at = state['localization_ros_at']
            loc_ok = state['localization_ok']
            pose_invalid = bool(state.get('pose_invalid'))
            cloud_invalid = bool(state.get('cloud_invalid'))
        if not loc_ok or now_wall - loc_at > max_input_age:
            return 'E_LOCAL_LOCALIZATION'
        if pose_invalid or now_wall - pose_at > max_input_age:
            return 'E_LOCAL_POSE_STALE'
        if cloud_invalid or now_wall - cloud_at > max_input_age:
            return 'E_TRAV_INPUT_STALE'
        if now_ros is not None:
            if now_ros - loc_ros_at > max_input_age or now_ros - loc_ros_at < -0.5:
                return 'E_LOCAL_LOCALIZATION'
            if now_ros - pose_ros_at > max_input_age or now_ros - pose_ros_at < -0.5:
                return 'E_LOCAL_POSE_STALE'
            if now_ros - cloud_ros_at > max_input_age or now_ros - cloud_ros_at < -0.5:
                return 'E_TRAV_INPUT_STALE'
        return None

    def _route_check(route, now):
        if not isinstance(route, dict):
            return 'E_TRAV_ROUTE_MISSING'
        view = traversability_view
        validity = route.get('validity') or {}
        if not validity or not (float(validity.get('valid_from', 0.0)) - 0.5 <= now <
                                float(validity.get('valid_until', -1.0))):
            return 'E_TRAV_EXPIRED'
        cap = route.get('capability') or {}
        if route_robot:
            return fixture_route_error(route, state.get('mapping'), route_robot)
        vcap = view.get('capability') or {}
        if cap.get('robot_id') != vcap.get('robot_id') or cap.get('capability_version') != vcap.get('capability_version'):
            return 'E_TRAV_POLICY_MISMATCH'
        bound = route.get('traversability') or {}
        if (bound.get('view_id') != view.get('view_id')
                or bound.get('content_sha256') != view.get('content_sha256')):
            return 'E_TRAV_DIGEST'
        source_map = ((view.get('source') or {}).get('support_map') or {})
        rmap = route.get('map') or {}
        if (rmap.get('map_id') != source_map.get('map_id')
                or int(rmap.get('map_version', -1)) != int(source_map.get('map_version', -2))):
            return 'E_TRAV_MAP_MISMATCH'
        try:
            map_v1, _ = _load_view_module()
            map_v1.validate_view_time(view, now)
        except Exception as error:  # noqa: BLE001
            return getattr(error, 'code', 'E_TRAV_EXPIRED')
        return None

    def _dynamic_error(pose_msg, goal_msg, route_points, require_actual=False):
        gate_context.pending = False
        if traversability_view is None:
            return None
        if not state.get('view_map_ok') or not state.get('resolution'):
            return 'E_TRAV_MAP_MISMATCH'
        now = rospy.get_time()
        wall = time.monotonic()
        with lock:
            route = state.get('route')
            stop_latched = state.get('stop_latched')
            stop_reason = state.get('stop_reason')
            cancelled = state.get('cancelled')
            route_error = state.get('route_error')
            pending = bool(state.get('live_compute_pending'))
            identity = state.get('route_identity') or {}
            revoked = int(state.get('revoked_goal_seq', -1))
        if stop_latched:
            return stop_reason or 'E_TRAV_LIVE_HOLD'
        if cancelled:
            return 'E_LOCAL_CANCELLED'
        if pending and route_error == 'E_TRAV_LIVE_HOLD':
            gate_context.pending = True
            return 'E_TRAV_LIVE_HOLD'
        if route_error:
            return route_error
        if route is None:
            return 'E_TRAV_ROUTE_MISSING'
        if int(identity.get('goal_seq') or 0) <= revoked:
            return 'E_LOCAL_TASK_REVOKED'
        route_error = _route_check(route, now)
        if route_error:
            return route_error
        input_error = _inputs_fresh(wall, now)
        if input_error:
            return input_error
        slices_list = _path_slices(pose_msg, goal_msg, route_points)
        if not slices_list:
            return 'E_TRAV_ROUTE_MISSING'
        evaluation = None
        if require_live:
            with lock:
                pending = bool(state.get('live_compute_pending'))
                evaluation = state.get('live_evaluation')
                runtime = state.get('live_runtime')
                lease = float(state.get('live_wall_lease') or max_input_age)
            if pending:
                gate_context.pending = True
                return 'E_TRAV_LIVE_HOLD'
            live_error = live_module.live_runtime_error(
                traversability_view, evaluation, runtime, now, wall,
                wall_lease=lease)
            if live_error:
                return live_error
        with lock:
            live_geometry_key = state.get('live_geometry_key')
            revision = state.get('route_revision')
        live_key = _live_eval_key(evaluation, live_geometry_key) if require_live else None
        # Exact active-slice geometry digest: crossing a grid/cell boundary
        # inside the same coarse pose bucket changes the key and must re-sweep.
        slice_key = _slice_geometry_digest(slices_list, traversability_view)
        cache_key = (identity, revision, slice_key, live_key,
                     state.get('resolution'), sweep_radius)
        with lock:
            cached = state.get('slice_check_cache')
            hit = (slice_key is not None and cached is not None
                   and cached.get('key') == cache_key)
            cached_error = cached.get('error') if hit else None
        if hit:
            error = cached_error
        else:
            error = None
            mapping, exempt = _safety_context()
            for slices in slices_list:
                error = view_path_error(traversability_view, slices, state['resolution'],
                                        view_index=state.get('view_index'),
                                        radius=sweep_radius, mapping=mapping,
                                        exempt_cells=exempt)
                if error:
                    try:
                        rospy.logwarn_throttle(
                            1.0, 'scan_bridge slice gate: %s points=%d first=%s last=%s',
                            error, len(slices), slices[0], slices[-1])
                    except Exception:  # noqa: BLE001
                        pass
                    break
                if require_live:
                    error = live_path_error(traversability_view, evaluation, slices,
                                            state['resolution'],
                                            view_index=state.get('view_index'), now=now,
                                            validated=True, radius=sweep_radius,
                                            mapping=mapping, exempt_cells=exempt)
                    if error:
                        break
            with lock:
                state['slice_check_cache'] = {'key': cache_key, 'error': error}
        if not error and require_actual:
            # Time/identity/existence checks are cheap and must run even when
            # the sliced-reference geometry result is cached.
            error = _bspline_error(now, wall)
        return error

    def publish_reference():
        with lock:
            goal = state['goal']
            pose = state['pose']
            route = state.get('route')
            stop_latched = state.get('stop_latched')
            stop_reason = state.get('stop_reason')
        if goal is None or pose is None:
            return
        g = goal.pose.position
        goal_xyz = (g.x, g.y, g.z)
        p = pose.pose.position
        pose_xyz = (p.x, p.y, p.z)
        if route_mode:
            if route is None:
                _latch_route_error('E_TRAV_ROUTE_MISSING')
                return
            if stop_latched:
                _latch_route_error(stop_reason or 'E_TRAV_LIVE_HOLD')
                return
            route_points = list(state.get('route_points') or [])
            points = reference_points(route_points, pose_xyz, goal_xyz)
            if not points:
                _latch_route_error('E_TRAV_ROUTE_MISSING')
                return
            gate = _dynamic_error(pose, goal, route_points)
            if gate:
                if _pending_gate(gate):
                    return
                if (gate == 'E_TRAV_MAP_MISMATCH' and _map_not_ready()) or _live_missing_transient(gate):
                    _block(gate)
                else:
                    _hold(gate)
                return
        else:
            with lock:
                stored = state.get('path')
            if stored is not None and stored.header.frame_id and stored.header.frame_id != frame:
                _latch_route_error('E_TRAV_ROUTE_FRAME')
                return
            stored_points = []
            if stored is not None and len(stored.poses) >= 2:
                for item in stored.poses:
                    sp = item.pose.position
                    stored_points.append((sp.x, sp.y, sp.z))
            points = reference_points(stored_points, pose_xyz, goal_xyz)
            if not points:
                _latch_route_error('E_TRAV_ROUTE_MISSING')
                return
        with lock:
            pending_blocked = bool(
                traversability_view is not None and require_live
                and state.get('live_compute_pending'))
            if not pending_blocked:
                state['route_error'] = None
        if pending_blocked:
            _transient_hold('E_TRAV_LIVE_HOLD')
            return
        stamp = rospy.Time.now()
        path = Path()
        path.header.frame_id = frame
        path.header.stamp = stamp
        for point in points:
            x, y, z = point[:3]
            item = PoseStamped()
            item.header = path.header
            item.pose.position.x, item.pose.position.y, item.pose.position.z = x, y, z
            item.pose.orientation.w = 1.0
            path.poses.append(item)
        with lock:
            if (state['goal'] is not goal or state.get('route') is not route
                    or state['stop_latched'] or state['cancelled']):
                return
            # One monotonically distinct token per reference, even within a clock tick.
            if stamp <= state['last_reference']:
                stamp = state['last_reference'] + rospy.Duration(0, 1)
                path.header.stamp = stamp
            state.update(reference_stamp=stamp, last_reference=stamp,
                         reference_goal=goal, reference_route=route, bound_curve=None)
            state['bspline_points'] = None
            initial_path_pub.publish(path)

    def _tracking_error_now(points, start, duration, pose):
        if not points or pose is None or not isinstance(duration, (int, float)) \
                or not isinstance(start, (int, float)) or duration <= 0.0:
            return None
        now_ros = rospy.get_time()
        elapsed = max(0.0, min(float(duration), float(now_ros) - float(start)))
        ratio = elapsed / float(duration) * (len(points) - 1)
        low = min(len(points) - 2, int(math.floor(ratio)))
        alpha = ratio - low
        ex = (1.0 - alpha) * float(points[low][0]) + alpha * float(points[low + 1][0])
        ey = (1.0 - alpha) * float(points[low][1]) + alpha * float(points[low + 1][1])
        px = float(pose.pose.position.x)
        py = float(pose.pose.position.y)
        return math.hypot(px - ex, py - ey)

    def publish_trajectory(reason):
        with lock:
            route = state.get('route')
            route_points = state.get('route_points')
            identity = state.get('route_identity')
            stored = state.get('path')
            points = state.get('bspline_points')
            control_points = state.get('bspline_control_points')
            knots = state.get('bspline_knots')
            order = state.get('bspline_order')
            start = state.get('bspline_start')
            duration = float(state.get('bspline_duration') or 0.0)
            traj_id = state.get('bspline_traj_id')
            pose = state.get('pose')
            stop_latched = state.get('stop_latched')
            stop_reason = state.get('stop_reason')
            route_error = state.get('route_error')
        if not isinstance(points, (list, tuple)) or len(points) < 2:
            return
        if not isinstance(start, (int, float)) or not math.isfinite(float(start)) \
                or duration <= 0.0 or not isinstance(control_points, list) \
                or not isinstance(knots, list) or len(control_points) < 2:
            return
        if route_mode:
            if not route_points:
                return
            reference_path = [[p[0], p[1], p[2]] for p in route_points]
        else:
            if stored is None or len(stored.poses) < 2:
                return
            reference_path = []
            for item in stored.poses:
                sp = item.pose.position
                reference_path.append([sp.x, sp.y, sp.z])
        trajectory = []
        count = len(points)
        for index, point in enumerate(points):
            stamp = float(start) + duration * index / max(1, count - 1)
            trajectory.append([float(point[0]), float(point[1]), float(point[2]), stamp])
        if stop_latched:
            gate_reason = stop_reason or 'E_LOCAL_STOPPED'
        elif route_error:
            gate_reason = route_error
        elif reason == 'arrived':
            gate_reason = 'arrived'
        else:
            gate_reason = 'ok'
        payload = {
            'map_version': ((route or {}).get('map') or {}).get('map_version', 1),
            'reason': reason,
            'trajectory_kind': 'actual_bspline',
            'trajectory': trajectory,
            'reference_path': reference_path,
            'route_id': (route or {}).get('route_id'),
            'identity': identity,
            'route_identity': identity,
            'map_id': ((route or {}).get('map') or {}).get('map_id'),
            'capability': (route or {}).get('capability'),
            'traversability': (route or {}).get('traversability'),
            'traj_id': traj_id,
            'order': order,
            'start_time': float(start),
            'duration': duration,
            'control_points': control_points,
            'knots': knots,
            'tracking_error_m': _tracking_error_now(points, start, duration, pose),
            'tracking_error_limit_m': tracking_deviation_max_m,
            'safety_gate_reason': gate_reason,
        }
        trajectory_pub.publish(String(data=json.dumps(payload, ensure_ascii=False)))

    def _header_stamp(msg):
        header = getattr(msg, 'header', None)
        stamp = getattr(header, 'stamp', None)
        if hasattr(stamp, 'to_sec'):
            try:
                value = float(stamp.to_sec())
                return value if math.isfinite(value) else None
            except (TypeError, ValueError):
                return None
        secs = getattr(stamp, 'secs', None)
        if isinstance(secs, (int, float)):
            value = float(secs) + float(getattr(stamp, 'nsecs', 0) or 0) * 1e-9
            return value if math.isfinite(value) else None
        return None

    def _source_fresh(stamp, now_ros):
        if stamp is None or stamp <= 0.0:
            return False
        age = now_ros - stamp
        return age <= max_input_age and age >= -0.5

    def _stamp_status(stamp, now_ros, last_stamp):
        """Classify a source timestamp as fresh/reject/ignore."""
        if stamp is None or stamp <= 0.0 or not math.isfinite(stamp):
            return 'reject'
        age = now_ros - stamp
        if age < -0.5:
            return 'reject'
        if last_stamp is not None and stamp < last_stamp:
            return 'reject'
        if age <= max_input_age:
            return 'fresh'
        # A monotonic stream whose callback was briefly delayed by scheduling
        # may arrive a little late; ignore it without faking freshness, but do
        # not poison the last accepted sample unless the gap is sustained.
        if last_stamp is not None and age <= max_input_age * 2.0:
            return 'ignore'
        return 'reject'

    def on_pose(msg):
        now_ros = rospy.get_time()
        stamp = _header_stamp(msg)
        with lock:
            prior = state.get('pose_source_stamp')
            status = _stamp_status(stamp, now_ros, prior)
            if getattr(msg.header, 'frame_id', '') != frame:
                status = 'reject'
            if robot:
                p, q = msg.pose.position, msg.pose.orientation
                if (not all(math.isfinite(v) for v in (p.x, p.y, p.z, q.x, q.y, q.z, q.w))
                        or abs(q.x*q.x + q.y*q.y + q.z*q.z + q.w*q.w - 1.) > .01):
                    status = 'reject'
            if status != 'fresh':
                if status == 'reject':
                    state['pose_invalid'] = True
                return
            state['pose'] = msg
            state['pose_at'] = time.monotonic()
            state['pose_ros_at'] = now_ros
            state['pose_source_stamp'] = stamp
            state['pose_invalid'] = False
        odom = Odometry()
        odom.header.frame_id = frame
        odom.header.stamp = msg.header.stamp or rospy.Time.now()
        odom.child_frame_id = 'base_link'
        odom.pose.pose = msg.pose
        odom_pub.publish(odom)

    def on_localization(msg):
        with lock:
            state['localization_ok'] = bool(msg.data)
            state['localization_at'] = time.monotonic()
            state['localization_ros_at'] = rospy.get_time()
            if route_robot and not msg.data and state['goal'] is not None:
                _hold('E_LOCAL_LOCALIZATION')
            if atomic is not None:
                atomic.receive('loc', bool(msg.data), state['localization_at'])
                if not msg.data and state['goal'] is not None:
                    revoke_atomic()
                elif msg.data and atomic.task and not atomic.sent:
                    dispatch_atomic()

    cloud_mailbox = {'entry': None}
    cloud_wake = threading.Event()

    def forward_cloud(entry):
        msg, transform = entry
        target = frame
        src = msg.header.frame_id or target
        raw = list(point_cloud2.read_points(msg, skip_nans=True, field_names=('x', 'y', 'z')))
        raw = raw[::cloud_stride]
        if src == target:
            pts = [tuple(float(value) for value in point[:3]) for point in raw]
        elif transform is None:
            return
        else:
            t, q = transform
            if _np is not None and raw:
                arr = _np.asarray(raw, dtype=float)
                if arr.ndim == 2 and arr.shape[1] >= 3:
                    n = math.sqrt(q.x * q.x + q.y * q.y + q.z * q.z + q.w * q.w) or 1.0
                    x, y, z, w = q.x / n, q.y / n, q.z / n, q.w / n
                    r = _np.array(quat_matrix(x, y, z, w), dtype=float)
                    moved = arr[:, :3].dot(r.T) + _np.array([t.x, t.y, t.z], dtype=float)
                    pts = [tuple(row) for row in moved.tolist()]
                else:
                    pts = transform_points(raw, (t.x, t.y, t.z), (q.x, q.y, q.z, q.w))
            else:
                pts = transform_points(raw, (t.x, t.y, t.z), (q.x, q.y, q.z, q.w))
        with lock:
            mapping = state.get('mapping')
            pose = state.get('pose')
        if mapping is not None and pose is not None:
            p = pose.pose.position
            layers = (traversability_view or {}).get('layers') or []
            support_z = min((float(layer.get('z_reference', p.z)) for layer in layers),
                            key=lambda value: abs(value - p.z), default=float(p.z))
            limits = (((traversability_view or {}).get('capability') or {}).get('limits') or {})
            vertical_extent = float(limits.get('height_m') or body_height) + float(
                limits.get('min_clearance_m') or 0.0)
            pts.extend(static_obstacle_surface_points(
                mapping, (p.x, p.y, p.z), max_range=5.0, spacing=0.10,
                z_range=(support_z, support_z + vertical_extent)))
            if robot:
                with lock:
                    boxes = state['boxes']
                pts.extend(static_obstacle_surface_points({'obstacles': boxes}, (p.x, p.y, p.z)))
        if not pts:
            return
        header = msg.header
        header.frame_id = target
        cloud_pub.publish(point_cloud2.create_cloud_xyz32(header, pts))

    def cloud_loop():
        last = 0.0
        while not rospy.is_shutdown():
            if not cloud_wake.wait(0.2):
                continue
            cloud_wake.clear()
            entry = cloud_mailbox['entry']
            if entry is None:
                continue
            now = time.monotonic()
            if now - last < cloud_period:
                time.sleep(max(0.0, cloud_period - (now - last)))
                entry = cloud_mailbox['entry']
                now = time.monotonic()
            last = now
            try:
                forward_cloud(entry)
            except Exception as error:  # noqa: BLE001
                rospy.logwarn_throttle(5.0, 'scan_local_bridge cloud forward failed: %s', error)

    def on_cloud(msg):
        if not sim_boxes and (not msg.header.frame_id or not msg.width or not msg.height):
            with lock:
                state['cloud_invalid'] = True
            return
        now_ros = rospy.get_time()
        stamp = _header_stamp(msg)
        with lock:
            prior = state.get('cloud_source_stamp')
            status = _stamp_status(stamp, now_ros, prior)
            if status != 'fresh':
                if status == 'reject':
                    state['cloud_invalid'] = True
                return
        target = frame
        src = msg.header.frame_id or target
        transform = None
        if src != target:
            try:
                tf = tf_buffer.lookup_transform(target, src, msg.header.stamp,
                                                rospy.Duration(0.0))
            except TransformException as error:
                # Camera timestamps can be a few ms ahead of the latest TF tick;
                # fall back to the newest TF only when it is close to the source
                # stamp, otherwise treat the cloud as unusable.
                try:
                    latest = tf_buffer.lookup_transform(target, src, rospy.Time(0),
                                                        rospy.Duration(0.0))
                except TransformException:
                    rospy.logwarn_throttle(
                        5.0, 'scan_local_bridge cloud TF unavailable: %s', error)
                    with lock:
                        state['cloud_invalid'] = True
                    return
                tf_stamp = None
                tf_header = getattr(latest, 'header', None)
                tf_s = getattr(tf_header, 'stamp', None)
                if hasattr(tf_s, 'to_sec'):
                    try:
                        tf_stamp = float(tf_s.to_sec())
                    except (TypeError, ValueError):
                        tf_stamp = None
                if tf_stamp is None or abs(stamp - tf_stamp) > max_input_age:
                    rospy.logwarn_throttle(
                        5.0, 'scan_local_bridge cloud TF unavailable: %s', error)
                    with lock:
                        state['cloud_invalid'] = True
                    return
                tf = latest
            transform = (tf.transform.translation, tf.transform.rotation)
        if p4_gate:
            with lock:
                position = pose_xyz()
            try:
                if position is None or src != frame:
                    raise ValueError('P4 requires registered map-frame returns')
                raw = list(point_cloud2.read_points(msg, skip_nans=True, field_names=('x', 'y', 'z')))
                if not raw:
                    raise ValueError('empty registered cloud')
                nearby = near_returns(raw, position)
            except Exception as exc:
                with lock:
                    state['cloud_invalid'] = True
                rospy.logwarn_throttle(2., 'invalid registered cloud: %s', exc)
                return
        with lock:
            if p4_gate:
                state['returns'] = nearby
            state['cloud_at'] = time.monotonic()
            state['cloud_ros_at'] = now_ros
            state['cloud_source_stamp'] = stamp
            state['cloud_invalid'] = False
        cloud_mailbox['entry'] = (msg, transform)
        cloud_wake.set()

    def on_boxes(msg):
        # The simulator publishes a map-frame heartbeat even when no objects
        # move. A missing source must expire through the normal cloud watchdog.
        with lock:
            mapping, pose = state.get('mapping'), state.get('pose')
        if not mapping or pose is None:
            return
        try:
            stamp = rospy.Time.now()
            boxes = moving_boxes(json.loads(msg.data), stamp.to_sec(), mapping,
                                 None if sim_boxes else max_input_age)
            if not sim_boxes:
                with lock:
                    if state['mapping'] is mapping:
                        state['boxes'], state['boxes_at'] = boxes, time.monotonic()
                return
            pos = pose.pose.position
            points = static_obstacle_surface_points({'obstacles': boxes},
                                                     (pos.x, pos.y, pos.z))
            header = Header(stamp=stamp, frame_id=frame)
            # forward_cloud adds support-map geometry for this floor.
            on_cloud(point_cloud2.create_cloud_xyz32(header, points))
        except (ValueError, KeyError, IndexError, TypeError, OverflowError) as exc:
            with lock:
                state['boxes_at'] = -1e100
                if sim_boxes:
                    state['cloud_invalid'] = True
            rospy.logerr_throttle(2., 'invalid obstacle input: %s', exc)

    def on_map(msg):
        if traversability_view is None:
            try:
                raw = json.loads(msg.data)
                value = raw.get('map', raw)
                map_key(raw)
            except (ValueError, TypeError, AttributeError, KeyError):
                value = None
            with lock:
                old = state.get('mapping')
                if value is None or (old is not None and map_key(old) != map_key(value)):
                    if atomic is not None:
                        atomic.revoke()
                    # Never unlock the previous task merely because a new map heartbeat arrived.
                    seq = int((state.get('route_identity') or {}).get('goal_seq') or
                              state.get('task_goal_seq') or 0)
                    state.update(revoked_goal_seq=max(state['revoked_goal_seq'], seq),
                                 map_barrier=rospy.Time.now(), goal=None, path=None, route=None,
                                 route_points=None, route_identity=None, task_identity=None,
                                 pending_task_goal=None, reference_stamp=None, reference_goal=None,
                                 reference_route=None, bound_curve=None, bspline_points=None,
                                 route_error='E_TRAV_MAP_MISMATCH', cancelled=True, stop_latched=True)
                    _publish_zero()
                if old != value or value is None:
                    state['boxes_at'] = -1e100
                    state['mapping'] = value
                    if sim_boxes:
                        state['cloud_invalid'] = True
            return
        try:
            raw = json.loads(msg.data)
            value = raw.get('map', raw) if isinstance(raw, dict) else raw
            map_v1, _live = _load_view_module()
            map_v1.verify_view_for_map(traversability_view, value)
            exemptions = map_v1.static_obstacle_exempt_cells(traversability_view, value)
        except Exception as error:  # noqa: BLE001
            with lock:
                state['view_map_ok'] = False
                state['mapping'] = None
                state['obstacle_exempt_cells'] = frozenset()
            _latch_route_error(getattr(error, 'code', 'E_TRAV_MAP_MISMATCH'))
            return
        with lock:
            state['view_map_ok'] = True
            state['mapping'] = value
            state['obstacle_exempt_cells'] = exemptions
            state['route_live_cache'] = None
            state['slice_check_cache'] = None
            state['bspline_check_cache'] = None
            state['command_check_cache'] = None
        if state['goal'] is not None:
            publish_reference()

    def _live_job_current(token=None):
        if live_worker is None:
            return True
        token = getattr(live_job_context, 'token', None) if token is None else token
        if token is None:
            return True
        with lock:
            return (live_worker.is_current(token)
                    and getattr(live_job_context, 'token', None) == token
                    and getattr(live_job_context, 'epoch', None) == int(state.get('live_job_epoch', 0)))

    def _publish_live_state(evaluation, geometry_key, validity, update_lease=True, runtime=None,
                            evaluation_ms=None, evaluate_calls=None, reused=None):
        if not _live_job_current():
            return
        with lock:
            if not _live_job_current():
                return
            state['live_compute_pending'] = False
            lease = max_input_age
            if isinstance(validity, dict) and isinstance(
                    validity.get('max_age_s'), (int, float)) and not isinstance(
                    validity.get('max_age_s'), bool) and math.isfinite(
                    float(validity['max_age_s'])) and float(validity['max_age_s']) > 0:
                lease = max(max_input_age, float(validity['max_age_s']))
            if update_lease:
                state['live_wall_at'] = time.monotonic()
                state['live_wall_lease'] = lease
            previous_error = state.get('route_error')
            waiting = (state.get('route') is not None
                       and previous_error == 'E_TRAV_LIVE_HOLD'
                       and not state.get('stop_latched')
                       and int((state.get('route_identity') or {}).get('goal_seq') or 0)
                       > int(state.get('revoked_goal_seq', -1)))
            state['live_evaluation'] = evaluation
            state['live_runtime'] = runtime
            state['live_geometry_key'] = geometry_key
            state['live_evaluation_ms'] = (
                round(float(evaluation_ms), 3)
                if isinstance(evaluation_ms, (int, float))
                and not isinstance(evaluation_ms, bool)
                and math.isfinite(float(evaluation_ms)) else None)
            state['live_evaluate_calls'] = evaluate_calls
            state['live_reused'] = reused
            ready = evaluation.get('status') == 'ready'
            if ready:
                state['live_seen_ready'] = True
                state['live_last_error'] = None
                state['live_last_error_detail'] = None
                if previous_error == 'E_TRAV_LIVE_HOLD':
                    state['route_error'] = None
            else:
                reason = evaluation.get('reason') or 'not_ready'
                state['live_last_error'] = reason
                state['live_last_error_detail'] = evaluation.get('fault_reason') or reason
            seen_ready = bool(state.get('live_seen_ready'))
        if not ready:
            if seen_ready:
                _hold('E_TRAV_LIVE_HOLD')
            else:
                _block('E_TRAV_LIVE_HOLD')
            return
        with lock:
            route = state.get('route')
            route_points = list(state.get('route_points') or [])
            route_identity = state.get('route_identity') or {}
            route_key = (_route_geometry_digest(route_points, traversability_view),
                         state.get('route_revision'),
                         route_identity.get('goal_seq'),
                         _live_eval_key(evaluation, geometry_key),
                         state.get('resolution'), sweep_radius)
            route_cache = state.get('route_live_cache')
        mapping, exempt = _safety_context()
        route_key = route_key + (id(mapping), exempt)
        if route is not None and route_points:
            if (isinstance(route_cache, dict) and route_cache.get('key') == route_key
                    and 'error' in route_cache):
                route_live_error = route_cache.get('error')
            else:
                route_live_error = live_path_error(
                    traversability_view, evaluation, route_points, state['resolution'],
                    view_index=state.get('view_index'), now=rospy.get_time(),
                    validated=True, radius=sweep_radius,
                    mapping=mapping, exempt_cells=exempt)
                with lock:
                    state['route_live_cache'] = (
                        {'key': route_key, 'error': None} if route_live_error is None else None)
            if route_live_error:
                if _live_job_current():
                    _hold(route_live_error)
                return
        if waiting:
            with lock:
                goal = state.get('pending_task_goal') or state.get('goal')
                route_error = state.get('route_error')
                if route_error == 'E_TRAV_LIVE_HOLD':
                    state['route_error'] = None
            if goal is not None:
                _publish_goal_to_scan(goal)
                publish_reference()
                with lock:
                    ok = state.get('route_error') is None
                if ok:
                    publish_trajectory('tracking')
                    _publish_status(False, 'track')

    def _reject_live_error(code):
        if not _live_job_current():
            return
        with lock:
            if not _live_job_current():
                return
            state['live_evaluation'] = {'status': 'hold', 'reason': code}
            state['live_runtime'] = None
            state['live_geometry_key'] = None
            state['live_compute_pending'] = False
            state['live_evaluation_ms'] = None
            state['live_evaluate_calls'] = None
            state['live_reused'] = None
            state['live_last_error'] = code
            state['live_last_error_detail'] = code
            seen = bool(state.get('live_seen_ready'))
        if seen:
            _hold('E_TRAV_LIVE_HOLD')
        else:
            _block('E_TRAV_LIVE_HOLD')

    def _process_snapshot(msg):
        if traversability_view is None or live_feed is None:
            return
        with live_feed_lock:
            try:
                raw = json.loads(msg.data)
            except Exception:  # noqa: BLE001
                _reject_live_error('E_TRAV_OBSERVATION_INVALID')
                return
            try:
                info = live_feed.on_snapshot(raw)
            except Exception as error:  # noqa: BLE001
                if not getattr(error, 'stale_replay', False):
                    _reject_live_error(getattr(error, 'code', 'E_TRAV_LIVE_INVALID'))
                else:
                    _clear_live_pending()
                return
            pending = live_feed.pending_heartbeat
            result = None
            pending_error = None
            evaluation_ms = None
            if pending is not None:
                started = time.monotonic()
                try:
                    result = live_feed.on_heartbeat(pending, rospy.get_time())
                    evaluation_ms = (time.monotonic() - started) * 1000.0
                except Exception as error:  # noqa: BLE001
                    pending_error = error
            if result is not None:
                runtime = live_module.make_live_runtime(
                    result['evaluation'], result.get('heartbeat') or pending,
                    time.monotonic(), snapshot=result.get('snapshot'))
                _publish_live_state(result['evaluation'], result['geometry_key'],
                                    result.get('validity'), update_lease=True,
                                    runtime=runtime, evaluation_ms=evaluation_ms,
                                    evaluate_calls=result.get('evaluate_calls'),
                                    reused=result.get('reused'))
            elif pending_error is not None and not getattr(
                    pending_error, 'stale_replay', False):
                _reject_live_error(getattr(pending_error, 'code', 'E_TRAV_LIVE_INVALID'))
            elif info.get('changed'):
                if not _live_job_current():
                    return
                with lock:
                    if not _live_job_current():
                        return
                    state['live_evaluation'] = {'status': 'hold',
                                                'reason': 'awaiting_heartbeat'}
                    state['live_runtime'] = None
                    state['live_geometry_key'] = None
                    state['live_wall_at'] = -1e100
                    state['live_wall_lease'] = 0.0
                    state['live_evaluation_ms'] = None
                    state['live_evaluate_calls'] = None
                    state['live_reused'] = None
                    state['live_last_error'] = 'awaiting_heartbeat'
                    state['live_last_error_detail'] = 'snapshot received; heartbeat pending'
                    seen = bool(state.get('live_seen_ready'))
                if seen:
                    _hold('E_TRAV_LIVE_HOLD')
                else:
                    _block('E_TRAV_LIVE_HOLD')
            else:
                _clear_live_pending()

    def _process_observation(msg):
        if traversability_view is None:
            return
        if live_feed is None:
            _legacy_live_observation(msg)
            return
        with live_feed_lock:
            try:
                raw = json.loads(msg.data)
            except Exception:  # noqa: BLE001
                _reject_live_error('E_TRAV_OBSERVATION_INVALID')
                return
            if isinstance(raw, dict) and raw.get('schema') == live_module.SNAPSHOT_SCHEMA:
                _process_snapshot(msg)
                return
            if not isinstance(raw, dict) or raw.get('schema') != live_module.HEARTBEAT_SCHEMA:
                _legacy_live_observation(msg)
                return
            started = time.monotonic()
            try:
                result = live_feed.on_heartbeat(raw, rospy.get_time())
            except Exception as error:  # noqa: BLE001
                if not getattr(error, 'stale_replay', False):
                    _reject_live_error(getattr(error, 'code', 'E_TRAV_LIVE_INVALID'))
                else:
                    _clear_live_pending()
                return
            evaluation_ms = (time.monotonic() - started) * 1000.0
            runtime = live_module.make_live_runtime(
                result['evaluation'], result.get('heartbeat') or raw,
                time.monotonic(), snapshot=result.get('snapshot'))
            _publish_live_state(result['evaluation'], result['geometry_key'],
                                result.get('validity'), update_lease=True,
                                runtime=runtime, evaluation_ms=evaluation_ms,
                                evaluate_calls=result.get('evaluate_calls'),
                                reused=result.get('reused'))

    def _legacy_live_observation(msg):
        if traversability_view is None:
            return
        evaluation_ms = None
        reused = False
        try:
            _, live = _load_view_module()
            raw = json.loads(msg.data)
            now = rospy.get_time()
            geometry_key = _live_geometry_key(raw)
            with lock:
                previous_eval = state.get('live_evaluation')
                previous_key = state.get('live_geometry_key')
            reuse = (geometry_key is not None and geometry_key == previous_key
                     and isinstance(previous_eval, dict)
                     and previous_eval.get('status') == 'ready')
            if reuse:
                validity_raw = raw.get('validity') if isinstance(raw, dict) else None
                stamp_raw = raw.get('stamp') if isinstance(raw, dict) else None
                try:
                    age = now - float(stamp_raw)
                except (TypeError, ValueError):
                    age = None
                max_age = 4.0
                if isinstance(validity_raw, dict):
                    try:
                        max_age = float(validity_raw.get('max_age_s', max_age))
                    except (TypeError, ValueError):
                        pass
                if age is None or age < -0.5 or age > max_age:
                    reuse = False
                else:
                    evaluation = dict(previous_eval)
                    evaluation['observation_stamp'] = float(stamp_raw)
                    evaluation['evaluated_at'] = now
                    if isinstance(validity_raw, dict):
                        evaluation['observation_validity'] = validity_raw
                    evaluation_ms = 0.0
                    reused = True
            if not reuse:
                started = time.monotonic()
                evaluation = live.evaluate_live(traversability_view, raw,
                                                now=now, validated=True)
                evaluation_ms = (time.monotonic() - started) * 1000.0
        except Exception as error:  # noqa: BLE001
            if not _live_job_current():
                return
            with lock:
                if not _live_job_current():
                    return
                code = getattr(error, 'code', 'E_TRAV_LIVE_INVALID')
                state['live_evaluation'] = {
                    'status': 'hold',
                    'reason': code}
                state['live_runtime'] = None
                state['live_geometry_key'] = None
                state['live_evaluation_ms'] = None
                state['live_evaluate_calls'] = None
                state['live_reused'] = None
                state['live_last_error'] = code
                state['live_last_error_detail'] = str(error)
                seen = bool(state.get('live_seen_ready'))
            if seen:
                _hold('E_TRAV_LIVE_HOLD')
            else:
                _block('E_TRAV_LIVE_HOLD')
            return
        if not _live_job_current():
            return
        with lock:
            if not _live_job_current():
                return
            validity = raw.get('validity') if isinstance(raw, dict) else None
            lease = max_input_age
            if (isinstance(validity, dict)
                    and isinstance(validity.get('max_age_s'), (int, float))
                    and not isinstance(validity.get('max_age_s'), bool)
                    and math.isfinite(float(validity['max_age_s']))
                    and float(validity['max_age_s']) > 0):
                lease = max(max_input_age, float(validity['max_age_s']))
            state['live_wall_at'] = time.monotonic()
            state['live_wall_lease'] = lease
            previous_error = state.get('route_error')
            waiting = (state.get('route') is not None
                       and previous_error == 'E_TRAV_LIVE_HOLD'
                       and not state.get('stop_latched')
                       and int((state.get('route_identity') or {}).get('goal_seq') or 0)
                       > int(state.get('revoked_goal_seq', -1)))
            state['live_evaluation'] = evaluation
            state['live_runtime'] = live_module.make_live_runtime(
                evaluation, raw, time.monotonic()) if live_module is not None else None
            state['live_geometry_key'] = geometry_key if 'geometry_key' in locals() else None
            state['live_compute_pending'] = False
            state['live_evaluation_ms'] = (
                round(float(evaluation_ms), 3)
                if isinstance(evaluation_ms, (int, float))
                and not isinstance(evaluation_ms, bool)
                and math.isfinite(float(evaluation_ms)) else None)
            state['live_evaluate_calls'] = (
                state.get('live_evaluate_calls') if reused else 1)
            state['live_reused'] = bool(reused)
            ready = evaluation.get('status') == 'ready'
            if ready:
                state['live_seen_ready'] = True
                state['live_last_error'] = None
                state['live_last_error_detail'] = None
                if previous_error == 'E_TRAV_LIVE_HOLD':
                    state['route_error'] = None
            else:
                reason = evaluation.get('reason') or 'not_ready'
                state['live_last_error'] = reason
                state['live_last_error_detail'] = evaluation.get('fault_reason') or reason
        if not ready:
            if state.get('live_seen_ready'):
                _hold('E_TRAV_LIVE_HOLD')
            else:
                _block('E_TRAV_LIVE_HOLD')
            return
        with lock:
            route = state.get('route')
            route_points = list(state.get('route_points') or [])
            route_identity = state.get('route_identity') or {}
            route_key = (_route_geometry_digest(route_points, traversability_view),
                         state.get('route_revision'),
                         route_identity.get('goal_seq'),
                         _live_eval_key(evaluation, geometry_key),
                         state.get('resolution'), sweep_radius)
            route_cache = state.get('route_live_cache')
        mapping, exempt = _safety_context()
        route_key = route_key + (id(mapping), exempt)
        if route is not None and route_points:
            if (isinstance(route_cache, dict) and route_cache.get('key') == route_key
                    and 'error' in route_cache):
                route_live_error = route_cache.get('error')
            else:
                route_live_error = live_path_error(
                    traversability_view, evaluation, route_points, state['resolution'],
                    view_index=state.get('view_index'), now=rospy.get_time(),
                    validated=True, radius=sweep_radius,
                    mapping=mapping, exempt_cells=exempt)
                with lock:
                    state['route_live_cache'] = (
                        {'key': route_key, 'error': None} if route_live_error is None else None)
            if route_live_error:
                if _live_job_current():
                    _hold(route_live_error)
                return
        if waiting:
            with lock:
                goal = state.get('pending_task_goal') or state.get('goal')
                route_error = state.get('route_error')
                if route_error == 'E_TRAV_LIVE_HOLD':
                    state['route_error'] = None
            if goal is not None:
                _publish_goal_to_scan(goal)
                publish_reference()
                with lock:
                    ok = state.get('route_error') is None
                if ok:
                    publish_trajectory('tracking')
                    _publish_status(False, 'track')

    def on_bspline(sample):
        message = sample.curve
        with lock:
            if state['reference_stamp'] != sample.reference_stamp:
                return
        points = sample_bspline_xyz(message)
        now_ros = rospy.get_time()
        start = None
        start_time = getattr(message, 'start_time', None)
        if hasattr(start_time, 'to_sec'):
            try:
                start = float(start_time.to_sec())
            except (TypeError, ValueError):
                start = None
        duration = bspline_duration(message)
        valid = (len(points) >= 2 and start is not None and
                 math.isfinite(start) and start > 0.0 and duration > 0.0 and
                 now_ros >= start - 0.5 and now_ros <= start + duration + 0.5)
        layout = _bspline_layout(message)
        with lock:
            if (state['reference_stamp'] != sample.reference_stamp or state['cancelled']
                    or state['goal'] is not state['reference_goal']
                    or state.get('route') is not state['reference_route']):
                return
            route_identity = state.get('route_identity')
            if (valid and layout is not None and message.start_time >= sample.reference_stamp):
                state['bound_curve'] = (sample.reference_stamp, message.start_time, message.traj_id)
                ctrl, knots, order, _lo, _hi = layout
                state['bspline_points'] = points
                state['bspline_control_points'] = [[float(q[0]), float(q[1]), float(q[2])]
                                                   for q in ctrl]
                state['bspline_knots'] = [float(k) for k in knots]
                state['bspline_order'] = int(order)
                state['bspline_at'] = time.monotonic()
                state['bspline_ros_at'] = now_ros
                state['bspline_start'] = start
                state['bspline_duration'] = duration
                state['bspline_identity'] = (dict(route_identity)
                                             if isinstance(route_identity, dict) else None)
                state['bspline_traj_id'] = getattr(message, 'traj_id', None)
                state['bspline_seen'] = True
            else:
                state['bspline_points'] = None
                state['bspline_control_points'] = None
                state['bspline_knots'] = None
                state['bspline_order'] = None
                state['bspline_identity'] = None
                state['bound_curve'] = None
                state['bspline_at'] = -1e100
                state['bspline_ros_at'] = -1e100
                state['bspline_start'] = None
                state['bspline_duration'] = 0.0
                state['bspline_traj_id'] = None
            route = state.get('route')
            stored = state.get('path')
            stop_latched = state.get('stop_latched')
            route_error = state.get('route_error')
        if valid and layout is not None and (route is not None or stored is not None) \
                and not stop_latched and not route_error:
            publish_trajectory('tracking')

    def revoke_atomic():
        atomic.revoke()
        state.update(goal=None, path=None, stop_latched=True, cancelled=True)
        _publish_zero()

    def dispatch_atomic():
        # Called under the same lock as cancel and command publication.
        match = atomic.current(time.monotonic())
        if not match:
            state['goal'] = None
            _publish_zero()
            return
        key, xyz = match
        if key == atomic.sent:
            return
        path = Path()
        path.header.frame_id, path.header.stamp = frame, rospy.Time.now()
        for coords in atomic.path['poses']:
            point = PoseStamped()
            point.header = path.header
            point.pose.position.x, point.pose.position.y, point.pose.position.z = coords
            point.pose.orientation.w = 1.
            path.poses.append(point)
        state.update(path=path, stop_latched=False, route_error=None, task_goal_seq=key[0])
        atomic.sent = key
        on_goal(path.poses[key[3]], matched=True)

    def on_atomic(msg, kind):
        with lock:
            state['atomic_mode'] = True
            try:
                atomic.receive(kind, json.loads(msg.data), time.monotonic())
                dispatch_atomic()
            except (ValueError, TypeError, IndexError, AttributeError, KeyError, OverflowError) as exc:
                revoke_atomic()
                rospy.logerr_throttle(2., 'invalid atomic SCAN reference: %s', exc)

    def on_global_path(msg):
        if route_mode:
            # View-bound SCAN must consume the identity/validity-bound Route.
            return
        with lock:
            if atomic is not None and state['atomic_mode']:
                return
            state['path'] = msg
            state['route_error'] = None
            has_goal = state['goal'] is not None
        if has_goal:
            publish_reference()

    def _publish_goal_to_scan(goal_msg):
        scan_goal = PoseStamped()
        scan_goal.header.frame_id = frame
        scan_goal.header.stamp = goal_msg.header.stamp or rospy.Time.now()
        scan_goal.pose = goal_msg.pose
        scan_goal_pub.publish(scan_goal)

    def on_goal(msg, matched=False):
        with lock:
            route = state.get('route')
            identity = state.get('route_identity') or {}
            stop_latched = state.get('stop_latched')
            revoked = int(state.get('revoked_goal_seq', -1))
            route_points = list(state.get('route_points') or [])
        if route_mode:
            if route is None:
                _latch_route_error('E_TRAV_ROUTE_MISSING')
                return
            if int(identity.get('goal_seq') or 0) <= revoked:
                _hold('E_LOCAL_TASK_REVOKED')
                return
            if stop_latched:
                _hold(state.get('stop_reason') or 'E_TRAV_LIVE_HOLD')
                return
            with lock:
                task_payload = state.get('task_identity')
                if not task_payload or not task_identity_matches(identity, task_payload):
                    _block('E_REFERENCE_IDENTITY')
                    return
                state['goal'] = msg
                state['arrived'] = False
            gate = _dynamic_error(None, msg, route_points)
            if gate:
                if _pending_gate(gate):
                    return
                if (gate == 'E_TRAV_MAP_MISMATCH' and _map_not_ready()) or _live_missing_transient(gate):
                    _block(gate)
                else:
                    _hold(gate)
                return
            _publish_goal_to_scan(msg)
            publish_reference()
            route_ok = (state.get('route_error') is None
                        and not (require_live
                                 and state.get('live_compute_pending')))
            if not route_ok:
                return
            publish_trajectory('tracking')
            _publish_status(False, 'track')
            return
        with lock:
            if p4_gate and msg.header.stamp <= state['map_barrier']:
                return
            if atomic is not None and not matched and (state['atomic_mode'] or state['stop_latched']):
                return
            if msg.header.frame_id != frame:
                return
            state['goal'] = msg
            state['arrived'] = False
            state['cancelled'] = False
            state['stop_latched'] = False
            state['route_error'] = None
        gate = _dynamic_error(None, msg, [])
        if gate:
            _latch_route_error(gate)
            return
        _publish_goal_to_scan(msg)
        publish_reference()
        with lock:
            route_ok = state['route_error'] is None
        if not route_ok:
            return
        publish_trajectory('tracking')
        _publish_status(False, 'track')

    def on_goal_task(msg):
        if not route_mode:
            return
        try:
            payload = json.loads(msg.data)
            x, y, z = float(payload['x']), float(payload['y']), float(payload['z'])
            reference = payload.get('reference_identity')
            if isinstance(reference, dict) and reference.get('goal_seq') is not None:
                seq = int(reference['goal_seq'])
            else:
                seq = int(payload.get('mission_id', 0) or 0)
        except (KeyError, TypeError, ValueError, AttributeError):
            _latch_route_error('E_TRAV_ROUTE_INVALID')
            return
        goal = PoseStamped()
        goal.header.frame_id = str(payload.get('frame') or frame)
        goal.header.stamp = rospy.Time.now()
        goal.pose.position.x, goal.pose.position.y, goal.pose.position.z = x, y, z
        goal.pose.orientation.w = 1.0
        with lock:
            route = state.get('route')
            identity = state.get('route_identity') or {}
            revoked = int(state.get('revoked_goal_seq', -1))
            stop_latched = state.get('stop_latched')
            route_points = list(state.get('route_points') or [])
            if seq <= 0 or seq <= revoked:
                _block('E_LOCAL_TASK_REVOKED')
                return
            if route is not None:
                route_seq = int(identity.get('goal_seq') or 0)
                if seq < route_seq:
                    _block('E_LOCAL_TASK_REVOKED')
                    return
                if seq == route_seq and not task_identity_matches(identity, payload):
                    _hold('E_REFERENCE_IDENTITY')
                    return
                # seq > route_seq is the normal new task arriving before its
                # Route (including after cancel); store it as pending only.
            if route is None and stop_latched:
                state['task_identity'] = payload
                state['task_goal_seq'] = seq
                state['pending_task_goal'] = goal
                _block(state.get('stop_reason') or 'E_TRAV_LIVE_HOLD')
                return
            state['task_identity'] = payload
            state['task_goal_seq'] = seq
            state['pending_task_goal'] = goal
            allow = route is not None and not stop_latched and int(
                identity.get('goal_seq') or 0) == seq
            if allow:
                state['goal'] = goal
                state['arrived'] = False
        if not allow:
            return
        gate = _dynamic_error(None, goal, route_points)
        if gate:
            if _pending_gate(gate):
                return
            if (gate == 'E_TRAV_MAP_MISMATCH' and _map_not_ready()) or _live_missing_transient(gate):
                _block(gate)
            else:
                _hold(gate)
            return
        _publish_goal_to_scan(goal)
        publish_reference()
        with lock:
            route_ok = (state.get('route_error') is None
                        and not (require_live
                                 and state.get('live_compute_pending')))
        if route_ok:
            publish_trajectory('tracking')
            _publish_status(False, 'track')

    def on_route(msg):
        if not route_mode:
            return
        try:
            payload = json.loads(msg.data)
            route_contract = _load_route_contract()
            route_contract.validate_reference_route(payload)
            route_points = []
            for point in payload.get('path') or []:
                xyz = point.get('xyz') or []
                if len(xyz) < 3 or not point.get('surface_id'):
                    raise ValueError('route point lacks xyz/surface')
                route_points.append((float(xyz[0]), float(xyz[1]), float(xyz[2]),
                                     str(point['surface_id'])))
            identity = dict(payload['identity'])
            seq = int(identity['goal_seq'])
            generation = int(identity['execution_generation'])
            revision = int(payload['revision'])
        except Exception:  # noqa: BLE001
            _hold('E_TRAV_ROUTE_INVALID')
            return
        now = rospy.get_time()
        with lock:
            revoked = int(state.get('revoked_goal_seq', -1))
            previous = state.get('route_identity')
            previous_revision = int(state.get('route_revision') or 0)
            task_payload = state.get('task_identity')
            pending_goal = state.get('pending_task_goal')
            matched_goal = (pending_goal if (
                pending_goal is not None and task_payload is not None
                and task_identity_matches(identity, task_payload)) else None)
        if seq <= revoked:
            _latch_route_error('E_LOCAL_TASK_REVOKED')
            return
        if previous is not None:
            if generation < int(previous.get('execution_generation', 0)):
                _latch_route_error('E_LOCAL_STALE_TASK_VERSION')
                return
            previous_seq = int(previous.get('goal_seq', 0))
            if seq < previous_seq:
                _latch_route_error('E_LOCAL_STALE_TASK_VERSION')
                return
            if seq == previous_seq:
                if identity != previous or revision <= previous_revision:
                    _latch_route_error('E_LOCAL_STALE_TASK_VERSION')
                    return
        route_error = _route_check(payload, now)
        if route_error:
            _latch_route_error(route_error)
            return
        mapping, exempt = _safety_context()
        error = None
        if traversability_view is not None:
            error = view_path_error(traversability_view, route_points, state['resolution'],
                                    view_index=state.get('view_index'),
                                    radius=sweep_radius, mapping=mapping,
                                    exempt_cells=exempt)
        if error:
            _latch_route_error(error)
            return
        with lock:
            changed_task = (previous is None
                            or int(identity.get('goal_seq') or 0)
                            != int(previous.get('goal_seq', 0))
                            or identity != previous)
            state['route'] = payload
            state['route_points'] = route_points
            state['route_identity'] = identity
            state['route_revision'] = revision
            state['live_job_epoch'] = int(state.get('live_job_epoch', 0)) + 1
            state['route_error'] = None
            state['stop_latched'] = False
            state['stop_reason'] = None
            state['cancelled'] = False
            if matched_goal is not None:
                state['goal'] = matched_goal
                state['task_identity'] = task_payload
                state['pending_task_goal'] = matched_goal
            else:
                state['goal'] = None
                state['task_identity'] = None
                state['pending_task_goal'] = None
            state['arrived'] = False
            if changed_task:
                state['bspline_points'] = None
                state['bspline_control_points'] = None
                state['bspline_knots'] = None
                state['bspline_order'] = None
                state['bspline_identity'] = None
                state['bspline_seen'] = False
        if require_live:
            with lock:
                evaluation = state.get('live_evaluation')
                pending = bool(state.get('live_compute_pending'))
            if pending or not isinstance(evaluation, dict) or evaluation.get('status') != 'ready':
                # First live observation may not have arrived yet, or an async
                # update is pending: keep the new route armed but hold motion
                # until fresh live evidence appears.
                with lock:
                    state['route_error'] = 'E_TRAV_LIVE_HOLD'
                _publish_zero()
                _publish_status(True, 'E_TRAV_LIVE_HOLD')
                return
            error = live_path_error(traversability_view, evaluation, route_points,
                                    state['resolution'],
                                    view_index=state.get('view_index'), now=now,
                                    validated=True, radius=sweep_radius,
                                    mapping=mapping, exempt_cells=exempt)
            if error:
                _hold(error)
                return
        with lock:
            accepted_goal = state.get('goal')
        if accepted_goal is not None:
            _publish_goal_to_scan(accepted_goal)
            publish_reference()
            with lock:
                route_ok = (state.get('route_error') is None
                            and not (require_live
                                     and state.get('live_compute_pending')))
            if route_ok:
                publish_trajectory('tracking')
                _publish_status(False, 'track')

    def on_arrived(msg):
        if not msg.data:
            return
        with lock:
            state['arrived'] = True
        zero = TwistStamped()
        zero.header.frame_id = frame
        zero.header.stamp = rospy.Time.now()
        _emit_command(zero)
        if twist_pub is not None:
            twist_pub.publish(Twist())
        publish_trajectory('arrived')
        _publish_status(True, 'arrived')

    def command_matches(sample):
        return (state['reference_stamp'] is not None
                and state['reference_stamp'] == sample.reference_stamp
                and state['goal'] is state['reference_goal']
                and state.get('route') is state['reference_route']
                and state['bound_curve'] == (sample.reference_stamp, sample.trajectory_start,
                                              sample.traj_id)
                and state['bspline_points'] is not None
                and 0 <= (rospy.Time.now()-sample.stamp).to_sec() <= .25
                and 0 <= (sample.stamp-sample.trajectory_start).to_sec()
                    <= state['bspline_duration'] + .5)

    def on_scan_cmd(sample):
        msg = sample.twist
        with lock:
            if not command_matches(sample):
                _publish_zero()
                reason = ('cancel' if state['cancelled'] else 'arrived' if state['arrived']
                          else state.get('route_error') or 'E_LOCAL_WAIT_BOUND_SPLINE')
                _publish_status(True, reason)
                return
            pose = state['pose']
            goal = state['goal']
            arrived = state['arrived']
            cancelled = state['cancelled']
            localization_ok = state['localization_ok']
            route = state.get('route')
            route_points = list(state.get('route_points') or [])
            route_identity = state.get('route_identity')
            route_revision = state.get('route_revision')
            stop_latched = state.get('stop_latched')
            path = state.get('path')
            route_error = state.get('route_error')
        if traversability_view is not None:
            # Gate computation can be expensive (geometry/caches); keep it
            # outside the state lock so cancellation/cloud/live callbacks are
            # not starved, then re-check and publish atomically under lock.
            dynamic_error = _dynamic_error(pose, goal, route_points,
                                           require_actual=True)
            speed = math.sqrt(msg.linear.x ** 2 + msg.linear.y ** 2 + msg.linear.z ** 2)
            if dynamic_error is None:
                dynamic_error = command_speed_error(traversability_view, speed, max_vel)
            if dynamic_error is not None:
                if _pending_gate(dynamic_error):
                    return
                missing_route_or_goal = route is None or goal is None
                if ((dynamic_error == 'E_TRAV_MAP_MISMATCH' and _map_not_ready())
                        or _live_missing_transient(dynamic_error)
                        or missing_route_or_goal):
                    _block(dynamic_error, cancel_live=not missing_route_or_goal)
                else:
                    _hold(dynamic_error)
                return
            route_ok = route is not None and not stop_latched
        elif route_robot:
            dynamic_error = _route_check(route, rospy.get_time())
            if not task_identity_matches(route_identity, state.get('task_identity')):
                dynamic_error = dynamic_error or 'E_REFERENCE_IDENTITY'
            route_ok = (not dynamic_error and not stop_latched and not route_error
                        and goal is not None and bool(route_points))
        else:
            dynamic_error = None
            route_ok = (route_error is None and not stop_latched and goal is not None and path is not None
                        and len(path.poses) >= 2)
        yaw = 0.0
        if pose is not None:
            q = pose.pose.orientation
            yaw = yaw_from_quat(q.x, q.y, q.z, q.w)
        vx, vy = command_velocity(msg.linear.x, msg.linear.y, yaw, arrived,
                                  localization_ok, cancelled, route_ok=route_ok)
        stop = bool(arrived or cancelled or not route_ok)
        reason = ('cancel' if cancelled else ('arrived' if arrived else
                  (dynamic_error or 'E_TRAV_ROUTE_MISSING' if not route_ok else 'track')))
        if (traversability_view is not None and not stop and pose is not None
                and (abs(vx) > 1e-9 or abs(vy) > 1e-9)):
            mapping, exempt = _safety_context()
            p0 = pose.pose.position
            predicted = [(float(p0.x), float(p0.y), float(p0.z)),
                         (float(p0.x) + vx * command_predict_s,
                          float(p0.y) + vy * command_predict_s,
                          float(p0.z))]
            command_points = None
            if goal is not None and route_points:
                g = goal.pose.position
                command_points = project_command_path(
                    traversability_view, route_points,
                    (float(p0.x), float(p0.y), float(p0.z)),
                    (float(g.x), float(g.y), float(g.z)),
                    predicted, state.get('resolution'),
                    view_index=state.get('view_index'))
            compute_prediction = True
            with lock:
                evaluation = state.get('live_evaluation')
                live_key = (state.get('live_geometry_key')
                            if require_live else None)
                eval_key = (_live_eval_key(evaluation, live_key)
                            if require_live and isinstance(evaluation, dict)
                            and evaluation.get('status') == 'ready' else None)
                cache_key = (
                    tuple((round(float(p[0]), 6), round(float(p[1]), 6),
                           round(float(p[2]), 6)) for p in predicted),
                    _geometry_digest_payload({'points': command_points}),
                    route_revision, state.get('resolution'), sweep_radius, eval_key,
                    id(mapping), exempt)
                cached = state.get('command_check_cache')
                if cached is not None and cached.get('key') == cache_key:
                    pred_error = cached.get('error')
                    compute_prediction = False
            if compute_prediction:
                if command_points is None:
                    pred_error = 'E_TRAV_VIEW_BLOCKED'
                else:
                    pred_error = view_path_error(
                        traversability_view, command_points, state.get('resolution'),
                        view_index=state.get('view_index'), radius=sweep_radius,
                        mapping=mapping, exempt_cells=exempt)
                    if not pred_error and require_live and eval_key is not None:
                        pred_error = live_path_error(
                            traversability_view, evaluation, command_points,
                            state.get('resolution'), view_index=state.get('view_index'),
                            now=rospy.get_time(), validated=True, radius=sweep_radius,
                            mapping=mapping, exempt_cells=exempt)
                if pred_error:
                    try:
                        rospy.logwarn_throttle(
                            1.0, 'scan_bridge command gate: %s points=%s first=%s last=%s',
                            pred_error,
                            len(command_points) if command_points else 0,
                            command_points[0] if command_points else None,
                            command_points[-1] if command_points else None)
                    except Exception:  # noqa: BLE001
                        pass
                with lock:
                    state['command_check_cache'] = {'key': cache_key,
                                                    'error': pred_error}
            if pred_error:
                _hold(pred_error)
                return
        out = TwistStamped()
        out.header.frame_id = frame
        out.header.stamp = rospy.Time.now()
        out.twist.linear.x, out.twist.linear.y, out.twist.linear.z = vx, vy, 0.0
        out.twist.angular.z = 0.0
        with lock:
            invalidated = (not command_matches(sample)
                           or state.get('cancelled') != cancelled
                           or state.get('stop_latched') != stop_latched
                           or state.get('arrived') != arrived
                           or state.get('route_identity') is not route_identity
                           or state.get('goal') is not goal)
            runtime_error = None
            if (traversability_view is not None and require_live
                    and not invalidated and not stop):
                if state.get('live_compute_pending'):
                    runtime_error = 'E_TRAV_LIVE_HOLD'
                else:
                    runtime_error = live_module.live_runtime_error(
                        traversability_view, state.get('live_evaluation'),
                        state.get('live_runtime'), rospy.get_time(), time.monotonic(),
                        wall_lease=float(state.get('live_wall_lease') or max_input_age))
            now = time.monotonic()
            if not stop and not invalidated and (traversability_view is None or robot):
                runtime_error = runtime_error or _inputs_fresh(now, rospy.get_time())
                if not sim_boxes and (state.get('mapping') is None or now-state['boxes_at'] > max_input_age):
                    runtime_error = runtime_error or 'E_LOCAL_OBSTACLES_STALE'
                if atomic is not None and state['atomic_mode']:
                    current = atomic.current(now)
                    if not current or current[0] != atomic.sent:
                        runtime_error = runtime_error or 'E_LOCAL_TASK_REVOKED'
                if runtime_error == 'E_LOCAL_LOCALIZATION' and atomic is not None:
                    revoke_atomic()
                if not runtime_error and not sim_boxes and pose is not None:
                    p = pose.pose.position
                    start, end = (p.x, p.y, p.z), (p.x+vx*.35, p.y+vy*.35, p.z)
                    speed = math.hypot(vx, vy)
                    # HDL registration allowance plus half of a 10 cm perception voxel.
                    # The command guard consumes no simulator truth or test obstacle poses.
                    if p4_gate and swept_blocked(start, end, state['returns'], guard_radius+.15+.05,
                                                 body_height, speed):
                        runtime_error = 'E_LOCAL_CLOUD_CLEARANCE'
                    elif swept_blocked(start, end, state['boxes'], guard_radius, body_height, speed):
                        runtime_error = 'E_LOCAL_OBSTACLE'
            if robot and not stop and not invalidated:
                gait = gait_hold.update(state['desired'], state['gait'], state['gait_at'], now)
                if (not state['desired'] or state['gait'] != state['desired']
                        or state['gait_at'] is None
                        or now - state['gait_at'] > stale_limit
                        or gait['hold']):
                    runtime_error = runtime_error or 'E_LOCAL_GAIT_HOLD'
                if (not math.isfinite(math.hypot(vx, vy)) or math.hypot(vx, vy) > robot_limit
                        or msg.linear.z != 0. or state['pose'] is not pose or goal is None):
                    runtime_error = runtime_error or 'E_LOCAL_COMMAND_INVALID'
            if invalidated or runtime_error:
                vx = vy = 0.0
                stop = True
                if state.get('cancelled'):
                    reason = 'cancel'
                elif state.get('arrived'):
                    reason = 'arrived'
                elif runtime_error:
                    reason = runtime_error
                else:
                    reason = (state.get('stop_reason')
                              or state.get('route_error')
                              or 'E_LOCAL_TASK_REVOKED')
                out.twist.linear.x = out.twist.linear.y = out.twist.linear.z = 0.0
            _emit_command(out, goal, sample)
            if twist_pub is not None:
                tw = Twist()
                # Map-frame velocity drives the kinematic carrier. The physical
                # mux consumes body-frame Twist and always receives gated zeros.
                if robot and not stop:
                    tw.linear.x, tw.linear.y = rotate_xy(vx, vy, -yaw)
                elif not robot:
                    tw.linear.x, tw.linear.y = out.twist.linear.x, out.twist.linear.y
                twist_pub.publish(tw)
            _publish_status(stop, reason, velocity=[out.twist.linear.x, out.twist.linear.y, 0.0])

    def on_cancel(msg):
        with lock:
            if atomic is not None:
                atomic.revoke()
            ident = state.get('route_identity') or {}
            seq = int(ident.get('goal_seq') or state.get('task_goal_seq') or 0)
            state['cancelled'] = True
            state['stop_latched'] = True
            state['live_compute_pending'] = False
            state['live_job_epoch'] = int(state.get('live_job_epoch', 0)) + 1
            state['stop_reason'] = 'E_LOCAL_CANCELLED'
            state['revoked_goal_seq'] = max(int(state.get('revoked_goal_seq', -1)), seq)
            state['route_error'] = 'E_LOCAL_CANCELLED'
            state['goal'] = None
            state['pending_task_goal'] = None
            state['task_identity'] = None
            state['bspline_points'] = None
            state['bspline_control_points'] = None
            state['bspline_knots'] = None
            state['bspline_order'] = None
            state['bspline_identity'] = None
            state['bspline_seen'] = False
            out = TwistStamped()
            out.header.frame_id = frame
            out.header.stamp = rospy.Time.now()
            _emit_command(out)
            if twist_pub is not None:
                twist_pub.publish(Twist())
            cancel_ack_pub.publish(msg)
            _publish_status(True, 'cancel')

    live_async_enabled = _bool_param(rospy.get_param('~live_compute_async', True))
    live_worker = None
    live_job_context = threading.local()
    if require_live and live_async_enabled and live_module is not None:
        def _live_worker_handler(token, payload):
            kind, data, epoch = payload
            with lock:
                if int(state.get('live_job_epoch', 0)) != epoch:
                    return
            live_job_context.token = token
            live_job_context.epoch = epoch
            try:
                message = types.SimpleNamespace(data=data)
                if kind == 'snapshot':
                    _process_snapshot(message)
                else:
                    _process_observation(message)
            finally:
                live_job_context.token = None
                live_job_context.epoch = None
        live_worker = live_module.LatestOnlyWorker(_live_worker_handler)
        live_worker.start()

    def _submit_live_job(kind, data, lane):
        with lock:
            epoch = int(state.get('live_job_epoch', 0))
            state['live_compute_pending'] = True
            live_worker.submit((kind, data, epoch), lane=lane)

    def on_live_snapshot(msg):
        if live_worker is not None:
            _submit_live_job('snapshot', msg.data, 'snapshot')
            return
        _process_snapshot(msg)

    def on_live_observation(msg):
        if live_worker is not None:
            _submit_live_job('observe', msg.data, 'live')
            return
        _process_observation(msg)

    rospy.Subscriber(pose_topic, PoseStamped, on_pose, queue_size=20)
    rospy.Subscriber(localization_topic, Bool, on_localization, queue_size=5)
    if sim_boxes:
        from std_msgs.msg import Header
    else:
        rospy.Subscriber(cloud_topic, PointCloud2, on_cloud, queue_size=2)
    if sim_boxes or traversability_view is None or robot:
        rospy.Subscriber('/nav/local/obstacles', String, on_boxes, queue_size=1)
    if atomic is not None:
        rospy.Subscriber(global_path_topic + '_task', String, on_atomic, callback_args='path', queue_size=5)
        rospy.Subscriber(goal_task_topic, String, on_atomic, callback_args='task', queue_size=5)
    rospy.Subscriber(global_path_topic, Path, on_global_path, queue_size=2)
    if not route_robot:
        rospy.Subscriber(goal_topic, PoseStamped, on_goal, queue_size=5)
    rospy.Subscriber(scan_cmd_topic, BoundCommand, on_scan_cmd, queue_size=4)
    rospy.Subscriber(arrived_topic, Bool, on_arrived, queue_size=5)
    rospy.Subscriber(cancel_topic, String, on_cancel, queue_size=5)
    rospy.Subscriber(bspline_topic, BoundSpline, on_bspline, queue_size=4)
    rospy.Subscriber(map_topic, String, on_map, queue_size=1)
    if route_mode:
        rospy.Subscriber(route_topic, String, on_route, queue_size=5)
        rospy.Subscriber(goal_task_topic, String, on_goal_task, queue_size=5)
    if require_live:
        observation_topic = str(rospy.get_param('~live_observation_topic',
                                                '/nav/local/terrain_observation'))
        snapshot_topic = str(rospy.get_param(
            '~live_snapshot_topic', live_module.snapshot_topic_for(observation_topic)))
        rospy.Subscriber(snapshot_topic, String, on_live_snapshot, queue_size=1)
        rospy.Subscriber(observation_topic, String, on_live_observation, queue_size=1)
    threading.Thread(target=cloud_loop, daemon=True).start()
    rospy.loginfo('scan_local_bridge up: frame=%s pose=%s cloud=%s', frame, pose_topic, cloud_topic)
    rospy.spin()


if __name__ == '__main__':
    main()
