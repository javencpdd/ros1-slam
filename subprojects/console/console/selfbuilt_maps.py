"""Offline mapping-result conversion and self-built map catalog helpers."""
from __future__ import annotations

import json
import re
import shlex
import subprocess
import time
import uuid
from pathlib import Path

import paths
import sim_tools

ARCHIVE_REL = 'data/console/saved_maps/archive'
GENERATED_REL = 'data/maps/generated'
REGISTRY_REL = 'data/maps/registry.json'
MAP_ID_RE = re.compile(r'^selfbuilt_[a-z0-9_]{1,40}$')
PCD_RE = re.compile(r'^map_[A-Za-z0-9_.-]+\.pcd$')
CONTAINER_ROOT = '/opt/ros1-slam'
CONTAINER = 'ros1-slam-sim-viz'


class SelfbuiltMapError(ValueError):
    pass


def world_spec(world_id):
    for item in sim_tools.MAPPING_WORLDS:
        if item['id'] == world_id:
            return dict(item)
    raise SelfbuiltMapError('unknown mapping world: %r' % (world_id,))


def pcd_path(root, name):
    if not isinstance(name, str) or not PCD_RE.fullmatch(name):
        raise SelfbuiltMapError('invalid archived PCD name')
    archive = Path(root) / ARCHIVE_REL
    path = (archive / name).resolve()
    try:
        path.relative_to(archive.resolve())
    except ValueError as error:
        raise SelfbuiltMapError('PCD path escapes archive') from error
    if not path.is_file() or path.stat().st_size <= 0:
        raise SelfbuiltMapError('archived PCD not found: %s' % name)
    return path


def _sidecar(path):
    side = Path(path).with_suffix('.json')
    if not side.is_file():
        return {}
    try:
        payload = json.loads(side.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return payload if isinstance(payload, dict) else {}


def list_pcds(root):
    archive = Path(root) / ARCHIVE_REL
    if not archive.is_dir():
        return []
    items = []
    for path in sorted(archive.glob('*.pcd'), key=lambda p: p.stat().st_mtime, reverse=True):
        if not PCD_RE.fullmatch(path.name):
            continue
        meta = _sidecar(path)
        stat = path.stat()
        items.append({
            'name': path.name,
            'bytes': stat.st_size,
            'mtime': stat.st_mtime,
            'updated_at': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(stat.st_mtime)),
            'world': meta.get('world') or '',
            'tool': meta.get('tool') or '',
        })
    return items


def _world_labels(root):
    path = Path(root) / 'subprojects/console/console/world_registry.json'
    labels = {}
    try:
        payload = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return labels
    for group in ('worlds', 'fixture_worlds', 'legacy_worlds'):
        for world in payload.get(group, []) if isinstance(payload, dict) else []:
            if isinstance(world, dict) and world.get('id'):
                labels[world['id']] = world.get('label') or world['id']
    return labels


def _pcd_points(path):
    try:
        with Path(path).open('rb') as handle:
            for _ in range(80):
                line = handle.readline()
                if not line:
                    break
                if line.startswith(b'POINTS'):
                    return int(line.split()[1])
                if line.startswith(b'DATA'):
                    break
    except (OSError, ValueError):
        pass
    return None


