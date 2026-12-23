"""Runtime live-terrain evaluation over a static traversability_map/v1 view.

The static view is read-only.  Live observations share the same resolved
capability limits and can only tighten the static allowed set: static blocked
or static unknown cells never become passable.  A static-passable cell with
missing/stale/unknown live evidence is not passable until fresh complete
evidence is supplied.
"""
import copy
import hashlib
import json
import math
import threading
import time

from .map_v1 import (MapError, ViewIndex, evaluate_cell, validate_view,
                     validate_view_time, point_candidates, swept_cells,
                     _finite_measure)

LIVE_REQUIRED = ('step_height_m', 'slope_deg', 'roughness_m',
                 'overhead_clearance_m', 'support_width_m')


SNAPSHOT_SCHEMA = 'terrain_observation_snapshot/v1'
HEARTBEAT_SCHEMA = 'terrain_observation_heartbeat/v1'
DEFAULT_LIVE_OBSERVATION_TOPIC = '/nav/local/terrain_observation'
DEFAULT_LIVE_SNAPSHOT_TOPIC = '/nav/local/terrain_observation_snapshot'
SNAPSHOT_GEOMETRY_KEYS = ('observation_id', 'source', 'frame', 'map_id',
                          'map_version', 'unknown_policy', 'tf', 'cells')
_HEARTBEAT_FAULT_KEYS = ('stale', 'packet_lost', 'clock_regressed', 'fault_reason')


def snapshot_topic_for(topic):
    text = str(topic or DEFAULT_LIVE_OBSERVATION_TOPIC).strip()
    if not text:
        text = DEFAULT_LIVE_OBSERVATION_TOPIC
    return text.rstrip('/') + '_snapshot'


def geometry_digest(observation):
    if not isinstance(observation, dict):
        raise MapError('E_TRAV_OBSERVATION_INVALID',
                       'live geometry must be an object')
    payload = {key: observation.get(key) for key in SNAPSHOT_GEOMETRY_KEYS}
    try:
        encoded = json.dumps(payload, sort_keys=True, separators=(',', ':'),
                             ensure_ascii=False, allow_nan=False).encode('utf-8')
    except (TypeError, ValueError) as error:
        raise MapError('E_TRAV_OBSERVATION_INVALID',
                       'live geometry is not serializable: %s' % error)
    return hashlib.sha256(encoded).hexdigest()


def build_live_snapshot(observation, publisher_generation, capability_version=None,
                        snapshot_version=1):
    if not isinstance(observation, dict):
        raise MapError('E_TRAV_OBSERVATION_INVALID',
                       'live geometry must be an object')
    if not isinstance(publisher_generation, str) or not publisher_generation.strip():
        raise MapError('E_TRAV_LIVE_GENERATION',
                       'publisher_generation must be a non-empty string')
    if isinstance(snapshot_version, bool) or not isinstance(snapshot_version, int) \
            or snapshot_version < 1:
        raise MapError('E_TRAV_LIVE_VERSION',
                       'snapshot_version must be a positive integer')
    if capability_version is None:
        capability_version = observation.get('capability_version')
    snapshot = {key: copy.deepcopy(observation.get(key))
                for key in SNAPSHOT_GEOMETRY_KEYS}
    snapshot.update({
        'schema': SNAPSHOT_SCHEMA,
        'publisher_generation': publisher_generation,
        'snapshot_version': snapshot_version,
        'capability_version': capability_version,
        'snapshot_digest': geometry_digest(observation),
    })
    return snapshot


def build_live_heartbeat(snapshot, stamp, seq, validity=None, fault=None):
    if not isinstance(snapshot, dict) or snapshot.get('schema') != SNAPSHOT_SCHEMA:
        raise MapError('E_TRAV_LIVE_SCHEMA', 'heartbeat requires a geometry snapshot')
    if isinstance(seq, bool) or not isinstance(seq, int) or seq < 1:
        raise MapError('E_TRAV_LIVE_ORDER', 'heartbeat seq must be a positive integer')
    validity = copy.deepcopy(validity or {'max_age_s': 4.0})
    if not isinstance(validity, dict):
        raise MapError('E_TRAV_OBSERVATION_INVALID', 'heartbeat validity must be an object')
    fault = fault or {}
    heartbeat = {
        'schema': HEARTBEAT_SCHEMA,
        'publisher_generation': snapshot.get('publisher_generation'),
        'snapshot_version': snapshot.get('snapshot_version'),
        'snapshot_digest': snapshot.get('snapshot_digest'),
        'capability_version': snapshot.get('capability_version'),
        'observation_id': snapshot.get('observation_id'),
        'source': snapshot.get('source'),
        'frame': snapshot.get('frame'),
        'map_id': snapshot.get('map_id'),
        'map_version': snapshot.get('map_version'),
        'unknown_policy': snapshot.get('unknown_policy'),
        'stamp': stamp,
        'validity': validity,
        'seq': seq,
        'stale': bool(fault.get('stale', False)),
        'packet_lost': bool(fault.get('packet_lost', False)),
        'clock_regressed': bool(fault.get('clock_regressed', False)),
        'fault_reason': fault.get('fault_reason'),
    }
    return heartbeat


