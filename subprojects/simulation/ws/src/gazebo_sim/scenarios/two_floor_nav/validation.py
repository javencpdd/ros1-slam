"""Scene-specific observation checks, separate from the planner and old gates."""
import bisect
import hashlib
import json
import math
from pathlib import Path

import scene
import navigation_geometry


class ValidationError(ValueError):
    pass


# Local replanning may deviate modestly from a global polyline while moving
# around cells and support boundaries. Keep separate bounds for the predicted
# local horizon and the actually observed carrier motion. Across r6, maxima are
# 0.521 m for SCAN's predicted B-spline and 0.283 m for observed carrier motion.
LOCAL_PLAN_ROUTE_CORRIDOR_M = .60
OBSERVED_ROUTE_CORRIDOR_M = .35


def require(value, message):
    if not value:
        raise ValidationError(message)


def finite(value):
    if isinstance(value, bool) or value is None or isinstance(value, str):
        return True
    if isinstance(value, (int, float)):
        return math.isfinite(value)
    if isinstance(value, list):
        return all(finite(item) for item in value)
    if isinstance(value, dict):
        return all(isinstance(k, str) and finite(v) for k, v in value.items())
    return False


def xyz(value):
    require(isinstance(value, (list, tuple)) and len(value) >= 3, 'missing xyz')
    require(all(type(v) in (int, float) and math.isfinite(v) for v in value[:3]), 'invalid xyz')
    return tuple(value[:3])


def distance(a, b):
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a[:3], b[:3])))


def route_deviation(points, routes):
    """Maximum 3D distance to any segment in the accepted global path set."""
    segments_ = [(a, b) for route in routes for a, b in segments(route)]
    require(segments_, 'global route has no segments')
    maximum = 0.0
    for point in points:
        closest = math.inf
        for a, b in segments_:
            delta = [b[i] - a[i] for i in range(3)]
            denom = sum(v * v for v in delta)
            t = 0.0 if denom <= 1e-18 else max(0.0, min(1.0,
                sum((point[i] - a[i]) * delta[i] for i in range(3)) / denom))
            projected = [a[i] + t * delta[i] for i in range(3)]
            closest = min(closest, distance(point, projected))
        maximum = max(maximum, closest)
    return maximum


def intersects(a, b, lo, hi):
    """Strict-volume intersection of the complete segment; tangent contact allowed."""
    near, far = 0., 1.
    for i in range(3):
        lower, upper = lo[i] + 1e-7, hi[i] - 1e-7
        delta = b[i] - a[i]
        if abs(delta) < 1e-12:
            if not lower <= a[i] <= upper:
                return False
        else:
            p, q = sorted(((lower - a[i]) / delta, (upper - a[i]) / delta))
            near, far = max(near, p), min(far, q)
            if near > far:
                return False
    return near <= far


def segments(points):
    if len(points) == 1:
        return [(points[0], points[0])]
    return list(zip(points, points[1:]))


def collision_free(points, geometry):
    """Check actual carrier visual sweep AND declared planner body vs obstacles.

    This checks geometry only. The carrier has no collision body or feet.
    Support transfers remain the current kinematic step approximation.
    """
    half = [.225, .15, .1]
    supports = {'ground_floor', 'upper_floor'} | {'step%02d' % i for i in range(1, scene.STEP_COUNT + 1)}
    for a, b in segments(points):
        for box in geometry['boxes']:
            lo = [box['min'][i] - half[i] for i in range(3)]
            hi = [box['max'][i] + half[i] for i in range(3)]
            visual_a, visual_b = list(a[:3]), list(b[:3])
            visual_a[2] += .30; visual_b[2] += .30
            require(not intersects(visual_a, visual_b, lo, hi), 'carrier visual intersects ' + box['name'])
            if box['name'] not in supports:
                pad = scene.RADIUS + scene.CLEARANCE
                lo = [box['min'][0] - pad, box['min'][1] - pad, box['min'][2] - scene.HEIGHT]
                hi = list(box['max'])
                hi[0] += pad; hi[1] += pad
                require(not intersects(a, b, lo, hi), 'planning envelope intersects ' + box['name'])


def level_visits(points):
    return {i for i in range(scene.STEP_COUNT + 1)
            if any(abs(p[2] - scene.STEP_RISE * i) <= .045 for p in points)}


