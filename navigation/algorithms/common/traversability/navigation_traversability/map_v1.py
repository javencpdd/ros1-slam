"""Static simulation traversability_map/v1 contract and offline compiler.

This module is pure Python (no ROS).  The capability values come only from the
robot.v2 profile; the simulation policy references that profile and supplies
conditions, never duplicate capability limits.  All artefacts are immutable
derived views and never grant motion.
"""
import copy
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import NamedTuple

try:
    from navigation_geometry import decode_cells, surface_cells
except ModuleNotFoundError:
    _NAV = next((p / 'navigation' for p in Path(__file__).resolve().parents
                 if (p / 'navigation' / 'algorithms').is_dir()), None)
    if _NAV is not None:
        sys.path.insert(0, str(_NAV / 'algorithms/common/geometry'))
    from navigation_geometry import decode_cells, surface_cells

SCHEMA = 'traversability_map/v1'
POLICY_SCHEMA = 'simulation_capability_policy/v1'
REQUIRED_GEOMETRY = ('step_height_m', 'slope_deg', 'roughness_m',
                     'overhead_clearance_m', 'support_width_m')
CAPABILITY_FIELDS = ('max_step_height_m', 'max_slope_deg', 'max_roughness_m',
                     'min_clearance_m')


class MapError(ValueError):
    def __init__(self, code, detail):
        super().__init__('%s: %s' % (code, detail))
        self.code = code
        self.detail = detail


def canonical_bytes(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True,
                       separators=(',', ':'), allow_nan=False) + '\n').encode('utf-8')


def digest_bytes(raw):
    return hashlib.sha256(raw).hexdigest()


def digest_value(value):
    return digest_bytes(canonical_bytes(value))


def _require_mapping(value, label, code='E_TRAV_VIEW_INVALID'):
    if not isinstance(value, dict):
        raise MapError(code, '%s must be an object' % label)
    return value


def _finite(value, label, positive=False, nonnegative=False,
            code='E_TRAV_VIEW_INVALID'):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise MapError(code, '%s must be finite numeric' % label)
    number = float(value)
    if not math.isfinite(number):
        raise MapError(code, '%s must be finite numeric' % label)
    if positive and number <= 0:
        raise MapError(code, '%s must be positive' % label)
    if nonnegative and number < 0:
        raise MapError(code, '%s must be nonnegative' % label)
    return number


def load_json_file(path):
    path = Path(path)
    try:
        raw = path.read_bytes()
        return json.loads(raw.decode('utf-8')), digest_bytes(raw)
    except (OSError, ValueError) as error:
        raise MapError('E_TRAV_VIEW_MISSING', 'cannot read %s: %s' % (path, error))


def _policy_path_value(policy, key):
    item = policy.get(key) or {}
    return item.get('value'), item.get('source')


def _accept_field(field, item, policy):
    """Return whether a profile item is usable under the simulation policy."""
    if not isinstance(item, dict):
        raise MapError('E_TRAV_CAPABILITY_UNVERIFIED', '%s missing in profile' % field)
    level = item.get('level')
    use = item.get('composition_use')
    accepted = policy.get('accept_declared_fields') or []
    if use == 'prohibited':
        # tested+prohibited is never usable, even under a simulation policy.
        if level != 'declared' or field not in accepted:
            raise MapError('E_TRAV_CAPABILITY_UNVERIFIED',
                           '%s is %s/%s; prohibited values cannot be used' %
                           (field, level, use))
        return 'simulation-declared'
    if level == 'tested' and use == 'allowed' and item.get('report'):
        return 'tested-allowed'
    raise MapError('E_TRAV_CAPABILITY_UNVERIFIED',
                   '%s is %s/%s without accepted evidence' % (field, level, use))


def resolve_capability(profile_path, policy_path, scenario=None,
                       execution_domain='simulation', target='x86_sim'):
    profile, profile_sha = load_json_file(profile_path)
    policy, policy_sha = load_json_file(policy_path)
    _require_mapping(profile, 'profile')
    _require_mapping(policy, 'policy')
    if profile.get('schema_version') != 2:
        raise MapError('E_TRAV_PROFILE_INVALID', 'robot.v2 profile required')
    if policy.get('schema') != POLICY_SCHEMA:
        raise MapError('E_TRAV_POLICY_MISMATCH', 'policy schema mismatch')
    if policy.get('grants_motion') is not False:
        raise MapError('E_TRAV_POLICY_MISMATCH', 'policy must not grant motion')
    if policy.get('real_robot') != 'prohibited':
        raise MapError('E_TRAV_DOMAIN', 'real robot/ARM must be prohibited')
    if execution_domain != 'simulation' or target != policy.get('target'):
        raise MapError('E_TRAV_DOMAIN',
                       'policy is limited to simulation/%s, got %s/%s' %
                       (policy.get('target'), execution_domain, target))
    if execution_domain not in (policy.get('execution_domains') or []):
        raise MapError('E_TRAV_DOMAIN', 'execution domain not allowed')
    declared_profile = policy.get('profile') or {}
    if declared_profile.get('sha256') != profile_sha:
        raise MapError('E_TRAV_POLICY_MISMATCH',
                       'policy profile digest differs from profile file')
    allowed_ids = policy.get('allowed_robot_ids') or []
    allowed_models = policy.get('allowed_models') or []
    if profile.get('robot_id') not in allowed_ids or profile.get('model') not in allowed_models:
        raise MapError('E_TRAV_ROBOT_MISMATCH', 'robot/model not allowed by policy')
    allow = policy.get('scenario_allowlist') or []
    if scenario not in allow:
        raise MapError('E_TRAV_DOMAIN', 'scenario %r not allowed by simulation policy' % scenario)
    binding = (policy.get('model_bindings') or {}).get(scenario)
    if not isinstance(binding, dict) or not binding.get('vehicle_model') \
            or not binding.get('binding'):
        raise MapError('E_TRAV_ROBOT_MISMATCH', 'scenario model binding missing')
    allowed_models = ('generic_sim',)
    if scenario.endswith('_fixture'):
        allowed_models = ('generic_sim', 'fixture_carrier')
    if binding.get('vehicle_model') not in allowed_models:
        raise MapError('E_TRAV_ROBOT_MISMATCH', 'unsupported scenario model binding')

    limits, sources = {}, {}
    for field in CAPABILITY_FIELDS:
        item = profile.get('capability', {}).get(field)
        mode = _accept_field(field, item, policy)
        limits[field] = _finite(item.get('value'), 'capability.%s' % field,
                                positive=False)
        sources[field] = {
            'profile_field': 'capability.%s' % field,
            'profile_sha256': profile_sha,
            'original_level': item.get('level'),
            'original_composition_use': item.get('composition_use'),
            'accepted_by': mode,
            'policy_id': policy.get('policy_id'),
        }
    footprint = copy.deepcopy(profile.get('footprint') or {})
    _require_mapping(footprint, 'profile.footprint')
    if footprint.get('type') not in ('polygon', 'circle'):
        raise MapError('E_TRAV_PROFILE_INVALID', 'invalid footprint type')
    height = _finite(footprint.get('height_m'), 'profile.footprint.height_m',
                     positive=True)
    if footprint['type'] == 'polygon':
        pts = footprint.get('points') or []
        if len(pts) < 3:
            raise MapError('E_TRAV_PROFILE_INVALID', 'polygon footprint needs >=3 points')
        for point in pts:
            if (not isinstance(point, (list, tuple)) or len(point) != 2
                    or any(isinstance(v, bool) or not isinstance(v, (int, float))
                           or not math.isfinite(v) for v in point)):
                raise MapError('E_TRAV_PROFILE_INVALID', 'invalid footprint point')
        radius = max(math.hypot(float(p[0]), float(p[1])) for p in pts)
        xs = [float(p[0]) for p in pts]
        ys = [float(p[1]) for p in pts]
        min_width = min(max(xs) - min(xs), max(ys) - min(ys))
        sources['footprint'] = {'profile_field': 'footprint', 'profile_sha256': profile_sha,
                                'accepted_by': 'simulation-declared'}
    else:
        radius = _finite(footprint.get('radius_m'), 'footprint.radius_m', positive=True)
        min_width = 2.0 * radius
        sources['footprint'] = {'profile_field': 'footprint', 'profile_sha256': profile_sha,
                                'accepted_by': 'simulation-declared'}
    sources['height_m'] = {'profile_field': 'footprint.height_m',
                           'profile_sha256': profile_sha,
                           'accepted_by': 'simulation-declared'}

    brake_item = profile.get('brake') or {}
    _accept_field('brake', brake_item, policy)
    decel = _finite(brake_item.get('max_decel_mps2'), 'brake.max_decel_mps2', positive=True)
    latency = _finite(brake_item.get('latency_s'), 'brake.latency_s', nonnegative=True)
    sources['brake'] = {'profile_field': 'brake', 'profile_sha256': profile_sha,
                        'original_level': brake_item.get('level'),
                        'original_composition_use': brake_item.get('composition_use'),
                        'accepted_by': 'simulation-declared',
                        'policy_id': policy.get('policy_id')}

    conditions, condition_sources = {}, {}
    for key in policy.get('required_conditions') or []:
        entry = (policy.get('conditions') or {}).get(key)
        if not isinstance(entry, dict):
            raise MapError('E_TRAV_CONDITIONS_MISSING', 'policy lacks condition %s' % key)
        value = _finite(entry.get('value'), 'conditions.%s' % key,
                        nonnegative=(key != 'speed_mps'),
                        positive=(key == 'speed_mps'))
        conditions[key] = value
        condition_sources[key] = entry.get('source')
    speed = conditions.get('speed_mps')
    if speed is None or conditions.get('brake_margin_m') is None:
        raise MapError('E_TRAV_CONDITIONS_MISSING',
                       'simulation policy needs speed_mps and brake_margin_m')
    stopping = speed * latency + (speed * speed) / (2.0 * decel)
    if stopping > conditions['brake_margin_m'] + 1e-12:
        raise MapError('E_TRAV_BRAKE_BOUNDARY',
                       'stopping distance %.6f exceeds brake margin %.6f' %
                       (stopping, conditions['brake_margin_m']))
    if profile.get('capability', {}).get('max_speed_mps'):
        max_speed = _finite(profile['capability']['max_speed_mps'].get('value'),
                            'max_speed_mps', positive=True)
        if speed > max_speed + 1e-12:
            raise MapError('E_TRAV_BRAKE_BOUNDARY', 'condition speed exceeds profile max speed')
    limits.update({
        'footprint': footprint,
        'height_m': height,
        'circumscribed_radius_m': round(radius, 6),
        'footprint_min_width_m': round(min_width, 6),
        'brake': {'max_decel_mps2': decel, 'latency_s': latency},
        'conditions': copy.deepcopy(conditions),
    })
    return {
        'robot_id': profile['robot_id'],
        'model': profile.get('model'),
        'profile_sha256': profile_sha,
        'policy_id': policy.get('policy_id'),
        'policy_sha256': policy_sha,
        'capability_version': profile_sha,
        'execution_domain': execution_domain,
        'target': target,
        'scenario': scenario,
        'model_binding': binding,
        'limits': limits,
        'limit_sources': sources,
        'conditions': conditions,
        'condition_sources': condition_sources,
        'stopping_distance_m': round(stopping, 6),
        'grants_motion': False,
        'real_robot': 'prohibited',
        'contract_exception': copy.deepcopy(policy.get('contract_exception') or {}),
    }