def _validate_snapshot(view, snapshot):
    if not isinstance(snapshot, dict):
        raise MapError('E_TRAV_OBSERVATION_INVALID',
                       'live geometry snapshot must be an object')
    if snapshot.get('schema') != SNAPSHOT_SCHEMA:
        raise MapError('E_TRAV_LIVE_SCHEMA', 'message is not a geometry snapshot')
    if not isinstance(snapshot.get('publisher_generation'), str) \
            or not snapshot['publisher_generation'].strip():
        raise MapError('E_TRAV_LIVE_GENERATION',
                       'snapshot publisher_generation missing')
    version = snapshot.get('snapshot_version')
    if isinstance(version, bool) or not isinstance(version, int) or version < 1:
        raise MapError('E_TRAV_LIVE_VERSION', 'snapshot snapshot_version invalid')
    _validate_live_observation(view, snapshot)
    source = view.get('source') or {}
    static_map = source.get('support_map') or {}
    if snapshot.get('map_id') != static_map.get('map_id'):
        raise MapError('E_TRAV_MAP_MISMATCH', 'snapshot map_id differs')
    if static_map.get('map_version') is not None:
        try:
            same_version = int(snapshot.get('map_version')) == int(static_map['map_version'])
        except (TypeError, ValueError):
            same_version = False
        if not same_version:
            raise MapError('E_TRAV_MAP_MISMATCH', 'snapshot map_version differs')
    frame = snapshot.get('frame')
    tf = snapshot.get('tf')
    if tf is not None and (not isinstance(tf, dict)
                           or tf.get('source_frame') != frame
                           or tf.get('target_frame') != frame):
        raise MapError('E_TRAV_MAP_MISMATCH', 'snapshot TF differs')
    if not isinstance(snapshot.get('observation_id'), str) \
            or not snapshot['observation_id'].strip():
        raise MapError('E_TRAV_LIVE_IDENTITY', 'snapshot observation_id missing')
    if not isinstance(snapshot.get('source'), str) or not snapshot['source'].strip():
        raise MapError('E_TRAV_LIVE_IDENTITY', 'snapshot source missing')
    expected_capability = (view.get('capability') or {}).get('capability_version')
    if snapshot.get('capability_version') != expected_capability:
        raise MapError('E_TRAV_LIVE_CAPABILITY',
                       'snapshot capability_version differs')
    if not isinstance(snapshot.get('cells'), list):
        raise MapError('E_TRAV_OBSERVATION_INVALID', 'snapshot cells must be a list')
    if snapshot.get('snapshot_digest') != geometry_digest(snapshot):
        raise MapError('E_TRAV_LIVE_DIGEST', 'snapshot geometry digest mismatch')


def _fault_fields(raw):
    fault = raw.get('fault') if isinstance(raw.get('fault'), dict) else {}
    out = {}
    for key in _HEARTBEAT_FAULT_KEYS:
        if key == 'fault_reason':
            value = raw.get('fault_reason')
            if value in (None, '') and 'fault_reason' in fault:
                value = fault.get('fault_reason')
            out[key] = value
        else:
            out[key] = raw.get(key) is True or fault.get(key) is True
    return out


