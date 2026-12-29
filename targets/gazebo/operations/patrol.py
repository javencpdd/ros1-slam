"""Bounded ordered missions for the Console's isolated Gazebo runner."""
import json
import math
import os
import re
import sys
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from targets.gazebo.maps import world
from targets.gazebo.maps.collections import local, TASKS_REL

PATROL = 'gazebo.patrol/v1'
WINDOW_ID = 'T20261229-SCAN-upstairs'


def window_for(algorithm, case, default):
    return 'T20261230-PCT-' + case if algorithm == 'pct' else default

MAX_GOALS = 16  # nav_bt pending queue, including all repetitions
MIN_DWELL = 1  # 2 Hz BT outcome stream, also the default XML dwell
MAX_DWELL = 30


def normalize(value):
    if not isinstance(value, dict) or set(value) != {'waypoints', 'laps'}:
        raise ValueError('patrol 需要 waypoints 和 laps')
    points, laps = value['waypoints'], value['laps']
    if (type(laps) is not int or laps < 1 or not isinstance(points, list)
            or len(points) < 2 or len(points) * laps > MAX_GOALS):
        raise ValueError('每轮至少 2 个航点，轮数须为正整数，合计最多 16 个目标')
    waypoints = []
    for index, item in enumerate(points, 1):
        if not isinstance(item, dict) or set(item) != {'pose', 'dwell_s'}:
            raise ValueError('航点 %d 需要 pose 和 dwell_s' % index)
        pose, dwell = item['pose'], item['dwell_s']
        if (not isinstance(pose, list) or len(pose) != 4 or
                any(type(n) not in (int, float) or not -1e308 <= n <= 1e308 for n in pose)):
            raise ValueError('航点 %d 需要四个有限数值 x,y,z,yaw' % index)
        if (type(dwell) not in (int, float) or not MIN_DWELL <= dwell <= MAX_DWELL
                or round(dwell, 3) != dwell):
            raise ValueError('航点 %d 的停留时间须为 1～30 秒，最多三位小数' % index)
        waypoints.append({'pose': list(map(float, pose)), 'dwell_s': float(dwell)})
    return {'waypoints': waypoints, 'laps': laps}


def timeout_s(route):
    # Retain the tree's 30 s path / 60 s arrival limits for each leg.
    return math.ceil(60 + route['laps'] * sum(90 + p['dwell_s'] for p in route['waypoints']))