def _timed_trajectory(payload):
    planned = payload.get('trajectory')
    require(isinstance(planned, list) and len(planned) >= 2, 'local trajectory points missing')
    stamps = []
    points = []
    for point in planned:
        require(isinstance(point, (list, tuple)) and len(point) >= 4,
                'local trajectory timestamps missing')
        points.append(xyz(point))
        stamp = point[3]
        require(type(stamp) in (int, float) and math.isfinite(stamp),
                'local trajectory timestamp invalid')
        stamps.append(stamp)
    require(all(b >= a for a, b in zip(stamps, stamps[1:])),
            'local trajectory timestamps reversed')
    require(stamps[-1] > stamps[0], 'local trajectory timestamps do not advance')
    return points


def _validate_bspline_trajectory(payload, check_path, start, goal):
    require(payload.get('trajectory_kind') == 'actual_bspline',
            'local trajectory is not an actual B-spline')
    control = payload.get('control_points')
    require(isinstance(control, list) and len(control) >= 2,
            'B-spline control points missing')
    for point in control:
        require(isinstance(point, (list, tuple)) and len(point) >= 3,
                'B-spline control point malformed')
        xyz(point)
    order = payload.get('order')
    require(type(order) is int and order >= 1, 'B-spline order invalid')
    knots = payload.get('knots')
    require(isinstance(knots, list) and len(knots) == len(control) + order + 1,
            'B-spline knots mismatch')
    require(all(type(k) in (int, float) and math.isfinite(k) for k in knots),
            'B-spline knots invalid')
    require(all(b >= a for a, b in zip(knots, knots[1:])),
            'B-spline knots not monotonic')
    start_time = payload.get('start_time')
    duration = payload.get('duration')
    require(type(start_time) in (int, float) and math.isfinite(start_time),
            'B-spline start time missing')
    require(type(duration) in (int, float) and math.isfinite(duration) and duration > 0,
            'B-spline duration invalid')
    require(payload.get('traj_id') is not None, 'B-spline traj_id missing')
    identity = payload.get('route_identity') or payload.get('identity')
    require(isinstance(identity, dict) and identity, 'route identity missing')
    for key in ('request_id', 'task_id', 'map_id', 'map_version', 'goal_seq',
                'capability_version'):
        require(key in identity, 'route identity missing ' + key)
    reference = payload.get('reference_path')
    require(isinstance(reference, list) and len(reference) >= 2,
            'reference path missing')
    reference_points = [xyz(point) for point in reference]
    check_path(reference_points)
    require(distance(reference_points[0], start) <= .4
            and distance(reference_points[-1], goal) <= .4,
            'reference path endpoints')
    tracking = payload.get('tracking_error_m')
    require(type(tracking) in (int, float) and math.isfinite(tracking) and tracking >= 0,
            'tracking error invalid')
    limit = payload.get('tracking_error_limit_m', .35)
    require(type(limit) in (int, float) and math.isfinite(limit) and limit > 0,
            'tracking error limit invalid')
    require(tracking <= limit + 1e-6, 'tracking error exceeds limit')
    gate = payload.get('safety_gate_reason')
    require(isinstance(gate, str) and gate, 'safety gate reason missing')
    require(not gate.startswith('E_'), 'safety gate rejected recorded trajectory')


def _validate_local_native_trajectory(payload):
    require(payload.get('trajectory_kind') in (None, ''),
            'unknown local trajectory kind')
    require(type(payload.get('created_at')) in (int, float)
            and math.isfinite(payload['created_at']),
            'local trajectory lacks actual planner created_at')
    require(type(payload.get('valid_until')) in (int, float)
            and math.isfinite(payload['valid_until']),
            'local trajectory lacks actual planner valid_until')
    require(isinstance(payload.get('map_id'), str) and payload['map_id'],
            'local trajectory map_id missing')


def _trace_map_path(raw_path):
    """Resolve a trace map path both inside and outside the x86 container."""
    text = str(raw_path or '')
    if not text:
        return None
    path = Path(text)
    candidates = [path]
    if text.startswith('/opt/ros1-slam/'):
        candidates.insert(0, scene.ROOT / text[len('/opt/ros1-slam/'):])
    elif not path.is_absolute():
        candidates.insert(0, scene.ROOT / path)
    return next((candidate for candidate in candidates if candidate.is_file()), None)


def _validate_map_identity(identity, declared_id, declared_version, source):
    version = identity.get('map_version') if isinstance(identity, dict) else None
    try:
        version = int(version)
    except (TypeError, ValueError):
        version = -1
    require(isinstance(identity, dict) and identity.get('map_id') == declared_id
            and version == declared_version,
            '%s map identity disagrees with trace declaration' % source)