class LiveObservationFeed:
    """Validate snapshot+heartbeat frames and reuse geometry evaluation.

    Snapshot changes force a new geometry evaluation; repeated heartbeats with
    the same snapshot reuse the cached evaluation after rechecking TF, map,
    capability, publisher generation, order, validity and fault flags.
    """

    def __init__(self, view):
        self.view = view
        self.snapshot = None
        self.publisher_generation = None
        self.snapshot_version = None
        self.snapshot_digest = None
        self.seen_generations = set()
        self.seen_snapshots = set()
        self.last_seq = None
        self.last_stamp = None
        self.pending_heartbeat = None
        self.last_heartbeat = None
        self.evaluation = None
        self._ready_evaluation = None
        self._ready_digest = None
        self.evaluate_calls = 0
        self.seen_ready = False

    def _stale_error(self, code, detail):
        error = MapError(code, detail)
        error.stale_replay = True
        return error

    def on_snapshot(self, raw):
        _validate_snapshot(self.view, raw)
        generation = raw['publisher_generation']
        version = raw['snapshot_version']
        digest = raw['snapshot_digest']
        signature = (generation, version, digest)
        old_generation = self.publisher_generation
        old_digest = self.snapshot_digest
        changed = False
        if self.snapshot is None:
            changed = True
        elif generation == self.publisher_generation:
            if version < self.snapshot_version:
                raise self._stale_error('E_TRAV_LIVE_ORDER',
                                        'older snapshot version')
            if version == self.snapshot_version:
                if digest != self.snapshot_digest:
                    raise MapError('E_TRAV_LIVE_DIGEST',
                                   'snapshot digest conflicts with version')
                return {'accepted': True, 'changed': False, 'duplicate': True,
                        'publisher_generation': generation,
                        'snapshot_version': version,
                        'snapshot_digest': digest}
            changed = True
        else:
            if generation in self.seen_generations:
                raise self._stale_error('E_TRAV_LIVE_ORDER',
                                        'stale publisher generation')
            changed = True
        if changed:
            self.snapshot = copy.deepcopy(raw)
            self.publisher_generation = generation
            self.snapshot_version = version
            self.snapshot_digest = digest
            self.seen_generations.add(generation)
            self.seen_snapshots.add(signature)
            if generation != old_generation:
                self.last_seq = None
                self.last_stamp = None
                self._ready_evaluation = None
                self._ready_digest = None
                self.evaluation = None
            elif digest != old_digest:
                self._ready_evaluation = None
                self._ready_digest = None
                self.evaluation = None
            if self.pending_heartbeat is not None:
                pending = self.pending_heartbeat
                if (pending.get('publisher_generation') != generation
                        or pending.get('snapshot_version') != version
                        or pending.get('snapshot_digest') != digest):
                    self.pending_heartbeat = None
        return {'accepted': True, 'changed': changed, 'duplicate': False,
                'publisher_generation': generation,
                'snapshot_version': version,
                'snapshot_digest': digest}

    def _validate_heartbeat_binding(self, raw):
        if raw.get('schema') != HEARTBEAT_SCHEMA:
            raise MapError('E_TRAV_LIVE_SCHEMA', 'message is not a heartbeat')
        if 'cells' in raw:
            raise MapError('E_TRAV_LIVE_SCHEMA', 'heartbeat must not carry cells')
        if self.snapshot is None:
            self.pending_heartbeat = copy.deepcopy(raw)
            raise MapError('E_TRAV_LIVE_SNAPSHOT_MISSING',
                           'heartbeat arrived before geometry snapshot')
        snapshot = self.snapshot
        generation = raw.get('publisher_generation', raw.get('generation',
                                                              self.publisher_generation))
        version = raw.get('snapshot_version', raw.get('version'))
        digest = raw.get('snapshot_digest', raw.get('digest'))
        signature = (generation, version, digest)
        if generation != self.publisher_generation:
            if generation in self.seen_generations \
                    or (signature in self.seen_snapshots and signature != (
                        self.publisher_generation, self.snapshot_version,
                        self.snapshot_digest)):
                raise self._stale_error('E_TRAV_LIVE_ORDER',
                                        'stale publisher generation')
            raise MapError('E_TRAV_LIVE_GENERATION',
                           'heartbeat publisher_generation mismatch')
        if digest != self.snapshot_digest:
            if signature in self.seen_snapshots:
                raise self._stale_error('E_TRAV_LIVE_ORDER',
                                        'stale snapshot digest')
            raise MapError('E_TRAV_LIVE_DIGEST',
                           'heartbeat snapshot_digest mismatch')
        if version != self.snapshot_version:
            if signature in self.seen_snapshots:
                raise self._stale_error('E_TRAV_LIVE_ORDER',
                                        'stale snapshot version')
            raise MapError('E_TRAV_LIVE_VERSION',
                           'heartbeat snapshot_version mismatch')
        expected_capability = (self.view.get('capability') or {}).get('capability_version')
        if 'capability_version' in raw \
                and raw.get('capability_version') != expected_capability:
            raise MapError('E_TRAV_LIVE_CAPABILITY',
                           'heartbeat capability_version differs')
        source = self.view.get('source') or {}
        static_map = source.get('support_map') or {}
        expected_frame = snapshot.get('frame')
        if expected_frame != static_map.get('frame'):
            raise MapError('E_TRAV_MAP_MISMATCH', 'snapshot frame differs')
        if raw.get('frame') is not None and raw.get('frame') != expected_frame:
            raise MapError('E_TRAV_MAP_MISMATCH', 'heartbeat frame differs')
        if raw.get('map_id') is not None and raw.get('map_id') != snapshot.get('map_id'):
            raise MapError('E_TRAV_MAP_MISMATCH', 'heartbeat map_id differs')
        if raw.get('map_version') is not None:
            try:
                same_version = int(raw.get('map_version')) == int(snapshot.get('map_version'))
            except (TypeError, ValueError):
                same_version = False
            if not same_version:
                raise MapError('E_TRAV_MAP_MISMATCH',
                               'heartbeat map_version differs')
        if raw.get('unknown_policy') is not None \
                and raw.get('unknown_policy') != snapshot.get('unknown_policy'):
            raise MapError('E_TRAV_UNKNOWN_AS_FREE',
                           'heartbeat unknown_policy differs')
        for key in ('observation_id', 'source'):
            if raw.get(key) is not None and raw.get(key) != snapshot.get(key):
                raise MapError('E_TRAV_LIVE_IDENTITY',
                               'heartbeat %s differs from snapshot' % key)
        raw_tf = raw.get('tf')
        if raw_tf is not None and (not isinstance(raw_tf, dict)
                                   or raw_tf.get('source_frame') != expected_frame
                                   or raw_tf.get('target_frame') != expected_frame):
            raise MapError('E_TRAV_MAP_MISMATCH', 'heartbeat TF differs')
        tf = snapshot.get('tf')
        if tf is not None and (not isinstance(tf, dict)
                               or tf.get('source_frame') != expected_frame
                               or tf.get('target_frame') != expected_frame):
            raise MapError('E_TRAV_MAP_MISMATCH', 'heartbeat TF differs')

    def on_heartbeat(self, raw, now):
        if not isinstance(raw, dict):
            raise MapError('E_TRAV_OBSERVATION_INVALID',
                           'heartbeat must be an object')
        if raw.get('schema') != HEARTBEAT_SCHEMA:
            raise MapError('E_TRAV_LIVE_SCHEMA', 'message is not a heartbeat')
        if 'cells' in raw:
            raise MapError('E_TRAV_LIVE_SCHEMA', 'heartbeat must not carry cells')
        if self.snapshot is None:
            self.pending_heartbeat = copy.deepcopy(raw)
            raise MapError('E_TRAV_LIVE_SNAPSHOT_MISSING',
                           'heartbeat arrived before geometry snapshot')
        self._validate_heartbeat_binding(raw)
        seq = raw.get('seq')
        if seq is not None:
            if isinstance(seq, bool) or not isinstance(seq, int) or seq < 1:
                raise MapError('E_TRAV_LIVE_ORDER', 'heartbeat seq invalid')
            if self.last_seq is not None and seq <= self.last_seq:
                raise self._stale_error('E_TRAV_LIVE_ORDER',
                                        'older heartbeat seq')
        stamp = raw.get('stamp')
        if not _finite_measure(stamp):
            raise MapError('E_TRAV_OBSERVATION_INVALID',
                           'heartbeat stamp invalid')
        if not _finite_measure(now):
            raise MapError('E_TRAV_OBSERVATION_INVALID',
                           'evaluation clock invalid')
        stamp = float(stamp)
        if self.last_stamp is not None:
            if stamp < float(self.last_stamp) - 1e-6:
                raise self._stale_error('E_TRAV_LIVE_ORDER',
                                        'heartbeat stamp regressed')
            if seq is None and stamp <= float(self.last_stamp):
                raise self._stale_error('E_TRAV_LIVE_ORDER',
                                        'duplicate heartbeat stamp')
        if seq is not None:
            self.last_seq = seq
        self.last_stamp = stamp
        self.pending_heartbeat = None
        self.last_heartbeat = copy.deepcopy(raw)
        fault = _fault_fields(raw)
        check = dict(raw)
        check.update(fault)
        fresh, fresh_reason = _fresh(check, now)
        if fresh and fault.get('fault_reason'):
            fresh, fresh_reason = False, str(fault['fault_reason'])
        validity = copy.deepcopy(raw.get('validity'))
        if fresh and self._ready_evaluation is not None \
                and self._ready_digest == self.snapshot_digest:
            evaluation = copy.copy(self._ready_evaluation)
            evaluation['observation_stamp'] = stamp
            evaluation['observation_validity'] = validity
            evaluation['snapshot_digest'] = self.snapshot_digest
            evaluation['snapshot_version'] = self.snapshot_version
            evaluation['publisher_generation'] = self.publisher_generation
            evaluation['heartbeat_seq'] = seq
            evaluation['fault_reason'] = None
            self.evaluation = evaluation
            reused = True
        elif fresh:
            snapshot = self.snapshot
            observation = {
                'observation_id': snapshot.get('observation_id'),
                'source': snapshot.get('source'),
                'frame': snapshot.get('frame'),
                'map_id': snapshot.get('map_id'),
                'map_version': snapshot.get('map_version'),
                'unknown_policy': snapshot.get('unknown_policy'),
                'tf': copy.deepcopy(snapshot.get('tf')),
                'cells': snapshot.get('cells'),
                'stamp': stamp,
                'validity': validity,
                'stale': False,
                'packet_lost': False,
                'clock_regressed': False,
                'fault_reason': None,
            }
            self.evaluate_calls += 1
            evaluation = evaluate_live(self.view, observation, now=now, validated=True)
            evaluation['evaluated_wall_at'] = time.monotonic()
            evaluation['snapshot_digest'] = self.snapshot_digest
            evaluation['snapshot_version'] = self.snapshot_version
            evaluation['publisher_generation'] = self.publisher_generation
            evaluation['heartbeat_seq'] = seq
            self._ready_evaluation = evaluation
            self._ready_digest = self.snapshot_digest
            self.evaluation = evaluation
            reused = False
        else:
            evaluation = {
                'schema': 'traversability_live_evaluation/v1',
                'status': 'hold',
                'reason': fresh_reason,
                'view_id': self.view.get('view_id'),
                'content_sha256': self.view.get('content_sha256'),
                'observation_id': self.snapshot.get('observation_id'),
                'observation_stamp': stamp,
                'observation_validity': validity,
                'evaluated_at': now,
                'limits': copy.deepcopy((self.view.get('capability') or {}).get('limits') or {}),
                'cells': {},
                'edges': {},
                'summary': {'cells': {'total': 0, 'passable': 0, 'blocked': 0,
                                      'unknown': 0},
                            'edges': {'total': 0, 'passable': 0}},
                'transitions': [],
                'grants_motion': False,
                'snapshot_digest': self.snapshot_digest,
                'snapshot_version': self.snapshot_version,
                'publisher_generation': self.publisher_generation,
                'heartbeat_seq': seq,
                'fault_reason': fault.get('fault_reason') or fresh_reason,
            }
            self.evaluation = evaluation
            reused = False
        if evaluation.get('status') == 'ready':
            self.seen_ready = True
        return {
            'evaluation': evaluation,
            'fresh': fresh,
            'fresh_reason': fresh_reason,
            'reused': reused,
            'evaluate_calls': self.evaluate_calls,
            'geometry_key': self.snapshot_digest,
            'snapshot': self.snapshot,
            'snapshot_version': self.snapshot_version,
            'publisher_generation': self.publisher_generation,
            'heartbeat_seq': seq,
            'heartbeat_stamp': stamp,
            'heartbeat': copy.deepcopy(raw),
            'validity': validity,
            'stale': fault.get('stale') is True,
            'packet_lost': fault.get('packet_lost') is True,
            'clock_regressed': fault.get('clock_regressed') is True,
            'fault_reason': fault.get('fault_reason') if not fresh else None,
        }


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
    cells = observation.get('cells')
    if isinstance(cells, list):
        numeric = ('z_min', 'z_max', 'z_mean', 'step_height_m', 'slope_deg',
                   'roughness_m', 'overhead_clearance_m', 'support_width_m')
        for cell in cells:
            if not isinstance(cell, dict):
                raise MapError('E_TRAV_OBSERVATION_INVALID',
                               'live cell must be an object')
            for key in numeric:
                if key in cell and cell.get(key) is not None \
                        and not _finite_measure(cell.get(key)):
                    raise MapError('E_TRAV_OBSERVATION_INVALID',
                                   'live cell %s is not finite' % key)