def finish(state, app_file, live):
    """Keep confirmed arrivals after the relay exits, including partial runs."""
    route = state['patrol']
    total = route['laps'] * len(route['waypoints'])
    try:
        app = json.loads(app_file.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        app = None
    progress = app.get('mission_progress') if isinstance(app, dict) else None
    valid = isinstance(progress, dict) and progress.get('total') == total
    source = progress if valid else (live or {}).get('mission_progress', {})
    reached = source.get('reached_indices') if isinstance(source, dict) and source.get('total') == total else None
    if (not isinstance(reached, list) or
            any(type(i) is not int or not 1 <= i <= total for i in reached)):
        reached = []
    state['mission_progress'] = {'total': total, 'reached_indices': reached}
    if state['status'] == 'done' and not (
            valid and app.get('ok') is True and reached == list(range(1, total + 1))):
        state.update(status='failed', success=False, error='缺少完整的逐点到达回执')


def _surface(map_value, pose, label):
    x, y, z = pose[:3]
    candidates = []
    for surface in map_value['surfaces']:
        fp = surface.get('footprint') or {}
        if (surface.get('traversability') == 'supported' and fp
                and fp['min_x'] <= x <= fp['max_x'] and fp['min_y'] <= y <= fp['max_y']):
            h = float(surface['z_reference'])
            candidates.append((abs(h - z), surface['surface_id'], h))
    if not candidates or min(candidates)[0] > .06:
        raise ValueError('%s 不在对应高度的支撑面上' % label)
    _, surface_id, height = min(candidates)
    if any(height < h < height + .55 - 1e-9 for _, _, h in candidates):
        raise ValueError('%s 上方净空不足' % label)
    for obstacle in map_value.get('obstacles', []):
        lo, hi = obstacle['min'], obstacle['max']
        if (lo[0] - .35 <= x <= hi[0] + .35 and lo[1] - .35 <= y <= hi[1] + .35
                and lo[2] - .5 <= height < hi[2]):
            raise ValueError('%s 落入障碍物包络' % label)
    return surface_id


def _pose(value):
    if (not isinstance(value, list) or len(value) != 4
            or any(type(n) not in (int, float) or not -1e308 <= n <= 1e308 for n in value)):
        raise ValueError('需要有限的 Gazebo 初始位姿')
    return list(value)


def validate_document(root, document):
    if (not isinstance(document, dict) or set(document) !=
            {'schema', 'name', 'world', 'initial_pose', 'route'} or document['schema'] != PATROL
            or not isinstance(document['name'], str)
            or not re.fullmatch(r'[A-Za-z0-9_-]{1,96}', document['name'])):
        raise ValueError('需要 Gazebo 巡航任务')
    world.validate(root, document['world'])
    _pose(document['initial_pose'])
    normalize(document['route'])


def prepare_inputs(root, run_dir, run_id, request):
    """Build private inputs, preserving the selected map, graph and tolerances."""
    root = Path(root).resolve()
    relative = Path(run_dir).absolute().relative_to(root)
    run_dir = local(root, relative)
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,96}', run_id):
        raise ValueError('invalid run id')
    if relative != Path('data/gazebo/runs') / run_id:
        raise ValueError('inconsistent run directory')
    route = normalize(request['patrol'])
    ref, support, task, app = world.resolve(root, request)
    graph_path = Path(app['graph'])
    graph = json.loads((root / graph_path).read_bytes())
    # The BT checks the wire identity against the selected capability view.
    robot_id = request.get('patrol_robot_id') or graph['robot_id']
    task['robot_id'] = robot_id
    for node in graph['instances']:
        if node['id'] == 'bt':
            node['params'].update(stop_on_terminal_failure=True, queue_max=MAX_GOALS,
                                  robot_id=robot_id)
        if node.get('config'):
            node['config'] = os.path.relpath(root / graph_path.parent / node['config'], run_dir)
    start = _pose(request['initial_pose'])
    _surface(support, start, '初始点')
    task['start'] = {'xyz': start[:3], 'yaw': start[3]}
    goals = []
    previous = start
    for number, item in enumerate(route['waypoints'] * route['laps'], 1):
        pose = item['pose']
        label = '第 %d 个目标' % number
        surface = _surface(support, pose, label)
        tolerance = task['goal'].get('tolerance', {}).get('position_m', .2)
        if math.dist(previous[:3], pose[:3]) <= tolerance:
            raise ValueError('%s 与上一点过近，请调整坐标或轮次' % label)
        goals.append(dict(task['goal'], xyz=pose[:3], yaw=pose[3], surface_hint=surface,
                          surface_disambiguation='explicit_hint', dwell_s=item['dwell_s'],
                          label='patrol_%02d' % number, retry_max=0))
        previous = pose
    timeout = timeout_s(route)
    task.update(task_id='patrol_' + run_id, goals=goals, goal=goals[0],
                timeout={'budget_s': timeout, 'harness_deadline_s': timeout + 60,
                         'source': 'operator'})
    app.update(name='patrol_' + run_id, graph=str(relative / 'graph.yaml'),
               task=str(relative / 'task.json'))
    document = dict(schema=PATROL, name=run_id, world=ref, initial_pose=start, route=route)
    files = [(run_dir / 'task.json', task), (run_dir / 'graph.yaml', graph),
             (run_dir / 'app.yaml', app), (run_dir / 'patrol.json', document)]
    library = local(root, TASKS_REL)
    library.mkdir(parents=True, exist_ok=True)
    files.append((library / (run_id + '.patrol.json'), document))
    for path, obj in files:
        with path.open('x', encoding='utf-8') as stream:
            json.dump(obj, stream, ensure_ascii=False, indent=2)
            stream.write('\n')
    return app['task'], str(relative / 'app.yaml')
