#!/usr/bin/env python3
"""Acquire two_floor with Gazebo lidar/IMU and Super-LIO, then convert and validate it.

The collision-free scanning rig is a prescribed simulator input. No simulator
pose or scene geometry enters LIO. The exported PCD is camera_init and is only
transformed by the explicit declaration recorded in frame.json. Conversion uses
one fixed, reproducible parameter set, binds every artifact to the PCD/frame
hashes, and can run the four-goal Gazebo acceptance in the same invocation.
"""
import argparse
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
SCENE = ROOT / 'subprojects/simulation/ws/src/gazebo_sim/scenarios/two_floor_nav'
SIM = SCENE.parents[1]
START = (5., 1., .11)
# Smoothly carried above the stairs. Upper and ground loops avoid furniture.
TOUR = [START, (5., 3., .11), (2.5, 3., .11), (-2.5, 3., .11),
        (2.5, 3., .11), (5., 1., .11), (3.6, 1., .22),
        (-4.4, 1., 1.21), (-5.2, 1., 1.21), (-5.2, 2.7, 1.21),
        (-6.1, 2.7, 1.21), (-6.1, 0., 1.21), (-6.8, 0., 1.21),
        (-6.8, -4.5, 1.21), (-4.8, -4.5, 1.21), (-4.8, -1., 1.21),
        (-5.2, 1., 1.21), (-4.4, 1., 1.21), (3.6, 1., .22), START]
FRAME = {'source_frame': 'camera_init', 'target_frame': 'map',
         'translation_m': [5., 1., .45], 'yaw_deg': 0., 'pitch_deg': 15.}
MAP_ID = 'superlio_two_floor'
MAP_VERSION = 1
CAPABILITY_VERSION = 'superlio_two_floor_kinematic_v1'
MISSION_START_XY = (-5.1, 1.1)
MISSION_GOAL_XY = [(-7.1, 1.1), (-7.1, -3.9), (-4.7, -3.9), (-4.7, 1.1)]
MISSION_TARGET_Z = 1.1
CONVERSION_ARGS = [
    '--resolution', '.20', '--voxel', '.04', '--min-horizontal', '.7',
    '--min-side', '.4', '--min-area', '.4', '--xy-gap', '.3',
    '--max-z-step', '.16', '--z-quantize', '.05', '--resolve-step-overlap',
    '--surface-z-min', '-.25', '--surface-z-max', '1.6', '--min-cells', '3',
    '--obstacle-mode', 'full', '--obstacle-band=-.25,2.1',
    '--obstacle-band-m', '.40', '--obstacle-cell', '.20',
    '--obstacle-min-points', '5', '--goal-max', '3.0',
    '--start-x', '-0.1', '--start-y', '-0.5',
    '--goal-x', '2.3', '--goal-y', '-3.7',
]
FORBIDDEN_TRUTH_TOPICS = (
    '/gazebo/model_states', '/gazebo/link_states', '/gazebo/odometry',
    '/ground_truth', '/sim/ground_truth', '/quad_0/lidar_pose', '/quad_0/body_pose',
)
FORBIDDEN_RIG_TRUTH_TOPICS = ('/quad_0/lidar_pose', '/quad_0/body_pose')


def acl(path):
    if shutil.which('setfacl') is None:
        return
    subprocess.run(['setfacl', '-m', 'u:ros1-slam:rwx', str(path)], check=False,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def dump(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n',
                         encoding='utf-8')
    temporary.replace(path)
    acl(path)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sample_segment(a, b, elapsed, duration):
    u = max(0., min(1., elapsed / duration))
    s = u ** 3 * (10. - 15. * u + 6. * u * u)
    ds = 30. * u * u * (1. - u) ** 2 / duration
    return ([a[k] + (b[k] - a[k]) * s for k in range(3)],
            [(b[k] - a[k]) * ds for k in range(3)])


def rig_urdf(xml):
    root = ET.fromstring(xml)
    for element in root.findall('.//collision'):
        for parent in root.iter():
            if element in list(parent):
                parent.remove(element)
                break
    for gazebo in root.findall('gazebo'):
        for plugin in list(gazebo.findall('plugin')):
            gazebo.remove(plugin)  # no planar drive or truth odometry publisher
    for link in root.findall('link'):
        gazebo = ET.SubElement(root, 'gazebo', reference=link.attrib['name'])
        ET.SubElement(gazebo, 'gravity').text = 'false'
    return ET.tostring(root, encoding='unicode')


def stop_process(process):
    if process.poll() is not None:
        return
    os.killpg(process.pid, signal.SIGINT)
    try:
        process.wait(timeout=45)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGTERM)
        process.wait(timeout=15)


def _map_tool_module():
    """Load the canonical PCD reader without mutating the process cwd."""
    os.environ.setdefault('ROS1_SLAM_ROOT', str(ROOT))
    platform = ROOT / 'navigation/platform/nav_platform'
    for path in (platform / 'src', platform / 'regression', platform / 'framework/tools',
                 ROOT / 'navigation/algorithms/common/geometry'):
        text = str(path)
        if text not in sys.path:
            sys.path.insert(0, text)
    import map_from_pcd
    return map_from_pcd


def _frame_transform(frame):
    required = ('source_frame', 'target_frame', 'translation_m',
                'yaw_deg', 'pitch_deg')
    if not isinstance(frame, dict) or any(key not in frame for key in required):
        raise ValueError('frame declaration is incomplete')
    if frame['source_frame'] != 'camera_init' or frame['target_frame'] != 'map':
        raise ValueError('frame declaration must map camera_init to map')
    if [float(value) for value in frame['translation_m']] != [5., 1., .45]:
        raise ValueError('frame declaration translation differs from the declared rig start')
    if float(frame['yaw_deg']) != 0. or float(frame['pitch_deg']) != 15.:
        raise ValueError('frame declaration yaw/pitch differs from the declared rig extrinsic')
    return (5., 1., .45, 0., math.radians(15.))


