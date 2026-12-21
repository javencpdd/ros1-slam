"""Runtime live-terrain evaluation over a static traversability_map/v1 view.

The static view is read-only.  Live observations share the same resolved
capability limits and can only tighten the static allowed set: static blocked
or static unknown cells never become passable.  A static-passable cell with
missing/stale/unknown live evidence is not passable until fresh complete
evidence is supplied.
"""
import copy
import math

from .map_v1 import (MapError, ViewIndex, evaluate_cell, validate_view,
                     validate_view_time, point_candidates, swept_cells,
                     _finite_measure)

LIVE_REQUIRED = ('step_height_m', 'slope_deg', 'roughness_m',
                 'overhead_clearance_m', 'support_width_m')


def _validate_live_observation(view, observation):
    if not isinstance(observation, dict):
        raise MapError('E_TRAV_OBSERVATION_INVALID', 'live observation must be an object')
    source = view.get('source') or {}
    static_map = source.get('support_map') or {}
    if observation.get('map_id') not in (None, static_map.get('map_id')) \
            or (observation.get('map_version') is not None
                and int(observation['map_version']) != int(static_map.get('map_version'))):
        raise MapError('E_TRAV_MAP_MISMATCH', 'live observation map identity differs')
    frame = observation.get('frame')
    if not frame or frame != static_map.get('frame'):
        raise MapError('E_TRAV_MAP_MISMATCH', 'live observation frame differs')
    if observation.get('unknown_policy') != 'keep_unknown':
        raise MapError('E_TRAV_UNKNOWN_AS_FREE', 'live unknown_policy must keep_unknown')
    if observation.get('tf') is not None:
        tf = observation.get('tf')
        if not isinstance(tf, dict) or tf.get('source_frame') != frame \
                or tf.get('target_frame') != frame:
            raise MapError('E_TRAV_MAP_MISMATCH', 'live observation TF mismatch')


def _fresh(observation, now):
    validity = observation.get('validity')
    if not isinstance(validity, dict):
        return False, 'missing_validity'
    stamp = observation.get('stamp')
    if 'max_age_s' in validity:
        if not _finite_measure(stamp) or now is None:
            return False, 'missing_stamp_or_clock'
        age = float(now) - float(stamp)
        if age < -0.5:
            return False, 'observation_from_future'
        if age > float(validity['max_age_s']) + 1e-9:
            return False, 'observation_expired'
    elif 'valid_until' in validity:
        if now is None or now > float(validity['valid_until']) + 1e-9:
            return False, 'observation_expired'
    else:
        return False, 'missing_validity'
    if observation.get('stale') is True or observation.get('clock_regressed') is True \
            or observation.get('packet_lost') is True:
        return False, observation.get('fault_reason') or 'observation_invalidated'
    return True, 'ok'


def _observation_cells(observation):
    raw = observation.get('cells')
    out = {}
    if isinstance(raw, dict):
        for key, value in raw.items():
            if isinstance(value, dict):
                sid = value.get('surface_id', key[0] if isinstance(key, (list, tuple)) else None)
                ix = value.get('ix', key[1] if isinstance(key, (list, tuple)) and len(key) > 2 else None)
                iy = value.get('iy', key[2] if isinstance(key, (list, tuple)) and len(key) > 2 else None)
                if sid is not None and ix is not None and iy is not None:
                    out[(str(sid), int(ix), int(iy))] = value
    elif isinstance(raw, list):
        for value in raw:
            if isinstance(value, dict) and {
                    'surface_id', 'ix', 'iy'}.issubset(value):
                out[(str(value['surface_id']), int(value['ix']), int(value['iy']))] = value
    return out


def _static_result(observation_cell, limits, *, class_name, reason, transition,
                   constraints=None):
    result = dict(observation_cell or {})
    result.update({'class': class_name, 'passable': False, 'cost': None,
                   'reason': reason, 'transition': transition,
                   'constraints': list(constraints or [reason])})
    if observation_cell is not None:
        live = evaluate_cell(observation_cell, limits)
        result['live_evaluated'] = bool(live.get('passable'))
    return result