def _fresh(observation, now):
    validity = observation.get('validity')
    if not isinstance(validity, dict):
        return False, 'missing_validity'
    stamp = observation.get('stamp')
    if 'max_age_s' in validity:
        max_age = validity.get('max_age_s')
        if isinstance(max_age, bool) or not isinstance(max_age, (int, float)) \
                or not math.isfinite(float(max_age)) or float(max_age) < 0:
            return False, 'invalid_validity'
        if not _finite_measure(stamp) or not _finite_measure(now):
            return False, 'missing_stamp_or_clock'
        age = float(now) - float(stamp)
        if age < -0.5:
            return False, 'observation_from_future'
        if age > float(max_age) + 1e-9:
            return False, 'observation_expired'
    elif 'valid_until' in validity:
        valid_until = validity.get('valid_until')
        if not _finite_measure(valid_until):
            return False, 'invalid_validity'
        if not _finite_measure(now) or float(now) > float(valid_until) + 1e-9:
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


class LatestOnlyWorker:
    """Single-worker latest-only compute queue; submit never blocks."""

    def __init__(self, handler, name='live-latest-worker'):
        self._handler = handler
        self._name = name
        self._lock = threading.Lock()
        self._cv = threading.Condition(self._lock)
        self._slots = {}
        self._token = 0
        self._busy = False
        self._closed = False
        self._thread = None
        self.submitted = 0
        self.dropped = 0
        self.processed = 0

    def start(self):
        with self._lock:
            if self._thread is not None or self._closed:
                return
            self._thread = threading.Thread(target=self._run, name=self._name,
                                            daemon=True)
            self._thread.start()

    def submit(self, payload, lane='live'):
        with self._lock:
            self._token += 1
            token = self._token
            self.submitted += 1
            if lane in self._slots:
                self.dropped += 1
            self._slots[lane] = (token, payload)
            self._cv.notify()
            return token

    def latest_token(self):
        with self._lock:
            return self._token

    def is_current(self, token):
        with self._lock:
            return token == self._token

    def wait_idle(self, timeout=5.0):
        deadline = time.monotonic() + float(timeout)
        with self._lock:
            while (bool(self._slots) or self._busy) \
                    and time.monotonic() < deadline:
                self._cv.wait(max(0.0, deadline - time.monotonic()))
            return not self._slots and not self._busy

    def close(self):
        with self._lock:
            self._closed = True
            self._cv.notify_all()

    def _run(self):
        while True:
            with self._lock:
                while not self._slots and not self._closed:
                    self._cv.wait()
                if self._closed and not self._slots:
                    return
                lane = 'snapshot' if 'snapshot' in self._slots else next(iter(self._slots))
                token, payload = self._slots.pop(lane)
                self._busy = True
            try:
                self._handler(token, payload)
            finally:
                with self._lock:
                    self._busy = False
                    self.processed += 1
                    self._cv.notify_all()


