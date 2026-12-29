"""Offline mapping-result conversion and self-built map catalog helpers."""
from __future__ import annotations

import fcntl
import hashlib
import json
import math
import os
import re
import shlex
import shutil
import subprocess
import tempfile
import time
import uuid
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from targets.gazebo.operations import tools as sim_tools

COLLECTIONS_REL = 'data/gazebo/collections'
GENERATED_REL = 'data/gazebo/generated'
REGISTRY_REL = 'data/gazebo/registry.json'
TASKS_REL = 'data/gazebo/tasks'
MAP_ID_RE = re.compile(r'^selfbuilt_[a-z0-9_]{1,40}$')
MAP_FOLDER_RE = re.compile(r'^map(\d{8})(\d{2})$')
PCD_NAME_RE = re.compile(r'^[A-Za-z0-9_.-]+\.pcd$')
WORLD_DIR_RE = re.compile(r'^[A-Za-z0-9_-]+$')
CONTAINER_ROOT = '/opt/ros1-slam'
CONTAINER = 'ros1-slam-sim-viz'
BT_APP_TEMPLATE = ('subprojects/simulation/ws/src/gazebo_sim/scenarios/two_floor_nav/'
                   'apps/upstairs_bt.yaml')
TWO_FLOOR_WORLDS = {'open.world', 'demo_two_floor.world'}


class SelfbuiltMapError(ValueError):
    pass


def world_spec(world_id):
    for item in sim_tools.MAPPING_WORLDS:
        if item['id'] == world_id:
            return dict(item)
    raise SelfbuiltMapError('unknown mapping world: %r' % (world_id,))


def world_dir_id(world_id):
    return Path(str(world_id)).stem


def _entry_paths(root, entry):
    """Only the artifacts produced for a registered Gazebo world belong here."""
    if not isinstance(entry, dict) or entry.get('selfbuilt') is not True:
        return False
    try:
        world = world_spec(entry.get('world'))
    except SelfbuiltMapError:
        return False
    mid, version = entry.get('map_id'), entry.get('version')
    if (entry.get('world_path') != world['path'] or not isinstance(mid, str)
            or not MAP_ID_RE.fullmatch(mid) or type(version) is not int or version < 1):
        return False
    stem = '%s/%s_v%d' % (GENERATED_REL, mid, version)
    for field, ext in [('path', '.json'), ('task', '_task.json'), ('bt_app', '_bt_app.yaml')]:
        rel = stem + ext
        if field == 'task':
            rel = rel.replace(GENERATED_REL, TASKS_REL)
        path = Path(root).resolve() / rel
        if entry.get(field) != rel or path.resolve() != path:
            return False
    return True


def local(root, relative):
    base = Path(root).resolve()
    path = base / relative
    if Path(relative).is_absolute() or '..' in Path(relative).parts or path.resolve() != path:
        raise SelfbuiltMapError('invalid or linked Gazebo asset: %s' % relative)
    return path


def runs_directory(root, data_dir, *, managed=False):
    """Check the configured path before resolving it or creating any outputs."""
    root = Path(root).resolve()
    store = Path(data_dir).absolute()
    expected = root / 'data/gazebo'
    runs = store / 'runs'
    if (runs.resolve() != runs or (store != expected and
            (managed or store == root / 'data' or root / 'data' in store.parents))):
        raise SelfbuiltMapError('invalid or linked Gazebo run store')
    if managed:
        local(root, TASKS_REL)
    return runs