def evaluate_live(view, observation, now=None, validated=False):
    """Re-evaluate a static view with a fresh live terrain observation.

    Static blocked/unknown cells are locked impassable.  Static passable cells
    require fresh complete live geometry within the same resolved limits.
    ``validated`` may be set only when the caller loaded the immutable view
    through the full preflight validator; the cheap path still enforces the
    static validity window on every observation.
    """
    if validated:
        validate_view_time(view, now)
    else:
        validate_view(view, now=now)
    _validate_live_observation(view, observation)
    fresh, fresh_reason = _fresh(observation, now)
    limits = copy.deepcopy((view.get('capability') or {}).get('limits') or {})
    static_cells = {}
    for layer in view.get('layers') or []:
        sid = layer['surface_id']
        for cell in layer.get('cells') or []:
            static_cells[(sid, int(cell['ix']), int(cell['iy']))] = cell
    live_cells = _observation_cells(observation) if fresh else {}
    results = {}
    transitions = []
    for key, static_cell in sorted(static_cells.items()):
        live_cell = live_cells.get(key)
        static_class = static_cell.get('class')
        if static_class == 'blocked':
            result = _static_result(live_cell, limits, class_name='blocked',
                                    reason=static_cell.get('reason') or 'static_blocked',
                                    transition='static_blocked_locked',
                                    constraints=static_cell.get('constraints'))
        elif static_class != 'passable' or not static_cell.get('passable'):
            result = _static_result(live_cell, limits, class_name='unknown',
                                    reason='static_unknown_cannot_be_opened',
                                    transition='static_unknown_locked',
                                    constraints=['static_unknown'])
        elif not fresh:
            result = _static_result(live_cell, limits, class_name='unknown',
                                    reason=fresh_reason, transition='hold_stale',
                                    constraints=['live_observation_' + fresh_reason])
        elif live_cell is None or not live_cell.get('covered', False):
            result = _static_result(live_cell, limits, class_name='unknown',
                                    reason='live_missing', transition='live_missing',
                                    constraints=['live_missing'])
        elif live_cell.get('unknown'):
            result = _static_result(live_cell, limits, class_name='unknown',
                                    reason='live_marked_unknown', transition='live_unknown',
                                    constraints=['live_unknown'])
        else:
            evaluated = evaluate_cell(live_cell, limits)
            result = dict(live_cell)
            result.update(evaluated)
            result['transition'] = 'live_evaluated'
        result['static_class'] = static_class
        result['static_passable'] = bool(static_cell.get('passable'))
        result['live_present'] = live_cell is not None
        results[key] = result
        if result.get('transition') != 'live_evaluated' or not result.get('passable'):
            transitions.append({'cell': list(key), 'class': result.get('class'),
                                'passable': bool(result.get('passable')),
                                'transition': result.get('transition'),
                                'reason': result.get('reason')})

    edges = {}
    for edge in view.get('edges') or []:
        source = (edge['from_surface'], tuple(int(v) for v in edge['from_cell']))
        target = (edge['to_surface'], tuple(int(v) for v in edge['to_cell']))
        a = results.get((source[0], source[1][0], source[1][1]))
        b = results.get((target[0], target[1][0], target[1][1]))
        static_ok = edge.get('class') == 'passable' and edge.get('passable')
        if not static_ok:
            state = {'class': edge.get('class') or 'blocked', 'passable': False,
                     'reason': 'static_edge_not_passable',
                     'constraints': edge.get('constraints') or []}
        elif not fresh:
            state = {'class': 'unknown', 'passable': False,
                     'reason': fresh_reason, 'constraints': ['hold_stale']}
        elif a is None or b is None or not a.get('passable') or not b.get('passable'):
            state = {'class': 'blocked', 'passable': False,
                     'reason': 'live_endpoint_not_passable',
                     'constraints': ['live_endpoint_not_passable']}
        else:
            kind = edge.get('kind', 'step')
            za = a.get('z_mean')
            zb = b.get('z_mean')
            if not (_finite_measure(za) and _finite_measure(zb)):
                state = {'class': 'unknown', 'passable': False,
                         'reason': 'live_edge_geometry_missing',
                         'constraints': ['live_edge_geometry_missing']}
            else:
                dz = abs(float(zb) - float(za))
                violation = None
                if kind == 'slope':
                    resolution = float(((view.get('source') or {}).get('support_map') or
                                        {}).get('resolution') or 0.0)
                    run = math.hypot(float(target[1][0] - source[1][0]),
                                     float(target[1][1] - source[1][1])) * resolution
                    if run <= 1e-9:
                        violation = 'live_slope_run_unknown'
                    elif math.degrees(math.atan2(dz, run)) > float(
                            limits.get('max_slope_deg', 0.0)) + 1e-12:
                        violation = 'live_max_slope_deg'
                elif dz > float(limits.get('max_step_height_m', 0.0)) + 1e-12:
                    violation = 'live_max_step_height_m'
                if violation:
                    state = {'class': 'blocked', 'passable': False,
                             'reason': 'live_geometry_exceeds:' + violation,
                             'constraints': [violation], 'measure': {'dz': round(dz, 6)}}
                else:
                    state = {'class': 'passable', 'passable': True,
                             'reason': 'within_capability', 'constraints': [],
                             'measure': {'dz': round(dz, 6)}}
        edges[(source[0], source[1], target[0], target[1])] = state

    summary = {
        'cells': {
            'total': len(results),
            'passable': sum(1 for row in results.values() if row.get('passable')),
            'blocked': sum(1 for row in results.values() if row.get('class') == 'blocked'),
            'unknown': sum(1 for row in results.values() if row.get('class') == 'unknown'),
        },
        'edges': {
            'total': len(edges),
            'passable': sum(1 for row in edges.values() if row.get('passable')),
        },
    }
    return {
        'schema': 'traversability_live_evaluation/v1',
        'status': 'ready' if fresh else 'hold',
        'reason': fresh_reason,
        'view_id': view.get('view_id'),
        'content_sha256': view.get('content_sha256'),
        'observation_id': observation.get('observation_id'),
        'observation_stamp': observation.get('stamp'),
        'observation_validity': copy.deepcopy(observation.get('validity')),
        'evaluated_at': now,
        'limits': limits,
        'cells': results,
        'edges': edges,
        'summary': summary,
        'transitions': transitions,
        'grants_motion': False,
    }