def pcd_summary(path, frame=None, min_band_points=500):
    """Return a non-empty, finite PCD summary and two-floor height counts."""
    path = Path(path)
    if not path.is_file() or path.stat().st_size <= 0:
        raise ValueError('PCD map missing or empty: %s' % path)
    tool = _map_tool_module()
    try:
        points = tool.read_pcd(path)
    except Exception as error:
        raise ValueError('PCD map is unreadable: %s' % error) from error
    if points is None or len(points) == 0:
        raise ValueError('PCD map contains no points')
    if not tool.np.isfinite(points).all():
        raise ValueError('PCD map contains non-finite points')
    frame = frame or dict(FRAME, schema='mapping_frame_declaration/v1')
    transform = _frame_transform(frame)
    mapped = tool.apply_frame_transform(points, transform)
    z_values = mapped[:, 2]
    low = int(((z_values >= -.25) & (z_values <= .35)).sum())
    upper = int(((z_values >= .75) & (z_values <= 1.50)).sum())
    if low < min_band_points or upper < min_band_points:
        raise ValueError('PCD height coverage missing: low=%d upper=%d minimum=%d'
                         % (low, upper, min_band_points))
    return {'points': int(len(points)), 'finite_points': int(len(points)),
            'low_band_points': low, 'upper_band_points': upper,
            'z_min_m': float(z_values.min()), 'z_max_m': float(z_values.max())}


def truth_dependency(subscriber_graph):
    """List forbidden truth-pose subscriptions made by Super-LIO nodes."""
    estimator_nodes = set()
    findings = []
    for row in subscriber_graph or []:
        if not isinstance(row, (list, tuple)) or len(row) != 2:
            continue
        topic, nodes = row
        selected = [str(node) for node in (nodes or [])
                    if 'super_lio' in str(node).lower()]
        estimator_nodes.update(selected)
        if selected and any(token in str(topic).lower() for token in FORBIDDEN_TRUTH_TOPICS):
            findings.append({'topic': str(topic), 'nodes': sorted(selected)})
    return sorted(estimator_nodes), findings


def accidental_rig_truth_publishers(publisher_graph):
    findings = []
    for row in publisher_graph or []:
        if not isinstance(row, (list, tuple)) or len(row) != 2:
            continue
        topic, nodes = row
        if str(topic) in FORBIDDEN_RIG_TRUTH_TOPICS and nodes:
            findings.append({'topic': str(topic), 'nodes': sorted(str(node) for node in nodes)})
    return findings


def validate_frame_and_hash(out):
    out = Path(out)
    frame_path = out / 'frame.json'
    if not frame_path.is_file():
        raise ValueError('mapping frame declaration missing')
    frame = json.loads(frame_path.read_text(encoding='utf-8'))
    if frame.get('schema') != 'mapping_frame_declaration/v1':
        raise ValueError('mapping frame declaration schema mismatch')
    _frame_transform(frame)
    urdf_path = out / 'scan_rig.urdf'
    if not urdf_path.is_file() or frame.get('urdf_sha256') != digest(urdf_path):
        raise ValueError('mapping URDF hash does not match frame declaration')
    return frame, digest(frame_path)


def _acquisition_evidence(out, report, min_band_points=500):
    out = Path(out)
    if report.get('algorithm') != 'super_lio':
        raise ValueError('acquisition report is not a Super-LIO run')
    if report.get('truth_used_by_estimator') is not False:
        raise ValueError('estimator truth independence is not established')
    estimator_nodes, truth_findings = truth_dependency(report.get('subscriber_graph'))
    publisher_findings = accidental_rig_truth_publishers(report.get('publisher_graph'))
    if not estimator_nodes or truth_findings or publisher_findings:
        raise ValueError('Super-LIO truth independence is not established: subscribers=%s publishers=%s'
                         % (truth_findings, publisher_findings))
    counts = report.get('counts') or {}
    minimum = {'imu': 1000, 'input_cloud': 100, 'raw_odom': 100, 'registered': 100}
    for key, value in minimum.items():
        if int(counts.get(key, 0)) < value:
            raise ValueError('too few %s observations: %s' % (key, counts.get(key, 0)))
    pcd_path = out / 'map.pcd'
    if not pcd_path.is_file():
        raise ValueError('acquisition did not produce map.pcd')
    actual_sha = digest(pcd_path)
    if report.get('pcd_sha256') != actual_sha or report.get('pcd_bytes') != pcd_path.stat().st_size:
        raise ValueError('acquisition PCD hash/size does not match the file')
    frame, frame_sha = validate_frame_and_hash(out)
    summary = pcd_summary(pcd_path, frame, min_band_points=min_band_points)
    return {'pcd': {'path': str(pcd_path.resolve()), 'sha256': actual_sha,
                    'bytes': pcd_path.stat().st_size, **summary},
            'frame': {'path': str((out / 'frame.json').resolve()), 'sha256': frame_sha},
            'urdf': {'path': str((out / 'scan_rig.urdf').resolve()),
                     'sha256': digest(out / 'scan_rig.urdf')},
            'estimator_nodes': estimator_nodes, 'truth_findings': truth_findings,
            'truth_publisher_findings': publisher_findings, 'counts': counts}


def validate_acquisition(out, min_band_points=500):
    out = Path(out)
    try:
        report = json.loads((out / 'acquisition.json').read_text(encoding='utf-8'))
    except (OSError, ValueError) as error:
        raise ValueError('acquisition report missing or unreadable: %s' % error) from error
    if report.get('ok') is not True:
        raise ValueError('acquisition report is not a successful Super-LIO run')
    return _acquisition_evidence(out, report, min_band_points=min_band_points)


def install_graph():
    path = ROOT / 'navigation/algorithms/common/geometry'
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))
    import navigation_geometry
    return navigation_geometry