def _resolve_collection_map(root, ref, library=COLLECTIONS_REL):
    root = Path(root).resolve()
    if not isinstance(ref, str) or not ref.strip():
        raise SelfbuiltMapError('PCD map reference is required')
    parts = ref.strip().replace('\\', '/').strip('/').split('/')
    requested_pcd = None
    if len(parts) == 3 and parts[2].endswith('.pcd'):
        requested_pcd = parts[2]
        parts = parts[:2]
    if len(parts) != 2:
        raise SelfbuiltMapError('invalid PCD map reference (expected <world>/<mapYYYYMMDDNN>)')
    world_dir, map_name = parts
    if not WORLD_DIR_RE.fullmatch(world_dir) or not MAP_FOLDER_RE.fullmatch(map_name):
        raise SelfbuiltMapError('invalid PCD map reference: %r' % (ref,))
    collections = local(root, library)
    folder = local(collections, world_dir + "/" + map_name)
    try:
        folder.relative_to(collections)
    except ValueError as error:
        raise SelfbuiltMapError('PCD map path escapes collections') from error
    if not folder.is_dir():
        raise SelfbuiltMapError('PCD map folder not found: %s/%s' % (world_dir, map_name))
    info_path = folder / 'info.json'
    if info_path.is_symlink() or not info_path.is_file():
        raise SelfbuiltMapError('PCD map info.json missing: %s/%s' % (world_dir, map_name))
    try:
        info_bytes = info_path.read_bytes()
        info = json.loads(info_bytes)
    except (OSError, ValueError) as error:
        raise SelfbuiltMapError('PCD map info.json invalid: %s' % error) from error
    if not isinstance(info, dict) or info.get('schema') != 'pcd_map_info/v1':
        raise SelfbuiltMapError('PCD map info.json must be an object')
    pcd_name = info.get('pcd') or 'map.pcd'
    if not isinstance(pcd_name, str) or not PCD_NAME_RE.fullmatch(pcd_name):
        raise SelfbuiltMapError('invalid PCD filename in info.json: %r' % (pcd_name,))
    if requested_pcd is not None and requested_pcd != pcd_name:
        raise SelfbuiltMapError('PCD filename does not match info.json')
    pcd = local(folder, pcd_name)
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
        'info_bytes': info_bytes,
        'pcd': pcd,
        'pcd_name': pcd_name,
        'world_file': world_file,
    }


def pcd_path(root, ref):
    return _resolve_collection_map(root, ref)['pcd']


def file_sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def check_capture_identity(resolved, world):
    info = resolved['info']
    fields = {'map_id': resolved['map_id'], 'world': resolved['world_dir'],
              'world_file': world['id'], 'world_path': world['path']}
    if (world_dir_id(world['id']) != resolved['world_dir']
            or any(info.get(key) != expected for key, expected in fields.items())):
        raise SelfbuiltMapError('PCD map metadata does not match its simulation world or collection')


def capture_metadata(resolved, world):
    check_capture_identity(resolved, world)
    info = resolved['info']
    frame = info.get('frame')
    transform = info.get('frame_transform') or ''
    if frame == 'camera_init':
        try:
            values = [float(part) for part in transform.split(',')]
        except (AttributeError, ValueError):
            values = []
        if len(values) not in (4, 5) or not all(math.isfinite(value) for value in values):
            raise SelfbuiltMapError('camera_init PCD requires a finite map transform in info.json')
    elif frame != 'map' or transform:
        raise SelfbuiltMapError('invalid PCD frame or transform in info.json')
    expected_sha = info.get('sha256', '')
    if (not isinstance(expected_sha, str) or not re.fullmatch(r'[0-9a-f]{64}', expected_sha)
            or info.get('bytes') != resolved['pcd'].stat().st_size):
        raise SelfbuiltMapError('PCD size or SHA-256 metadata is missing or invalid')
    algorithm = info.get('source')
    return {'id': resolved['map_id'], 'algorithm': algorithm if isinstance(algorithm, str) and algorithm else 'unknown',
            'sha256': expected_sha, 'frame': frame, 'frame_transform': transform}


def _world_labels(root):
    path = Path(root) / 'apps/sim_console/world_registry.json'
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
    base = local(root, COLLECTIONS_REL)
    if not base.is_dir():
        return []
    items = []
    for world_path in sorted(base.iterdir()):
        if world_path.is_symlink() or not world_path.is_dir() or not WORLD_DIR_RE.fullmatch(world_path.name):
            continue
        for folder in sorted(world_path.iterdir()):
            if not folder.is_dir() or not MAP_FOLDER_RE.fullmatch(folder.name):
                continue
            ref = '%s/%s' % (world_path.name, folder.name)
            try:
                resolved = _resolve_collection_map(root, ref)
                world = world_spec(resolved['world_file'])
                check_capture_identity(resolved, world)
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
    source = local(root, saved_rel)
    try:
        source.relative_to(root / 'data/gazebo/saved_maps')
    except ValueError as error:
        raise SelfbuiltMapError('saved PCD path escapes repository') from error
    if not source.is_file() or source.stat().st_size <= 0:
        raise SelfbuiltMapError('saved PCD not found: %s' % saved_rel)
    world_file = request.get('world') or sim_tools.TOOL_SPECS['mapping_save'].get(
        'default_world', 'm1_world.world')
    world = world_spec(world_file)
    world_dir = world_dir_id(world['id'])
    parent = local(root, Path(COLLECTIONS_REL) / world_dir)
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


