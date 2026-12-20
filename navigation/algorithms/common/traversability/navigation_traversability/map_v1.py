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
    if binding and binding.get('vehicle_model') != 'generic_sim':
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
            item = evaluate_cell(obs_cells.get(key), resolved['limits'])
            item_out = {'ix': int(ix), 'iy': int(iy), 'surface_id': sid}
            item_out.update(item)
            obs_item = obs_cells.get(key) or {}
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
            target = raw_edge.get('to')
            if target not in surfaces or surfaces[target].get('traversability') != 'supported':
                continue
            target_cells = _cells_for_surface(surfaces[target], resolution)
            pairs = _nearest_pairs(source_cells, target_cells)
            edge = {'from': sid, 'to': target, 'kind': raw_edge.get('kind', 'step'),
                    'bidirectional': bool(raw_edge.get('bidirectional', False))}
            for source_cell, target_cell in pairs:
                forward = _evaluate_transition(edge, (source_cell, target_cell),
                                               source_surface, surfaces[target],
                                               cells_result, obs_cells, resolution,
                                               resolved['limits'])
                entry = {'from_surface': sid, 'to_surface': target,
                         'from_cell': [int(source_cell[0]), int(source_cell[1])],
                         'to_cell': [int(target_cell[0]), int(target_cell[1])],
                         'kind': edge['kind'], 'direction': 'forward'}
                entry.update(forward)
                edge_entries.append(entry)
                edge_counts[forward['class']] = edge_counts.get(forward['class'], 0) + 1
                if edge['bidirectional']:
                    reverse = _evaluate_transition(edge, (target_cell, source_cell),
                                                   surfaces[target], source_surface,
                                                   cells_result, obs_cells, resolution,
                                                   resolved['limits'])
                    rev = {'from_surface': target, 'to_surface': sid,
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
    if view.get('unknown_policy') != 'keep_unknown':
        raise MapError('E_TRAV_UNKNOWN_AS_FREE', 'unknown policy must keep_unknown')
    if view.get('static_unknown_passable') is not False:
        raise MapError('E_TRAV_UNKNOWN_AS_FREE', 'static unknown must be impassable')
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
    for layer in view.get('layers') or []:
        for cell in layer.get('cells') or []:
            if cell.get('class') != 'passable' and cell.get('passable'):
                raise MapError('E_TRAV_VIEW_INVALID', 'non-passable cell marked passable')
            if cell.get('class') == 'unknown' and cell.get('passable'):
                raise MapError('E_TRAV_UNKNOWN_AS_FREE', 'static unknown cell is passable')
    if now is not None:
        validity = (view.get('source', {}).get('terrain_observation') or {}).get('validity')
        if validity and 'valid_until' in validity and now > float(validity['valid_until']) + 1e-9:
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
        self.cells = {}
        for layer in view.get('layers') or []:
            sid = layer['surface_id']
            for cell in layer.get('cells') or []:
                self.cells[(sid, int(cell['ix']), int(cell['iy']))] = cell
        self.edges = {}
        for edge in view.get('edges') or []:
            key = (edge['from_surface'], tuple(edge['from_cell']),
                   edge['to_surface'], tuple(edge['to_cell']))
            self.edges[key] = edge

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
    best = min(abs(value - z) for value in layers.values())
    candidates = [(name, ix, iy) for name, value in sorted(layers.items())
                  if abs(abs(value - z) - best) <= 1e-9]
    existing = [key for key in candidates if index.cell(*key) is not None]
    return existing or candidates


def verify_path_points(view, points, resolution, *, allow_unknown=False,
                       view_index=None):
    """Final fail-closed check: every route point must hit a passable view cell."""
    if isinstance(resolution, bool) or not isinstance(resolution, (int, float)) \
            or not math.isfinite(resolution) or resolution <= 0:
        raise MapError('E_TRAV_VIEW_INVALID', 'resolution must be positive for route check')
    index = view_index if view_index is not None else ViewIndex(view)
    for number, point in enumerate(points or []):
        if not isinstance(point, (list, tuple)) or len(point) < 3:
            raise MapError('E_TRAV_VIEW_BLOCKED', 'route point %d malformed' % number)
        candidates = point_candidates(view, point, resolution, view_index=index)
        if not candidates:
            raise MapError('E_TRAV_VIEW_BLOCKED', 'view has no layers')
        passed = False
        for key in candidates:
            cell = index.cell(*key)
            if allow_unknown and cell and cell.get('class') == 'unknown':
                passed = True
                break
            if cell and cell.get('class') == 'passable' and cell.get('passable'):
                passed = True
                break
        if not passed:
            raise MapError('E_TRAV_VIEW_BLOCKED',
                           'route point %d hits non-passable cell %s(%d,%d)' %
                           (number, candidates[0][0], candidates[0][1], candidates[0][2]))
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