def validate_two_floor_map(value):
    surfaces = [item for item in value.get('surfaces') or []
                if item.get('traversability', 'supported') == 'supported']
    low = [item for item in surfaces if float(item.get('z_reference', 9.)) <= .25]
    high = [item for item in surfaces if float(item.get('z_reference', -9.)) >= .85]
    if not low or not high:
        raise ValueError('converted map lacks low/upper support coverage')
    z_span = max(float(item['z_reference']) for item in high) - min(
        float(item['z_reference']) for item in low)
    if z_span < .8:
        raise ValueError('converted map floor separation is below 0.8 m')
    adjacency = {item['surface_id']: set() for item in surfaces}
    for item in surfaces:
        for edge in item.get('edges') or []:
            other = edge.get('to')
            if other in adjacency:
                adjacency[item['surface_id']].add(other)
                adjacency[other].add(item['surface_id'])
    reachable = set()
    queue = [item['surface_id'] for item in low]
    while queue:
        current = queue.pop(0)
        if current in reachable:
            continue
        reachable.add(current)
        queue.extend(sorted(adjacency.get(current, ())))
    connected_high = [item['surface_id'] for item in high if item['surface_id'] in reachable]
    if not connected_high:
        raise ValueError('low and upper supports are not connected by promoted edges')
    return {'supported_surfaces': len(surfaces), 'low_surfaces': len(low),
            'upper_surfaces': len(high), 'z_span_m': round(z_span, 6),
            'edge_connected_high_surfaces': connected_high,
            'cross_floor_traversability': 'NOT_VERIFIED_BY_MAP_GATE',
            'obstacles': len(value.get('obstacles') or [])}


def _select_mission_pose(map_value, xy, target_z):
    geometry = install_graph()
    resolution = float(map_value['resolution'])
    x, y = float(xy[0]), float(xy[1])
    candidates = []
    for surface in map_value.get('surfaces') or []:
        cells = geometry.surface_cells(surface)
        if geometry.contains_xy(surface, resolution, x, y, cells=cells):
            candidates.append(surface)
    if not candidates:
        raise ValueError('mission coordinate is outside mapped support: %s' % (xy,))
    surface = min(candidates, key=lambda item: (
        abs(float(item['z_reference']) - target_z), -float(item['z_reference'])))
    return [x, y, float(surface['z_reference'])], surface['surface_id']


def mission_graph(map_id, map_version, map_path):
    template = json.loads((SCENE / 'graphs/navigation_bt.yaml').read_text(encoding='utf-8'))
    graph = copy.deepcopy(template)
    graph['name'] = 'two_floor_superlio_mission_bt'
    instances = {item['id']: item for item in graph['instances']}
    instances['map']['params']['map_json'] = str(Path(map_path).resolve())
    instances['global']['params'].update({
        'budget': 50000, 'min_clearance_m': .55, 'robot_height_m': .5,
        'robot_radius_m': .35, 'route_topic': '/nav/local/route',
        'goal_task_topic': '/nav/local/goal_task', 'require_route_binding': True,
        'route_validity_s': 60.0,
    })
    instances['bt']['params'].update({
        'robot_id': 'robot', 'map_id': map_id, 'map_version': int(map_version),
        'capability_version': CAPABILITY_VERSION, 'recovery_mode': 'skip',
        'stop_on_terminal_failure': True, 'retry_max': 0, 'retry_delay_s': 0.0,
    })
    instances['local']['config'] = str((SCENE / 'configs/local.yaml').resolve())
    instances['local']['params'].update({
        'route_execution': True, 'robot_id': 'robot',
        'capability_version': CAPABILITY_VERSION, 'route_min_goal_m': .4,
        'route_topic': '/nav/local/route',
    })
    edge = {'from': 'global.route', 'to': 'local.route'}
    if edge not in graph.get('edges', []):
        graph.setdefault('edges', []).append(edge)
    return graph


def build_mission_bundle(out, map_value, map_path, registry_path):
    out = Path(out)
    directory = out / 'mission_detour_a'
    if directory.exists():
        raise ValueError('mission output directory already exists: %s' % directory)
    directory.mkdir(parents=True)
    start, start_surface = _select_mission_pose(map_value, MISSION_START_XY,
                                                MISSION_TARGET_Z)
    goals = []
    for index, xy in enumerate(MISSION_GOAL_XY, 1):
        xyz, surface = _select_mission_pose(map_value, xy, MISSION_TARGET_Z)
        goals.append({
            'xyz': xyz, 'yaw': 0.0, 'surface_hint': surface,
            'surface_disambiguation': 'explicit_hint',
            'tolerance': {'position_m': .2, 'yaw_rad': .2, 'source': 'operator'},
            'label': 'upper_%02d' % index, 'arrival_timeout_s': 90, 'retry_max': 0,
        })
    task = {
        'schema_version': 1, 'task_id': 'superlio_two_floor_detour_a',
        'map': {'map_id': MAP_ID, 'map_version': MAP_VERSION}, 'frame': 'map',
        'goal_reference': 'support_surface',
        'start': {'xyz': start, 'yaw': 0.0}, 'goals': goals, 'goal': copy.deepcopy(goals[0]),
        'timeout': {'budget_s': 300, 'harness_deadline_s': 360, 'source': 'operator'},
    }
    if start_surface != goals[0]['surface_hint']:
        raise ValueError('mission start/goals do not share the expected upper support')
    task_path = directory / 'task.json'
    dump(task_path, task)

    graph = mission_graph(MAP_ID, MAP_VERSION, map_path)
    graph_path = directory / 'graph.yaml'
    dump(graph_path, graph)

    template = json.loads((SCENE / 'apps/upper_detour_bt.yaml').read_text(encoding='utf-8'))
    app = copy.deepcopy(template)
    app['name'] = 'superlio_two_floor_detour_a_bt'
    app['graph'] = str(graph_path.resolve())
    app['task'] = str(task_path.resolve())
    app['map'] = {'id': MAP_ID, 'version': MAP_VERSION}
    app['map_registry'] = str(Path(registry_path).resolve())
    app['goal_topic'] = '/nav/bt/goal'
    app['mission_topic'] = '/nav/bt/goal_mission'
    app['layer1_fixture_inputs'] = True
    carrier = app.get('carrier') or {}
    for key in ('model_path', 'world', 'world_launch', 'simulation_declaration'):
        if key in carrier:
            carrier[key] = str((ROOT / carrier[key]).resolve())
    app['carrier'] = carrier
    app_path = directory / 'app.yaml'
    dump(app_path, app)
    return {'task': str(task_path.resolve()), 'app': str(app_path.resolve()),
            'graph': str(graph_path.resolve()), 'task_sha256': digest(task_path),
            'app_sha256': digest(app_path), 'graph_sha256': digest(graph_path),
            'start': start, 'goals': [item['xyz'] for item in goals],
            'surface_hints': [item['surface_hint'] for item in goals],
            'recovery_mode': 'skip', 'retry_max': 0}