def _bt_app(root, map_id, version, world, task_rel):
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
        'model_path': 'subprojects/simulation/ws/src/gazebo_sim/assets/maps/worlds',
        'snap_m': 0.12,
        'spawn': True,
        'world': world['path'],
        'world_launch': 'subprojects/simulation/ws/src/gazebo_sim/launch/app_world.launch',
        'simulation_declaration': 'subprojects/simulation/ws/src/simulation/config/sim_backends.yaml',
    })
    app['carrier'] = carrier
    return app


def _publish_conversion(root, staging, files, entry):
    """Publish the registry last, after all validated files are in place."""
    path = local(root, REGISTRY_REL)
    local(root, TASKS_REL).mkdir(parents=True, exist_ok=True)
    with local(root, 'data/gazebo/registry.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        payload = {'schema': 'map_registry/v1', 'maps': []}
        if path.exists():
            payload = json.loads(path.read_text(encoding='utf-8'))
        entries = payload.get('maps') if isinstance(payload, dict) else None
        if not isinstance(entries, list) or payload.get('schema') != 'map_registry/v1':
            raise SelfbuiltMapError('map registry malformed')
        if any(item.get('map_id') == entry['map_id'] and str(item.get('version')) == str(entry['version'])
               for item in entries):
            raise SelfbuiltMapError('converted map is already in the registry: %s' % entry['map_id'])
        published = []
        try:
            entries.append(entry)
            registry = staging / 'registry.json'
            registry.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + '\n',
                                encoding='utf-8')
            if path.exists():
                shutil.copymode(path, registry)
            for rel in files:
                destination = root / rel
                # link() also refuses to replace a file created by another writer.
                os.link(staging / destination.name, destination)
                published.append(destination)
            registry.replace(path)
        except OSError:
            for destination in published:
                destination.unlink()
            raise


def _conversion_parameters(world):
    if world['id'] in TWO_FLOOR_WORLDS:
        # Retain both floor levels and the measured 11 cm stair treads.
        return ['--resolution', '0.20', '--voxel', '0.04', '--min-horizontal', '0.70',
                '--surface-z-min', '-0.25', '--surface-z-max', '1.60',
                '--min-cells', '3', '--min-side', '0.40', '--min-area', '0.40',
                '--xy-gap', '0.30', '--max-z-step', '0.16', '--resolve-step-overlap',
                '--obstacle-band=-0.25,2.10', '--obstacle-band-m', '0.40']
    absorb = '0.30' if world['id'] in ('m1_world.world', 'm1_world_v2.world') else '0.10'
    return ['--resolution', '0.10', '--voxel', '0.03',
            '--surface-z-min', '-0.20', '--surface-z-max', '0.15',
            '--obstacle-min-z', '0.15', '--min-cells', '4', '--min-side', '0.25',
            '--min-area', '0.50', '--xy-gap', '0.20', '--z-align',
            '--absorb-near-floor', absorb, '--obstacle-band', '0.02,2.50',
            '--start-x', '0', '--start-y', '0',
            '--fill-start', '0,0', '--fill-radius', '0.7', '--fill-gap-radius', '0.25']