def _cells_for_surface(surface, resolution):
    cells = surface_cells(surface)
    if cells is not None:
        return cells
    box = surface.get('footprint') or {}
    x0 = int(math.floor(float(box.get('min_x', 0.0)) / resolution + 1e-9))
    x1 = int(math.ceil(float(box.get('max_x', 0.0)) / resolution - 1e-9)) - 1
    y0 = int(math.floor(float(box.get('min_y', 0.0)) / resolution + 1e-9))
    y1 = int(math.ceil(float(box.get('max_y', 0.0)) / resolution - 1e-9)) - 1
    return {(i, j) for i in range(x0, x1 + 1) for j in range(y0, y1 + 1)}


def _finite_measure(value):
    return not (value is None or isinstance(value, bool)
                or not isinstance(value, (int, float)) or not math.isfinite(value))


def static_obstacle_clearance(support_map, surface, ix, iy, resolution):
    """Return (clearance_m, obstacle_ids) for static boxes over a cell center.

    The support-map obstacle boxes are in the same map frame as the surface
    cells.  A cell is affected only when its centre lies in the half-open XY
    footprint and the obstacle reaches above this support surface's top
    (``max_z > z_reference``).  Obstacles entirely below an independent layer
    are ignored.  The returned clearance is the free vertical gap from the
    surface top to the obstacle bottom (zero when the obstacle intersects the
    surface/body column); the capability compiler decides whether that gap
    satisfies ``height_m + min_clearance_m``.  Cells outside an obstacle keep
    their observation clearance, so no horizontal inflation is added here.
    """
    if not isinstance(support_map, dict):
        raise MapError('E_TRAV_MAP_MISMATCH', 'support_map must be an object')
    obstacles = support_map.get('obstacles')
    if obstacles is None:
        return None, ()
    if not isinstance(obstacles, list):
        raise MapError('E_TRAV_MAP_MISMATCH', 'support_map obstacles must be a list')
    if isinstance(ix, bool) or isinstance(iy, bool) \
            or not isinstance(ix, int) or not isinstance(iy, int):
        raise MapError('E_TRAV_OBSERVATION_INVALID', 'cell indices must be integers')
    try:
        res = float(resolution)
    except (TypeError, ValueError, OverflowError) as error:
        raise MapError('E_TRAV_OBSERVATION_INVALID', 'resolution must be numeric') from error
    if not math.isfinite(res) or res <= 0:
        raise MapError('E_TRAV_OBSERVATION_INVALID', 'resolution must be positive')
    if not isinstance(surface, dict) or not surface.get('surface_id'):
        raise MapError('E_TRAV_MAP_MISMATCH', 'supported surface required')
    try:
        z_ref = float(surface.get('z_reference', 0.0))
    except (TypeError, ValueError, OverflowError) as error:
        raise MapError('E_TRAV_MAP_MISMATCH', 'surface z_reference must be numeric') from error
    if not math.isfinite(z_ref):
        raise MapError('E_TRAV_MAP_MISMATCH', 'surface z_reference must be finite')
    cx = (int(ix) + 0.5) * res
    cy = (int(iy) + 0.5) * res
    best = None
    ids = []
    for obstacle in obstacles:
        if not isinstance(obstacle, dict):
            raise MapError('E_TRAV_MAP_MISMATCH', 'static obstacle must be an object')
        low, high = obstacle.get('min'), obstacle.get('max')
        if not (isinstance(low, (list, tuple)) and isinstance(high, (list, tuple))
                and len(low) >= 3 and len(high) >= 3):
            raise MapError('E_TRAV_MAP_MISMATCH', 'static obstacle needs min/max xyz')
        try:
            lo = [float(low[i]) for i in range(3)]
            hi = [float(high[i]) for i in range(3)]
        except (TypeError, ValueError, OverflowError) as error:
            raise MapError('E_TRAV_MAP_MISMATCH', 'static obstacle bounds must be numeric') from error
        if any(not math.isfinite(v) for v in lo + hi) or any(hi[i] < lo[i] for i in range(3)):
            raise MapError('E_TRAV_MAP_MISMATCH', 'static obstacle bounds invalid')
        if not (lo[0] - 1e-9 <= cx < hi[0] - 1e-9
                and lo[1] - 1e-9 <= cy < hi[1] - 1e-9):
            continue
        if hi[2] <= z_ref + 1e-9:
            continue
        clearance = max(0.0, lo[2] - z_ref)
        if best is None or clearance < best:
            best = clearance
        ids.append(str(obstacle.get('obstacle_id') or 'obstacle'))
    return best, tuple(ids)