def build_failure_bundle(out, positive_mission):
    """Create a four-goal task whose second leg times out at runtime only.

    The static task remains plannable for preflight, while the BT path wait is
    deliberately sub-millisecond on leg 2. This isolates terminal recovery and
    verifies that the runner stops without executing goals 3 or 4.
    """
    out = Path(out)
    directory = out / 'failure_faststop'
    if directory.exists():
        raise ValueError('failure-probe output directory already exists: %s' % directory)
    directory.mkdir(parents=True)
    task = json.loads(Path(positive_mission['task']).read_text(encoding='utf-8'))
    if len(task.get('goals') or []) != 4:
        raise ValueError('failure probe requires the four-goal mission')
    task['task_id'] = 'superlio_two_floor_fail_fast'
    task['goals'][1]['path_timeout_s'] = .001
    task['goal'] = copy.deepcopy(task['goals'][0])
    task_path = directory / 'task.json'
    dump(task_path, task)
    graph = json.loads(Path(positive_mission['graph']).read_text(encoding='utf-8'))
    graph_path = directory / 'graph.yaml'
    dump(graph_path, graph)
    app = json.loads(Path(positive_mission['app']).read_text(encoding='utf-8'))
    app['name'] = 'superlio_two_floor_fail_fast_bt'
    app['task'] = str(task_path.resolve())
    app['graph'] = str(graph_path.resolve())
    app_path = directory / 'app.yaml'
    dump(app_path, app)
    return {'task': str(task_path.resolve()), 'app': str(app_path.resolve()),
            'graph': str(graph_path.resolve()), 'task_sha256': digest(task_path),
            'app_sha256': digest(app_path), 'graph_sha256': digest(graph_path),
            'failure_goal_index': 2, 'failure_injection': 'path_timeout_s=0.001'}


def write_map_registry(out, map_path, map_sha, surfaces, evidence):
    out = Path(out)
    registry_path = out / 'map_registry.json'
    registry = {'schema': 'map_registry/v1', 'maps': [{
        'map_id': MAP_ID, 'version': MAP_VERSION, 'path': str(Path(map_path).resolve()),
        'frame': 'map', 'surfaces': int(surfaces), 'sha256': map_sha,
        'label': 'Super-LIO two_floor auto-converted map',
        'pcd_path': evidence['pcd']['path'], 'pcd_sha256': evidence['pcd']['sha256'],
        'frame_path': evidence['frame']['path'],
        'frame_declaration_sha256': evidence['frame']['sha256'],
    }]}
    dump(registry_path, registry)
    return registry_path


def conversion_environment():
    env = dict(os.environ)
    paths = [
        ROOT / 'navigation/platform/nav_platform/src',
        ROOT / 'navigation/algorithms/common/geometry',
        ROOT / 'navigation/platform/nav_platform/framework/tools',
    ]
    existing = env.get('PYTHONPATH')
    if existing:
        paths.extend(Path(item) for item in existing.split(os.pathsep) if item)
    env['PYTHONPATH'] = os.pathsep.join(dict.fromkeys(str(item) for item in paths))
    env['ROS1_SLAM_ROOT'] = str(ROOT)
    return env


def conversion_command(out, pcd_path, frame_path, map_path):
    return [sys.executable, '-B',
            str(ROOT / 'navigation/platform/nav_platform/framework/tools/map_from_pcd.py'),
            '--pcd', str(Path(pcd_path).resolve()), '--map-id', MAP_ID,
            '--version', str(MAP_VERSION), '--pcd-frame', 'camera_init',
            '--frame-transform', '5,1,0.45,0,15',
            '--frame-declaration', str(Path(frame_path).resolve()),
            *CONVERSION_ARGS, '--world',
            str((SCENE / 'worlds/open.world').resolve()), '--world-launch',
            str((SIM / 'launch/app_world.launch').resolve()),
            '--simulation-declaration',
            str((ROOT / 'subprojects/simulation/ws/src/simulation/config/sim_backends.yaml').resolve()),
            '--model-path', str(SCENE.resolve()), '--out', str(Path(map_path).resolve())]


def validate_conversion(out, evidence):
    out = Path(out)
    map_path = out / 'nav_map.json'
    if not map_path.is_file():
        raise ValueError('converter did not produce nav_map.json')
    value = json.loads(map_path.read_text(encoding='utf-8'))
    map_sha = digest(map_path)
    if value.get('map_id') != MAP_ID or int(value.get('map_version', -1)) != MAP_VERSION:
        raise ValueError('converted map identity mismatch')
    source = value.get('source') or {}
    if source.get('sha256') != evidence['pcd']['sha256']:
        raise ValueError('converted map is not bound to the acquisition PCD hash')
    if ('decl=' + evidence['frame']['sha256']) not in str(source.get('uri', '')):
        raise ValueError('converted map does not bind the frame declaration hash')
    coverage = validate_two_floor_map(value)
    task_path = out / ('%s_v%d_task.json' % (MAP_ID, MAP_VERSION))
    app_path = out / ('%s_v%d_app.yaml' % (MAP_ID, MAP_VERSION))
    if not task_path.is_file() or not app_path.is_file():
        raise ValueError('converter did not produce its task/app artifacts')
    task = json.loads(task_path.read_text(encoding='utf-8'))
    app = json.loads(app_path.read_text(encoding='utf-8'))
    if task.get('map') != {'map_id': MAP_ID, 'map_version': MAP_VERSION}:
        raise ValueError('converted task identity mismatch')
    if app.get('map') != {'id': MAP_ID, 'version': MAP_VERSION}:
        raise ValueError('converted app identity mismatch')
    registry = write_map_registry(out, map_path, map_sha, len(value['surfaces']), evidence)
    return value, map_sha, registry, coverage, task_path, app_path