def convert_pcd(root, pcd_name, world_id=None, map_id=None, runner=subprocess.run):
    root = Path(root).resolve()
    resolved = _resolve_collection_map(root, pcd_name)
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
    capture = capture_metadata(resolved, world)
    if not (root / BT_APP_TEMPLATE).is_file():
        raise SelfbuiltMapError('bt app template missing: %s' % BT_APP_TEMPLATE)
    if map_id in (None, ''):
        map_id = _next_map_id()
    if not isinstance(map_id, str) or not MAP_ID_RE.fullmatch(map_id):
        raise SelfbuiltMapError('map_id must match selfbuilt_[a-z0-9_]{1,40}')
    version = 1
    map_rel = '%s/%s_v%d.json' % (GENERATED_REL, map_id, version)
    task_rel = '%s/%s_v%d_task.json' % (TASKS_REL, map_id, version)
    generated_app_rel = '%s/%s_v%d_app.yaml' % (GENERATED_REL, map_id, version)
    bt_app_rel = '%s/%s_v%d_bt_app.yaml' % (GENERATED_REL, map_id, version)
    files = (map_rel, task_rel, generated_app_rel, bt_app_rel)
    for rel in files:
        if (root / rel).exists():
            raise SelfbuiltMapError('converted map files already exist: %s' % rel)
    generated = local(root, GENERATED_REL)
    try:
        generated.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='.convert-', dir=generated) as temp:
            staging = Path(temp)
            pcd = staging / resolved['pcd_name']
            shutil.copyfile(resolved['pcd'], pcd)
            if file_sha256(pcd) != capture['sha256']:
                raise SelfbuiltMapError('PCD SHA-256 does not match info.json')
            declaration = staging / 'info.json'
            declaration.write_bytes(resolved['info_bytes'])
            staged_map, staged_task, staged_app, staged_bt = (staging / Path(rel).name for rel in files)
            container_staging = CONTAINER_ROOT + '/' + staging.relative_to(root).as_posix()
            args = [
                'python3', '-B',
                CONTAINER_ROOT + '/navigation/platform/nav_platform/framework/tools/map_from_pcd.py',
                '--pcd', container_staging + '/' + pcd.name,
                '--map-id', map_id, '--version', str(version),
                '--pcd-frame', capture['frame'], '--frame-declaration', container_staging + '/info.json',
                '--z-quantize', '0.05', '--obstacle-mode', 'full',
                '--obstacle-cell', '0.20', '--obstacle-min-points', '5', '--goal-max', '3.0',
                '--require-routable-task',
                *_conversion_parameters(world),
                '--world', world['path'],
                '--world-launch', 'subprojects/simulation/ws/src/gazebo_sim/launch/app_world.launch',
                '--simulation-declaration',
                'subprojects/simulation/ws/src/simulation/config/sim_backends.yaml',
                '--model-path', 'subprojects/simulation/ws/src/gazebo_sim/assets/maps/worlds', '--out', container_staging + '/' + staged_map.name,
            ]
            if capture['frame_transform']:
                args += ['--frame-transform', capture['frame_transform']]
            inner = 'cd %s && exec %s' % (shlex.quote(CONTAINER_ROOT), shlex.join(args))
            proc = runner(['docker', 'exec', CONTAINER, 'bash', '-lc', inner],
                          cwd=str(root), capture_output=True, text=True, timeout=180)
            output = (proc.stdout or '') + (proc.stderr or '')
            if proc.returncode != 0:
                raise SelfbuiltMapError('map conversion failed (rc=%s): %s' % (
                    proc.returncode, output[-1200:]))
            map_value = json.loads(staged_map.read_text(encoding='utf-8'))
            task = json.loads(staged_task.read_text(encoding='utf-8'))
            source = map_value.get('source') or {}
            if (map_value.get('kind') != 'support_map' or map_value.get('frame') != 'map'
                    or not map_value.get('surfaces') or map_value.get('map_id') != map_id
                    or map_value.get('map_version') != version
                    or task.get('map') != {'map_id': map_id, 'map_version': version}
                    or source.get('sha256') != capture['sha256']
                    or 'decl=' + file_sha256(declaration) not in str(source.get('uri', ''))):
                raise SelfbuiltMapError('converted map or task identity does not match the PCD capture')
            app = json.loads(staged_app.read_text(encoding='utf-8'))
            app.update(task=task_rel, map_registry=REGISTRY_REL)
            staged_app.write_text(json.dumps(app, ensure_ascii=False, indent=1) + '\n',
                                  encoding='utf-8')
            app_bt = _bt_app(root, map_id, version, world, task_rel)
            verify_generated(dict(map_id=map_id, version=version, world_path=world['path'],
                                  task=task_rel), map_value, task, app_bt, capture, file_sha256(declaration))
            staged_bt.write_text(json.dumps(app_bt, ensure_ascii=False, indent=1) + '\n',
                                 encoding='utf-8')
            _publish_conversion(root, staging, files, {
                'map_id': map_id, 'version': version, 'path': map_rel, 'frame': 'map',
                'surfaces': len(map_value['surfaces']), 'sha256': file_sha256(staged_map),
                'label': '自建地图 %s（%s PCD）' % (map_id, capture['algorithm']),
                'selfbuilt': True, 'world': world['id'], 'world_path': world['path'],
                'task': task_rel, 'bt_app': bt_app_rel, 'capture': capture,
                'task_sha256': file_sha256(staged_task), 'app_sha256': file_sha256(staged_bt),
                'converted_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
            })
    except SelfbuiltMapError:
        raise
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        raise SelfbuiltMapError('map conversion failed: %s' % error) from error
    return {
        'ok': True,
        'map_id': map_id,
        'version': version,
        'pcd': pcd_name,
        'collection_map': resolved['map_id'],
        'capture': capture,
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


def verify_generated(entry, support, task, app, capture, declaration_sha):
    """The three runtime files must describe the same registered capture."""
    ref = {'map_id': entry['map_id'], 'map_version': entry['version']}
    origin = support.get('source', {})
    carrier = app.get('carrier', {})
    if (support.get('kind') != 'support_map' or support.get('frame') != 'map'
            or any(support.get(k) != v for k, v in ref.items())
            or origin.get('sha256') != capture['sha256']
            or 'decl=' + declaration_sha not in origin.get('uri', '')
            or task.get('map') != ref or task.get('schema_version') != 1
            or 'schema' in task or task.get('frame') != 'map'
            or app.get('schema') != 'navigation_app/v1' or app.get('execution_mode') != 'simulation'
            or app.get('robot_id') != 'generic_sim' or carrier.get('backend') != 'gazebo'
            or carrier.get('world') != entry['world_path']
            or app.get('map') != {'id': ref['map_id'], 'version': ref['map_version']}
            or app.get('task') != entry['task'] or app.get('map_registry') != REGISTRY_REL
            or app.get('graph') != 'subprojects/simulation/ws/src/gazebo_sim/scenarios/two_floor_nav/graphs/navigation_bt.yaml'):
        raise SelfbuiltMapError('Gazebo map, task, world or capture mismatch')


def verified_files(root, entry):
    if not _entry_paths(root, entry):
        raise SelfbuiltMapError('invalid Gazebo entry')
    ref = entry['capture']
    source = _resolve_collection_map(root, ref['id'])
    capture = capture_metadata(source, world_spec(entry['world']))
    if ref != capture or file_sha256(source['pcd']) != capture['sha256']:
        raise SelfbuiltMapError('Gazebo capture changed')
    documents = []
    for key, sha in [('path', 'sha256'), ('task', 'task_sha256'), ('bt_app', 'app_sha256')]:
        raw = local(root, entry[key]).read_bytes()
        if hashlib.sha256(raw).hexdigest() != entry[sha]:
            raise SelfbuiltMapError('Gazebo artifact changed: ' + key)
        documents.append(json.loads(raw))
    verify_generated(entry, *documents, capture, hashlib.sha256(source['info_bytes']).hexdigest())
    return documents


def gazebo_entry(root, entry):
    try:
        verified_files(root, entry)
        return True
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return False


def selected_files(root, request):
    try:
        data = json.loads(local(root, REGISTRY_REL).read_bytes())
        if data['schema'] != 'map_registry/v1':
            raise ValueError('wrong registry')
        matches = [item for item in data['maps'] if item['path'] == request['map_json']]
        if len(matches) != 1:
            raise ValueError('missing or ambiguous map')
        entry = matches[0]
        if (entry['task'] != request['task'] or entry['bt_app'] != request['app']
                or any(request.get(k, entry[f]) != entry[f] for k, f in
                       [('world', 'world'), ('map_id', 'map_id'), ('map_version', 'version')])):
            raise ValueError('wrong Gazebo selection')
        return verified_files(root, entry)
    except (KeyError, TypeError, AttributeError, OSError, ValueError) as exc:
        raise SelfbuiltMapError('invalid Gazebo selection: %s' % exc) from exc


def selfbuilt_scenes(root):
    root = Path(root)
    registry = local(root, REGISTRY_REL)
    if not registry.is_file():
        return []
    try:
        payload = json.loads(registry.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return []
    scenes = []
    if not isinstance(payload, dict) or payload.get('schema') != 'map_registry/v1':
        return []
    for entry in payload.get('maps', []):
        try:
            _, task, _ = verified_files(root, entry)
            map_id, version = entry['map_id'], entry['version']
            map_rel, task_rel, app_rel = entry['path'], entry['task'], entry['bt_app']
            start = list(task['start']['xyz']) + [float(task['start'].get('yaw', 0.0))]
            goal = list(task['goal']['xyz']) + [float(task['goal'].get('yaw', 0.0))]
            scenes.append({
                'id': '%s_v%d' % (map_id, version),
                'name': map_id,
                'label': '自建 PCD 地图 / %s v%d' % (map_id, version),
                'map_id': map_id,
                'map_version': version,
                'world': entry.get('world') or '',
                'selfbuilt': True,
                'app': app_rel,
                'task': task_rel,
                'map_json': map_rel,
                'capture': entry.get('capture'),
                'initial_points': [start],
                'goal_points': [goal],
                'default_initial_pose': start,
                'default_goal_pose': goal,
                'envelope': {'robot_radius_m': 0.35, 'robot_height_m': 0.5,
                             'min_clearance_m': 0.55},
            })
        except (TypeError, KeyError, ValueError, OSError, AttributeError):
            continue
    return scenes


def localization_prior(root, world_id):
    """Use the newest registered collection for the fixed simulation world."""
    world_spec(world_id)
    refs = [scene['capture']['id'] for scene in selfbuilt_scenes(root) if scene['world'] == world_id]
    if not refs:
        raise SelfbuiltMapError('该世界没有已核验的定位点云，请先建图并转换')
    capture = _resolve_collection_map(root, max(refs))
    if capture['pcd_name'] != 'map.pcd':
        raise SelfbuiltMapError('HDL 场景需要标准 map.pcd')
    meta = capture_metadata(capture, world_spec(world_id))
    if meta['frame'] == 'map':
        return 'collections/' + capture['map_id'] + '/map'
    # HDL consumes map-frame points. Apply the same declared Rz(yaw) *
    # Ry(pitch) and translation as the support map conversion, exactly once.
    from navigation.maps.geometry.pointcloud import read_cloud, write_cloud
    cloud, _, dropped = read_cloud(capture['pcd'], meta['sha256'], with_intensity=False)
    if dropped or len(cloud) != capture['info'].get('points'):
        raise SelfbuiltMapError('PCD 有无效坐标或点数不匹配')
    x, y, z, yaw, pitch = ([float(v) for v in meta['frame_transform'].split(',')] + [0.])[:5]
    cy, sy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    cp, sp = math.cos(math.radians(pitch)), math.sin(math.radians(pitch))
    ax = cp * cloud[:, 0] + sp * cloud[:, 2]
    cloud[:, 2] = -sp * cloud[:, 0] + cp * cloud[:, 2] + z
    cloud[:, 0] = cy * ax - sy * cloud[:, 1] + x
    cloud[:, 1] = sy * ax + cy * cloud[:, 1] + y
    folder = local(root, 'data/gazebo/priors')
    folder.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as stage:
        output = Path(stage) / 'map.pcd'
        write_cloud(output, cloud)
        name = hashlib.sha256(output.read_bytes()).hexdigest()
        target = local(folder, name + '.pcd')
        os.replace(output, target)
    return 'priors/' + name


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
    root = Path(root).resolve()
    run_dir = Path(run_dir).absolute()
    if (not re.fullmatch(r'[A-Za-z0-9_-]{1,96}', run_id)
            or run_dir != local(root, 'data/gazebo/runs/' + run_id)):
        raise SelfbuiltMapError('wrong Gazebo run directory')
    map_value, task, app = selected_files(root, request)
    initial = request['initial_pose']
    goal = request['goal_pose']
    task['start'] = {'xyz': [float(v) for v in initial[:3]], 'yaw': float(initial[3])}
    task['goal']['xyz'] = [float(v) for v in goal[:3]]
    task['goal']['yaw'] = float(goal[3])
    surface_id = _surface_for_goal(map_value, goal)
    task['goal']['surface_hint'] = surface_id
    task['goal']['surface_disambiguation'] = 'explicit_hint'
    task['task_id'] = (request.get('task_id') or task.get('task_id') or run_id) + '_' + run_id
    task_rel = '%s/%s/task.json' % ('data/gazebo/runs', run_id)
    task_path = run_dir / 'task.json'
    with task_path.open('x', encoding='utf-8') as stream:
        json.dump(task, stream, ensure_ascii=False, indent=1)
    app['task'] = task_rel
    app['name'] = app.get('name', 'selfbuilt_bt') + '_' + run_id
    app_rel = '%s/%s/app.yaml' % ('data/gazebo/runs', run_id)
    with (run_dir / 'app.yaml').open('x', encoding='utf-8') as stream:
        json.dump(app, stream, ensure_ascii=False, indent=1)
    return task_rel, app_rel