def pcd_catalog(root):
    """Group raw PCD maps by their corresponding Gazebo world for local Foxglove opening."""
    root = Path(root).resolve()
    labels = _world_labels(root)
    groups = {}

    def add(world_id, label, entry):
        group = groups.setdefault(world_id, {
            'world': world_id, 'label': label or world_id, 'pcds': []})
        group['pcds'].append(entry)

    collections = root / 'data/maps/collections'
    if collections.is_dir():
        for manifest_path in sorted(collections.glob('*/manifest.json')):
            try:
                manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
            except (OSError, ValueError):
                continue
            if not isinstance(manifest, dict):
                continue
            world_info = manifest.get('world') if isinstance(manifest.get('world'), dict) else {}
            world_id = world_info.get('name') or manifest_path.parent.name
            label = labels.get(world_id, world_id)
            collection_dir = manifest_path.parent.resolve()
            for key, role in (('pcd', 'primary'), ('pcd_secondary', 'secondary')):
                info = manifest.get(key)
                if not isinstance(info, dict) or not info.get('path'):
                    continue
                pcd = (collection_dir / str(info['path'])).resolve()
                if not pcd.is_file():
                    continue
                add(world_id, label, {
                    'name': pcd.name,
                    'kind': 'collection',
                    'role': role,
                    'source': info.get('source') or '',
                    'path': str(pcd),
                    'file': str(pcd),
                    'directory': str(collection_dir),
                    'collection': collection_dir.name,
                    'bytes': pcd.stat().st_size,
                    'points': info.get('points') or _pcd_points(pcd),
                    'world': world_id,
                })

    archive = root / ARCHIVE_REL
    if archive.is_dir():
        for path in sorted(archive.glob('*.pcd'), key=lambda item: item.stat().st_mtime,
                           reverse=True):
            if not PCD_RE.fullmatch(path.name):
                continue
            meta = _sidecar(path)
            world_file = meta.get('world') or ''
            if world_file:
                world_id = world_file[:-6] if world_file.endswith('.world') else world_file
                label = labels.get(world_id) or labels.get(world_file) or world_id
            else:
                world_id = '_archive'
                label = '未关联世界（旧归档 PCD）'
            add(world_id, label, {
                'name': path.name,
                'kind': 'archive',
                'role': 'mapping_archive',
                'source': meta.get('tool') or 'mapping_save archive',
                'path': str(path.resolve()),
                'file': str(path.resolve()),
                'directory': str(archive.resolve()),
                'bytes': path.stat().st_size,
                'points': _pcd_points(path),
                'world': world_file or None,
                'updated_at': time.strftime('%Y-%m-%d %H:%M:%S',
                                            time.localtime(path.stat().st_mtime)),
            })

    result = []
    for world_id, group in groups.items():
        group['pcds'].sort(key=lambda item: (
            item.get('kind') != 'collection',
            item.get('role') != 'primary',
            item.get('name') or ''))
        group['count'] = len(group['pcds'])
        group['directory'] = group['pcds'][0].get('directory') if group['pcds'] else ''
        result.append(group)
    result.sort(key=lambda group: (group['world'] == '_archive', group['world']))
    return result


def record_archive_metadata(root, saved_rel, request):
    """Write sidecar metadata for a freshly archived mapping PCD."""
    if not saved_rel:
        return
    path = Path(root) / saved_rel
    if not path.is_file():
        return
    side = path.with_suffix('.json')
    payload = {
        'world': request.get('world') or '',
        'tool': request.get('tool') or '',
        'duration_s': request.get('duration_s'),
        'recorded_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
    }
    try:
        side.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    except OSError:
        pass


def _next_map_id():
    return 'selfbuilt_' + time.strftime('%Y%m%d_%H%M%S') + '_' + uuid.uuid4().hex[:4]


BT_APP_TEMPLATE = ('subprojects/simulation/ws/src/gazebo_sim/scenarios/two_floor_nav/'
                   'apps/upstairs_bt.yaml')


def _write_bt_app(root, map_id, version, world, task_rel):
    template = Path(root) / BT_APP_TEMPLATE
    if not template.is_file():
        raise SelfbuiltMapError('bt app template missing: %s' % BT_APP_TEMPLATE)
    try:
        app = json.loads(template.read_text(encoding='utf-8'))
    except (OSError, ValueError) as error:
        raise SelfbuiltMapError('bt app template invalid: %s' % error) from error
    app.update({
        'schema': 'navigation_app/v1',
        'name': map_id + '_bt',
        'execution_mode': 'simulation',
        'robot_id': 'generic_sim',
        'graph': 'subprojects/simulation/ws/src/gazebo_sim/scenarios/two_floor_nav/graphs/navigation_bt.yaml',
        'map': {'id': map_id, 'version': int(version)},
        'map_registry': REGISTRY_REL,
        'task': task_rel,
        'localization': {'source': 'carrier'},
        'layer1_fixture_inputs': True,
        'global': {'budget': 50000, 'min_clearance_m': 0.55},
        'goal_topic': '/nav/bt/goal',
        'mission_topic': '/nav/bt/goal_mission',
        'visualization': {'markers': True, 'rviz': False},
    })
    carrier = dict(app.get('carrier') or {})
    carrier.update({
        'backend': 'gazebo',
        'body_radius_m': 0.3,
        'center_z': 0.3,
        'model_name': 'app_carrier',
        'model_path': 'data/maps/worlds',
        'snap_m': 0.12,
        'spawn': True,
        'world': world['path'],
        'world_launch': 'subprojects/simulation/ws/src/gazebo_sim/launch/app_world.launch',
        'simulation_declaration': 'subprojects/simulation/ws/src/simulation/config/sim_backends.yaml',
    })
    app['carrier'] = carrier
    rel = '%s/%s_v%d_bt_app.yaml' % (GENERATED_REL, map_id, int(version))
    out = Path(root) / rel
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(app, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    return rel


def _update_registry_selfbuilt(root, map_id, version, world, task_rel, bt_app_rel):
    path = Path(root) / REGISTRY_REL
    payload = json.loads(path.read_text(encoding='utf-8'))
    entries = payload.get('maps') if isinstance(payload, dict) else None
    if not isinstance(entries, list):
        raise SelfbuiltMapError('map registry malformed')
    for entry in entries:
        if entry.get('map_id') == map_id and int(entry.get('version') or 0) == int(version):
            entry.update({
                'label': '自建地图 %s（super_lio PCD）' % map_id,
                'selfbuilt': True,
                'world': world['id'],
                'world_path': world['path'],
                'task': task_rel,
                'bt_app': bt_app_rel,
                'converted_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
            })
            path.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + '\n',
                            encoding='utf-8')
            return entry
    raise SelfbuiltMapError('converted map missing from registry: %s' % map_id)