def _cell_open(row, allow_unknown=False):
    if not row:
        return False
    if allow_unknown and row.get('class') == 'unknown':
        return True
    return bool(row.get('class') == 'passable' and row.get('passable'))


def _live_cell_ok(evaluation, key):
    row = (evaluation.get('cells') or {}).get(key)
    return bool(row and row.get('passable'))


def _choose_live_cell(view, index, evaluation, point, resolution, sid=None,
                      allow_unknown=False):
    """Pick an open static+live cell for a path point (primary surface first)."""
    if sid is not None:
        ix = int(math.floor(float(point[0]) / resolution + 1e-9))
        iy = int(math.floor(float(point[1]) / resolution + 1e-9))
        key = (sid, ix, iy)
        row = index.cell(*key)
        if _cell_open(row, allow_unknown) and _live_cell_ok(evaluation, key):
            return key
        return None
    for key in point_candidates(view, point, resolution, view_index=index):
        row = index.cell(*key)
        if _cell_open(row, allow_unknown) and _live_cell_ok(evaluation, key):
            return key
    return None


def _live_sweep_open(view, index, evaluation, point, resolution, radius,
                     sid=None, allow_unknown=False):
    neighbors = getattr(index, 'neighbors', {}) or {}
    if sid is not None:
        primary = {sid}
    else:
        primary = {key[0] for key in point_candidates(view, point, resolution,
                                                       view_index=index)}
    if not primary:
        return False
    expanded = set(primary)
    for name in list(primary):
        expanded.update(neighbors.get(name, ()))
    for ix, iy in swept_cells(point, resolution, radius):
        covered = False
        for name in primary:
            static_row = index.cell(name, ix, iy)
            if static_row is None:
                continue
            if not _cell_open(static_row, allow_unknown):
                return False
            if not _live_cell_ok(evaluation, (name, ix, iy)):
                return False
            covered = True
        if covered:
            continue
        for name in expanded - primary:
            static_row = index.cell(name, ix, iy)
            if static_row is None:
                continue
            if not _cell_open(static_row, allow_unknown):
                return False
            if _live_cell_ok(evaluation, (name, ix, iy)):
                covered = True
            else:
                return False
        if not covered:
            return False
    return True