def make_live_runtime(evaluation, raw, received_wall, snapshot=None):
    raw = raw if isinstance(raw, dict) else {}
    identity = snapshot if isinstance(snapshot, dict) and snapshot else raw
    fault = _fault_fields(raw)
    evaluation = evaluation if isinstance(evaluation, dict) else {}
    return {
        'source_stamp': raw.get('stamp'),
        'received_wall': received_wall,
        'evaluated_at': evaluation.get('evaluated_at'),
        'evaluation_wall_at': evaluation.get('evaluated_wall_at', received_wall),
        'validity': copy.deepcopy(raw.get('validity')),
        'stale': fault.get('stale') is True,
        'packet_lost': fault.get('packet_lost') is True,
        'clock_regressed': fault.get('clock_regressed') is True,
        'fault_reason': fault.get('fault_reason'),
        'observation_id': identity.get('observation_id'),
        'source': identity.get('source'),
        'frame': identity.get('frame'),
        'map_id': identity.get('map_id'),
        'map_version': identity.get('map_version'),
        'unknown_policy': identity.get('unknown_policy'),
        'capability_version': identity.get('capability_version'),
        'tf': copy.deepcopy(identity.get('tf')),
        'publisher_generation': (snapshot or {}).get('publisher_generation')
        if isinstance(snapshot, dict) else raw.get('publisher_generation'),
        'snapshot_digest': (snapshot or {}).get('snapshot_digest')
        if isinstance(snapshot, dict) else raw.get('snapshot_digest'),
        'snapshot_version': (snapshot or {}).get('snapshot_version')
        if isinstance(snapshot, dict) else raw.get('snapshot_version'),
        'heartbeat_seq': raw.get('seq'),
    }