def _required_overhead_clearance(limits):
    height = limits.get('height_m')
    min_clearance = limits.get('min_clearance_m')
    if not _finite_measure(height) or not _finite_measure(min_clearance):
        raise MapError('E_TRAV_VIEW_INVALID', 'capability height/clearance missing')
    return float(height) + float(min_clearance)


class HorizontalEnvelope(NamedTuple):
    body_radius_m: float
    lateral_margin_m: float

    @property
    def obstacle_radius_m(self):
        return self.body_radius_m + self.lateral_margin_m


def horizontal_envelope(view, *, body_radius_m=0.0, lateral_margin_m=0.0):
    """Resolve footprint and clearance separately so the margin is added once."""
    limits = (view.get('capability') or {}).get('limits') or {}
    radius = _finite(limits.get('circumscribed_radius_m'), 'circumscribed_radius_m',
                     nonnegative=True)
    margin = _finite((limits.get('conditions') or {}).get('lateral_margin_m'), 'lateral_margin_m',
                     nonnegative=True)
    return HorizontalEnvelope(
        max(radius, _finite(body_radius_m, 'body_radius_m', nonnegative=True)),
        max(margin, _finite(lateral_margin_m, 'lateral_margin_m', nonnegative=True)))


def static_obstacle_exempt_cells(view, mapping):
    """Cells blocked solely by rasterized static obstacles, not natural terrain.

    These cells may be exempted from the coarse cell-sweep only after the
    continuous body sweep against the exact static obstacle boxes passes.
    Unknown cells, capability-blocked cells, and non-matching clearance cells
    are never exempted.
    """
    limits = ((view or {}).get('capability') or {}).get('limits') or {}
    required = _required_overhead_clearance(limits)
    try:
        resolution = float(mapping.get('resolution'))
    except (TypeError, ValueError, OverflowError):
        return frozenset()
    if not math.isfinite(resolution) or resolution <= 0:
        return frozenset()
    surfaces = {s['surface_id']: s for s in (mapping.get('surfaces') or [])
                if isinstance(s, dict) and s.get('surface_id')}
    out = set()
    for layer in (view or {}).get('layers') or []:
        sid = layer.get('surface_id')
        surface = surfaces.get(sid)
        if surface is None:
            continue
        for row in layer.get('cells') or []:
            if row.get('class') != 'blocked' or row.get('passable'):
                continue
            constraints = row.get('constraints') or []
            if constraints and any(item != 'overhead_clearance_m' for item in constraints):
                continue
            try:
                clearance, _ids = static_obstacle_clearance(
                    mapping, surface, int(row['ix']), int(row['iy']), resolution)
            except (MapError, TypeError, ValueError):
                continue
            if clearance is None or clearance >= required - 1e-12:
                continue
            geometry = row.get('geometry') or {}
            observed = geometry.get('overhead_clearance_m')
            if not _finite_measure(observed) or abs(float(observed) - clearance) > 1e-6:
                continue
            out.add((str(sid), int(row['ix']), int(row['iy'])))
    return frozenset(out)


def _obstacle_boxes(mapping):
    obstacles = mapping.get('obstacles') if isinstance(mapping, dict) else None
    if obstacles is None:
        return []
    if not isinstance(obstacles, list):
        raise MapError('E_TRAV_MAP_MISMATCH', 'support_map obstacles must be a list')
    out = []
    for obstacle in obstacles:
        if not isinstance(obstacle, dict):
            raise MapError('E_TRAV_MAP_MISMATCH', 'static obstacle must be an object')
        low, high = obstacle.get('min'), obstacle.get('max')
        if not (isinstance(low, (list, tuple)) and isinstance(high, (list, tuple))
                and len(low) >= 3 and len(high) >= 3):
            raise MapError('E_TRAV_MAP_MISMATCH', 'static obstacle needs min/max xyz')
        try:
            lo = [float(low[i]) for i in range(3)]
            hi = [float(high[i]) for i in range(3)]
        except (TypeError, ValueError, OverflowError) as error:
            raise MapError('E_TRAV_MAP_MISMATCH', 'static obstacle bounds must be numeric') from error
        if any(not math.isfinite(v) for v in lo + hi) or any(hi[i] < lo[i] for i in range(3)):
            raise MapError('E_TRAV_MAP_MISMATCH', 'static obstacle bounds invalid')
        out.append((lo, hi, str(obstacle.get('obstacle_id') or 'obstacle')))
    return out


def _disc_hits_box(a, b, lo, hi, radius):
    """Exact XY segment against a rectangle with rounded corners."""
    r = radius + 1e-9
    if (max(a[0], b[0]) < lo[0] - r or min(a[0], b[0]) > hi[0] + r
            or max(a[1], b[1]) < lo[1] - r or min(a[1], b[1]) > hi[1] + r):
        return False
    # Between face crossings, squared distance to the box is quadratic.
    # Its minimum is at an endpoint, a face crossing, or a corner projection.
    dx, dy = b[0] - a[0], b[1] - a[1]
    length2 = dx * dx + dy * dy
    times = [0., 1.]
    if dx:
        times.extend((x - a[0]) / dx for x in (lo[0], hi[0]))
    if dy:
        times.extend((y - a[1]) / dy for y in (lo[1], hi[1]))
    if length2:
        times.extend(((x - a[0]) * dx + (y - a[1]) * dy) / length2
                     for x in (lo[0], hi[0]) for y in (lo[1], hi[1]))
    for t in times:
        if 0. <= t <= 1.:
            x, y = a[0] + t * dx, a[1] + t * dy
            if math.hypot(max(lo[0] - x, 0., x - hi[0]),
                          max(lo[1] - y, 0., y - hi[1])) <= r:
                return True
    return False


def verify_static_obstacle_path(view, mapping, points, resolution, *,
                                radius=0.0, view_index=None):
    """Continuous body sweeps must clear exact static obstacle boxes.

    Uses the view capability vertical envelope (height + minimum clearance)
    relative to each sampled point's support-surface z_reference, ignoring
    obstacles wholly below an independent layer. Horizontal sweep uses the
    requested body radius as a circular envelope around each sample;
    obstacles above the required clearance are allowed.
    """
    if isinstance(resolution, bool) or not isinstance(resolution, (int, float)) \
            or not math.isfinite(resolution) or resolution <= 0:
        raise MapError('E_TRAV_VIEW_INVALID', 'resolution must be positive')
    if isinstance(radius, bool) or not isinstance(radius, (int, float)) \
            or not math.isfinite(radius) or radius < 0:
        raise MapError('E_TRAV_VIEW_INVALID', 'sweep radius must be finite nonnegative')
    limits = ((view or {}).get('capability') or {}).get('limits') or {}
    required = _required_overhead_clearance(limits)
    boxes = _obstacle_boxes(mapping)
    pts = list(points or [])
    if not pts or not boxes:
        return True
    index = view_index if view_index is not None else ViewIndex(view)
    layer_z = {layer.get('surface_id'): float(layer.get('z_reference', 0.0) or 0.0)
               for layer in (view or {}).get('layers') or []}

    def heights(sample):
        candidates = point_candidates(view, sample, resolution, view_index=index)
        return {layer_z[sid] for sid, _, _ in candidates if sid in layer_z}

    for number, point in enumerate(pts):
        if (not isinstance(point, (list, tuple)) or len(point) < 3
                or not all(_finite_measure(v) for v in point[:3])):
            raise MapError('E_TRAV_VIEW_BLOCKED', 'route point %d malformed' % number)
    previous = pts[0]
    previous_heights = heights(previous)
    for number, end in enumerate(pts[1:] or pts):
        start = previous
        length = math.dist(start[:3], end[:3])
        steps = max(1, int(math.ceil(length / (resolution * 0.5))))
        for k in range(1, steps + 1):
            sample = end if k == steps else tuple(
                start[i] + (end[i] - start[i]) * k / steps for i in range(3))
            current_heights = heights(sample)
            layers = previous_heights | current_heights
            for lo, hi, oid in boxes:
                if not _disc_hits_box(previous, sample, lo, hi, radius):
                    continue
                if any(hi[2] > z + 1e-9 and lo[2] < z + required - 1e-9 for z in layers):
                    raise MapError('E_TRAV_VIEW_BLOCKED',
                                   'route segment %d body sweep hits static obstacle %s' %
                                   (number, oid))
            previous, previous_heights = sample, current_heights
    return True