def convert_pcd(out, runner=subprocess.run, min_band_points=500):
    out = Path(out).resolve()
    report = {'schema': 'super_lio_two_floor_conversion/v1', 'ok': False,
              'map_id': MAP_ID, 'map_version': MAP_VERSION,
              'conversion_args': CONVERSION_ARGS}
    try:
        evidence = validate_acquisition(out, min_band_points=min_band_points)
        pcd_path = Path(evidence['pcd']['path'])
        frame_path = Path(evidence['frame']['path'])
        map_path = out / 'nav_map.json'
        command = conversion_command(out, pcd_path, frame_path, map_path)
        completed = runner(command, cwd=str(ROOT), env=conversion_environment(),
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           text=True, timeout=300)
        output = getattr(completed, 'stdout', '') or ''
        (out / 'conversion.log').write_text(output, encoding='utf-8')
        acl(out / 'conversion.log')
        if completed.returncode != 0:
            raise RuntimeError('map conversion failed rc=%s: %s'
                               % (completed.returncode, output[-1200:]))
        value, map_sha, registry_path, coverage, task_path, app_path = validate_conversion(out, evidence)
        mission = build_mission_bundle(out, value, map_path, registry_path)
        failure_mission = build_failure_bundle(out, mission)
        report.update({
            'ok': True, 'pcd': evidence['pcd'], 'frame': evidence['frame'],
            'urdf': evidence['urdf'], 'estimator_nodes': evidence['estimator_nodes'],
            'truth_findings': evidence['truth_findings'],
            'truth_publisher_findings': evidence['truth_publisher_findings'],
            'counts': evidence['counts'],
            'map': {'path': str(map_path), 'sha256': map_sha,
                    'surfaces': len(value['surfaces']),
                    'obstacles': len(value.get('obstacles') or [])},
            'registry': {'path': str(registry_path), 'sha256': digest(registry_path)},
            'converted_task': {'path': str(task_path), 'sha256': digest(task_path)},
            'converted_app': {'path': str(app_path), 'sha256': digest(app_path)},
            'coverage': coverage, 'mission': mission,
            'failure_mission': failure_mission,
        })
        return report
    except BaseException as error:
        report['error'] = repr(error)
        raise
    finally:
        dump(out / 'conversion.json', report)


TERMINAL_FAILURE_EVENTS = frozenset((
    'recovered_skip', 'recovered_abort', 'retry_exhausted'))


def _distance(a, b):
    return math.sqrt(sum((float(x) - float(y)) ** 2 for x, y in zip(a[:3], b[:3])))


def validate_failure_evidence(summary, app_result, trace, task):
    """Accept only an expected fast stop after the first leg completed."""
    if summary.get('ok') is not False or summary.get('app_rc') in (0, None):
        raise ValueError('failure probe unexpectedly succeeded or did not launch')
    if not isinstance(trace, dict) or trace.get('capture_ok') is not True:
        raise ValueError('failure probe trace was not captured cleanly')
    error = str(app_result.get('error') or '')
    if 'BT mission failed:' not in error:
        raise ValueError('failure probe did not stop on a terminal BT failure: %r' % error)
    progress = app_result.get('mission_progress') or {}
    status = progress.get('bt_status') or {}
    terminal = status.get('terminal_failure')
    if terminal not in TERMINAL_FAILURE_EVENTS:
        raise ValueError('failure probe lacks a persistent terminal failure event')
    if int(status.get('terminal_failure_seq', 0)) <= 0:
        raise ValueError('failure probe terminal failure has no sequence')
    if int(status.get('terminal_failure_index', 0)) != 2:
        raise ValueError('failure probe terminated on the wrong goal')
    if (status.get('stop_on_terminal_failure') is not True
            or status.get('terminal_stop_latch') is not True
            or status.get('terminal_stop_recoverable') is not True
            or int(status.get('queue_depth', -1)) != 0
            or status.get('leg_active') is not False):
        raise ValueError('failure probe did not engage the BT terminal stop gate')
    if progress.get('reached_indices') != [1]:
        raise ValueError('failure probe reached an unexpected goal sequence: %r'
                         % (progress.get('reached_indices'),))
    if status.get('outcome') != 'failed':
        raise ValueError('failure probe terminal outcome is not failed')
    goals = task.get('goals') or []
    if len(goals) != 4:
        raise ValueError('failure probe task does not contain four goals')
    final_pose = app_result.get('carrier_final')
    tolerance = float((goals[0].get('tolerance') or {}).get('position_m', .2))
    events = sorted(trace.get('events') or [],
                    key=lambda event: event.get('wall_monotonic', 0.0))
    observed_poses = [event['payload']['xyz'] for event in events
                      if event.get('kind') == 'pose'
                      and isinstance(event.get('payload', {}).get('xyz'), list)]
    if not observed_poses or not any(
            _distance(point, goals[0]['xyz']) <= tolerance for point in observed_poses):
        raise ValueError('failure probe never observed arrival at the first goal')
    if not final_pose or min(_distance(final_pose, goals[2]['xyz']),
                             _distance(final_pose, goals[3]['xyz'])) <= .5:
        raise ValueError('failure probe carrier reached a goal after the failure')
    carrier_status = app_result.get('carrier_status') or {}
    if max(abs(float(value)) for value in (carrier_status.get('velocity') or [9.])) > .05:
        raise ValueError('failure probe carrier is still moving')
    command_events = [event for event in events if event.get('kind') == 'command']
    if not command_events:
        raise ValueError('failure probe trace has no command samples')
    last_command = command_events[-1]
    last = last_command['payload']
    values = list(last.get('linear') or []) + list(last.get('angular') or [])
    if len(values) != 6 or max(abs(float(value)) for value in values) > .01:
        raise ValueError('failure probe did not finish with a stopped command')
    stopped_at = last_command['wall_monotonic']
    stopped_models = [event['payload']['xyz'] for event in events
                      if event.get('kind') == 'gazebo_model'
                      and event.get('wall_monotonic', -1.) >= stopped_at
                      and event.get('payload', {}).get('present') is True
                      and isinstance(event.get('payload', {}).get('xyz'), list)]
    if len(stopped_models) < 3 or events[-1]['wall_monotonic'] - stopped_at < .15:
        raise ValueError('failure probe trace does not cover the post-stop interval')
    stopped_span = max(_distance(stopped_models[0], point) for point in stopped_models)
    if stopped_span > .05:
        raise ValueError('failure probe carrier moved after the stop command')
    paths = [event['payload'] for event in events
             if event.get('kind') == 'global_path' and event['payload'].get('points')]
    if not paths or not any(_distance(path['points'][-1], goals[0]['xyz']) <= .5
                            for path in paths):
        raise ValueError('failure probe trace lacks the completed first-leg path')
    for path in paths:
        endpoint = path['points'][-1]
        if min(_distance(endpoint, item['xyz']) for item in goals[:2]) > .5:
            raise ValueError('failure probe planned beyond the failed second goal')
    return {'ok': True, 'terminal_failure': terminal,
            'terminal_failure_goal_index': 2, 'reached_indices': [1],
            'recovery_mode': status.get('recovery_mode'),
            'post_stop_observations': len(stopped_models),
            'post_stop_motion_m': stopped_span,
            'last_command_stopped': True}