def convert_pcd(root, pcd_name, world_id, map_id=None, runner=subprocess.run):
    root = Path(root).resolve()
    world = world_spec(world_id)
    pcd = pcd_path(root, pcd_name)
    if not (root / BT_APP_TEMPLATE).is_file():
        raise SelfbuiltMapError('bt app template missing: %s' % BT_APP_TEMPLATE)
    if map_id in (None, ''):
        map_id = _next_map_id()
    if not isinstance(map_id, str) or not MAP_ID_RE.fullmatch(map_id):
        raise SelfbuiltMapError('map_id must match selfbuilt_[a-z0-9_]{1,40}')
    version = 1
    map_rel = '%s/%s_v%d.json' % (GENERATED_REL, map_id, version)
    task_rel = '%s/%s_v%d_task.json' % (GENERATED_REL, map_id, version)
    generated_app_rel = '%s/%s_v%d_app.yaml' % (GENERATED_REL, map_id, version)
    bt_app_rel = '%s/%s_v%d_bt_app.yaml' % (GENERATED_REL, map_id, version)
    for rel in (map_rel, task_rel, generated_app_rel, bt_app_rel):
        if (root / rel).exists():
            raise SelfbuiltMapError('converted map files already exist: %s' % rel)
    absorb = ('0.30' if world['id'] in ('m1_world.world', 'm1_world_v2.world')
              else '0.10')
    args = [
        'python3', '-B',
        CONTAINER_ROOT + '/navigation/platform/nav_platform/framework/tools/map_from_pcd.py',
        '--pcd', CONTAINER_ROOT + '/' + str(pcd.relative_to(root)),
        '--map-id', map_id, '--version', str(version),
        '--pcd-frame', 'camera_init', '--frame-transform', '0,0,0.45,0,15.0',
        '--resolution', '0.10', '--voxel', '0.03',
        '--surface-z-min', '-0.20', '--surface-z-max', '0.15',
        '--obstacle-min-z', '0.15', '--min-cells', '4', '--min-side', '0.25',
        '--min-area', '0.50', '--xy-gap', '0.20',
        '--z-quantize', '0.05', '--z-align', '--absorb-near-floor', absorb,
        '--obstacle-mode', 'full', '--obstacle-cell', '0.20',
        '--obstacle-min-points', '5', '--obstacle-band', '0.02,2.50',
        '--goal-max', '3.0', '--start-x', '0', '--start-y', '0',
        '--fill-start', '0,0', '--fill-radius', '0.7',
        '--fill-gap-radius', '0.25',
        '--world', world['path'],
        '--world-launch', 'subprojects/simulation/ws/src/gazebo_sim/launch/app_world.launch',
        '--simulation-declaration',
        'subprojects/simulation/ws/src/simulation/config/sim_backends.yaml',
        '--model-path', 'data/maps/worlds',
        '--out', CONTAINER_ROOT + '/' + map_rel,
        '--register',
    ]
    inner = 'cd %s && exec %s' % (shlex.quote(CONTAINER_ROOT), shlex.join(args))
    try:
        proc = runner(['docker', 'exec', CONTAINER, 'bash', '-lc', inner],
                      cwd=str(root), capture_output=True, text=True, timeout=180)
    except (OSError, subprocess.SubprocessError) as error:
        raise SelfbuiltMapError('map conversion failed to start: %s' % error) from error
    output = (proc.stdout or '') + (proc.stderr or '')
    if proc.returncode != 0:
        raise SelfbuiltMapError('map conversion failed (rc=%s): %s' % (
            proc.returncode, output[-1200:]))
    for rel in (map_rel, task_rel):
        if not (root / rel).is_file():
            raise SelfbuiltMapError('map conversion did not produce %s' % rel)
    map_value = json.loads((root / map_rel).read_text(encoding='utf-8'))
    task = json.loads((root / task_rel).read_text(encoding='utf-8'))
    if not map_value.get('surfaces'):
        raise SelfbuiltMapError('converted map has no supported surfaces')
    bt_app_rel = _write_bt_app(root, map_id, version, world, task_rel)
    _update_registry_selfbuilt(root, map_id, version, world, task_rel, bt_app_rel)
    return {
        'ok': True,
        'map_id': map_id,
        'version': version,
        'pcd': pcd_name,
        'world': world['id'],
        'map': map_rel,
        'task': task_rel,
        'app': bt_app_rel,
        'surfaces': len(map_value.get('surfaces') or []),
        'obstacles': len(map_value.get('obstacles') or []),
        'start': task.get('start'),
        'goal': task.get('goal'),
        'log_tail': output[-1200:],
    }