def live_runtime_error(view, evaluation, runtime, now, wall_now, wall_lease=None):
    """Per-frame lightweight validation shared by cache hit and miss paths."""
    if view is None:
        return 'E_TRAV_VIEW_MISSING'
    if not isinstance(evaluation, dict):
        return 'E_TRAV_LIVE_MISSING'
    if evaluation.get('status') != 'ready':
        return 'E_TRAV_LIVE_HOLD'
    if not isinstance(runtime, dict):
        return 'E_TRAV_LIVE_MISSING'
    if not _finite_measure(wall_now):
        return 'E_TRAV_LIVE_HOLD'
    if wall_lease is not None and (isinstance(wall_lease, bool)
                                   or not isinstance(wall_lease, (int, float))
                                   or not math.isfinite(float(wall_lease))
                                   or float(wall_lease) < 0):
        return 'E_TRAV_LIVE_HOLD'
    source_stamp = runtime.get('source_stamp')
    received_wall = runtime.get('received_wall')
    if not _finite_measure(received_wall) or float(received_wall) <= 0:
        return 'E_TRAV_LIVE_HOLD'
    if wall_now < float(received_wall) - 0.5:
        return 'E_TRAV_LIVE_HOLD'
    validity = runtime.get('validity')
    if not isinstance(validity, dict):
        return 'E_TRAV_LIVE_HOLD'
    if 'max_age_s' in validity:
        max_age = validity.get('max_age_s')
        if isinstance(max_age, bool) or not isinstance(max_age, (int, float)) \
                or not math.isfinite(float(max_age)) or float(max_age) < 0:
            return 'E_TRAV_LIVE_HOLD'
        if not _finite_measure(source_stamp):
            return 'E_TRAV_LIVE_HOLD'
        if now is not None:
            if not _finite_measure(now):
                return 'E_TRAV_LIVE_HOLD'
            age = float(now) - float(source_stamp)
            if not math.isfinite(age) or age < -0.5 \
                    or age > float(max_age) + 1e-9:
                return 'E_TRAV_LIVE_HOLD'
        lease = float(max_age) if wall_lease is None else float(wall_lease)
    elif 'valid_until' in validity:
        valid_until = validity.get('valid_until')
        if not _finite_measure(valid_until):
            return 'E_TRAV_LIVE_HOLD'
        if now is not None and (not _finite_measure(now)
                                or float(now) > float(valid_until) + 1e-9):
            return 'E_TRAV_LIVE_HOLD'
        lease = 0.0 if wall_lease is None else float(wall_lease)
    else:
        return 'E_TRAV_LIVE_HOLD'
    lease = float(wall_lease) if wall_lease is not None else lease
    if wall_now - float(received_wall) > lease + 0.5:
        return 'E_TRAV_LIVE_HOLD'
    evaluated_at = runtime.get('evaluated_at')
    if evaluated_at is not None and not _finite_measure(evaluated_at):
        return 'E_TRAV_LIVE_HOLD'
    evaluation_wall_at = runtime.get('evaluation_wall_at')
    if evaluation_wall_at is not None:
        if not _finite_measure(evaluation_wall_at) \
                or float(evaluation_wall_at) > wall_now + 0.5:
            return 'E_TRAV_LIVE_HOLD'
    if runtime.get('stale') is True or runtime.get('packet_lost') is True \
            or runtime.get('clock_regressed') is True:
        return 'E_TRAV_LIVE_HOLD'
    if runtime.get('fault_reason'):
        return 'E_TRAV_LIVE_HOLD'
    if evaluation.get('status') != 'ready':
        return 'E_TRAV_LIVE_HOLD'
    if evaluation.get('view_id') != view.get('view_id') \
            or evaluation.get('content_sha256') != view.get('content_sha256'):
        return 'E_TRAV_DIGEST'
    source = view.get('source') or {}
    static_map = source.get('support_map') or {}
    frame = static_map.get('frame')
    if runtime.get('frame') is not None and runtime.get('frame') != frame:
        return 'E_TRAV_MAP_MISMATCH'
    if runtime.get('map_id') is not None \
            and runtime.get('map_id') != static_map.get('map_id'):
        return 'E_TRAV_MAP_MISMATCH'
    if runtime.get('map_version') is not None and static_map.get('map_version') is not None:
        try:
            if int(runtime.get('map_version')) != int(static_map['map_version']):
                return 'E_TRAV_MAP_MISMATCH'
        except (TypeError, ValueError):
            return 'E_TRAV_MAP_MISMATCH'
    if runtime.get('unknown_policy') is not None \
            and runtime.get('unknown_policy') != 'keep_unknown':
        return 'E_TRAV_UNKNOWN_AS_FREE'
    tf = runtime.get('tf')
    if tf is not None and (not isinstance(tf, dict)
                           or tf.get('source_frame') != frame
                           or tf.get('target_frame') != frame):
        return 'E_TRAV_MAP_MISMATCH'
    expected_capability = (view.get('capability') or {}).get('capability_version')
    if runtime.get('capability_version') is not None \
            and runtime.get('capability_version') != expected_capability:
        return 'E_TRAV_LIVE_CAPABILITY'
    obs_id = runtime.get('observation_id')
    if obs_id is not None and evaluation.get('observation_id') is not None \
            and evaluation.get('observation_id') != obs_id:
        return 'E_TRAV_LIVE_IDENTITY'
    if evaluation.get('observation_stamp') is not None \
            and _finite_measure(evaluation.get('observation_stamp')) \
            and _finite_measure(source_stamp):
        if abs(float(evaluation['observation_stamp']) - float(source_stamp)) > 1e-6:
            return 'E_TRAV_LIVE_HOLD'
    generation = runtime.get('publisher_generation')
    digest = runtime.get('snapshot_digest')
    version = runtime.get('snapshot_version')
    seq = runtime.get('heartbeat_seq')
    if generation is not None:
        if not isinstance(generation, str) or not generation.strip():
            return 'E_TRAV_LIVE_GENERATION'
        if evaluation.get('publisher_generation') != generation:
            return 'E_TRAV_LIVE_GENERATION'
    if digest is not None:
        if not isinstance(digest, str) or not digest:
            return 'E_TRAV_DIGEST'
        if evaluation.get('snapshot_digest') != digest:
            return 'E_TRAV_DIGEST'
    if version is not None:
        if isinstance(version, bool) or not isinstance(version, int) or version < 1:
            return 'E_TRAV_LIVE_VERSION'
        if evaluation.get('snapshot_version') != version:
            return 'E_TRAV_LIVE_VERSION'
    if seq is not None:
        if isinstance(seq, bool) or not isinstance(seq, int) or seq < 1:
            return 'E_TRAV_LIVE_ORDER'
        if evaluation.get('heartbeat_seq') != seq:
            return 'E_TRAV_LIVE_ORDER'
    return None