def validate_trace_map(metadata, app_result, task):
    """Bind the trace to an actual map asset, resolving archived /opt paths."""
    scene_map = scene.scene_map()
    scene_bytes = scene.json_bytes(scene_map)
    scene_sha = hashlib.sha256(scene_bytes).hexdigest()
    declared = app_result.get('map')
    require(declared is None or isinstance(declared, dict),
            'trace map declaration malformed')
    declared = declared or {}

    if declared:
        declared_id = declared.get('id')
        require(isinstance(declared_id, str) and declared_id,
                'trace map identity missing')
        try:
            declared_version = int(declared.get('version', -1))
        except (TypeError, ValueError):
            declared_version = -1
        require(declared_version >= 0, 'trace map version invalid')
        map_path = _trace_map_path(declared.get('path'))
        if map_path is not None:
            try:
                map_bytes = map_path.read_bytes()
                map_value = json.loads(map_bytes.decode('utf-8'))
            except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
                raise ValidationError('trace map asset is unreadable: %s' % error)
        elif (declared_id == scene_map.get('map_id')
              and declared_version == int(scene_map.get('map_version', -1))
              and declared.get('sha256') == scene_sha
              and metadata.get('map_sha256') == scene_sha):
            # Historical/synthetic evidence may carry a container-only path or
            # no path at all. Only accept that fallback when the declaration
            # proves it names the committed scene map byte-for-byte.
            map_bytes, map_value = scene_bytes, scene_map
        else:
            raise ValidationError('trace map asset path missing')
        map_sha = hashlib.sha256(map_bytes).hexdigest()
        require(declared.get('sha256') == map_sha and metadata.get('map_sha256') == map_sha,
                'trace map hash does not match the loaded map asset')
        require(isinstance(map_value, dict) and map_value.get('map_id') == declared_id
                and str(map_value.get('map_version')) == str(declared_version),
                'loaded map identity disagrees with trace declaration')
        require(metadata.get('map_id') == declared_id,
                'trace metadata map identity disagrees with declaration')
        if task is not None:
            _validate_map_identity(task.get('map'), declared_id,
                                   declared_version, 'task')
        resolved_map = (app_result.get('task_resolved') or {}).get('map')
        if resolved_map is not None:
            _validate_map_identity(resolved_map, declared_id,
                                   declared_version, 'resolved task')
        return map_value, map_path

    # Synthetic fixtures predate app_result.map. Keep their explicit scene-map
    # hash binding while still requiring the task to name the same map.
    require(metadata.get('map_sha256') == scene_sha,
            'trace map does not match declared scene')
    if 'map_id' in metadata:
        require(metadata.get('map_id') == scene_map.get('map_id'),
                'trace metadata map identity disagrees with scene map')
    if task is not None:
        _validate_map_identity(task.get('map'), scene_map.get('map_id'),
                               int(scene_map.get('map_version', -1)), 'task')
    resolved_map = (app_result.get('task_resolved') or {}).get('map')
    if resolved_map is not None:
        _validate_map_identity(resolved_map, scene_map.get('map_id'),
                               int(scene_map.get('map_version', -1)), 'resolved task')
    return scene_map, None


def _scan_support_path(path, reference):
    """SCAN samples describe the body. Check the footprint on the bound support layer.

    The raw 3D curve separately passes the corridor, collision and spline checks.
    Preserve XY exactly, including any detour over unknown or obstructed cells.
    """
    result = []
    for x, y, z in path:
        nearest = min(reference, key=lambda p: math.hypot(x - p[0], y - p[1]))
        floor = nearest[2]
        require(floor - .10 <= z <= floor + scene.HEIGHT + .10,
                'SCAN body outside support height envelope')
        result.append((x, y, floor))
    return result


