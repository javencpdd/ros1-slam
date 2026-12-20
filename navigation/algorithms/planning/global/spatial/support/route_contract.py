"""Global planning references and the unchanged CAP-05 complete-route validator."""
import copy
import math

SCHEMA_VERSION = 1
TRANSITION_KINDS = {'flat', 'slope', 'step', 'terrain'}

# ★公共类型标识★（R3-02 L2）：唯一权威在 navigation/interfaces/type_registry.json。
# 历史问题：Route 在本文件叫 v9.global_route/1、在 wire 上叫 v9.route/1 —— 同一语义两个名字，
# 消费端认一个，另一个就成了"看不见的类型"。现统一为公共登记的 v9.route/1。
# 不 import 公共包：未换版的安装空间里它还是旧版，节点会在 import 阶段直接起不来。
# 一致性由 navigation/interfaces/tests/test_reference_type_ids.py 扫描本文件守住。
ROUTE_TYPE_ID = 'v9.route/1'
WAYPOINT_STREAM_TYPE_ID = 'v9.waypoint_stream/1'
TRAJECTORY_TYPE_ID = 'v9.trajectory/1'


class RouteError(Exception):
    def __init__(self, code, detail):
        super().__init__(code + ': ' + detail)
        self.code = code
        self.detail = detail


def _require(value, keys):
    if not isinstance(value, dict):
        raise RouteError('E_ROUTE_TYPE', 'route must be an object')
    missing = [key for key in keys if key not in value]
    if missing:
        raise RouteError('E_ROUTE_MISSING', 'missing %s' % missing)


def validate_route(value):
    _require(value, ('schema_version', 'backend', 'map', 'capability', 'path',
                     'transitions', 'cost_decomposition'))
    if value['schema_version'] != SCHEMA_VERSION:
        raise RouteError('E_ROUTE_VERSION', 'schema_version must be %d' % SCHEMA_VERSION)
    if value['backend'] not in ('support', 'far', 'pct'):
        raise RouteError('E_ROUTE_BACKEND', 'unsupported backend %r' % value['backend'])
    _require(value['map'], ('map_id', 'map_version'))
    _require(value['capability'], ('robot_id', 'capability_version'))
    if not isinstance(value['path'], list) or len(value['path']) < 2:
        raise RouteError('E_ROUTE_PATH', 'complete route needs at least two points')
    for index, point in enumerate(value['path']):
        _require(point, ('xyz',))
        if len(point['xyz']) != 3:
            raise RouteError('E_ROUTE_PATH', 'point %d xyz must have three numbers' % index)
        if value['backend'] in ('support', 'pct') and not point.get('surface_id'):
            raise RouteError('E_ROUTE_SURFACE', 'support route point %d lacks surface_id' % index)
    transitions = value['transitions']
    if not isinstance(transitions, list):
        raise RouteError('E_ROUTE_TRANSITION', 'transitions must be a list')
    last = -1
    for item in transitions:
        _require(item, ('from_index', 'to_index', 'kind'))
        if item['kind'] not in TRANSITION_KINDS:
            raise RouteError('E_ROUTE_TRANSITION', 'unknown kind %r' % item['kind'])
        if not (0 <= item['from_index'] < item['to_index'] < len(value['path'])):
            raise RouteError('E_ROUTE_TRANSITION', 'transition indexes out of order')
        if item['from_index'] < last:
            raise RouteError('E_ROUTE_TRANSITION', 'transitions overlap/backtrack')
        last = item['to_index']
        if value['backend'] in ('support', 'pct'):
            source = value['path'][item['from_index']]['surface_id']
            target = value['path'][item['to_index']]['surface_id']
            if item.get('from_surface') != source or item.get('to_surface') != target:
                raise RouteError('E_ROUTE_TRANSITION', 'transition surface mismatch at %d' % item['from_index'])
            if item['kind'] == 'flat' and source != target:
                raise RouteError('E_ROUTE_TRANSITION', 'flat transfer cannot change surface')
            if item['kind'] in ('slope', 'step') and source == target:
                raise RouteError('E_ROUTE_TRANSITION', 'slope/step must change surface')
    cost = value['cost_decomposition']
    _require(cost, ('distance_m', 'time_s', 'risk_expected_m', 'risk_known'))
    if cost['risk_known'] and cost['risk_expected_m'] is None:
        raise RouteError('E_ROUTE_COST', 'known risk needs a value')
    if not cost['risk_known'] and cost['risk_expected_m'] is not None:
        raise RouteError('E_ROUTE_COST', 'unknown risk must stay null')
    return True


