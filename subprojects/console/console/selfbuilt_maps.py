"""Offline mapping-result conversion and self-built map catalog helpers."""
from __future__ import annotations

import hashlib
import json
import re
import shlex
import shutil
import subprocess
import time
import uuid
from pathlib import Path

import paths
import sim_tools

COLLECTIONS_REL = 'data/maps/collections'
GENERATED_REL = 'data/maps/generated'
REGISTRY_REL = 'data/maps/registry.json'
MAP_ID_RE = re.compile(r'^selfbuilt_[a-z0-9_]{1,40}$')
MAP_FOLDER_RE = re.compile(r'^map(\d{8})(\d{2})$')
PCD_NAME_RE = re.compile(r'^[A-Za-z0-9_.-]+\.pcd$')
WORLD_DIR_RE = re.compile(r'^[A-Za-z0-9_-]+$')
CONTAINER_ROOT = '/opt/ros1-slam'
CONTAINER = 'ros1-slam-sim-viz'
BT_APP_TEMPLATE = ('subprojects/simulation/ws/src/gazebo_sim/scenarios/two_floor_nav/'
                   'apps/upstairs_bt.yaml')


class SelfbuiltMapError(ValueError):
    pass


def world_spec(world_id):
    for item in sim_tools.MAPPING_WORLDS:
        if item['id'] == world_id:
            return dict(item)
    raise SelfbuiltMapError('unknown mapping world: %r' % (world_id,))


def world_dir_id(world_id):
    return Path(str(world_id)).stem