class IncrementalLiveEvaluator:
    """Incremental live-terrain evaluator with full-algorithm fallback."""

    def __init__(self, view):
        self.view = view
        self.limits = copy.deepcopy((view.get('capability') or {}).get('limits') or {})
        self.static_cells = {}
        for layer in view.get('layers') or []:
            sid = layer['surface_id']
            for cell in layer.get('cells') or []:
                self.static_cells[(sid, int(cell['ix']), int(cell['iy']))] = cell
        self.view_edges = list(view.get('edges') or [])
        self.evaluation = None
        self.version = None
        self.prev_rows = {}
        self.dependencies = {}
        self.invalid_dependencies = set()
        self.last_changed = set()
        self.full_rebuilds = 0
        self.incremental_updates = 0
        self.recomputed_cells = 0

    def reset(self):
        self.evaluation = None
        self.version = None
        self.prev_rows = {}
        self.dependencies = {}
        self.invalid_dependencies = set()

    def register_dependency(self, key, points, resolution, radius=0.0):
        cells = set()
        for point in points or []:
            if not isinstance(point, (list, tuple)) or len(point) < 2:
                continue
            for ix, iy in swept_cells(point, resolution, radius):
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        cells.add((int(ix) + dx, int(iy) + dy))
        self.dependencies[key] = cells
        self.invalid_dependencies.discard(key)
        return cells

    def dependency_valid(self, key, changed=None):
        if self.evaluation is None or self.evaluation.get('status') != 'ready':
            return False
        cells = self.dependencies.get(key)
        if cells is None or key in self.invalid_dependencies:
            return False
        if changed is None:
            changed = self.last_changed
        invalid = set()
        for _sid, ix, iy in changed:
            invalid.update((ix + dx, iy + dy)
                           for dx in (-1, 0, 1) for dy in (-1, 0, 1))
        return not bool(cells & invalid)

    def _cell_result(self, static_cell, live_cell, fresh, fresh_reason):
        static_class = static_cell.get('class')
        if static_class == 'blocked':
            result = _static_result(live_cell, self.limits, class_name='blocked',
                                    reason=static_cell.get('reason') or 'static_blocked',
                                    transition='static_blocked_locked',
                                    constraints=static_cell.get('constraints'))
        elif static_class != 'passable' or not static_cell.get('passable'):
            result = _static_result(live_cell, self.limits, class_name='unknown',
                                    reason='static_unknown_cannot_be_opened',
                                    transition='static_unknown_locked',
                                    constraints=['static_unknown'])
        elif not fresh:
            result = _static_result(live_cell, self.limits, class_name='unknown',
                                    reason=fresh_reason, transition='hold_stale',
                                    constraints=['live_observation_' + fresh_reason])
        elif live_cell is None or not live_cell.get('covered', False):
            result = _static_result(live_cell, self.limits, class_name='unknown',
                                    reason='live_missing', transition='live_missing',
                                    constraints=['live_missing'])
        elif live_cell.get('unknown'):
            result = _static_result(live_cell, self.limits, class_name='unknown',
                                    reason='live_marked_unknown', transition='live_unknown',
                                    constraints=['live_unknown'])
        else:
            evaluated = evaluate_cell(live_cell, self.limits)
            result = dict(live_cell)
            result.update(evaluated)
            result['transition'] = 'live_evaluated'
        result['static_class'] = static_class
        result['static_passable'] = bool(static_cell.get('passable'))
        result['live_present'] = live_cell is not None
        return result

    def _edge_result(self, edge, results, fresh, fresh_reason):
        source = (edge['from_surface'], tuple(int(v) for v in edge['from_cell']))
        target = (edge['to_surface'], tuple(int(v) for v in edge['to_cell']))
        a = results.get((source[0], source[1][0], source[1][1]))
        b = results.get((target[0], target[1][0], target[1][1]))
        static_ok = edge.get('class') == 'passable' and edge.get('passable')
        if not static_ok:
            return {'class': edge.get('class') or 'blocked', 'passable': False,
                    'reason': 'static_edge_not_passable',
                    'constraints': edge.get('constraints') or []}
        if not fresh:
            return {'class': 'unknown', 'passable': False,
                    'reason': fresh_reason, 'constraints': ['hold_stale']}
        if a is None or b is None or not a.get('passable') or not b.get('passable'):
            return {'class': 'blocked', 'passable': False,
                    'reason': 'live_endpoint_not_passable',
                    'constraints': ['live_endpoint_not_passable']}
        kind = edge.get('kind', 'step')
        za, zb = a.get('z_mean'), b.get('z_mean')
        if not (_finite_measure(za) and _finite_measure(zb)):
            return {'class': 'unknown', 'passable': False,
                    'reason': 'live_edge_geometry_missing',
                    'constraints': ['live_edge_geometry_missing']}
        dz = abs(float(zb) - float(za))
        violation = None
        if kind == 'slope':
            resolution = float(((self.view.get('source') or {}).get('support_map') or
                                {}).get('resolution') or 0.0)
            run = math.hypot(float(target[1][0] - source[1][0]),
                             float(target[1][1] - source[1][1])) * resolution
            if run <= 1e-9:
                violation = 'live_slope_run_unknown'
            elif math.degrees(math.atan2(dz, run)) > float(
                    self.limits.get('max_slope_deg', 0.0)) + 1e-12:
                violation = 'live_max_slope_deg'
        elif dz > float(self.limits.get('max_step_height_m', 0.0)) + 1e-12:
            violation = 'live_max_step_height_m'
        if violation:
            return {'class': 'blocked', 'passable': False,
                    'reason': 'live_geometry_exceeds:' + violation,
                    'constraints': [violation], 'measure': {'dz': round(dz, 6)}}
        return {'class': 'passable', 'passable': True,
                'reason': 'within_capability', 'constraints': [],
                'measure': {'dz': round(dz, 6)}}

    def update(self, observation, now=None, validated=False, version=None):
        if validated:
            validate_view_time(self.view, now)
        else:
            validate_view(self.view, now=now)
        _validate_live_observation(self.view, observation)
        fresh, fresh_reason = _fresh(observation, now)
        if version is not None and self.version is not None and version <= self.version:
            raise MapError('E_TRAV_LIVE_ORDER',
                           'incremental observation version went backwards')
        gap = (version is not None and self.version is not None
               and version != self.version + 1)
        full = (self.evaluation is None
                or self.evaluation.get('status') != 'ready'
                or not fresh or gap)
        new_rows = _observation_cells(observation) if fresh else {}
        if full:
            evaluation = evaluate_live(self.view, observation, now=now, validated=True)
            self.evaluation = evaluation
            self.version = version
            self.prev_rows = {k: copy.deepcopy(v) for k, v in new_rows.items()}
            self.last_changed = set(self.static_cells) | set(self.prev_rows)
            self.dependencies.clear()
            self.invalid_dependencies.clear()
            self.full_rebuilds += 1
            return evaluation
        all_keys = set(self.prev_rows) | set(new_rows)
        changed = {key for key in all_keys
                   if self.prev_rows.get(key) != new_rows.get(key)}
        self.last_changed = set(changed)
        invalid_neighbor = set()
        for _sid, ix, iy in changed:
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    invalid_neighbor.add((ix + dx, iy + dy))
        for dep_key, dep_cells in self.dependencies.items():
            if dep_cells & invalid_neighbor:
                self.invalid_dependencies.add(dep_key)
        results = dict(self.evaluation.get('cells') or {})
        recomputed = 0
        for key in changed:
            static_cell = self.static_cells.get(key)
            if static_cell is None:
                continue
            results[key] = self._cell_result(static_cell, new_rows.get(key),
                                             fresh, fresh_reason)
            recomputed += 1
        edges = dict(self.evaluation.get('edges') or {})
        for edge in self.view_edges:
            source = (edge['from_surface'], int(edge['from_cell'][0]),
                      int(edge['from_cell'][1]))
            target = (edge['to_surface'], int(edge['to_cell'][0]),
                      int(edge['to_cell'][1]))
            if source in changed or target in changed:
                key = (edge['from_surface'], tuple(int(v) for v in edge['from_cell']),
                       edge['to_surface'], tuple(int(v) for v in edge['to_cell']))
                edges[key] = self._edge_result(edge, results, fresh, fresh_reason)
        transitions = []
        for key in sorted(self.static_cells):
            row = results.get(key)
            if not row or row.get('transition') != 'live_evaluated' or not row.get('passable'):
                transitions.append({'cell': list(key), 'class': row.get('class') if row else None,
                                    'passable': bool(row.get('passable')) if row else False,
                                    'transition': row.get('transition') if row else None,
                                    'reason': row.get('reason') if row else None})
        summary = {
            'cells': {'total': len(results),
                      'passable': sum(1 for row in results.values() if row.get('passable')),
                      'blocked': sum(1 for row in results.values() if row.get('class') == 'blocked'),
                      'unknown': sum(1 for row in results.values() if row.get('class') == 'unknown')},
            'edges': {'total': len(edges),
                      'passable': sum(1 for row in edges.values() if row.get('passable'))},
        }
        evaluation = copy.copy(self.evaluation)
        evaluation.update({
            'status': 'ready', 'reason': fresh_reason,
            'observation_id': observation.get('observation_id'),
            'observation_stamp': observation.get('stamp'),
            'observation_validity': copy.deepcopy(observation.get('validity')),
            'evaluated_at': now, 'cells': results, 'edges': edges,
            'summary': summary, 'transitions': transitions,
        })
        self.evaluation = evaluation
        if version is not None:
            self.version = version
        self.prev_rows = {k: copy.deepcopy(v) for k, v in new_rows.items()}
        self.recomputed_cells += recomputed
        self.incremental_updates += 1
        return evaluation