def selfbuilt_scenes(root):
    root = Path(root)
    registry = root / REGISTRY_REL
    if not registry.is_file():
        return []
    try:
        payload = json.loads(registry.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return []
    scenes = []
    for entry in payload.get('maps', []) if isinstance(payload, dict) else []:
        if not isinstance(entry, dict) or not entry.get('selfbuilt'):
            continue
        map_id = entry.get('map_id')
        version = int(entry.get('version') or 0)
        map_rel = entry.get('path') or entry.get('map_json')
        task_rel = entry.get('task')
        app_rel = entry.get('bt_app')
        if not all((map_id, version, map_rel, task_rel, app_rel)):
            continue
        for rel in (map_rel, task_rel, app_rel):
            if not (root / rel).is_file():
                break
        else:
            try:
                task = json.loads((root / task_rel).read_text(encoding='utf-8'))
            except (OSError, ValueError):
                continue
            start = list(task['start']['xyz']) + [float(task['start'].get('yaw', 0.0))]
            goal = list(task['goal']['xyz']) + [float(task['goal'].get('yaw', 0.0))]
            scenes.append({
                'id': '%s_v%d' % (map_id, version),
                'name': map_id,
                'label': '自建地图 / %s v%d' % (map_id, version),
                'map_id': map_id,
                'map_version': version,
                'world': entry.get('world') or '',
                'selfbuilt': True,
                'app': app_rel,
                'task': task_rel,
                'map_json': map_rel,
                'initial_points': [start],
                'goal_points': [goal],
                'default_initial_pose': start,
                'default_goal_pose': goal,
                'envelope': {'robot_radius_m': 0.35, 'robot_height_m': 0.5,
                             'min_clearance_m': 0.55},
            })
    return scenes


def _surface_for_goal(map_value, pose):
    x, y, z = (float(pose[0]), float(pose[1]), float(pose[2]))
    candidates = []
    for surface in map_value.get('surfaces') or []:
        if surface.get('traversability') != 'supported':
            continue
        fp = surface.get('footprint') or {}
        try:
            if not (float(fp['min_x']) <= x <= float(fp['max_x'])
                    and float(fp['min_y']) <= y <= float(fp['max_y'])):
                continue
            candidates.append((abs(float(surface.get('z_reference', 0.0)) - z),
                               surface.get('surface_id')))
        except (KeyError, TypeError, ValueError):
            continue
    if not candidates:
        raise SelfbuiltMapError('goal is outside the self-built map support surfaces')
    candidates.sort()
    return candidates[0][1]


def prepare_run_inputs(root, run_dir, run_id, request):
    """Write a per-run app/task copy with the requested start/goal poses."""
    root = Path(root)
    run_dir = Path(run_dir)
    try:
        task = json.loads((root / request['task']).read_text(encoding='utf-8'))
        map_value = json.loads((root / request['map_json']).read_text(encoding='utf-8'))
        app = json.loads((root / request['app']).read_text(encoding='utf-8'))
    except (OSError, ValueError) as error:
        raise SelfbuiltMapError('invalid self-built map files: %s' % error) from error
    initial = request['initial_pose']
    goal = request['goal_pose']
    task['start'] = {'xyz': [float(v) for v in initial[:3]], 'yaw': float(initial[3])}
    task['goal']['xyz'] = [float(v) for v in goal[:3]]
    task['goal']['yaw'] = float(goal[3])
    surface_id = _surface_for_goal(map_value, goal)
    task['goal']['surface_hint'] = surface_id
    task['goal']['surface_disambiguation'] = 'explicit_hint'
    task['task_id'] = (request.get('task_id') or task.get('task_id') or run_id) + '_' + run_id
    task_rel = '%s/%s/task.json' % ('data/console/scenario_runs', run_id)
    task_path = run_dir / 'task.json'
    task_path.write_text(json.dumps(task, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    app['task'] = task_rel
    app['name'] = app.get('name', 'selfbuilt_bt') + '_' + run_id
    app_rel = '%s/%s/app.yaml' % ('data/console/scenario_runs', run_id)
    (run_dir / 'app.yaml').write_text(json.dumps(app, ensure_ascii=False, indent=1) + '\n',
                                      encoding='utf-8')
    return task_rel, app_rel