def from_support_plan(plan_result, robot_id, capability_version, transition_kinds=None):
    transitions = []
    changes = [index for index in range(1, len(plan_result['path']))
               if plan_result['path'][index][3] != plan_result['path'][index - 1][3]]
    for index, change in enumerate(changes):
        source = plan_result['path'][change - 1][3]
        target = plan_result['path'][change][3]
        kind = (transition_kinds or {}).get((source, target), 'terrain')
        if kind not in TRANSITION_KINDS:
            raise RouteError('E_ROUTE_TRANSITION', 'unknown supplied kind %r' % kind)
        transitions.append({'from_index': change - 1, 'to_index': change,
                            'from_surface': source, 'to_surface': target, 'kind': kind})
    route = {
        'schema_version': SCHEMA_VERSION,
        'backend': 'support',
        'map': {'map_id': plan_result['map_id'], 'map_version': plan_result['map_version']},
        'capability': {'robot_id': robot_id, 'capability_version': capability_version},
        'path': [{'xyz': list(point[:3]), 'surface_id': point[3]} for point in plan_result['path']],
        'transitions': transitions,
        'cost_decomposition': {'distance_m': plan_result.get('length'),
                               'time_s': None, 'risk_expected_m': None, 'risk_known': False},
    }
    validate_route(route)
    return route


def _number(value):
    return (not isinstance(value, bool) and isinstance(value, (int, float))
            and math.isfinite(value))


def _integer(value, minimum=0):
    return type(value) is int and value >= minimum


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def reference_identity(value, reference_type):
    """Validate and snapshot the caller's planning identity; never issue a task."""
    strings = ('request_id', 'mission_id', 'task_id', 'session_id', 'sender',
               'robot_id', 'capability_version', 'map_id')
    integers = ('goal_seq', 'execution_generation', 'map_version')
    _require(value, (*strings, *integers, 'created_at', 'reference_type'))
    if (value['reference_type'] != reference_type
            or not all(_text(value[key]) for key in strings)
            or not all(_integer(value[key]) for key in integers)
            or not _number(value['created_at']) or value['created_at'] < 0):
        raise RouteError('E_REFERENCE_IDENTITY', 'invalid planning identity')
    if 'deadline_s' in value and (not _number(value['deadline_s']) or value['deadline_s'] <= 0):
        raise RouteError('E_REFERENCE_IDENTITY', 'invalid planning deadline')
    return copy.deepcopy(value)


def validate_reference_route(value):
    """Check the public reference envelope in addition to the CAP-05 route."""
    validate_route(value)
    _require(value, ('type_id', 'identity', 'route_id', 'revision'))
    if set(value) - {'type_id', 'schema_version', 'identity', 'route_id', 'revision',
                     'backend', 'frame', 'map', 'capability', 'path', 'transitions',
                     'cost_decomposition', 'validity', 'valid_until', 'evidence_ref',
                     'traversability'}:
        raise RouteError('E_ROUTE_TYPE', 'unexpected field in Route v1')
    if (value['type_id'] != ROUTE_TYPE_ID or type(value['schema_version']) is not int
            or not _integer(value['revision'], 1)
            or not (_text(value['route_id']) or type(value['route_id']) is int)):
        raise RouteError('E_REFERENCE_REVISION', 'invalid route type, id or revision')
    identity = reference_identity(value['identity'], 'path')
    if (value['map']['map_id'], value['map']['map_version']) != (
            identity['map_id'], identity['map_version']):
        raise RouteError('E_REFERENCE_MAP', 'route map differs from task identity')
    if (value['capability']['robot_id'], value['capability']['capability_version']) != (
            identity['robot_id'], identity['capability_version']):
        raise RouteError('E_REFERENCE_CAPABILITY', 'route capability differs from task identity')
    if not _integer(value['map']['map_version']) or len(value['path']) > 8192:
        raise RouteError('E_ROUTE_PATH', 'invalid map version or point count')
    for point in value['path']:
        if (not isinstance(point['xyz'], list) or not all(_number(v) for v in point['xyz'])
                or (value['backend'] in ('support', 'pct') and not _text(point.get('surface_id')))):
            raise RouteError('E_ROUTE_PATH', 'invalid position or support surface')
    for edge in value['transitions']:
        if not _integer(edge['from_index']) or not _integer(edge['to_index'], 1):
            raise RouteError('E_ROUTE_TRANSITION', 'transition indexes must be integers')
    cost = value['cost_decomposition']
    if type(cost['risk_known']) is not bool or any(
            cost[key] is not None and not _number(cost[key])
            for key in ('distance_m', 'time_s', 'risk_expected_m')):
        raise RouteError('E_ROUTE_COST', 'invalid cost decomposition')
    if 'traversability' in value:
        view = value['traversability']
        _require(view, ('schema', 'view_id', 'content_sha256', 'capability_version'))
        digest = view['content_sha256']
        if (view['schema'] != 'traversability_map/v1'
                or not _text(view['view_id']) or not _text(view['capability_version'])
                or not isinstance(digest, str) or len(digest) != 64
                or any(ch not in '0123456789abcdef' for ch in digest)
                or view['view_id'] != 'tm-' + digest[:16]):
            raise RouteError('E_TRAV_DIGEST', 'invalid route traversability digest/identity')
        if view['capability_version'] != value['capability']['capability_version']:
            raise RouteError('E_TRAV_POLICY_MISMATCH', 'route view capability differs from route')
    if 'validity' in value:
        window = value['validity']
        _require(window, ('valid_from', 'valid_until'))
        begin, end = window['valid_from'], window['valid_until']
        if not (_number(begin) and _number(end) and 0 <= begin < end):
            raise RouteError('E_REFERENCE_WINDOW', 'invalid route validity')
    return True


