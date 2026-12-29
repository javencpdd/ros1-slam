"""Discover installed v3 providers. A replay lock never authorizes live operation."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from navigation_interfaces.validator import validate

INDEX = 'share/nav_platform/catalog/index.json'
POSE = 'geometry_msgs/PoseStamped'
CLOUD = 'sensor_msgs/PointCloud2'
ODOM = 'nav_msgs/Odometry'
STRING = 'std_msgs/String'
MAP = (STRING, 'support_map/v1')
ROUTE = (STRING, 'v9.route/1')
# Required boundary ports, independent of the choice of provider.
INTERFACES = {
    'mapping': ('pointcloud', {'points': CLOUD, 'imu': 'sensor_msgs/Imu'},
                {'odometry': ODOM, 'point_cloud2': CLOUD}),
    'global_localization': ('pcd_prior', {'points': CLOUD, 'imu': 'sensor_msgs/Imu', 'prior': CLOUD}, {}),
    'global_planner': ('support_map/v1', {'map': MAP, 'start': POSE, 'goal': POSE},
                       {'path': 'nav_msgs/Path', 'route': ROUTE, 'status': STRING}),
    'local_planner': ('support_map/v1', {'map': MAP, 'pose': POSE, 'goal': POSE,
                                        'route': ROUTE, 'cancel': STRING, 'obstacles': STRING,
                                        'localization': 'std_msgs/Bool',
                                        'waypoint_stream': (STRING, 'v9.waypoint_stream/1'),
                                        'trajectory_ref': (STRING, 'v9.trajectory/1')},
                      {'cmd': 'geometry_msgs/TwistStamped', 'trajectory': STRING,
                       'cancel_ack': STRING, 'status': STRING}),
}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                     allow_nan=False).encode()).hexdigest()


def _read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def _inside(root, name):
    path = (root / name).resolve()
    if Path(name).is_absolute() or '..' in Path(name).parts or root not in path.parents:
        raise ValueError('outside installation: ' + name)
    return path


def _validate(meta, manifest):
    validate('manifest', manifest)
    role = meta['role']
    if (meta['schema'] != 'navigation.component/1' or role not in INTERFACES
            or role not in manifest['roles'] or meta['targets'] != ['x86_sim']
            or 'simulation' not in manifest['execution']['modes']
            or meta['validation'] != 'offline_replay'
            or not isinstance(meta['overrides'], dict)
            or type(meta['preference']) is not int or meta['preference'] < 1
            or type(meta['budget_ms']) is not int or meta['budget_ms'] <= 0
            or not isinstance(meta['dependencies'], list) or not meta['dependencies']
            or not all(isinstance(x, str) and x.strip() for x in
                       [meta[k] for k in ('entry', 'config', 'health', 'cancel')] + meta['dependencies'])):
        raise ValueError('invalid component: ' + manifest['id'])
    capability, inputs, outputs = INTERFACES[role]
    if meta['map_capability'] != capability:
        raise ValueError('map capability mismatch: ' + role)
    if role == 'global_localization':
        # An odometry pose and a covariance-stamped pose have different input contracts.
        if meta.get('pose_output') == 'odom':
            outputs = {'odom': ODOM}
        elif meta.get('pose_output') == 'pose':
            inputs = dict(inputs, odom=ODOM)
            outputs = {'pose': 'geometry_msgs/PoseWithCovarianceStamped'}
        else:
            raise ValueError('unknown localization interface')
    optional = {'inputs': {}, 'outputs': {}}
    if role == 'local_planner':
        optional = {'inputs': {'cloud': CLOUD, 'gait_desired': STRING, 'chassis_status': STRING},
                    'outputs': {'cmd_twist': 'geometry_msgs/Twist'}}
    for direction, required in [('inputs', inputs), ('outputs', outputs)]:
        ports = {p['name']: p for p in manifest['ports'][direction]}
        if required.keys() - ports.keys():
            raise ValueError('missing interface: %s.%s' % (role, direction))
        topics = set()
        for name, port in ports.items():
            expected = required.get(name, optional[direction].get(name))
            contract = (expected, None) if isinstance(expected, str) else expected
            topic = port.get('topic', '')
            if (not re.fullmatch(r'/[A-Za-z_][A-Za-z0-9_]*(/[A-Za-z_][A-Za-z0-9_]*)*', topic)
                    or topic in topics or (port['type'], port.get('schema')) != contract
                    or (role == 'global_localization' and direction == 'inputs'
                        and name == 'odom' and topic != '/prediction')):
                raise ValueError('wrong interface: %s.%s.%s' % (role, direction, name))
            topics.add(topic)


def _assets(root, meta, manifest):
    names = [meta['entry'], *meta['dependencies']]
    config = meta['config']
    if config.startswith('manifest:'):
        value = manifest
        for field in config.split(':', 1)[1].split('.'):
            value = value[field]
    else:
        names.append(config)
    result = {}
    for name in names:
        path = _inside(root, name)
        if not path.is_file() or not path.stat().st_size:
            result[name] = None
            continue
        hash_ = hashlib.sha256()
        with path.open('rb') as source:
            for block in iter(lambda: source.read(1024 * 1024), b''):
                hash_.update(block)
        result[name] = hash_.hexdigest()
    return result


def discover(prefix):
    root = Path(prefix).resolve()
    rows, ids, preferences = [], set(), set()
    for path in sorted(root.glob('share/*/components/component.json')):
        rel = str(path.relative_to(root))
        meta = _read(_inside(root, rel))
        filename = meta['manifest']
        if not re.fullmatch(r'manifest_[a-z0-9_]+\.json', filename):
            raise ValueError('invalid manifest path')
        manifest = _read(_inside(root, str(Path(rel).with_name(filename))))
        _validate(meta, manifest)
        key = manifest['id']
        rank = (meta['role'], meta['preference'])
        if key in ids or rank in preferences:
            raise ValueError('duplicate component ID or preference: ' + key)
        ids.add(key)
        preferences.add(rank)
        rows.append(dict(id=key, version=manifest['version'], path=rel,
                         sha256=digest([meta, manifest]), assets=_assets(root, meta, manifest),
                         component=meta, manifest=manifest))
    # Legacy consumers still open these paths. Detect a divergent copy before publishing.
    versions = {(r['id'], r['version']): r['manifest'] for r in rows}
    for directory in ('framework/fixtures', 'registry/data'):
        for path in (root / 'share/nav_platform' / directory / 'manifests').glob('manifest_*.json'):
            old = _read(path)
            key = (old['id'], old['version'])
            if key in versions and old != versions[key]:
                raise ValueError('conflicting legacy manifest: ' + old['id'])
    return rows


def _record(row):
    return {k: v for k, v in row.items() if k not in ('manifest', 'component')}


def index(prefix, target):
    rows = discover(prefix)
    if not rows:
        raise ValueError('empty component installation')
    path = Path(prefix) / INDEX
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(dict(schema='navigation.catalog/1', target=target,
                                    records=list(map(_record, rows))), indent=2) + '\n')


def catalog(prefix):
    root = Path(prefix).resolve()
    data = _read(_inside(root, INDEX))
    rows = discover(root)
    if data['schema'] != 'navigation.catalog/1' or len(rows) != len(data['records']):
        raise ValueError('catalog contents changed')
    for row, record in zip(rows, data['records']):
        if _record(row) != dict(record, assets=row['assets']):
            raise ValueError('component declaration changed: ' + row['id'])
        reasons = []
        for name, sha in row['assets'].items():
            if not sha:
                reasons.append('missing dependency: ' + name)
            elif sha != record['assets'].get(name):
                reasons.append('dependency changed: ' + name)
        if data['target'] not in row['component']['targets']:
            reasons.append('unsupported target: ' + data['target'])
        row.update(target=data['target'], replay_blockers=reasons, enabled=False,
                   disabled_reason='offline only, no closed-loop qualification')
    return {row['id']: row for row in rows}


def lock_replay(prefix, selection, *, session, input_sha256, issued_ms):
    """Bind a non-actuating trial to exact installed versions and a monotonic window."""
    if (not selection or not isinstance(session, str) or not session.strip()
            or not re.fullmatch('[0-9a-f]{64}', input_sha256)
            or type(issued_ms) is not int or issued_ms < 0):
        raise ValueError('invalid replay identity')
    providers = catalog(prefix)
    records, owners, readers, writers, limits = [], set(), {}, {}, []
    references = {}
    for key in selection:
        row = providers[key]
        if row['replay_blockers']:
            raise ValueError(', '.join(row['replay_blockers']))
        meta, manifest = row['component'], row['manifest']
        resources = {'role:' + r for r in manifest['roles']}
        resources.update('tf:' + edge['child'] for edge in manifest['ownership']['tf_edges'])
        resources.update('topic:' + t for t in manifest['ownership']['command_topics'])
        for direction, table in [('inputs', readers), ('outputs', writers)]:
            for port in manifest['ports'][direction]:
                topic = port.get('topic')
                if not topic:
                    continue
                if port.get('schema') == ROUTE[1]:
                    references[direction] = topic
                signature = (port['type'], port.get('schema'))
                if direction == 'outputs':
                    resources.add('topic:' + topic)
                if table.setdefault(topic, signature) != signature:
                    raise ValueError('inconsistent port: ' + topic)
        if owners & resources:
            raise ValueError('duplicate writer: ' + ', '.join(sorted(owners & resources)))
        owners.update(resources)
        records.append(dict(_record(row), config=meta['config'], overrides=meta['overrides']))
        limits.append(meta['budget_ms'])
    for topic in readers.keys() & writers.keys():
        if readers[topic] != writers[topic]:
            raise ValueError('wrong interface: ' + topic)
    if len(set(references.values())) > 1:
        raise ValueError('disconnected route topics')
    snapshot = dict(session=session, target='x86_sim', mode='offline_replay',
                    input_sha256=input_sha256, providers=records,
                    issued_ms=issued_ms, expires_ms=issued_ms + min(limits))
    return dict(snapshot, lock_sha256=digest(snapshot))


def check_result(lock, result, now_ms):
    """Require the consumer's clock, never extend a deadline from a producer."""
    snapshot = dict(lock)
    fingerprint = snapshot.pop('lock_sha256')
    if (digest(snapshot) != fingerprint or result['lock_sha256'] != fingerprint
            or result['id'] not in {r['id'] for r in lock['providers']}):
        raise ValueError('foreign or changed replay')
    times = (lock['issued_ms'], result['measured_ms'], now_ms,
             result['valid_until_ms'], lock['expires_ms'])
    if not all(type(t) is int for t in times) or not (times[0] <= times[1] <= times[2]
                                                      < times[3] <= times[4]):
        raise ValueError('stale or invalid result')
    if result['status'] != 'PASS':
        raise ValueError('unqualified result')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('prefix', type=Path)
    parser.add_argument('--index', choices=['x86_sim', 'robot'])
    args = parser.parse_args()
    if args.index:
        index(args.prefix, args.index)
    for row in catalog(args.prefix).values():
        meta = row['component']
        print(meta['role'], meta['preference'], row['id'], row['version'],
              row['replay_blockers'] or 'replay candidate', row['disabled_reason'])


if __name__ == '__main__':
    main()
