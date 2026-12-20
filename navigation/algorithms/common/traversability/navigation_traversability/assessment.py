"""Fixture-driven offline TraversabilityAssessment per v9.1 contract.

Pure library only: no ROS, no online consumer, and never a motion permit.
"""
import hashlib
import json


class TraversabilityError(Exception):
    def __init__(self, code, detail):
        self.code = code
        self.detail = detail
        super().__init__('%s: %s' % (code, detail))


def _require(mapping, name, code='E_TRAV_OBSERVATION_INVALID'):
    value = mapping.get(name)
    if value is None or value == '':
        raise TraversabilityError(code, 'missing required field: %s' % name)
    return value


def _tested_value(profile, block_name, field):
    block = profile.get(block_name) or {}
    item = block.get(field) if block_name == 'capability' else block
    if not isinstance(item, dict):
        raise TraversabilityError('E_TRAV_CAPABILITY_UNVERIFIED',
                                  '%s.%s missing' % (block_name, field))
    if item.get('level') != 'tested' or item.get('composition_use') != 'allowed' \
            or not item.get('report'):
        raise TraversabilityError('E_TRAV_CAPABILITY_UNVERIFIED',
                                  '%s.%s is not tested+allowed' % (block_name, field))
    return float(item['value'] if 'value' in item else item['max_decel_mps2']
                 if field == 'max_decel_mps2' else item.get('latency_s'))


def _limits(profile):
    caps = profile.get('capability') or {}
    limit = {}
    for field in ('max_slope_deg', 'max_step_height_m', 'max_roughness_m',
                  'max_speed_mps', 'min_clearance_m'):
        limit[field] = _tested_value(profile, 'capability', field)
    brake = profile.get('brake') or {}
    nested = isinstance(brake.get('max_decel_mps2'), dict)
    for field in ('max_decel_mps2', 'latency_s'):
        block = brake.get(field) if nested else brake
        if not isinstance(block, dict) or block.get('level') != 'tested' \
                or block.get('composition_use') != 'allowed' or not block.get('report'):
            raise TraversabilityError('E_TRAV_CAPABILITY_UNVERIFIED',
                                      'brake.%s is not tested+allowed' % field)
        raw = block.get(field) if nested else block.get(field)
        value = raw.get(field, raw.get('value')) if isinstance(raw, dict) else raw
        if value is None:
            raise TraversabilityError('E_TRAV_CAPABILITY_UNVERIFIED',
                                      'brake.%s value missing' % field)
        limit[field] = float(value)
    return limit


def _validity(observation, now):
    validity = _require(observation, 'validity')
    if 'max_age_s' in validity:
        age = now - float(observation['stamp'])
        if age > float(validity['max_age_s']) + 1e-9:
            raise TraversabilityError('E_TRAV_OBSERVATION_EXPIRED',
                                      'age %.3fs exceeds %.3fs' % (age, validity['max_age_s']))
        return float(observation['stamp']) + float(validity['max_age_s'])
    if 'valid_until' in validity:
        if now > float(validity['valid_until']) + 1e-9:
            raise TraversabilityError('E_TRAV_OBSERVATION_EXPIRED',
                                      'now %.3f after valid_until %.3f'
                                      % (now, validity['valid_until']))
        return float(validity['valid_until'])
    raise TraversabilityError('E_TRAV_OBSERVATION_INVALID', 'validity needs max_age_s or valid_until')


def _brake(conditions, coverage, limits):
    speed = float(conditions.get('speed_mps', 0.0))
    if speed < 0:
        raise TraversabilityError('E_TRAV_CONDITIONS_MISSING', 'speed_mps must be >= 0')
    max_speed = limits['max_speed_mps']
    if speed > max_speed + 1e-12:
        raise TraversabilityError('E_TRAV_BRAKE_BOUNDARY',
                                  'speed %.3f exceeds max_speed %.3f' % (speed, max_speed))
    decel = limits['max_decel_mps2']
    if decel <= 0:
        raise TraversabilityError('E_TRAV_BRAKE_BOUNDARY', 'brake decel must be > 0')
    stopping = speed * limits['latency_s'] + (speed * speed) / (2.0 * decel)
    margin = coverage.get('brake_margin_m')
    if margin is not None and stopping > float(margin) + 1e-12:
        raise TraversabilityError('E_TRAV_BRAKE_BOUNDARY',
                                  'stopping %.3fm exceeds margin %.3fm' % (stopping, float(margin)))
    return {'speed_mps': speed, 'stopping_distance_m': round(stopping, 6),
            'margin_m': None if margin is None else float(margin), 'within_boundary': True}