def run_failure_probe(out, mission, port, window_id, timeout_s):
    out = Path(out).resolve()
    output = out / 'failure_faststop/run.json'
    if output.exists() or output.is_symlink():
        raise ValueError('failure probe result already exists: %s' % output)
    sys.path.insert(0, str(ROOT / 'scripts/sim'))
    import two_floor_nav
    summary = two_floor_nav.execute_case(
        'upper_detour', output, port=port, timeout_s=timeout_s,
        window_id=window_id, app_path=mission['app'], algorithm='support',
        local='scan_planner')
    app_result = json.loads(output.with_suffix('.app.json').read_text(encoding='utf-8'))
    trace = json.loads(output.with_suffix('.trace.json').read_text(encoding='utf-8'))
    task = json.loads(Path(mission['task']).read_text(encoding='utf-8'))
    validation = validate_failure_evidence(summary, app_result, trace, task)
    summary['failure_probe_validation'] = validation
    dump(output, summary)
    return summary


def run_mission(out, mission, port, window_id, timeout_s):
    out = Path(out).resolve()
    output = out / 'mission_detour_a/run.json'
    if output.exists() or output.is_symlink():
        raise ValueError('mission result already exists: %s' % output)
    sys.path.insert(0, str(ROOT / 'scripts/sim'))
    import two_floor_nav
    return two_floor_nav.execute_case(
        'upper_detour', output, port=port, timeout_s=timeout_s,
        window_id=window_id, app_path=mission['app'], algorithm='support',
        local='scan_planner')


def finalize_acquisition_report(out, report, completed, stop_errors, min_band_points=500):
    out = Path(out)
    if stop_errors:
        report['stop_errors'] = list(stop_errors)
    try:
        exported = out / 'map.pcd'
        if exported.is_file():
            report['pcd_sha256'] = digest(exported)
            report['pcd_bytes'] = exported.stat().st_size
        evidence = _acquisition_evidence(out, report, min_band_points=min_band_points)
        report.update({'pcd_sha256': evidence['pcd']['sha256'],
                       'pcd_bytes': evidence['pcd']['bytes'],
                       'pcd_points': evidence['pcd']['points'],
                       'low_band_points': evidence['pcd']['low_band_points'],
                       'upper_band_points': evidence['pcd']['upper_band_points']})
    except Exception as error:
        report['validation_error'] = repr(error)
        completed = False
    report['ok'] = bool(completed and not report.get('error')
                        and report.get('truth_used_by_estimator') is False
                        and not stop_errors)
    return report