def verify_live_route_path(view, evaluation, points, resolution, *, radius=0.0,
                           allow_unknown=False, view_index=None, now=None,
                           validated=False):
    """Verify a continuous reference/actual trajectory against live terrain.

    Every sampled centerline point and body-swept cell must be closed-passable
    in both the static view and live evaluation; surface changes require an
    authorized directed edge that is also live-passable.
    """
    if isinstance(resolution, bool) or not isinstance(resolution, (int, float)) \
            or not math.isfinite(resolution) or resolution <= 0:
        raise MapError('E_TRAV_VIEW_INVALID', 'resolution must be positive')
    precheck = live_route_check(view, evaluation, [], now=now, validated=validated)
    if not precheck.get('ok'):
        raise MapError(str(precheck.get('reason') or 'E_TRAV_LIVE_HOLD').split(':', 1)[0],
                       'live evaluation not usable')
    index = view_index if view_index is not None else ViewIndex(view)
    pts = list(points or [])
    if not pts:
        raise MapError('E_TRAV_ROUTE_MISSING', 'route has no points')
    for number, point in enumerate(pts):
        if not isinstance(point, (list, tuple)) or len(point) < 3:
            raise MapError('E_TRAV_VIEW_BLOCKED', 'route point %d malformed' % number)
        sid = point[3] if len(point) >= 4 and isinstance(point[3], str) else None
        if not _live_sweep_open(view, index, evaluation, point, resolution, radius,
                                sid=sid, allow_unknown=allow_unknown):
            raise MapError('E_TRAV_LIVE_BLOCKED',
                           'route point %d or body sweep is not live-passable' % number)
    previous_key = None
    for number, (a, b) in enumerate(zip(pts, pts[1:])):
        sid_a = a[3] if len(a) >= 4 and isinstance(a[3], str) else None
        sid_b = b[3] if len(b) >= 4 and isinstance(b[3], str) else None
        length = math.dist(tuple(float(v) for v in a[:3]),
                           tuple(float(v) for v in b[:3]))
        steps = max(1, int(math.ceil(length / (resolution * 0.5))))
        if sid_a is not None and sid_b is not None and sid_a != sid_b:
            ca = (int(math.floor(float(a[0]) / resolution + 1e-9)),
                  int(math.floor(float(a[1]) / resolution + 1e-9)))
            cb = (int(math.floor(float(b[0]) / resolution + 1e-9)),
                  int(math.floor(float(b[1]) / resolution + 1e-9)))
            if not index.edge_passable(sid_a, ca, sid_b, cb):
                raise MapError('E_TRAV_VIEW_BLOCKED',
                               'transition %d has no passable directed view edge' % number)
            if not live_edge_passable(view, evaluation, {
                    'from_surface': sid_a, 'from_cell': ca,
                    'to_surface': sid_b, 'to_cell': cb}):
                raise MapError('E_TRAV_LIVE_EDGE_BLOCKED',
                               'transition %d is not live-passable' % number)
        for k in range(steps + 1):
            t = k / steps
            sample = tuple(float(a[i]) + (float(b[i]) - float(a[i])) * t
                           for i in range(3))
            sample_sid = None
            if sid_a is not None and sid_a == sid_b:
                sample_sid = sid_a
            elif sid_a is not None and sid_b is None:
                sample_sid = sid_a
            elif sid_b is not None and sid_a is None:
                sample_sid = sid_b
            if not _live_sweep_open(view, index, evaluation, sample, resolution,
                                    radius, sid=sample_sid,
                                    allow_unknown=allow_unknown):
                raise MapError('E_TRAV_LIVE_BLOCKED',
                               'route segment %d sweep hits non-live-passable cell' % number)
            chosen = _choose_live_cell(view, index, evaluation, sample, resolution,
                                       sid=sample_sid, allow_unknown=allow_unknown)
            if chosen is None:
                raise MapError('E_TRAV_LIVE_BLOCKED',
                               'route segment %d has no live-passable cell' % number)
            if previous_key is not None and chosen != previous_key:
                psid, pix, piy = previous_key
                csid, cix, ciy = chosen
                if psid != csid:
                    if not index.edge_passable(psid, (pix, piy), csid, (cix, ciy)):
                        raise MapError('E_TRAV_VIEW_BLOCKED',
                                       'segment %d crosses unauthorized surface edge' % number)
                    if not live_edge_passable(view, evaluation, {
                            'from_surface': psid, 'from_cell': (pix, piy),
                            'to_surface': csid, 'to_cell': (cix, ciy)}):
                        raise MapError('E_TRAV_LIVE_EDGE_BLOCKED',
                                       'segment %d live surface edge blocked' % number)
            previous_key = chosen
    return True