def _cell_open(row, allow_unknown=False, exempt=False):
    if exempt:
        return True
    if not row:
        return False
    if allow_unknown and row.get('class') == 'unknown':
        return True
    return bool(row.get('class') == 'passable' and row.get('passable'))


def _live_cell_ok(evaluation, key, exempt_cells=None):
    if exempt_cells and key in exempt_cells:
        return True
    row = (evaluation.get('cells') or {}).get(key)
    return bool(row and row.get('passable'))


def _choose_live_cell(view, index, evaluation, point, resolution, sid=None,
                      allow_unknown=False, exempt_cells=None):
    """Pick an open static+live cell for a path point (primary surface first)."""
    if sid is not None:
        ix = int(math.floor(float(point[0]) / resolution + 1e-9))
        iy = int(math.floor(float(point[1]) / resolution + 1e-9))
        key = (sid, ix, iy)
        exempt = bool(exempt_cells and key in exempt_cells)
        row = index.cell(*key)
        if _cell_open(row, allow_unknown, exempt) and _live_cell_ok(evaluation, key, exempt_cells):
            return key
        return None
    for key in point_candidates(view, point, resolution, view_index=index):
        exempt = bool(exempt_cells and key in exempt_cells)
        row = index.cell(*key)
        if _cell_open(row, allow_unknown, exempt) and _live_cell_ok(evaluation, key, exempt_cells):
            return key
    return None


def _live_sweep_open(view, index, evaluation, point, resolution, radius,
                     sid=None, allow_unknown=False, exempt_cells=None):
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
            key = (name, ix, iy)
            exempt = bool(exempt_cells and key in exempt_cells)
            static_row = index.cell(name, ix, iy)
            if static_row is None and not exempt:
                continue
            if not _cell_open(static_row, allow_unknown, exempt):
                return False
            if not _live_cell_ok(evaluation, key, exempt_cells):
                return False
            covered = True
        if covered:
            continue
        for name in expanded - primary:
            key = (name, ix, iy)
            exempt = bool(exempt_cells and key in exempt_cells)
            static_row = index.cell(name, ix, iy)
            if static_row is None and not exempt:
                continue
            if not _cell_open(static_row, allow_unknown, exempt):
                return False
            if _live_cell_ok(evaluation, key, exempt_cells):
                covered = True
            else:
                return False
        if not covered:
            return False
    return True


def verify_live_route_path(view, evaluation, points, resolution, *, radius=0.0,
                           allow_unknown=False, view_index=None, now=None,
                           validated=False, exempt_cells=None):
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
                                sid=sid, allow_unknown=allow_unknown,
                                exempt_cells=exempt_cells):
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
                                    allow_unknown=allow_unknown,
                                    exempt_cells=exempt_cells):
                raise MapError('E_TRAV_LIVE_BLOCKED',
                               'route segment %d sweep hits non-live-passable cell' % number)
            chosen = _choose_live_cell(view, index, evaluation, sample, resolution,
                                       sid=sample_sid, allow_unknown=allow_unknown,
                                       exempt_cells=exempt_cells)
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