def support_reference(result, mapping, identity, revision=1):
    """Build a finite, identity-bound Route from an independently computed Support plan."""
    identity = reference_identity(identity, 'path')
    if (identity['map_id'], identity['map_version']) != (mapping['map_id'], mapping['map_version']):
        raise RouteError('E_REFERENCE_MAP', 'request does not match the loaded map')
    if not _integer(revision, 1):
        raise RouteError('E_REFERENCE_REVISION', 'route revision must be positive')
    path = result['path']
    if path[0] == path[-1]:
        return {'identity': identity, 'outcome': 'ALREADY_AT_GOAL'}
    # Keep the declared transition type in both permitted directions.
    kinds = {}
    for surface in mapping['surfaces']:
        sid = surface['surface_id']
        for edge in surface['edges']:
            kinds.setdefault((sid, edge['to']), set()).add(edge['kind'])
            if edge['bidirectional']:
                kinds.setdefault((edge['to'], sid), set()).add(edge['kind'])
    actual_kinds = {}
    for edge in result['transitions']:
        pair = edge['from'], edge['to']
        candidates = kinds.get(pair, ())
        if len(candidates) != 1:
            raise RouteError('E_ROUTE_TRANSITION', 'undeclared or conflicting kinds for %r' % (pair,))
        kind = next(iter(candidates))
        # v1 flat transfers are same-surface; a declared co-planar transfer
        # between two support surfaces is represented as generic terrain.
        if kind == 'flat' and pair[0] != pair[1]:
            kind = 'terrain'
        actual_kinds[pair] = kind
    route = from_support_plan(
        dict(result, map_id=mapping['map_id'], map_version=mapping['map_version']),
        identity['robot_id'], identity['capability_version'], actual_kinds)
    route['cost_decomposition']['distance_m'] = sum(
        math.dist(a[:3], b[:3]) for a, b in zip(path, path[1:]))
    route.update(type_id=ROUTE_TYPE_ID, identity=identity, frame=mapping['frame'],
                 route_id=identity['request_id'], revision=revision)
    if result.get('traversability'):
        trav = result['traversability']
        route['traversability'] = {
            'schema': trav.get('schema'), 'view_id': trav.get('view_id'),
            'content_sha256': trav.get('content_sha256'),
            'capability_version': trav.get('capability_version'),
        }
    return route