def acquire(out, port, speed, max_wall_s):
    # Imported here so pure geometry tests require no ROS installation.
    sys.path.insert(0, str(ROOT / 'scripts/sim'))
    import two_floor_nav
    two_floor_nav.ports_idle(port)
    os.environ.update(ROS_MASTER_URI='http://127.0.0.1:%d' % port,
                      GAZEBO_MASTER_URI='http://127.0.0.1:%d' % (port + 1),
                      ROS_IP='127.0.0.1', ROS_HOSTNAME='127.0.0.1',
                      ROS_HOME=str(out / 'ros_home'), ROS_LOG_DIR=str(out / 'ros_logs'))
    plugin = ROOT / 'subprojects/simulation/ws/devel/lib'
    os.environ['GAZEBO_PLUGIN_PATH'] = str(plugin) + ':/opt/ros/noetic/lib:' + os.environ.get('GAZEBO_PLUGIN_PATH', '')
    processes, files = [], []
    report = {'schema': 'super_lio_two_floor_acquisition/v1', 'ok': False,
              'algorithm': 'super_lio', 'rig': 'prescribed_carried_sensor_no_contacts',
              'truth_used_by_estimator': None, 'tour': TOUR, 'port': port,
              'frame_transform': [5., 1., .45, 0., 15.], 'speed_limit_mps': speed}
    wall_start = time.monotonic()
    completed = False

    def start(name, command):
        stream = (out / (name + '.log')).open('w')
        files.append(stream)
        process = subprocess.Popen(command, stdout=stream, stderr=subprocess.STDOUT,
                                   start_new_session=True)
        processes.append(process)
        report.setdefault('commands', {})[name] = command
        return process

    def wait_until(predicate, timeout):
        deadline = min(time.monotonic() + timeout, wall_start + max_wall_s)
        while time.monotonic() < deadline:
            if any(p.poll() is not None for p in processes):
                raise RuntimeError('acquisition subprocess exited early')
            if predicate():
                return
            time.sleep(.05)
        raise TimeoutError('acquisition readiness or wall deadline exceeded')

    try:
        start('master', ['roscore', '-p', str(port)])
        import rosgraph
        wait_until(lambda: rosgraph.is_master_online(), 20.)
        import rospy
        from gazebo_msgs.msg import ModelState
        from gazebo_msgs.srv import SpawnModel, SetModelState
        from geometry_msgs.msg import Pose
        from nav_msgs.msg import Odometry
        from sensor_msgs.msg import PointCloud2, Imu
        rospy.init_node('two_floor_mapping', anonymous=True, disable_signals=True)
        rospy.set_param('/use_sim_time', True)
        start('gazebo', ['roslaunch', str(SIM / 'launch/app_world.launch'),
                         'world:=' + str(SCENE / 'worlds/open.world'),
                         'model_path:=' + str(SCENE), 'gui:=false'])
        rospy.wait_for_service('/gazebo/spawn_urdf_model', timeout=60.)
        source = SIM / 'assets/robots/lite3/urdf/lite3_planar.urdf.xacro'
        urdf = rig_urdf(subprocess.check_output(['xacro', str(source)], text=True))
        (out / 'scan_rig.urdf').write_text(urdf)
        pose = Pose(); pose.position.x, pose.position.y, pose.position.z = START
        pose.orientation.w = 1.
        spawned = rospy.ServiceProxy('/gazebo/spawn_urdf_model', SpawnModel)(
            'two_floor_scan_rig', urdf, '/', pose, 'world')
        if not spawned.success:
            raise RuntimeError(spawned.status_message)
        start('sensor_adapter', [sys.executable, str(ROOT / 'navigation/robots/drivers/drivers/scripts/sim_adapter.py'),
                                 '--input', 'custommsg', '--no-imu', '--rate-lidar', '10'])
        start('super_lio', ['roslaunch', str(ROOT / 'navigation/algorithms/mapping/super_lio_adapter/launch/mapping.launch'),
                            'config:=' + str(SIM / 'config/super_lio_sim.yaml'),
                            'use_sim_time:=true', 'liveness:=false', 'pcd_save:=true',
                            'pcd_save_path:=' + str(out / 'map.pcd'), 'pcd_voxel_size:=0.04'])
        counters = dict(imu=0, input_cloud=0, raw_odom=0, registered=0)
        estimates = []
        latest = {}

        def odom(message):
            p = message.pose.pose.position; q = message.pose.pose.orientation
            latest['odom'] = {'stamp': message.header.stamp.to_sec(), 'xyz': [p.x, p.y, p.z],
                              'quaternion': [q.x, q.y, q.z, q.w]}
            estimates.append(dict(latest['odom']))

        def count(key):
            def callback(message):
                counters[key] += 1
                latest[key + '_stamp'] = message.header.stamp.to_sec()
                if key == 'registered': latest['registered_wall'] = time.monotonic()
            return callback
        subscriptions = [rospy.Subscriber('/Odometry', Odometry, odom, queue_size=100),
                         rospy.Subscriber('/livox/imu', Imu, count('imu'), queue_size=1000),
                         rospy.Subscriber('/rslidar_points', PointCloud2, count('input_cloud'), queue_size=10),
                         rospy.Subscriber('/lio/odom', Odometry, count('raw_odom'), queue_size=100),
                         rospy.Subscriber('/cloud_registered', PointCloud2, count('registered'), queue_size=10)]
        wait_until(lambda: counters['registered'] >= 20 and counters['imu'] >= 200 and 'odom' in latest, 90.)
        system_state = rosgraph.Master(rospy.get_name()).getSystemState()
        report['publisher_graph'] = system_state[0]
        report['subscriber_graph'] = system_state[1]
        estimator_nodes, truth_findings = truth_dependency(report['subscriber_graph'])
        publisher_findings = accidental_rig_truth_publishers(report['publisher_graph'])
        report['estimator_nodes'] = estimator_nodes
        report['truth_findings'] = truth_findings
        report['truth_publisher_findings'] = publisher_findings
        report['truth_used_by_estimator'] = bool(truth_findings or publisher_findings)
        if not estimator_nodes or truth_findings or publisher_findings:
            raise RuntimeError('Super-LIO truth-independence evidence missing or violated')
        report['parameters'] = rospy.get_param('/')
        report['ready_counts'] = dict(counters)
        set_state = rospy.ServiceProxy('/gazebo/set_model_state', SetModelState, persistent=True)
        samples = []
        for index, (a, b) in enumerate(zip(TOUR, TOUR[1:]), 1):
            duration = max(2., math.dist(a, b) * 1.875 / speed)
            began = time.monotonic()
            while True:
                elapsed = time.monotonic() - began
                position, velocity = sample_segment(a, b, elapsed, duration)
                state = ModelState(); state.model_name = 'two_floor_scan_rig'; state.reference_frame = 'world'
                state.pose.position.x, state.pose.position.y, state.pose.position.z = position
                state.pose.orientation.w = 1.
                state.twist.linear.x, state.twist.linear.y, state.twist.linear.z = velocity
                reply = set_state(state)
                if not reply.success:
                    raise RuntimeError(reply.status_message)
                ros_now = rospy.Time.now().to_sec()
                if not samples or time.monotonic() - samples[-1]['wall_monotonic'] >= .5:
                    samples.append({'stamp': ros_now, 'wall_monotonic': time.monotonic(),
                                    'command_xyz': position, 'estimate': latest.get('odom')})
                if any(p.poll() is not None for p in processes):
                    raise RuntimeError('acquisition subprocess exited during tour')
                if time.monotonic() - wall_start > max_wall_s:
                    raise TimeoutError('acquisition wall deadline exceeded')
                if latest.get('registered_wall') is not None and time.monotonic() - latest['registered_wall'] > 15.:
                    raise RuntimeError('Super-LIO registered cloud stopped for 15 wall seconds')
                if elapsed >= duration:
                    break
                time.sleep(.10)
            print('SCAN waypoint %d/%d xyz=%s cloud_frames=%d' % (index, len(TOUR) - 1, b, counters['registered']), flush=True)
        report.update(counts=counters, latest=latest, samples=samples, estimates=estimates)
        dump(out / 'frame.json', {
            'schema': 'mapping_frame_declaration/v1', **FRAME,
            'source': 'declared initial rig pose and URDF lidar extrinsic',
            'urdf_sha256': digest(out / 'scan_rig.urdf')})
        completed = True
    except BaseException as error:
        completed = False
        report['error'] = repr(error)
        if 'counters' in locals(): report['counts'] = counters
        if 'samples' in locals(): report['samples'] = samples
        if 'estimates' in locals(): report['estimates'] = estimates
        raise
    finally:
        stop_errors = []
        for process in reversed(processes):
            try:
                stop_process(process)
            except Exception as error:
                stop_errors.append(repr(error))
        for stream in files:
            stream.close()
        report['wall_s'] = round(time.monotonic() - wall_start, 3)
        if stop_errors:
            completed = False
        finalize_acquisition_report(out, report, completed, stop_errors)
        dump(out / 'acquisition.json', report)