def validate_generated_map_constraints(map_value, series):
    """Independently sweep observed/planned motion against generated map v3."""
    resolution = float(map_value.get('resolution') or 0.0)
    require(resolution > 0.0, 'generated map resolution invalid')
    surfaces = []
    for surface in map_value.get('surfaces') or []:
        if surface.get('traversability') != 'supported':
            continue
        cells = navigation_geometry.surface_cells(surface)
        require(cells is not None, 'generated map support surface lacks measured cells')
        surfaces.append((float(surface.get('z_reference', 0.0)), cells))
    require(surfaces, 'generated map has no supported surfaces')
    obstacles = map_value.get('obstacles') or []
    radius = scene.RADIUS + scene.CLEARANCE
    height = scene.HEIGHT
    support_samples = 0
    obstacle_segments = 0

    def support_at(point):
        cell = (navigation_geometry.cell_snap(point[0], resolution),
                navigation_geometry.cell_snap(point[1], resolution))
        return any(abs(point[2] - z_reference) <= .06 and cell in cells
                   for z_reference, cells in surfaces)

    for label, points in series:
        for point in points:
            point = xyz(point)
            require(support_at(point),
                    'generated map support/unknown violation in %s at %s' % (label, point))
            support_samples += 1
        for a, b in segments(points):
            obstacle_segments += 1
            for obstacle in obstacles:
                lo = [obstacle['min'][0] - radius, obstacle['min'][1] - radius,
                      obstacle['min'][2] - height]
                hi = [obstacle['max'][0] + radius, obstacle['max'][1] + radius,
                      obstacle['max'][2] - 1e-9]
                require(not intersects(xyz(a), xyz(b), lo, hi),
                        'generated map obstacle intersects %s at %s' % (label, obstacle.get('obstacle_id')))
    return {'support_samples': support_samples, 'obstacle_segments': obstacle_segments}


def validate_local_route_identity(map_value, mission_goals, grouped):
    """Bind every local trajectory to one contemporaneous route_id."""
    records = []
    for event in grouped.get('local_route', []):
        value = event['payload']
        require(isinstance(value, dict), 'local route payload malformed')
        identity = value.get('identity') or {}
        mapping = value.get('map') or {}
        route_id = value.get('route_id')
        require(isinstance(route_id, str) and route_id, 'local route identity missing')
        require(mapping.get('map_id') == map_value.get('map_id')
                and int(mapping.get('map_version', -1)) == int(map_value.get('map_version', -2)),
                'local route map identity mismatch')
        require(value.get('frame') == 'map', 'local route frame mismatch')
        validity = value.get('validity') or {}
        valid_from = validity.get('valid_from')
        valid_until = validity.get('valid_until')
        require(all(type(value_) in (int, float) and math.isfinite(value_)
                    for value_ in (valid_from, valid_until)) and valid_from < valid_until,
                'local route validity invalid')
        points = []
        for point in value.get('path') or []:
            require(isinstance(point, dict), 'local route point malformed')
            points.append(xyz(point.get('xyz')))
        require(len(points) >= 2, 'local route has too few points')
        try:
            goal_seq = int(identity.get('goal_seq', 0))
        except (TypeError, ValueError):
            goal_seq = 0
        records.append({'event': event, 'route_id': route_id, 'goal_seq': goal_seq,
                        'valid_from': float(valid_from), 'valid_until': float(valid_until),
                        'points': points})
    records.sort(key=lambda item: (item['valid_from'], item['event']['wall_monotonic']))
    require(len({item['route_id'] for item in records}) >= len(mission_goals),
            'local routes do not cover ordered mission goals')
    require({item['goal_seq'] for item in records}.issuperset(
                set(range(1, len(mission_goals) + 1))),
            'local route goal identities do not cover ordered mission goals')
    bindings = []
    for event in grouped['local_trajectory']:
        payload = event['payload']
        scan = payload.get('trajectory_kind') == 'actual_bspline'
        created_at = float(payload['start_time'] if scan else payload['created_at'])
        candidates = [item for item in records
                      if item['valid_from'] - .05 <= created_at < item['valid_until']
                      and item['event']['wall_monotonic'] <= event['wall_monotonic'] + .50]
        require(candidates, 'local trajectory lacks a contemporaneous route identity')
        selected = max(candidates, key=lambda item: item['valid_from'])
        if scan:
            route = selected['event']['payload']
            require(payload.get('route_id') == selected['route_id']
                    and payload.get('route_identity') == route.get('identity'),
                    'SCAN trajectory bound to wrong local route')
            require([xyz(p) for p in payload['reference_path']] == selected['points'],
                    'SCAN reference differs from bound route')
        planned = _timed_trajectory(payload)
        deviation = route_deviation(planned, [selected['points']])
        require(deviation <= LOCAL_PLAN_ROUTE_CORRIDOR_M,
                'local trajectory left its bound route %s corridor (%.3f m > %.3f m)' %
                (selected['route_id'], deviation, LOCAL_PLAN_ROUTE_CORRIDOR_M))
        bindings.append({'route_id': selected['route_id'], 'goal_seq': selected['goal_seq'],
                         'deviation_m': deviation})
    bound_ids = {item['route_id'] for item in bindings}
    required_ids = {item['route_id'] for item in records
                    if item['goal_seq'] in range(1, len(mission_goals) + 1)}
    require(required_ids.issubset(bound_ids), 'a mission route has no bound local trajectory')
    return bindings