def live_edge_passable(view, evaluation, edge):
    if not isinstance(evaluation, dict) or evaluation.get('status') != 'ready':
        return False
    if evaluation.get('view_id') != view.get('view_id') \
            or evaluation.get('content_sha256') != view.get('content_sha256'):
        return False
    key = (edge.get('from_surface'), tuple(edge.get('from_cell') or ()),
           edge.get('to_surface'), tuple(edge.get('to_cell') or ()))
    state = (evaluation.get('edges') or {}).get(key)
    return bool(state and state.get('passable'))


def live_route_check(view, evaluation, cells, now=None, validated=False):
    """Verify every route cell (and adjoining view edge) is live-passable."""
    if not isinstance(evaluation, dict):
        return {'ok': False, 'reason': 'E_TRAV_LIVE_MISSING'}
    try:
        if validated:
            validate_view_time(view, now)
        else:
            validate_view(view, now=now)
    except MapError as error:
        return {'ok': False, 'reason': error.code}
    if evaluation.get('status') != 'ready':
        return {'ok': False, 'reason': 'E_TRAV_LIVE_HOLD:' + str(evaluation.get('reason'))}
    if now is not None:
        validity = evaluation.get('observation_validity')
        stamp = evaluation.get('observation_stamp')
        if isinstance(validity, dict) and 'max_age_s' in validity:
            if not _finite_measure(stamp) or not _finite_measure(now):
                return {'ok': False, 'reason': 'E_TRAV_LIVE_HOLD:missing_stamp_or_clock'}
            age = float(now) - float(stamp)
            if age < -0.5:
                return {'ok': False, 'reason': 'E_TRAV_LIVE_HOLD:observation_from_future'}
            if age > float(validity['max_age_s']) + 1e-9:
                return {'ok': False, 'reason': 'E_TRAV_LIVE_HOLD:observation_expired'}
        elif isinstance(validity, dict) and 'valid_until' in validity:
            if now > float(validity['valid_until']) + 1e-9:
                return {'ok': False, 'reason': 'E_TRAV_LIVE_HOLD:observation_expired'}
    if evaluation.get('view_id') != view.get('view_id') \
            or evaluation.get('content_sha256') != view.get('content_sha256'):
        return {'ok': False, 'reason': 'E_TRAV_DIGEST'}
    view_edges = {}
    for edge in view.get('edges') or []:
        key = (edge['from_surface'], tuple(int(v) for v in edge['from_cell']),
               edge['to_surface'], tuple(int(v) for v in edge['to_cell']))
        view_edges[key] = edge
    previous = None
    for item in cells or []:
        sid, ix, iy = item[0], int(item[1]), int(item[2])
        key = (sid, ix, iy)
        row = (evaluation.get('cells') or {}).get(key)
        if not row or not row.get('passable'):
            return {'ok': False, 'reason': 'E_TRAV_LIVE_BLOCKED',
                    'cell': key,
                    'detail': row.get('transition') if row else 'missing_live_cell'}
        if previous is not None and previous != key:
            edge_key = (previous[0], (previous[1], previous[2]), key[0], (key[1], key[2]))
            if edge_key in view_edges:
                state = (evaluation.get('edges') or {}).get(edge_key)
                if not state or not state.get('passable'):
                    return {'ok': False, 'reason': 'E_TRAV_LIVE_EDGE_BLOCKED',
                            'edge': edge_key}
        previous = key
    return {'ok': True, 'reason': 'ready', 'cells': len(cells or [])}