def _resolve_collection_map(root, ref):
    root = Path(root).resolve()
    if not isinstance(ref, str) or not ref.strip():
        raise SelfbuiltMapError('PCD map reference is required')
    parts = ref.strip().replace('\\', '/').strip('/').split('/')
    if len(parts) == 3 and parts[2].endswith('.pcd'):
        parts = parts[:2]
    if len(parts) != 2:
        raise SelfbuiltMapError('invalid PCD map reference (expected <world>/<mapYYYYMMDDNN>)')
    world_dir, map_name = parts
    if not WORLD_DIR_RE.fullmatch(world_dir) or not MAP_FOLDER_RE.fullmatch(map_name):
        raise SelfbuiltMapError('invalid PCD map reference: %r' % (ref,))
    collections = (root / COLLECTIONS_REL).resolve()
    folder = (collections / world_dir / map_name).resolve()
    try:
        folder.relative_to(collections)
    except ValueError as error:
        raise SelfbuiltMapError('PCD map path escapes collections') from error
    if not folder.is_dir():
        raise SelfbuiltMapError('PCD map folder not found: %s/%s' % (world_dir, map_name))
    info_path = folder / 'info.json'
    if not info_path.is_file():
        raise SelfbuiltMapError('PCD map info.json missing: %s/%s' % (world_dir, map_name))
    try:
        info = json.loads(info_path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as error:
        raise SelfbuiltMapError('PCD map info.json invalid: %s' % error) from error
    if not isinstance(info, dict):
        raise SelfbuiltMapError('PCD map info.json must be an object')
    pcd_name = info.get('pcd') or 'map.pcd'
    if not isinstance(pcd_name, str) or not PCD_NAME_RE.fullmatch(pcd_name):
        raise SelfbuiltMapError('invalid PCD filename in info.json: %r' % (pcd_name,))
    pcd = (folder / pcd_name).resolve()
    try:
        pcd.relative_to(folder)
    except ValueError as error:
        raise SelfbuiltMapError('PCD path escapes map folder') from error
    if not pcd.is_file() or pcd.stat().st_size <= 0:
        raise SelfbuiltMapError('PCD file not found: %s/%s/%s' % (world_dir, map_name, pcd_name))
    world_file = info.get('world_file') or (world_dir + '.world')
    return {
        'root': root,
        'world_dir': world_dir,
        'map_name': map_name,
        'map_id': '%s/%s' % (world_dir, map_name),
        'folder': folder,
        'info_path': info_path,
        'info': info,
        'pcd': pcd,
        'pcd_name': pcd_name,
        'world_file': world_file,
    }


def pcd_path(root, ref):
    return _resolve_collection_map(root, ref)['pcd']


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


def list_pcds(root):
    root = Path(root).resolve()
    base = root / COLLECTIONS_REL
    if not base.is_dir():
        return []
    items = []
    for world_path in sorted(base.iterdir()):
        if not world_path.is_dir() or not WORLD_DIR_RE.fullmatch(world_path.name):
            continue
        for folder in sorted(world_path.iterdir()):
            if not folder.is_dir() or not MAP_FOLDER_RE.fullmatch(folder.name):
                continue
            ref = '%s/%s' % (world_path.name, folder.name)
            try:
                resolved = _resolve_collection_map(root, ref)
            except SelfbuiltMapError:
                continue
            info = resolved['info']
            stat = resolved['pcd'].stat()
            items.append({
                'id': ref,
                'map_id': ref,
                'map_name': folder.name,
                'name': folder.name,
                'pcd': resolved['pcd_name'],
                'world': resolved['world_file'],
                'world_dir': world_path.name,
                'path': str(resolved['pcd'].relative_to(root)),
                'directory': str(folder.relative_to(root)),
                'info': str(resolved['info_path'].relative_to(root)),
                'bytes': stat.st_size,
                'mtime': stat.st_mtime,
                'updated_at': info.get('created_at') or time.strftime(
                    '%Y-%m-%d %H:%M:%S', time.localtime(stat.st_mtime)),
                'points': info.get('points') or _pcd_points(resolved['pcd']),
                'sha256': info.get('sha256') or '',
                'tool': info.get('tool') or '',
                'source': info.get('source') or '',
            })
    items.sort(key=lambda item: (item['world_dir'], item['map_name']), reverse=True)
    return items


def pcd_catalog(root):
    """Group PCD maps by Gazebo world for local Foxglove opening."""
    root = Path(root).resolve()
    labels = _world_labels(root)
    groups = {}
    for item in list_pcds(root):
        world_dir = item['world_dir']
        world_file = item['world']
        label = labels.get(world_dir) or labels.get(world_file) or world_dir
        group = groups.setdefault(world_dir, {
            'world': world_dir,
            'label': label,
            'directory': str((root / COLLECTIONS_REL / world_dir).resolve()),
            'pcds': [],
        })
        group['pcds'].append({
            'id': item['id'],
            'map_id': item['id'],
            'map_name': item['map_name'],
            'name': item['pcd'],
            'kind': 'collection',
            'role': 'map',
            'source': item['source'],
            'path': str((root / item['path']).resolve()),
            'file': str((root / item['path']).resolve()),
            'directory': str((root / item['directory']).resolve()),
            'world': world_dir,
            'world_file': world_file,
            'bytes': item['bytes'],
            'points': item['points'],
            'sha256': item['sha256'],
            'updated_at': item['updated_at'],
        })
    result = []
    for world_dir, group in groups.items():
        group['pcds'].sort(key=lambda item: item['map_name'], reverse=True)
        group['count'] = len(group['pcds'])
        result.append(group)
    result.sort(key=lambda group: group['world'])
    return result


def save_mapping_capture(root, saved_rel, request, run_id=''):
    """Move a captured mapping PCD into collections/<world>/<mapYYYYMMDDNN>/."""
    root = Path(root).resolve()
    if not saved_rel:
        raise SelfbuiltMapError('missing saved PCD path')
    source = (root / saved_rel).resolve()
    try:
        source.relative_to(root)
    except ValueError as error:
        raise SelfbuiltMapError('saved PCD path escapes repository') from error
    if not source.is_file() or source.stat().st_size <= 0:
        raise SelfbuiltMapError('saved PCD not found: %s' % saved_rel)
    world_file = request.get('world') or sim_tools.TOOL_SPECS['mapping_save'].get(
        'default_world', 'm1_world.world')
    world = world_spec(world_file)
    world_dir = world_dir_id(world['id'])
    parent = root / COLLECTIONS_REL / world_dir
    parent.mkdir(parents=True, exist_ok=True)
    day = time.strftime('%Y%m%d')
    used = set()
    for child in parent.iterdir():
        match = MAP_FOLDER_RE.fullmatch(child.name)
        if match and match.group(1) == day and child.is_dir():
            used.add(int(match.group(2)))
    seq = 1
    while seq <= 99 and seq in used:
        seq += 1
    if seq > 99:
        raise SelfbuiltMapError('daily map sequence limit reached for %s on %s' % (world_dir, day))
    folder = parent / ('map%s%02d' % (day, seq))
    try:
        folder.mkdir(exist_ok=False)
    except FileExistsError as error:
        raise SelfbuiltMapError('map folder already exists: %s' % folder.name) from error
    target = folder / 'map.pcd'
    shutil.move(str(source), str(target))
    stat = target.stat()
    sha = hashlib.sha256(target.read_bytes()).hexdigest()
    map_id = '%s/%s' % (world_dir, folder.name)
    info = {
        'schema': 'pcd_map_info/v1',
        'map_id': map_id,
        'map_name': folder.name,
        'world': world_dir,
        'world_file': world['id'],
        'world_path': world['path'],
        'pcd': target.name,
        'points': _pcd_points(target),
        'bytes': stat.st_size,
        'sha256': sha,
        'source': 'super_lio',
        'tool': request.get('tool') or 'mapping_save',
        'duration_s': request.get('duration_s'),
        'record_bag': bool(request.get('record_bag')),
        'voxel_stream': bool(request.get('voxel_stream')),
        'run_id': run_id or '',
        'frame': 'camera_init',
        'frame_transform': '0,0,0.45,0,15.0',
        'created_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
    }
    info_path = folder / 'info.json'
    info_path.write_text(json.dumps(info, ensure_ascii=False, indent=1) + '\n',
                         encoding='utf-8')
    try:
        source.parent.rmdir()
    except OSError:
        pass
    return {
        'map_id': map_id,
        'map_name': folder.name,
        'world': world_dir,
        'world_file': world['id'],
        'pcd': 'map.pcd',
        'path': str(target.relative_to(root)),
        'directory': str(folder.relative_to(root)),
        'info': str(info_path.relative_to(root)),
        'points': info['points'],
        'bytes': info['bytes'],
        'sha256': sha,
    }


def _next_map_id():
    return 'selfbuilt_' + time.strftime('%Y%m%d_%H%M%S') + '_' + uuid.uuid4().hex[:4]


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


def convert_pcd(root, pcd_name, world_id=None, map_id=None, runner=subprocess.run):
    root = Path(root).resolve()
    try:
        resolved = _resolve_collection_map(root, pcd_name)
    except SelfbuiltMapError:
        raise
    stored_world_file = resolved['world_file']
    try:
        stored_world = world_spec(stored_world_file)
    except SelfbuiltMapError as error:
        raise SelfbuiltMapError('PCD map has unknown world_file: %r' % (stored_world_file,)) from error
    if world_id not in (None, ''):
        aliases = {stored_world['id'], world_dir_id(stored_world['id'])}
        if world_id not in aliases:
            raise SelfbuiltMapError('PCD map %s belongs to %s, not %s' % (
                resolved['map_id'], stored_world['id'], world_id))
    world = stored_world
    pcd = resolved['pcd']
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
    frame_transform = str(resolved['info'].get('frame_transform') or '0,0,0.45,0,15.0')
    args = [
        'python3', '-B',
        CONTAINER_ROOT + '/navigation/platform/nav_platform/framework/tools/map_from_pcd.py',
        '--pcd', CONTAINER_ROOT + '/' + str(pcd.relative_to(root)),
        '--map-id', map_id, '--version', str(version),
        '--pcd-frame', 'camera_init', '--frame-transform', frame_transform,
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
        'collection_map': resolved['map_id'],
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