def evaluate_cell(observation_cell, limits):
    """Evaluate one cell using the resolved simulation capabilities."""
    base = {'class': 'unknown', 'passable': False, 'cost': None,
            'constraints': ['unknown_observation'], 'reason': 'unknown_observation'}
    if not observation_cell or not observation_cell.get('covered', False):
        return base
    if observation_cell.get('unknown'):
        return dict(base, reason='marked_unknown')
    geometry = {}
    missing = []
    for name in REQUIRED_GEOMETRY:
        value = observation_cell.get(name)
        if _finite_measure(value):
            geometry[name] = float(value)
        else:
            missing.append(name)
    if missing:
        return {'class': 'unknown', 'passable': False, 'cost': None,
                'constraints': ['missing:' + ','.join(missing)],
                'reason': 'missing_measurement', 'geometry': geometry}
    exceed = []
    if geometry['step_height_m'] > limits['max_step_height_m'] + 1e-12:
        exceed.append('max_step_height_m')
    if geometry['slope_deg'] > limits['max_slope_deg'] + 1e-12:
        exceed.append('max_slope_deg')
    if geometry['roughness_m'] > limits['max_roughness_m'] + 1e-12:
        exceed.append('max_roughness_m')
    required_clearance = limits['height_m'] + limits['min_clearance_m']
    if geometry['overhead_clearance_m'] < required_clearance - 1e-12:
        exceed.append('overhead_clearance_m')
    required_width = limits['footprint_min_width_m'] + 2.0 * limits['conditions']['lateral_margin_m']
    if geometry['support_width_m'] < required_width - 1e-12:
        exceed.append('support_width_m')
    if exceed:
        return {'class': 'blocked', 'passable': False, 'cost': None,
                'constraints': exceed,
                'reason': 'capability_exceeds:' + ','.join(exceed),
                'geometry': geometry}
    return {'class': 'passable', 'passable': True, 'cost': 0.0,
            'constraints': [], 'reason': 'within_capability', 'geometry': geometry}