def _cell(cell, limits):
    if cell.get('tested_prohibited'):
        raise TraversabilityError('E_TRAV_CAPABILITY_UNVERIFIED',
                                  'cell %s marked tested+prohibited' % cell.get('cell_id'))
    clearance = cell.get('clearance_m')
    base = {'cell_id': cell.get('cell_id'), 'x': cell.get('x'), 'y': cell.get('y'),
            'clearance_min_m': clearance}
    if cell.get('unknown'):
        return dict(base, **{'class': 'unknown', 'cost': None,
                             'constraints': ['unknown_policy:keep_unknown'],
                             'reason': 'unknown'})
    required = ('slope_deg', 'step_height_m', 'roughness_m', 'clearance_m')
    if any(cell.get(name) is None for name in required) or cell.get('supported') is False:
        reason = 'unsupported' if cell.get('supported') is False else 'missing_terrain_data'
        return dict(base, **{'class': 'infeasible', 'cost': None,
                             'constraints': [reason], 'reason': reason})
    exceed = []
    if float(cell['slope_deg']) > limits['max_slope_deg'] + 1e-12:
        exceed.append('slope_deg')
    if float(cell['step_height_m']) > limits['max_step_height_m'] + 1e-12:
        exceed.append('step_height_m')
    if float(cell['roughness_m']) > limits['max_roughness_m'] + 1e-12:
        exceed.append('roughness_m')
    if float(cell['clearance_m']) < limits['min_clearance_m'] - 1e-12:
        exceed.append('min_clearance_m')
    if exceed:
        return dict(base, **{'class': 'infeasible', 'cost': None,
                             'constraints': exceed,
                             'reason': 'capability_exceeds:' + ','.join(exceed)})
    utilization = max(
        float(cell['slope_deg']) / limits['max_slope_deg'] if limits['max_slope_deg'] else 0.0,
        float(cell['step_height_m']) / limits['max_step_height_m'] if limits['max_step_height_m'] else 0.0,
        float(cell['roughness_m']) / limits['max_roughness_m'] if limits['max_roughness_m'] else 0.0,
        limits['min_clearance_m'] / float(cell['clearance_m']) if float(cell['clearance_m']) else 1.0)
    if utilization >= 0.9:
        return dict(base, **{'class': 'risky', 'cost': round(1.0 + utilization, 6),
                             'constraints': ['near_capability_limit'],
                             'reason': 'utilization=%.3f' % utilization})
    return dict(base, **{'class': 'free', 'cost': 0.0, 'constraints': [], 'reason': 'ok'})


def assess(observation, context):
    """Return a TraversabilityAssessment dict; raises TraversabilityError on invalid input."""
    for name in ('observation_id', 'map_id', 'map_version', 'frame', 'stamp',
                 'coverage', 'unknown_policy', 'cells'):
        _require(observation, name)
    for name in ('robot', 'robot_id', 'capability_version', 'map_id', 'map_version',
                 'now', 'conditions', 'assessment_version', 'provenance'):
        _require(context, name, 'E_TRAV_CONDITIONS_MISSING')
    if observation['unknown_policy'] != 'keep_unknown':
        raise TraversabilityError('E_TRAV_UNKNOWN_AS_FREE',
                                  'unknown_policy must be keep_unknown')
    if observation['map_id'] != context['map_id'] \
            or int(observation['map_version']) != int(context['map_version']):
        raise TraversabilityError('E_TRAV_MAP_MISMATCH', 'observation map identity mismatch')
    profile = context['robot']
    if profile.get('robot_id') != context['robot_id']:
        raise TraversabilityError('E_TRAV_ROBOT_MISMATCH', 'profile robot_id mismatch')
    limits = _limits(profile)
    valid_until = _validity(observation, float(context['now']))
    brake = _brake(context['conditions'], observation['coverage'], limits)
    cells = [_cell(cell, limits) for cell in observation['cells']]
    counts = {name: sum(1 for cell in cells if cell['class'] == name)
              for name in ('free', 'risky', 'infeasible', 'unknown')}
    identity = {
        'observation_id': observation['observation_id'],
        'map_id': observation['map_id'], 'map_version': observation['map_version'],
        'robot_id': context['robot_id'], 'capability_version': context['capability_version'],
        'assessment_version': context['assessment_version'],
        'conditions': context['conditions'],
    }
    digest = hashlib.sha256(json.dumps(identity, sort_keys=True).encode('utf-8')).hexdigest()
    result = {
        'assessment_id': 'trav-' + digest[:16],
        'map_id': observation['map_id'], 'map_version': observation['map_version'],
        'frame': observation['frame'],
        'robot_id': context['robot_id'],
        'capability_version': context['capability_version'],
        'conditions': context['conditions'],
        'cells': cells,
        'summary': counts,
        'unknown_policy': observation['unknown_policy'],
        'validity': {'valid_until': valid_until},
        'assessment_version': context['assessment_version'],
        'provenance': dict(context['provenance'], observation_source=observation.get('source')),
        'grants_motion': False,
        'brake': brake,
    }
    if 'evidence_ref' in context:
        result['evidence_ref'] = context['evidence_ref']
    content = {key: value for key, value in result.items() if key != 'content_sha256'}
    content['limits'] = limits
    result['content_sha256'] = hashlib.sha256(
        json.dumps(content, sort_keys=True, ensure_ascii=False,
                   separators=(',', ':')).encode('utf-8')).hexdigest()
    return result