class StreamCursor:
    """Validate a single rolling reference for the request already held by the consumer."""

    def __init__(self, identity, stream_id, frame):
        self.identity = reference_identity(identity, 'waypoint_stream')
        if not _text(stream_id) or not _text(frame):
            raise RouteError('E_STREAM_IDENTITY', 'stream_id and frame are required')
        self.stream_id, self.frame = stream_id, frame
        self.last = None
        self.last_observed_at = None
        self.invalidated = False

    def _observe(self, now, execution_generation, active_request_id):
        if self.invalidated:
            raise RouteError('E_STREAM_TERMINAL', 'consumer invalidated this stream')
        if (not _integer(execution_generation)
                or execution_generation != self.identity['execution_generation']
                or active_request_id != self.identity['request_id']):
            self.invalidated = True
            raise RouteError('E_STREAM_IDENTITY', 'the active request or execution generation changed')
        if not _number(now) or now < 0:
            raise RouteError('E_STREAM_CLOCK', 'observation time must be finite')
        if self.last_observed_at is not None and now < self.last_observed_at:
            self.invalidated = True
            raise RouteError('E_STREAM_CLOCK', 'observation clock went backwards')
        self.last_observed_at = now

    def accept(self, value, now, *, execution_generation, active_request_id):
        self._observe(now, execution_generation, active_request_id)
        _require(value, ('type_id', 'schema_version', 'identity', 'stream_id', 'frame',
                         'source', 'seq', 'base_revision', 'revision',
                         'validity', 'end_state', 'reason', 'waypoints'))
        if (value['type_id'] != 'v9.waypoint_stream/1'
                or type(value['schema_version']) is not int or value['schema_version'] != 1):
            raise RouteError('E_STREAM_TYPE', 'unsupported rolling reference')
        if (reference_identity(value['identity'], 'waypoint_stream') != self.identity
                or value['stream_id'] != self.stream_id or value['frame'] != self.frame
                or not _text(value['source'])
                or (self.last is not None and value['source'] != self.last['source'])):
            raise RouteError('E_STREAM_IDENTITY', 'foreign identity, frame or producer')
        validity = value['validity']
        _require(validity, ('valid_from', 'valid_until'))
        start, stop = validity['valid_from'], validity['valid_until']
        if (not all(_number(item) for item in (start, stop, now))
                or not (self.identity['created_at'] <= start <= now < stop)):
            raise RouteError('E_STREAM_EXPIRED', 'outside the producer validity window')
        points, state = value['waypoints'], value['end_state']
        if state not in ('running', 'completed', 'aborted', 'unknown') or not isinstance(points, list):
            raise RouteError('E_STREAM_STATE', 'invalid stream state')
        if state != 'running' and (points or not _text(value['reason'])):
            raise RouteError('E_STREAM_STATE', 'terminal frames require a reason and no waypoints')
        if state == 'running' and (not points or value['reason'] is not None):
            raise RouteError('E_STREAM_STATE', 'running frames require waypoints and no terminal reason')
        if 'deadline_s' in self.identity:
            deadline = self.identity['created_at'] + self.identity['deadline_s']
            if ((state == 'running' and stop > deadline)
                    or (state == 'completed' and start >= deadline)):
                raise RouteError('E_STREAM_EXPIRED', 'reference exceeds the request deadline')
        for point in points:
            _require(point, ('xyz',))
            xyz = point['xyz']
            if not isinstance(xyz, (list, tuple)) or len(xyz) != 3 or not all(_number(n) for n in xyz):
                raise RouteError('E_STREAM_POINT', 'a waypoint must contain finite xyz')
        seq, base, revision = value['seq'], value['base_revision'], value['revision']
        if not (_integer(seq, 1) and _integer(base) and _integer(revision)):
            raise RouteError('E_STREAM_SEQUENCE', 'invalid sequence or revision')
        previous = self.last
        if previous is not None and seq == previous['seq']:
            if value == previous:
                return 'duplicate'
            raise RouteError('E_STREAM_SEQUENCE', 'same sequence carries different content')
        if previous is not None:
            if previous['end_state'] != 'running':
                raise RouteError('E_STREAM_TERMINAL', 'reference has ended')
            if start < previous['validity']['valid_from']:
                raise RouteError('E_STREAM_SEQUENCE', 'producer time went backwards')
        expected_seq = previous['seq'] + 1 if previous else 1
        expected_base = previous['revision'] if previous else 0
        if seq != expected_seq or base != expected_base or not base <= revision <= base + 1:
            raise RouteError('E_STREAM_SEQUENCE', 'gap, replay or mismatched base revision')
        if state == 'running' and (previous is None or points != previous['waypoints']) and revision == base:
            raise RouteError('E_STREAM_SEQUENCE', 'changed waypoint needs a new revision')
        self.last = copy.deepcopy(value)
        return state

    def is_usable(self, now, *, execution_generation, active_request_id):
        try:
            self._observe(now, execution_generation, active_request_id)
        except RouteError:
            return False
        return (self.last is not None and self.last['end_state'] == 'running'
                and self.last['validity']['valid_from'] <= now < self.last['validity']['valid_until'])