def validate_output_path(value):
    path = Path(value).resolve()
    try:
        path.relative_to(ROOT.resolve())
    except ValueError as error:
        raise ValueError('--out must be inside the repository root') from error
    if path.exists() or path.is_symlink():
        raise ValueError('output directory must be new')
    return path


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', required=True, type=Path)
    p.add_argument('--port', type=int, default=11771)
    p.add_argument('--mission-port', type=int, default=None)
    p.add_argument('--speed', type=float, default=.45)
    p.add_argument('--max-wall-s', type=float, default=1800.)
    p.add_argument('--window-id', required=True)
    p.add_argument('--mission-window-id',
                   help='registered upper_detour window; when set, run the four-goal acceptance')
    p.add_argument('--failure-window-id',
                   help='registered upper_detour window for the controlled second-leg failure probe')
    p.add_argument('--mission-timeout-s', type=float, default=360.)
    args = p.parse_args()
    if not math.isfinite(args.speed) or not 0.05 <= args.speed <= .6:
        p.error('speed must be within [0.05, 0.6] m/s')
    if not math.isfinite(args.max_wall_s) or args.max_wall_s <= 0:
        p.error('max-wall-s must be positive finite')
    if not math.isfinite(args.mission_timeout_s) or args.mission_timeout_s <= 0:
        p.error('mission-timeout-s must be positive finite')
    sys.path.insert(0, str(ROOT / 'scripts/sim'))
    import two_floor_nav
    receipt = two_floor_nav.validate_window(ROOT, args.window_id, 'mapping')
    try:
        out_resolved = validate_output_path(args.out)
    except ValueError as error:
        p.error(str(error))
    if args.mission_window_id:
        two_floor_nav.validate_window(ROOT, args.mission_window_id, 'upper_detour')
    if args.failure_window_id:
        if not args.mission_window_id:
            p.error('--failure-window-id requires --mission-window-id')
        two_floor_nav.validate_window(ROOT, args.failure_window_id, 'upper_detour')
    args.out.mkdir(parents=True)
    dump(args.out / 'window.json', receipt)
    checked = subprocess.run(['bash', str(ROOT / 'scripts/verify/nav_window_preflight.sh')],
                             env=two_floor_nav._preflight_env(), stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, timeout=120)
    (args.out / 'preflight.log').write_text(checked.stdout)
    if checked.returncode:
        raise SystemExit('preflight refused rc=%d' % checked.returncode)
    pipeline = {'schema': 'super_lio_two_floor_pipeline/v1', 'ok': False,
                'out': str(args.out.resolve()), 'mapping_window': receipt,
                'mission_window_id': args.mission_window_id,
                'failure_window_id': args.failure_window_id}
    try:
        acquire(args.out.resolve(), args.port, args.speed, args.max_wall_s)
    except Exception as error:
        pipeline['error'] = repr(error)
        dump(args.out / 'pipeline.json', pipeline)
        raise SystemExit('acquisition failed: %s' % error)
    pipeline['acquisition'] = {'path': str((args.out / 'acquisition.json').resolve()),
                               'sha256': digest(args.out / 'acquisition.json')}
    acquisition = json.loads((args.out / 'acquisition.json').read_text(encoding='utf-8'))
    if acquisition.get('ok') is not True:
        dump(args.out / 'pipeline.json', pipeline)
        raise SystemExit('acquisition failed; see acquisition.json')
    try:
        conversion = convert_pcd(args.out.resolve())
        pipeline['conversion'] = {'path': str((args.out / 'conversion.json').resolve()),
                                  'sha256': digest(args.out / 'conversion.json'),
                                  'map_sha256': conversion['map']['sha256']}
    except Exception as error:
        pipeline['error'] = repr(error)
        dump(args.out / 'pipeline.json', pipeline)
        raise SystemExit('conversion failed: %s' % error)
    if args.mission_window_id:
        mission_port = args.mission_port if args.mission_port is not None else args.port + 20
        try:
            result = run_mission(args.out.resolve(), conversion['mission'], mission_port,
                                 args.mission_window_id, args.mission_timeout_s)
        except Exception as error:
            pipeline['error'] = repr(error)
            dump(args.out / 'pipeline.json', pipeline)
            raise SystemExit('mission failed to start: %s' % error)
        pipeline['mission'] = {'ok': bool(result.get('ok')),
                               'path': str((args.out / 'mission_detour_a/run.json').resolve()),
                               'sha256': digest(args.out / 'mission_detour_a/run.json')}
        pipeline['ok'] = bool(result.get('ok'))
        if args.failure_window_id and pipeline['ok']:
            failure_port = args.mission_port + 20 if args.mission_port is not None else args.port + 40
            try:
                probe = run_failure_probe(
                    args.out.resolve(), conversion['failure_mission'], failure_port,
                    args.failure_window_id, min(240., args.mission_timeout_s))
            except Exception as error:
                pipeline['ok'] = False
                pipeline['error'] = repr(error)
                pipeline['failure_probe'] = {'ok': False}
                dump(args.out / 'pipeline.json', pipeline)
                return 6
            pipeline['failure_probe'] = {
                'ok': bool(probe.get('failure_probe_validation', {}).get('ok')),
                'path': str((args.out / 'failure_faststop/run.json').resolve()),
                'sha256': digest(args.out / 'failure_faststop/run.json'),
                'validation': probe.get('failure_probe_validation')}
            pipeline['ok'] = bool(pipeline['failure_probe']['ok'])
        dump(args.out / 'pipeline.json', pipeline)
        return 0 if pipeline['ok'] else 6
    pipeline['ok'] = True
    dump(args.out / 'pipeline.json', pipeline)
    return 0


if __name__ == '__main__':
    sys.exit(main())