def _nearest_pairs(cells_a, cells_b):
    if not cells_a or not cells_b:
        return []
    shared = cells_a & cells_b
    if shared:
        return [(cell, cell) for cell in sorted(shared)]
    best, distance = [], None
    for a in sorted(cells_a):
        for b in sorted(cells_b):
            d = (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2
            if distance is None or d < distance:
                best, distance = [(a, b)], d
            elif d == distance:
                best.append((a, b))
    return best


def _cell_z(obs, surface, cell, resolution):
    key = (surface['surface_id'], int(cell[0]), int(cell[1]))
    item = obs.get(key)
    if item and item.get('covered', False) and _finite_measure(item.get('z_mean')):
        return float(item['z_mean'])
    return float(surface.get('z_reference', 0.0))


def _evaluate_transition(edge, pair, source_surface, target_surface, cell_results,
                         obs, resolution, limits):
    source = source_surface['surface_id']
    target = target_surface['surface_id']
    a_cell, b_cell = pair
    a_eval = cell_results.get((source, int(a_cell[0]), int(a_cell[1])))
    b_eval = cell_results.get((target, int(b_cell[0]), int(b_cell[1])))
    if a_eval is None or b_eval is None:
        return {'class': 'unknown', 'passable': False,
                'constraints': ['unknown_cell'], 'reason': 'cell_not_in_view'}
    za = _cell_z(obs, source_surface, a_cell, resolution)
    zb = _cell_z(obs, target_surface, b_cell, resolution)
    kind = edge.get('kind', 'step')
    measure = {'step_height_m': abs(zb - za), 'slope_deg': None}
    constraints = []
    if kind == 'slope':
        run = math.hypot((int(b_cell[0]) - int(a_cell[0])) * resolution,
                         (int(b_cell[1]) - int(a_cell[1])) * resolution)
        if run <= 1e-9:
            return {'class': 'unknown', 'passable': False,
                    'constraints': ['slope_run_unknown'],
                    'reason': 'slope_transition_without_horizontal_run',
                    'measure': measure}
        measure['slope_deg'] = math.degrees(math.atan2(abs(zb - za), run))
        if measure['slope_deg'] > limits['max_slope_deg'] + 1e-12:
            constraints.append('max_slope_deg')
    else:
        if measure['step_height_m'] > limits['max_step_height_m'] + 1e-12:
            constraints.append('max_step_height_m')
    if not a_eval.get('passable') or not b_eval.get('passable'):
        for reason in ('source_cell_blocked', 'target_cell_blocked'):
            constraints.append(reason)
    if constraints:
        return {'class': 'blocked', 'passable': False,
                'constraints': constraints,
                'reason': 'transition_rejected:' + ','.join(constraints),
                'measure': measure}
    return {'class': 'passable', 'passable': True, 'constraints': [],
            'reason': 'within_capability', 'measure': measure}


def compile_view(support_map, observation, profile_path, policy_path, *,
                 scenario, execution_domain='simulation', target='x86_sim',
                 now=None, description=None):
    """Compile a static traversability_map/v1 derived view."""
    resolved = resolve_capability(profile_path, policy_path, scenario,
                                  execution_domain, target)
    map_value = _require_mapping(support_map, 'support_map', 'E_TRAV_MAP_MISMATCH')
    obs = _require_mapping(observation, 'observation', 'E_TRAV_OBSERVATION_INVALID')
    if map_value.get('kind') != 'support_map':
        raise MapError('E_TRAV_MAP_MISMATCH', 'support_map kind required')
    map_id, map_version = map_value.get('map_id'), map_value.get('map_version')
    resolution = _finite(map_value.get('resolution'), 'support_map.resolution', positive=True)
    frame = map_value.get('frame') or 'map'
    obs_map_id = obs.get('map_id', map_id)
    obs_map_version = obs.get('map_version', map_version)
    if obs_map_id != map_id or int(obs_map_version) != int(map_version):
        raise MapError('E_TRAV_MAP_MISMATCH', 'observation map identity differs')
    if obs.get('frame') != frame:
        raise MapError('E_TRAV_MAP_MISMATCH', 'observation frame differs')
    if obs.get('unknown_policy') != 'keep_unknown':
        raise MapError('E_TRAV_UNKNOWN_AS_FREE', 'observation unknown_policy must keep_unknown')
    validity = obs.get('validity')
    if validity:
        if now is not None:
            if 'max_age_s' in validity and 'stamp' in obs:
                if now - float(obs['stamp']) > float(validity['max_age_s']) + 1e-9:
                    raise MapError('E_TRAV_EXPIRED', 'observation expired')
            elif 'valid_until' in validity and now > float(validity['valid_until']) + 1e-9:
                raise MapError('E_TRAV_EXPIRED', 'observation expired')
    obs_cells = {}
    for cell in obs.get('cells') or []:
        if not isinstance(cell, dict):
            raise MapError('E_TRAV_OBSERVATION_INVALID', 'observation cell must be object')
        sid = cell.get('surface_id')
        ix, iy = cell.get('ix'), cell.get('iy')
        if not isinstance(sid, str) or isinstance(ix, bool) or isinstance(iy, bool) \
                or not isinstance(ix, int) or not isinstance(iy, int):
            raise MapError('E_TRAV_OBSERVATION_INVALID', 'cell needs surface_id/ix/iy')
        obs_cells[(sid, ix, iy)] = cell

    surfaces = {s['surface_id']: s for s in map_value.get('surfaces') or []
                if isinstance(s, dict) and 'surface_id' in s}
    cells_result = {}
    layers = []
    cell_counts = {'passable': 0, 'blocked': 0, 'unknown': 0}
    for sid in sorted(surfaces):
        surface = surfaces[sid]
        if surface.get('traversability') != 'supported':
            continue
        cell_set = _cells_for_surface(surface, resolution)
        items = []
        for ix, iy in sorted(cell_set):
            key = (sid, int(ix), int(iy))
            obs_item = obs_cells.get(key)
            static_clearance, _static_ids = static_obstacle_clearance(
                map_value, surface, int(ix), int(iy), resolution)
            effective_item = obs_item
            if obs_item is not None and static_clearance is not None:
                effective_item = copy.copy(obs_item)
                existing = obs_item.get('overhead_clearance_m')
                if _finite_measure(existing):
                    effective_item['overhead_clearance_m'] = min(
                        float(existing), static_clearance)
                else:
                    effective_item['overhead_clearance_m'] = static_clearance
            item = evaluate_cell(effective_item, resolved['limits'])
            item_out = {'ix': int(ix), 'iy': int(iy), 'surface_id': sid}
            item_out.update(item)
            obs_item = obs_item or {}
            for name in ('z_min', 'z_max', 'z_mean', 'point_count', 'confidence',
                         'coverage', 'method', 'source'):
                if name in obs_item:
                    item_out[name] = obs_item[name]
            items.append(item_out)
            cells_result[key] = item
            cell_counts[item['class']] = cell_counts.get(item['class'], 0) + 1
        layers.append({'surface_id': sid, 'z_reference': surface.get('z_reference'),
                       'traversability': surface.get('traversability'),
                       'cells': items})

    edge_entries = []
    edge_counts = {'passable': 0, 'blocked': 0, 'unknown': 0}
    for sid in sorted(surfaces):
        source_surface = surfaces[sid]
        if source_surface.get('traversability') != 'supported':
            continue
        source_cells = _cells_for_surface(source_surface, resolution)
        for raw_edge in source_surface.get('edges') or []:
            target_sid = raw_edge.get('to')
            if target_sid not in surfaces or surfaces[target_sid].get('traversability') != 'supported':
                continue
            target_cells = _cells_for_surface(surfaces[target_sid], resolution)
            pairs = _nearest_pairs(source_cells, target_cells)
            edge = {'from': sid, 'to': target_sid, 'kind': raw_edge.get('kind', 'step'),
                    'bidirectional': bool(raw_edge.get('bidirectional', False))}
            for source_cell, target_cell in pairs:
                forward = _evaluate_transition(edge, (source_cell, target_cell),
                                               source_surface, surfaces[target_sid],
                                               cells_result, obs_cells, resolution,
                                               resolved['limits'])
                entry = {'from_surface': sid, 'to_surface': target_sid,
                         'from_cell': [int(source_cell[0]), int(source_cell[1])],
                         'to_cell': [int(target_cell[0]), int(target_cell[1])],
                         'kind': edge['kind'], 'direction': 'forward'}
                entry.update(forward)
                edge_entries.append(entry)
                edge_counts[forward['class']] = edge_counts.get(forward['class'], 0) + 1
                if edge['bidirectional']:
                    reverse = _evaluate_transition(edge, (target_cell, source_cell),
                                                   surfaces[target_sid], source_surface,
                                                   cells_result, obs_cells, resolution,
                                                   resolved['limits'])
                    rev = {'from_surface': target_sid, 'to_surface': sid,
                           'from_cell': [int(target_cell[0]), int(target_cell[1])],
                           'to_cell': [int(source_cell[0]), int(source_cell[1])],
                           'kind': edge['kind'], 'direction': 'reverse'}
                    rev.update(reverse)
                    edge_entries.append(rev)
                    edge_counts[reverse['class']] = edge_counts.get(reverse['class'], 0) + 1

    view = {
        'schema': SCHEMA,
        'view_version': 1,
        'execution_domain': execution_domain,
        'target': target,
        'grants_motion': False,
        'real_robot': 'prohibited',
        'generator': {'name': 'navigation_traversability.map_v1',
                      'version': '1.0'},
        'source': {
            'support_map': {'map_id': map_id, 'map_version': map_version,
                            'frame': frame, 'resolution': resolution,
                            'kind': map_value.get('kind'),
                            'artifact_sha256': digest_value(map_value)},
            'terrain_observation': {
                'observation_id': obs.get('observation_id'),
                'source': obs.get('source'),
                'frame': obs.get('frame'),
                'stamp': obs.get('stamp'),
                'coverage': copy.deepcopy(obs.get('coverage')),
                'validity': copy.deepcopy(obs.get('validity')),
                'artifact_sha256': digest_value(obs),
            },
        },
        'capability': resolved,
        'conditions': copy.deepcopy(resolved['conditions']),
        'unknown_policy': 'keep_unknown',
        'static_unknown_passable': False,
        'layers': layers,
        'edges': edge_entries,
        'summary': {'cells': cell_counts, 'edges': edge_counts,
                    'surfaces': len(layers), 'edge_entries': len(edge_entries)},
        'description': description,
    }
    body = copy.deepcopy(view)
    content_sha = digest_value(body)
    view['view_id'] = 'tm-' + content_sha[:16]
    view['content_sha256'] = content_sha
    # Keep view_id/content_sha outside content digest; revalidate below.
    return view


def validate_view(view, profile_path=None, policy_path=None, *,
                  scenario=None, execution_domain='simulation', target='x86_sim',
                  now=None):
    _require_mapping(view, 'traversability_map')
    if view.get('schema') != SCHEMA:
        raise MapError('E_TRAV_VIEW_INVALID', 'schema must be %s' % SCHEMA)
    if view.get('grants_motion') is not False or view.get('real_robot') != 'prohibited':
        raise MapError('E_TRAV_DOMAIN', 'view may not grant motion or allow real robot')
    if view.get('execution_domain') != 'simulation' or view.get('target') != 'x86_sim':
        raise MapError('E_TRAV_DOMAIN', 'view must be x86_sim simulation only')
    if view.get('unknown_policy') != 'keep_unknown':
        raise MapError('E_TRAV_UNKNOWN_AS_FREE', 'unknown policy must keep_unknown')
    if view.get('static_unknown_passable') is not False:
        raise MapError('E_TRAV_UNKNOWN_AS_FREE', 'static unknown must be impassable')
    cap = view.get('capability') or {}
    if (cap.get('execution_domain') != 'simulation' or cap.get('target') != 'x86_sim'
            or cap.get('real_robot') != 'prohibited' or cap.get('grants_motion') is not False):
        raise MapError('E_TRAV_DOMAIN', 'capability must be x86_sim simulation only')
    if not isinstance(cap.get('scenario'), str) or not cap.get('scenario'):
        raise MapError('E_TRAV_SCENARIO_MISMATCH', 'view capability lacks scenario')
    if scenario is not None and cap.get('scenario') != scenario:
        raise MapError('E_TRAV_SCENARIO_MISMATCH',
                       'view scenario %r != expected %r' % (cap.get('scenario'), scenario))
    binding = cap.get('model_binding')
    if not isinstance(binding, dict) or not binding.get('vehicle_model'):
        raise MapError('E_TRAV_MODEL_MISMATCH', 'view lacks model binding')
    body = {k: v for k, v in view.items()
            if k not in ('view_id', 'content_sha256', 'artifact_sha256')}
    expected = digest_value(body)
    if view.get('content_sha256') != expected:
        raise MapError('E_TRAV_DIGEST', 'content_sha256 mismatch')
    if view.get('view_id') != 'tm-' + expected[:16]:
        raise MapError('E_TRAV_DIGEST', 'view_id does not match content digest')
    if profile_path is not None or policy_path is not None:
        if profile_path is None or policy_path is None:
            raise MapError('E_TRAV_POLICY_MISMATCH', 'profile and policy are both required')
        resolved = resolve_capability(profile_path, policy_path, scenario,
                                      execution_domain, target)
        cap = view.get('capability') or {}
        for field in ('profile_sha256', 'policy_sha256', 'capability_version'):
            if cap.get(field) != resolved[field]:
                raise MapError('E_TRAV_DIGEST', 'capability %s mismatch' % field)
        if cap.get('limits') != resolved['limits']:
            raise MapError('E_TRAV_POLICY_MISMATCH', 'resolved limits differ')
        if view.get('conditions') != resolved['conditions']:
            raise MapError('E_TRAV_POLICY_MISMATCH', 'conditions differ')
        if cap.get('model_binding') != resolved.get('model_binding'):
            raise MapError('E_TRAV_MODEL_MISMATCH', 'model binding differs from policy')
        if (cap.get('scenario'), cap.get('target'), cap.get('execution_domain')) != (
                resolved['scenario'], resolved['target'], resolved['execution_domain']):
            raise MapError('E_TRAV_SCENARIO_MISMATCH', 'scenario/target/domain differ')
    limits = cap.get('limits') or {}
    max_step = limits.get('max_step_height_m')
    max_slope = limits.get('max_slope_deg')
    max_rough = limits.get('max_roughness_m')
    body_height = limits.get('height_m')
    min_clear = limits.get('min_clearance_m')
    min_width = limits.get('footprint_min_width_m')
    conditions = limits.get('conditions') or {}
    lateral = conditions.get('lateral_margin_m')
    for name, value in (('height_m', body_height), ('min_clearance_m', min_clear),
                        ('footprint_min_width_m', min_width),
                        ('lateral_margin_m', lateral)):
        if not _finite_measure(value) or float(value) < 0:
            raise MapError('E_TRAV_VIEW_INVALID', 'capability limit %s missing' % name)
    required_clear = float(body_height) + float(min_clear)
    required_width = float(min_width) + 2.0 * float(lateral)
    required_geometry = ('step_height_m', 'slope_deg', 'roughness_m',
                         'overhead_clearance_m', 'support_width_m')
    for layer in view.get('layers') or []:
        for cell in layer.get('cells') or []:
            cls = cell.get('class')
            if cls == 'passable':
                if cell.get('passable') is not True:
                    raise MapError('E_TRAV_VIEW_INVALID', 'passable cell not marked passable')
                geometry = cell.get('geometry')
                if not isinstance(geometry, dict) or any(
                        not _finite_measure(geometry.get(field)) for field in required_geometry):
                    raise MapError('E_TRAV_VIEW_INVALID',
                                   'passable cell lacks complete measured geometry')
                if geometry['step_height_m'] > max_step + 1e-12:
                    raise MapError('E_TRAV_VIEW_INVALID', 'passable cell exceeds step limit')
                if geometry['slope_deg'] > max_slope + 1e-12:
                    raise MapError('E_TRAV_VIEW_INVALID', 'passable cell exceeds slope limit')
                if geometry['roughness_m'] > max_rough + 1e-12:
                    raise MapError('E_TRAV_VIEW_INVALID', 'passable cell exceeds roughness limit')
                if geometry['overhead_clearance_m'] + 1e-12 < required_clear:
                    raise MapError('E_TRAV_VIEW_INVALID',
                                   'passable cell lacks overhead clearance plus margin')
                if geometry['support_width_m'] + 1e-12 < required_width:
                    raise MapError('E_TRAV_VIEW_INVALID',
                                   'passable cell lacks support width plus lateral margin')
                if any(not _finite_measure(cell.get(k)) for k in ('z_min', 'z_max', 'z_mean')):
                    raise MapError('E_TRAV_VIEW_INVALID', 'passable cell lacks elevation measurements')
            elif cls in ('blocked', 'unknown'):
                if cell.get('passable') is True:
                    raise MapError('E_TRAV_UNKNOWN_AS_FREE' if cls == 'unknown'
                                   else 'E_TRAV_VIEW_INVALID',
                                   'non-passable cell marked passable')
            else:
                raise MapError('E_TRAV_VIEW_INVALID', 'invalid cell class: %r' % cls)
    for edge in view.get('edges') or []:
        if edge.get('class') != 'passable' and edge.get('passable'):
            raise MapError('E_TRAV_VIEW_INVALID', 'non-passable edge marked passable')
    if now is not None:
        validate_view_time(view, now)
    return True


def validate_view_time(view, now):
    """Cheap static freshness check for a view already validated at load."""
    if now is None:
        return True
    validity = ((view.get('source') or {}).get('terrain_observation') or {}).get('validity')
    try:
        now_value = float(now)
    except (TypeError, ValueError, OverflowError):
        raise MapError('E_TRAV_EXPIRED', 'view validity requires finite clock')
    if not math.isfinite(now_value):
        raise MapError('E_TRAV_EXPIRED', 'view validity requires finite clock')
    if validity and 'valid_until' in validity \
            and now_value > float(validity['valid_until']) + 1e-9:
        raise MapError('E_TRAV_EXPIRED', 'view validity expired')
    if validity and 'max_age_s' in validity:
        stamp = (view.get('source', {}).get('terrain_observation') or {}).get('stamp')
        if not _finite_measure(stamp):
            raise MapError('E_TRAV_EXPIRED', 'view validity requires finite stamp and now')
        age = now_value - float(stamp)
        if age < -0.5 or age > float(validity['max_age_s']) + 1e-9:
            raise MapError('E_TRAV_EXPIRED', 'view validity expired')
    return True


def load_view(path, **kwargs):
    view, sha = load_json_file(path)
    validate_view(view, **kwargs)
    view = copy.deepcopy(view)
    view['artifact_sha256'] = sha
    return view


_VIEW_CACHE = {}


class ViewIndex(object):
    """Fast lookup/index over a validated traversability_map/v1 view."""

    def __init__(self, view, validate=True):
        if validate:
            validate_view(view)
        self.view = view
        self.static_box_cells = None
        self.cells = {}
        self.layer_cells = {}
        for layer in view.get('layers') or []:
            sid = layer['surface_id']
            owned = self.layer_cells.setdefault(sid, set())
            for cell in layer.get('cells') or []:
                key = (sid, int(cell['ix']), int(cell['iy']))
                self.cells[key] = cell
                owned.add((int(cell['ix']), int(cell['iy'])))
        self.edges = {}
        self.neighbors = {}
        for edge in view.get('edges') or []:
            key = (edge['from_surface'], tuple(edge['from_cell']),
                   edge['to_surface'], tuple(edge['to_cell']))
            self.edges[key] = edge
            if edge.get('class') == 'passable' and edge.get('passable'):
                source, target = key[0], key[2]
                if source == target:
                    continue
                # Overlapping stacked layers must not mask each other's RLE holes.
                source_cells = self.layer_cells.get(source, set())
                target_cells = self.layer_cells.get(target, set())
                if (not source_cells or not target_cells
                        or source_cells & target_cells):
                    continue
                self.neighbors.setdefault(source, set()).add(target)

    def cell(self, surface_id, ix, iy):
        return self.cells.get((surface_id, int(ix), int(iy)))

    def cell_passable(self, surface_id, ix, iy):
        cell = self.cell(surface_id, ix, iy)
        return bool(cell and cell.get('class') == 'passable' and cell.get('passable'))

    def edge(self, from_surface, from_cell, to_surface, to_cell):
        return self.edges.get((from_surface, tuple(int(v) for v in from_cell),
                               to_surface, tuple(int(v) for v in to_cell)))

    def edge_passable(self, from_surface, from_cell, to_surface, to_cell):
        edge = self.edge(from_surface, from_cell, to_surface, to_cell)
        return bool(edge and edge.get('class') == 'passable' and edge.get('passable'))


def point_candidates(view, point, resolution, *, view_index=None):
    """Candidate (surface, ix, iy) keys for a point without surface identity.

    When layers share the same z_reference (e.g. top step and upper floor),
    both candidates are returned so callers can require one passable match
    instead of relying on alphabetical surface order.
    """
    index = view_index if view_index is not None else ViewIndex(view)
    layers = {layer.get('surface_id'): float(layer.get('z_reference', 0.0) or 0.0)
              for layer in view.get('layers') or []}
    x, y, z = float(point[0]), float(point[1]), float(point[2])
    ix = int(math.floor(x / resolution + 1e-9))
    iy = int(math.floor(y / resolution + 1e-9))
    sid = point[3] if len(point) >= 4 and isinstance(point[3], str) else None
    if sid is not None:
        return [(sid, ix, iy)]
    if not layers:
        return []
    existing = [((abs(value - z), name), (name, ix, iy))
                for name, value in layers.items() if index.cell(name, ix, iy) is not None]
    if existing:
        best = min(item[0][0] for item in existing)
        ordered = sorted(existing, key=lambda item: (item[0][0], item[0][1], item[1]))
        return [item[1] for item in ordered if abs(item[0][0] - best) <= 1e-9]
    best = min(abs(value - z) for value in layers.values())
    return [(name, ix, iy) for name, value in sorted(layers.items())
            if abs(abs(value - z) - best) <= 1e-9]


def swept_cells(point, resolution, radius):
    """Cell indices whose rectangle intersects the body circle at point."""
    if radius is None or float(radius) <= 0.0:
        return [(int(math.floor(float(point[0]) / resolution + 1e-9)),
                 int(math.floor(float(point[1]) / resolution + 1e-9)))]
    radius = float(radius)
    x, y = float(point[0]), float(point[1])
    x0 = int(math.floor((x - radius) / resolution + 1e-9))
    x1 = int(math.floor((x + radius) / resolution + 1e-9))
    y0 = int(math.floor((y - radius) / resolution + 1e-9))
    y1 = int(math.floor((y + radius) / resolution + 1e-9))
    out = []
    for ix in range(x0, x1 + 1):
        for iy in range(y0, y1 + 1):
            dx = max(ix * resolution - x, 0.0, x - (ix + 1) * resolution)
            dy = max(iy * resolution - y, 0.0, y - (iy + 1) * resolution)
            if math.hypot(dx, dy) <= radius + 1e-9:
                out.append((ix, iy))
    return out


def _cell_is_open(row, allow_unknown=False, exempt=False):
    if exempt:
        return True
    if not row:
        return False
    if allow_unknown and row.get('class') == 'unknown':
        return True
    return bool(row.get('class') == 'passable' and row.get('passable'))


def _sweep_cell_open(view, index, point, resolution, sid, ix, iy,
                     allow_unknown=False, exempt_cells=None):
    neighbors = getattr(index, 'neighbors', {}) or {}
    def exempt(name):
        return bool(exempt_cells and (name, int(ix), int(iy)) in exempt_cells)
    if sid is not None:
        row = index.cell(sid, ix, iy)
        if row is not None:
            return _cell_is_open(row, allow_unknown, exempt(sid))
        covered = False
        for other in neighbors.get(sid, ()):
            orow = index.cell(other, ix, iy)
            if orow is None:
                continue
            if not _cell_is_open(orow, allow_unknown, exempt(other)):
                return False
            covered = True
        return covered
    candidates = point_candidates(view, point, resolution, view_index=index)
    if not candidates:
        return False
    primary = {key[0] for key in candidates}
    expanded = set(primary)
    for name in list(primary):
        expanded.update(neighbors.get(name, ()))
    covered = False
    for name in expanded:
        row = index.cell(name, ix, iy)
        if row is None:
            continue
        row_open = _cell_is_open(row, allow_unknown, exempt(name))
        if name in primary and not row_open:
            return False
        if row_open:
            covered = True
    return covered


def sweep_point_open(view, index, point, resolution, radius, sid=None,
                     allow_unknown=False, exempt_cells=None):
    """True when the center cell and every swept cell are covered passably."""
    sid_value = sid
    if sid_value is None and len(point) >= 4 and isinstance(point[3], str):
        sid_value = point[3]
    if not _sweep_cell_open(view, index, point, resolution, sid_value,
                            *swept_cells(point, resolution, 0.0)[0],
                            allow_unknown=allow_unknown, exempt_cells=exempt_cells):
        return False
    for ix, iy in swept_cells(point, resolution, radius):
        if not _sweep_cell_open(view, index, point, resolution, sid_value, ix, iy,
                                allow_unknown=allow_unknown, exempt_cells=exempt_cells):
            return False
    return True


def verify_path_points(view, points, resolution, *, allow_unknown=False,
                       view_index=None, radius=0.0, exempt_cells=None):
    """Final fail-closed check: every route point (and body sweep) is open."""
    if isinstance(resolution, bool) or not isinstance(resolution, (int, float)) \
            or not math.isfinite(resolution) or resolution <= 0:
        raise MapError('E_TRAV_VIEW_INVALID', 'resolution must be positive for route check')
    index = view_index if view_index is not None else ViewIndex(view)
    for number, point in enumerate(points or []):
        if not isinstance(point, (list, tuple)) or len(point) < 3:
            raise MapError('E_TRAV_VIEW_BLOCKED', 'route point %d malformed' % number)
        sid = point[3] if len(point) >= 4 and isinstance(point[3], str) else None
        if sid is not None:
            center_open = _sweep_cell_open(
                view, index, point, resolution, sid,
                *swept_cells(point, resolution, 0.0)[0], allow_unknown=allow_unknown,
                exempt_cells=exempt_cells)
        else:
            candidates = point_candidates(view, point, resolution, view_index=index)
            if not candidates:
                raise MapError('E_TRAV_VIEW_BLOCKED', 'view has no layers')
            center_open = any(_cell_is_open(index.cell(*key), allow_unknown,
                                            bool(exempt_cells and key in exempt_cells))
                              for key in candidates)
        if not center_open:
            candidates = point_candidates(view, point, resolution, view_index=index)
            first = candidates[0] if candidates else (sid or '?', 0, 0)
            raise MapError('E_TRAV_VIEW_BLOCKED',
                           'route point %d hits non-passable cell %s(%d,%d)' %
                           (number, first[0], first[1], first[2]))
        if radius and radius > 0:
            if not sweep_point_open(view, index, point, resolution, radius,
                                    sid=sid, allow_unknown=allow_unknown,
                                    exempt_cells=exempt_cells):
                raise MapError('E_TRAV_VIEW_BLOCKED',
                               'route point %d body sweep hits blocked/unknown area' % number)
    return True


def verify_route_path(view, points, resolution, *, allow_unknown=False,
                      view_index=None, radius=0.0, exempt_cells=None):
    """Final fail-closed check for a complete route including swept samples.

    Consecutive points on different support surfaces require a passable directed
    view edge for that exact cell transition; same-surface segments are sampled
    at sub-cell resolution so unknown holes between route points cannot be
    skipped.
    """
    index = view_index if view_index is not None else ViewIndex(view)
    pts = list(points or [])
    verify_path_points(view, pts, resolution, allow_unknown=allow_unknown,
                       view_index=index, radius=radius, exempt_cells=exempt_cells)
    def cell(point):
        return (int(math.floor(float(point[0]) / resolution + 1e-9)),
                int(math.floor(float(point[1]) / resolution + 1e-9)))
    def allowed(sid, point):
        ix, iy = cell(point)
        if sid is not None:
            if exempt_cells and (sid, ix, iy) in exempt_cells:
                return True
            row = index.cell(sid, ix, iy)
            if allow_unknown and row and row.get('class') == 'unknown':
                return True
            return bool(row and row.get('class') == 'passable' and row.get('passable'))
        candidates = point_candidates(view, point, resolution, view_index=index)
        for key in candidates:
            if exempt_cells and key in exempt_cells:
                return True
            row = index.cell(*key)
            if allow_unknown and row and row.get('class') == 'unknown':
                return True
            if row and row.get('class') == 'passable' and row.get('passable'):
                return True
        return False
    for number, (a, b) in enumerate(zip(pts, pts[1:])):
        if len(a) < 3 or len(b) < 3:
            raise MapError('E_TRAV_VIEW_BLOCKED', 'route segment %d malformed' % number)
        sid_a = a[3] if len(a) >= 4 and isinstance(a[3], str) else None
        sid_b = b[3] if len(b) >= 4 and isinstance(b[3], str) else None
        if sid_a is not None and sid_b is not None and sid_a != sid_b:
            ca, cb = cell(a), cell(b)
            if not index.edge_passable(sid_a, ca, sid_b, cb):
                raise MapError('E_TRAV_VIEW_BLOCKED',
                               'route transition %d %s%s->%s%s not passable in view' %
                               (number, sid_a, ca, sid_b, cb))
            if radius and radius > 0:
                length = math.dist(tuple(float(v) for v in a[:3]),
                                   tuple(float(v) for v in b[:3]))
                steps = max(1, int(math.ceil(length / (resolution * 0.5))))
                for k in range(steps + 1):
                    t = k / steps
                    sample = tuple(float(a[i]) + (float(b[i]) - float(a[i])) * t
                                   for i in range(3))
                    for sample_sid in (sid_a, sid_b):
                        if not sweep_point_open(view, index, sample, resolution,
                                               radius, sid=sample_sid,
                                               allow_unknown=allow_unknown,
                                               exempt_cells=exempt_cells):
                            raise MapError('E_TRAV_VIEW_BLOCKED',
                                           'route transition %d body sweep blocked' % number)
            continue
        if sid_a is None and sid_b is None:
            cand_a = point_candidates(view, a, resolution, view_index=index)
            cand_b = point_candidates(view, b, resolution, view_index=index)
            same_surface = any(ca[0] == cb[0] for ca in cand_a for cb in cand_b)
            if not same_surface and cand_a and cand_b:
                if not any(index.edge_passable(ca[0], (ca[1], ca[2]),
                                               cb[0], (cb[1], cb[2]))
                           for ca in cand_a for cb in cand_b):
                    raise MapError('E_TRAV_VIEW_BLOCKED',
                                   'route transition %d crosses non-passable edge' % number)
                continue
        length = math.dist(tuple(float(v) for v in a[:3]),
                           tuple(float(v) for v in b[:3]))
        steps = max(1, int(math.ceil(length / (resolution * 0.5))))
        sid = sid_a or sid_b
        for k in range(1, steps + 1):
            t = k / steps
            sample = tuple(float(a[i]) + (float(b[i]) - float(a[i])) * t
                           for i in range(3))
            if radius and radius > 0:
                ok = sweep_point_open(view, index, sample, resolution, radius,
                                      sid=sid, allow_unknown=allow_unknown,
                                      exempt_cells=exempt_cells)
            else:
                ok = allowed(sid, sample)
            if not ok:
                raise MapError('E_TRAV_VIEW_BLOCKED',
                               'route segment %d crosses non-passable cell at %r' %
                               (number, sample))
    return True


def passable_cells(view):
    return {(key[0], key[1], key[2])
            for key, cell in ViewIndex(view).cells.items()
            if cell.get('class') == 'passable' and cell.get('passable')}

def load_preflight_view(view_path, *, profile_path=None, policy_path=None,
                        scenario=None, execution_domain='simulation', target='x86_sim',
                        now=None, support_map=None):
    """Load and validate an exact static view before a runner/node consumes it."""
    if execution_domain != 'simulation' or target != 'x86_sim':
        raise MapError('E_TRAV_DOMAIN', 'traversability map is x86 simulation only')
    if not profile_path:
        raise MapError('E_TRAV_PROFILE_MISSING', 'profile_path is required')
    if not policy_path:
        raise MapError('E_TRAV_POLICY_MISSING', 'policy_path is required')
    if not scenario:
        raise MapError('E_TRAV_SCENARIO_MISSING', 'scenario is required')
    view = load_view(view_path, profile_path=profile_path, policy_path=policy_path,
                     scenario=scenario, execution_domain=execution_domain,
                     target=target, now=now)
    if support_map is not None:
        verify_view_for_map(view, support_map)
    return view


def verify_view_for_map(view, mapping):
    """Validate a view and require it to reference the exact supplied map.

    The validated index is cached per live view object/content digest so a
    planner worker does not re-hash the whole multi-megabyte view per replan.
    """
    key = None
    if isinstance(view, dict):
        key = (id(view), view.get('view_id'), view.get('content_sha256'))
    cached = _VIEW_CACHE.get(key) if key is not None else None
    if cached is None:
        validate_view(view)
        index = ViewIndex(view, validate=False)
        if key is not None:
            if len(_VIEW_CACHE) > 16:
                _VIEW_CACHE.clear()
            _VIEW_CACHE[key] = index
    else:
        index = cached
    source = ((view.get('source') or {}).get('support_map') or {})
    if source.get('map_id') != mapping.get('map_id') \
            or int(source.get('map_version', -1)) != int(mapping.get('map_version', -2)):
        raise MapError('E_TRAV_MAP_MISMATCH', 'view map identity differs')
    if source.get('artifact_sha256') != digest_value(mapping):
        raise MapError('E_TRAV_DIGEST', 'view source map digest differs')
    # The verified pair is immutable. Avoid scanning every cell in each
    # waypoint selection and local planning tick.
    if index.static_box_cells is None:
        index.static_box_cells = static_obstacle_exempt_cells(view, mapping)
    return index

def check_runtime_speed(view, speed):
    """Re-check stopping margin for the actual runtime speed before motion."""
    if isinstance(speed, bool) or not isinstance(speed, (int, float)) \
            or not math.isfinite(speed) or speed < 0:
        raise MapError('E_TRAV_BRAKE_BOUNDARY', 'runtime speed must be finite nonnegative')
    limits = (view.get('capability') or {}).get('limits') or {}
    brake = limits.get('brake') or {}
    conditions = limits.get('conditions') or {}
    decel = _finite(brake.get('max_decel_mps2'), 'brake.max_decel_mps2', positive=True)
    latency = _finite(brake.get('latency_s'), 'brake.latency_s', nonnegative=True)
    margin = _finite(conditions.get('brake_margin_m'), 'conditions.brake_margin_m',
                     nonnegative=True)
    stopping = speed * latency + (speed * speed) / (2.0 * decel)
    if stopping > margin + 1e-12:
        raise MapError('E_TRAV_BRAKE_BOUNDARY',
                       'runtime stopping %.6f exceeds brake margin %.6f at speed %.3f' %
                       (stopping, margin, speed))
    return round(stopping, 6)