def _pose_at(times, points, at):
    require(bool(times), 'global route start lacks contemporaneous pose')
    index = bisect.bisect_left(times, at)
    candidates = [i for i in (index - 1, index) if 0 <= i < len(times)]
    nearest = min(candidates, key=lambda i: abs(times[i] - at))
    require(abs(times[nearest] - at) <= .50,
            'global route start lacks contemporaneous pose')
    return points[nearest]


def validate_ordered_arrivals(goals, path_events, pose_times, points):
    """A later lap must neither supply nor steal a previous leg's closest pose."""
    cursor = 1
    for index, item in enumerate(goals, 1):
        start = path_events[index - 1]['wall_monotonic']
        end = path_events[index]['wall_monotonic'] if index < len(goals) else math.inf
        cursor = max(cursor, bisect.bisect_left(pose_times, start))
        limit = bisect.bisect_left(pose_times, end)
        target = xyz(item['xyz'])
        tolerance = float((item.get('tolerance') or {}).get('position_m', .20))
        require(any(distance(points[i], target) <= tolerance + 1e-6
                    for i in range(cursor, limit)),
                'ordered mission goal %d was not observed within tolerance' % index)
        cursor = limit


def validate_trace(value, case, app_result, interactive=False, task=None, custom=False,
                   traversability_view=None, route_identity=False):
    require(case in scene.CASES, 'unknown scene case')
    require(isinstance(value, dict) and value.get('schema') == 'navigation_app_trace/v1', 'trace schema')
    require(value.get('capture_ok') is True and value.get('overflow') is False and value.get('errors') == [],
            'capture failed/overflow/error')
    require(finite(value), 'trace has nonfinite/unsupported data')
    meta = value.get('metadata', {})
    require(meta.get('backend') == 'gazebo' and meta.get('execution_mode') == 'simulation', 'wrong execution domain')
    require(meta.get('model_name') == 'app_carrier', 'wrong carrier')
    map_value, map_path = validate_trace_map(meta, app_result, task)
    task = task or scene.task(case)
    require(not app_result.get('error') and not app_result.get('stop_error') and not app_result.get('trace_error'),
            'runtime/cleanup/capture error')
    require(app_result.get('checks', {}).get('assembly_ready') is True, 'assembly was not ready')
    events = value.get('events')
    require(isinstance(events, list) and events, 'empty events')
    grouped = {}
    for e in events:
        require(isinstance(e, dict) and set(e) == {'kind', 'payload', 'ros_time', 'wall_monotonic'}, 'event structure')
        require(type(e['wall_monotonic']) in (int, float) and type(e['ros_time']) in (int, float), 'event clocks')
        require(isinstance(e['payload'], dict), 'event payload')
        grouped.setdefault(e['kind'], []).append(e)
    for kind in ('pose', 'command', 'gazebo_model', 'global_status'):
        require(grouped.get(kind), 'missing ' + kind)
    poses = sorted(grouped['pose'], key=lambda e: e['wall_monotonic'])
    commands = sorted(grouped['command'], key=lambda e: e['wall_monotonic'])
    models = [e for e in grouped['gazebo_model'] if e['payload'].get('present') is True]
    models.sort(key=lambda e: e['wall_monotonic'])
    require(len(poses) >= 20 and len(models) >= 20 and len(commands) >= 5, 'insufficient process samples')
    for e in poses:
        require(e['payload'].get('frame') == 'map', 'pose frame mismatch')
        require(type(e['payload'].get('stamp')) in (int, float) and
                math.isfinite(e['payload']['stamp']) and e['payload']['stamp'] >= 0,
                'pose source stamp must be finite real seconds')
        xyz(e['payload'].get('xyz'))
    require(poses[-1]['payload']['stamp'] > poses[0]['payload']['stamp'], 'pose source clock did not advance')
    model_gap = max((b['wall_monotonic'] - a['wall_monotonic'] for a, b in zip(models, models[1:])), default=0.)
    require(model_gap <= .25 and models[0]['wall_monotonic'] <= poses[0]['wall_monotonic'] + .15
            and models[-1]['wall_monotonic'] >= poses[-1]['wall_monotonic'] - .15,
            'Gazebo model observations do not cover the complete pose interval')
    for e in models:
        require(e['payload'].get('model') == 'app_carrier', 'model identity mismatch')
        xyz(e['payload'].get('xyz'))
    for previous, current in zip(poses, poses[1:]):
        dt = current['wall_monotonic'] - previous['wall_monotonic']
        require(current['payload'].get('stamp', -1) >= previous['payload'].get('stamp', 0), 'source time reversed')
        prev_xyz = xyz(previous['payload']['xyz'])
        cur_xyz = xyz(current['payload']['xyz'])
        horizontal = math.hypot(cur_xyz[0] - prev_xyz[0], cur_xyz[1] - prev_xyz[1])
        require(horizontal <= .8 * dt + .08,
                'pose jumped beyond velocity integration/snap allowance')
        require(abs(cur_xyz[2] - prev_xyz[2]) <= .8 * dt + scene.STEP_RISE + .02,
                'pose jumped beyond velocity integration/snap allowance')
    mission_goals = task.get('goals') or [task['goal']]
    start, goal = task['start']['xyz'], mission_goals[-1]['xyz']
    points = [xyz(e['payload']['xyz']) for e in poses]
    require(distance(points[0], start) <= .30, 'capture missed task start')
    # Compare observations from two topics against a common wall-time neighbourhood.
    model_times = [e['wall_monotonic'] for e in models]
    paired, mismatch = 0, 0
    for e in poses:
        at = e['wall_monotonic']; index = bisect.bisect_left(model_times, at)
        candidates = models[max(0, index - 1):min(len(models), index + 1)]
        if not candidates:
            continue
        model = min(candidates, key=lambda x: abs(x['wall_monotonic'] - at))
        dt = abs(model['wall_monotonic'] - at)
        if dt > .25:
            continue
        observed = list(xyz(model['payload']['xyz'])); observed[2] -= .30
        mismatch += distance(observed, xyz(e['payload']['xyz'])) > .8 * dt + scene.STEP_RISE + .02
        paired += 1
    require(paired >= 20 and paired >= .95 * len(poses) and mismatch == 0,
            'Gazebo/ROS pose mismatch or insufficient whole-run pairing coverage')
    # The carrier integrates the latest received linear command against a
    # monotonic wall clock (with its existing .5 s stale cutoff), not ROS time.
    # Source pose stamps and event ros_time may belong to different clocks.
    for e in commands:
        xyz(e['payload'].get('linear')); xyz(e['payload'].get('angular'))
    nonzero = [e for e in commands if any(abs(v) > 1e-6 for name in ('linear', 'angular')
                                         for v in xyz(e['payload'][name]))]
    pose_gap = max((b['wall_monotonic'] - a['wall_monotonic'] for a, b in zip(poses, poses[1:])), default=0.)
    command_gap = max((b['wall_monotonic'] - a['wall_monotonic'] for a, b in zip(commands, commands[1:])), default=0.)
    require(pose_gap <= .25 and command_gap <= .25, 'observation gap exceeds .25 s')
    require(commands[0]['wall_monotonic'] <= poses[0]['wall_monotonic'] + .15 and
            commands[-1]['wall_monotonic'] >= poses[-1]['wall_monotonic'] - .15,
            'commands do not cover the pose observation interval')
    command_times = [e['wall_monotonic'] for e in commands]
    prefix = [[0., 0., 0.]]
    for i, e in enumerate(commands[:-1]):
        dt = min(.5, max(0., command_times[i + 1] - command_times[i]))
        prefix.append([prefix[-1][axis] + xyz(e['payload']['linear'])[axis] * dt for axis in range(3)])
    def integral(at):
        i = bisect.bisect_right(command_times, at) - 1
        if i < 0:
            return [0., 0., 0.]
        dt = min(.5, max(0., at - command_times[i]))
        return [prefix[i][axis] + xyz(commands[i]['payload']['linear'])[axis] * dt for axis in range(3)]
    origin_integral = integral(poses[0]['wall_monotonic'])
    max_xy_error, max_z_error = 0., 0.
    for e, observed in zip(poses, points):
        total = integral(e['wall_monotonic'])
        predicted = [points[0][i] + total[i] - origin_integral[i] for i in range(3)]
        max_xy_error = max(max_xy_error, math.hypot(predicted[0] - observed[0], predicted[1] - observed[1]))
        max_z_error = max(max_z_error, abs(predicted[2] - observed[2]))
    require(max_xy_error <= .15, 'linear command integral does not explain observed XY motion')
    # The kinematic carrier snaps vertically to the declared stair treads: up to
    # STEP_COUNT transfers, each bounded by STEP_RISE (11 cm in this scene).
    require(max_z_error <= scene.STEP_RISE * scene.STEP_COUNT + .05,
            'linear command integral does not explain observed Z motion')
    if interactive:
        return {'ok': True, 'scope': 'interactive capture integrity only; no task arrival acceptance',
                'pose_samples': len(poses), 'gazebo_samples': len(models), 'paired': paired,
                'command_integral_max_xy_error_m': max_xy_error, 'command_integral_max_z_error_m': max_z_error}
    geometry = scene.geometry()
    pad = scene.RADIUS + scene.CLEARANCE
    if traversability_view is not None:
        from navigation_traversability import map_v1
        view_index = map_v1.verify_view_for_map(traversability_view, map_value)
        pad = max(pad, map_v1.horizontal_envelope(traversability_view).obstacle_radius_m)

    def check_path(path):
        collision_free(path, geometry)
        if traversability_view is not None:
            map_v1.verify_static_obstacle_path(traversability_view, map_value, path,
                                              map_value['resolution'], radius=pad,
                                              view_index=view_index)

    require(app_result.get('ok') is True, 'app did not report successful arrival')
    require(nonzero, 'no nonzero command during positive case')
    require(all(abs(v) <= 1e-6 for name in ('linear', 'angular')
                for v in xyz(commands[-1]['payload'].get(name))), 'last command was not zero')
    require(not any(abs(v) > 1e-6 for e in commands for v in xyz(e['payload']['angular'])),
            'fixed-heading carrier received unsupported angular commands')
    if len(mission_goals) > 1:
        progress = app_result.get('mission_progress') or {}
        require(progress.get('total') == len(mission_goals)
                and progress.get('reached_indices') == list(range(1, len(mission_goals) + 1)),
                'BT did not report every ordered mission goal reached')
        bt_status = progress.get('bt_status') or {}
        require(bt_status.get('goal_index') == len(mission_goals)
                and bt_status.get('goals_total') == len(mission_goals)
                and bt_status.get('outcome') == 'reached'
                and bt_status.get('outcome_seq') == bt_status.get('current_seq')
                and bt_status.get('queue_depth') == 0
                and bt_status.get('leg_active') is False,
                'BT terminal status is not the final mission arrival')
    final_tolerance = float((mission_goals[-1].get('tolerance') or {}).get('position_m', .20))
    require(distance(points[-1], goal) <= final_tolerance + 1e-6
            and abs(points[-1][2] - goal[2]) <= .03, 'actual pose did not reach task goal')
    require(grouped.get('local_trajectory') and grouped.get('local_status'), 'missing local planning process')
    path_events = grouped.get('global_path', [])
    require(path_events, 'missing complete global path')
    require(all(e['payload'].get('points') for e in path_events),
            'global path has no points')
    require(all(b['wall_monotonic'] >= a['wall_monotonic']
                for a, b in zip(path_events, path_events[1:])),
            'global routes are out of publication order')
    paths = [e['payload'] for e in path_events]
    routes = []
    for path in paths:
        require(path.get('frame') == 'map', 'global path frame')
        route = [xyz(p) for p in path['points']]
        require(len(route) >= 2, 'global route needs at least two points')
        routes.append(route)

    if len(mission_goals) > 1:
        require(len(routes) >= len(mission_goals),
                'global route count does not cover ordered mission goals')
        route_keys = [tuple(tuple(round(v, 6) for v in point) for point in route)
                      for route in routes]
        require(len(route_keys) == len(set(route_keys)),
                'duplicate global route in mission trace')
        pose_points = points
        pose_times = [e['wall_monotonic'] for e in poses]
        validate_ordered_arrivals(mission_goals, path_events, pose_times, pose_points)
        for index, (route, path_event, mission_goal) in enumerate(
                zip(routes, path_events, mission_goals), 1):
            route_pose = _pose_at(pose_times, pose_points, path_event['wall_monotonic'])
            require(distance(route[-1], xyz(mission_goal['xyz'])) <= .4,
                    'global route %d does not target ordered mission goal' % index)
            require(distance(route[0], route_pose) <= .4,
                    'global route %d start does not match contemporaneous pose' % index)
        for index, (route, path_event) in enumerate(
                zip(routes[len(mission_goals):], path_events[len(mission_goals):]),
                len(mission_goals) + 1):
            route_pose = _pose_at(pose_times, pose_points, path_event['wall_monotonic'])
            require(distance(route[0], route_pose) <= .4,
                    'global route %d start does not match contemporaneous pose' % index)
            require(any(distance(route[-1], xyz(item['xyz'])) <= .4
                        for item in mission_goals),
                    'extra global route %d does not target a mission goal' % index)
    else:
        for route in routes:
            require(distance(route[0], start) <= .4 and distance(route[-1], goal) <= .4,
                    'global path endpoints')

    for route in routes:
        check_path(route)
        if not custom and case in ('upstairs', 'downstairs'):
            require(level_visits(route) == set(range(scene.STEP_COUNT + 1)), 'global path skipped a stair level')
    for event in grouped['local_trajectory']:
        payload = event['payload']
        planned = _timed_trajectory(payload)
        deviation = route_deviation(planned, routes)
        require(deviation <= LOCAL_PLAN_ROUTE_CORRIDOR_M,
                'local trajectory left global route corridor (%.3f m > %.3f m)' %
                (deviation, LOCAL_PLAN_ROUTE_CORRIDOR_M))
        if payload.get('trajectory_kind') == 'actual_bspline':
            leg_start, leg_goal = start, goal
            if len(mission_goals) > 1:
                seq = (payload.get('route_identity') or {}).get('goal_seq')
                require(type(seq) is int and 1 <= seq <= len(mission_goals),
                        'SCAN trajectory has no ordered mission goal')
                leg_start = routes[seq - 1][0]
                leg_goal = xyz(mission_goals[seq - 1]['xyz'])
            _validate_bspline_trajectory(payload, check_path, leg_start, leg_goal)
        else:
            _validate_local_native_trajectory(payload)
        check_path(planned)
    max_route_deviation_m = route_deviation(points, routes)
    require(max_route_deviation_m <= OBSERVED_ROUTE_CORRIDOR_M,
            'observed execution left global route corridor (%.3f m > %.3f m)' %
            (max_route_deviation_m, OBSERVED_ROUTE_CORRIDOR_M))
    max_local_plan_deviation_m = max(
        route_deviation(_timed_trajectory(event['payload']), routes)
        for event in grouped['local_trajectory'])
    check_path(points)
    observed_model_points = []
    for e in models:
        p = list(xyz(e['payload']['xyz'])); p[2] -= .30; observed_model_points.append(p)
    check_path(observed_model_points)
    generated_map_result = None
    route_bindings = []
    if route_identity:
        route_bindings = validate_local_route_identity(map_value, mission_goals, grouped)
        local_paths = []
        for event in grouped['local_trajectory']:
            payload = event['payload']
            path = _timed_trajectory(payload)
            if payload.get('trajectory_kind') == 'actual_bspline':
                path = _scan_support_path(path, payload['reference_path'])
            local_paths.append(path)
        generated_map_result = validate_generated_map_constraints(
            map_value,
            [('pose', points), ('gazebo_model', observed_model_points)]
            + [('global_route_%d' % index, route) for index, route in enumerate(routes, 1)]
            + [('local_plan_%d' % index, path) for index, path in enumerate(local_paths, 1)])
    if not custom and case in ('upstairs', 'downstairs'):
        require(level_visits(points) == set(range(scene.STEP_COUNT + 1)), 'execution did not visit every stair height')
    if not custom and case == 'upper_detour':
        require(max(abs(p[1] + 3) for p in points) >= .70, 'execution did not route around the declared box')
    return {'ok': True, 'scope': 'declared-map Gazebo kinematic planning; no physical gait',
            'pose_samples': len(poses), 'gazebo_samples': len(models), 'command_samples': len(commands),
            'obstacle_radius_m': pad, 'paired': paired, 'global_paths': len(paths), 'local_plans': len(grouped['local_trajectory']),
            'trace_map_path': str(map_path) if map_path is not None else None,
            'command_integral_max_xy_error_m': max_xy_error, 'command_integral_max_z_error_m': max_z_error,
            'max_pose_gap_s': pose_gap, 'max_command_gap_s': command_gap, 'max_model_gap_s': model_gap,
            'visited_height_levels': sorted(level_visits(points)), 'four_foot_physics': 'NOT_TESTED',
            'global_corridor_following': 'ESTABLISHED: observed execution <= %.2f m and local plan horizon <= %.2f m from global route' %
                (OBSERVED_ROUTE_CORRIDOR_M, LOCAL_PLAN_ROUTE_CORRIDOR_M),
            'max_global_route_deviation_m': max_route_deviation_m,
            'max_local_plan_route_deviation_m': max_local_plan_deviation_m,
            'local_route_bindings': len(route_bindings),
            'max_bound_local_route_deviation_m': (
                max(item['deviation_m'] for item in route_bindings) if route_bindings else None),
            'generated_map_constraints': generated_map_result}
