"""Console fixed test-task and free-scenario catalog / validation (host-only)."""
from __future__ import annotations

import math
from pathlib import Path

import r5_tasks

ROLE_ORDER = ('mapping', 'localization', 'global', 'local')
TWO_FLOOR_WINDOWS = {
    'upstairs': 'T20261219-BT-upstairs',
    'downstairs': 'T20261219-BT-downstairs',
    'upper_detour': 'T20261219-BT-upper_detour',
    'blocked': 'T20261219-BT-blocked',
}
BT_TREES = ('navigate_with_planner.xml', 'navigate_single_goal.xml')
GLOBAL_OPTIONS = [
    {'id': 'support', 'name': 'support', 'label': 'Support 3D 支撑图'},
    {'id': 'pct', 'name': 'pct', 'label': 'PCT 断层（洁净室 CPU）'},
]
LOCAL_OPTIONS = [
    {'id': 'local_native', 'name': 'local_native', 'label': 'local_native（3D 步进规划）'},
]
LOCALIZATION_OPTIONS = [
    {'id': 'carrier', 'name': 'carrier', 'label': 'carrier（仿真真值位姿）'},
]
MAPPING_OPTIONS = [
    {'id': 'prebuilt_map', 'name': 'prebuilt_map', 'label': 'prebuilt_map（预置地图）'},
]
TREE_OPTIONS = [{'id': tree, 'name': tree, 'label': tree} for tree in BT_TREES]

TWO_FLOOR_TASKS = [
    ('two_floor_upstairs', 'upstairs', 'two_floor / upstairs（上楼）', [5.0, 1.0, 0.0, 0.0]),
    ('two_floor_downstairs', 'downstairs', 'two_floor / downstairs（下楼）', [-6.0, 1.0, 1.6, 0.0]),
    ('two_floor_upper_detour', 'upper_detour', 'two_floor / upper_detour（上层绕行）', [-4.5, -3.0, 1.6, 0.0]),
    ('two_floor_blocked', 'blocked', 'two_floor / blocked（堵塞预期拒绝）', [5.0, 1.0, 0.0, 0.0]),
]


class TaskError(ValueError):
    pass


def _choice(value, options, label):
    if isinstance(value, str):
        text = value.strip()
        for option in options:
            if text in {option['id'], option.get('name'), option.get('label')}:
                return option['id']
    raise TaskError('invalid %s: %r' % (label, value))


def _pose(value, label):
    if isinstance(value, str):
        parts = value.split(',')
    elif isinstance(value, (list, tuple)):
        parts = list(value)
    else:
        raise TaskError('%s must be [x,y,z,yaw]' % label)
    if len(parts) != 4:
        raise TaskError('%s must be [x,y,z,yaw]' % label)
    values = []
    for part in parts:
        try:
            number = float(part)
        except (TypeError, ValueError) as error:
            raise TaskError('%s must contain numbers' % label) from error
        if not math.isfinite(number):
            raise TaskError('%s must contain finite numbers' % label)
        values.append(number)
    return values


def _bool(value, label):
    if not isinstance(value, bool):
        raise TaskError('%s must be a boolean' % label)
    return value


def _two_floor_params(case, default_pose):
    return [
        {'id': 'global', 'label': '全局规划算法', 'type': 'select',
         'options': GLOBAL_OPTIONS, 'default': 'support'},
        {'id': 'local', 'label': '局部规划算法', 'type': 'select',
         'options': LOCAL_OPTIONS, 'default': 'local_native'},
        {'id': 'localization', 'label': '定位方式', 'type': 'select',
         'options': LOCALIZATION_OPTIONS, 'default': 'carrier'},
        {'id': 'initial_pose', 'label': '初始定位位姿（x,y,z,yaw）', 'type': 'pose',
         'default': default_pose, 'help': '不能自动定位的算法以此位姿为初值；可自动定位的算法自动定位'},
        {'id': 'bt_tree', 'label': 'BT 编排树', 'type': 'select',
         'options': TREE_OPTIONS, 'default': 'navigate_with_planner.xml'},
        {'id': 'visualize', 'label': '可视化过程（3D/Gazebo + BT 状态）', 'type': 'bool',
         'default': False},
    ]


def _fixed_tasks():
    tasks = []
    for task_id, case, label, default_pose in TWO_FLOOR_TASKS:
        tasks.append({
            'id': task_id, 'label': label, 'kind': 'two_floor', 'case': case,
            'description': 'two_floor 已知地图 BT 编排任务（固定用例）',
            'params': _two_floor_params(case, default_pose),
            'window_id': TWO_FLOOR_WINDOWS[case],
        })
    tasks.append({
        'id': 'p4_hdl_suite', 'label': 'P4 HDL 四工况（nav/obstacle/loc/cancel）',
        'kind': 'p4_hdl_suite', 'case': 'suite',
        'description': '自动准备隔离 Gazebo+HDL 对齐夹具链并汇总原 p4_judge',
        'params': [
            {'id': 'visualize', 'label': '可视化过程（3D/Gazebo + BT 状态）',
             'type': 'bool', 'default': False},
        ],
    })
    tasks.append({
        'id': 'far_scan_m1', 'label': 'FAR + SCAN M1 官方案例',
        'kind': 'far_scan', 'case': 'm1_official',
        'description': 'FAR 全局 + SCAN 局部 M1 官方案例（隔离端口 11323/11355）',
        'params': [
            {'id': 'mapping', 'label': '建图算法', 'type': 'select',
             'options': [
                 {'id': 'super_lio', 'name': 'super_lio', 'label': 'super_lio（默认）'},
                 {'id': 'faster_lio', 'name': 'faster_lio', 'label': 'faster_lio'},
             ], 'default': 'super_lio'},
            {'id': 'localization', 'label': '定位算法', 'type': 'select',
             'options': [{'id': 'mcl_3dl', 'name': 'mcl_3dl', 'label': 'mcl_3dl'}],
             'default': 'mcl_3dl'},
            {'id': 'global', 'label': '全局规划算法', 'type': 'select',
             'options': [{'id': 'far_scan', 'name': 'far_scan', 'label': 'far_scan'}],
             'default': 'far_scan'},
            {'id': 'local', 'label': '局部规划算法', 'type': 'select',
             'options': [{'id': 'scan_planner', 'name': 'scan_planner', 'label': 'scan_planner'}],
             'default': 'scan_planner'},
            {'id': 'visualize', 'label': '可视化过程（3D/Gazebo + BT 状态）',
             'type': 'bool', 'default': False},
        ],
    })
    tasks.append({
        'id': 'r5_gate', 'label': 'R5 门禁（dev.py gate）', 'kind': 'r5_gate',
        'description': '后台运行固定门禁串并原样展示成员 rc/日志', 'params': [],
    })
    generations = r5_tasks.list_generations()
    tasks.append({
        'id': 'r5_matrix', 'label': 'R5 12 计划安装矩阵', 'kind': 'r5_matrix',
        'description': '后台运行指定安装代际的 12 计划安装态矩阵',
        'params': [{
            'id': 'generation', 'label': '安装代际', 'type': 'select',
            'options': [{'id': item['id'], 'name': item['short'],
                         'label': item['short'] + ' / ' + (item['identity_short'] or '—') +
                                  (' · ' + item['updated_at'] if item.get('updated_at') else '')}
                        for item in generations],
            'default': generations[0]['id'] if generations else '',
            'help': '来自 V8_R5_WORKSPACES_ROOT 的有效安装代际',
        }],
    })
    return tasks


def free_catalog():
    return {
        'scenes': [
            {'id': 'two_floor_open', 'name': 'two_floor_nav',
             'label': 'two_floor_nav / open（两层开放世界）',
             'base_case': 'upstairs', 'map_id': 'two_floor_nav', 'world': 'open.world',
             'initial_points': [[5.0, 1.0, 0.0, 0.0], [-6.0, 1.0, 1.6, 0.0],
                                [-4.5, -3.0, 1.6, 0.0]],
             'goal_points': [[-5.9, 1.1, 1.6, 0.0], [5.1, 1.1, 0.0, 0.0],
                             [-6.9, -2.9, 1.6, 0.0]],
             'default_initial_pose': [5.0, 1.0, 0.0, 0.0],
             'default_goal_pose': [-5.9, 1.1, 1.6, 0.0]},
            {'id': 'two_floor_blocked', 'name': 'two_floor_blocked',
             'label': 'two_floor_nav / blocked（堵塞反例）',
             'base_case': 'blocked', 'map_id': 'two_floor_blocked', 'world': 'blocked.world',
             'initial_points': [[5.0, 1.0, 0.0, 0.0], [2.0, -2.0, 0.0, 0.0],
                                [5.0, 3.0, 0.0, 0.0]],
             'goal_points': [[-2.0, -2.0, 0.0, 0.0], [2.0, -2.0, 0.0, 0.0],
                             [4.0, 3.0, 0.0, 0.0]],
             'default_initial_pose': [5.0, 1.0, 0.0, 0.0],
             'default_goal_pose': [-2.0, -2.0, 0.0, 0.0]},
        ],
        'algorithms': {
            'mapping': MAPPING_OPTIONS,
            'localization': LOCALIZATION_OPTIONS,
            'global': GLOBAL_OPTIONS,
            'local': LOCAL_OPTIONS,
        },
        'bt_trees': TREE_OPTIONS,
        'initial_points': [[5.0, 1.0, 0.0, 0.0], [-6.0, 1.0, 1.6, 0.0],
                           [-4.5, -3.0, 1.6, 0.0]],
        'goal_points': [[-5.9, 1.1, 1.6, 0.0], [5.1, 1.1, 0.0, 0.0],
                        [-6.9, -2.9, 1.6, 0.0]],
        'defaults': {
            'scene': 'two_floor_open',
            'initial_pose': [5.0, 1.0, 0.0, 0.0],
            'goal_pose': [-5.9, 1.1, 1.6, 0.0],
            'algorithms': {'mapping': 'prebuilt_map', 'localization': 'carrier',
                           'global': 'support', 'local': 'local_native'},
            'bt_tree': 'navigate_with_planner.xml',
            'visualize': False,
        },
    }


def catalog():
    return {'ok': True, 'fixed': _fixed_tasks(), 'free': free_catalog()}


def _idempotency(body):
    key = body.get('idempotency_key')
    if not isinstance(key, str) or not (8 <= len(key) <= 128):
        raise TaskError('idempotency_key required (8..128 chars)')
    return key


def _scenario_defaults(root, scenario_id):
    import scenarios
    data = scenarios.load_catalog(root)
    item = next((entry for entry in data['scenarios'] if entry['id'] == scenario_id), None)
    if item is None:
        raise TaskError('scenario catalog missing ' + scenario_id)
    return item


def _resolve_params(task, supplied):
    if supplied is None:
        supplied = {}
    if not isinstance(supplied, dict):
        raise TaskError('params must be an object')
    allowed = {param['id'] for param in task['params']}
    unknown = sorted(set(supplied) - allowed)
    if unknown:
        raise TaskError('unknown parameter(s): ' + ','.join(unknown))
    resolved = {}
    for param in task['params']:
        value = supplied.get(param['id'], param.get('default'))
        if param['type'] == 'select':
            if value in (None, ''):
                raise TaskError('parameter %s is required' % param['id'])
            resolved[param['id']] = _choice(value, param['options'], param['id'])
        elif param['type'] == 'pose':
            resolved[param['id']] = _pose(value, param['id'])
        elif param['type'] == 'bool':
            resolved[param['id']] = _bool(value, param['id'])
        else:
            raise TaskError('unsupported parameter type')
    return resolved


def prepare_dispatch(body, root=None):
    root = Path(root).resolve()
    if not isinstance(body, dict):
        raise TaskError('body must be an object')
    key = _idempotency(body)
    flow = body.get('flow')
    if flow == 'free':
        return _prepare_free(body, key, root)
    if flow != 'fixed':
        raise TaskError('flow must be fixed or free')
    task_id = body.get('task_id')
    task = next((item for item in _fixed_tasks() if item['id'] == task_id), None)
    if task is None:
        raise TaskError('unknown fixed task: %r' % (task_id,))
    params = _resolve_params(task, body.get('params'))
    kind = task['kind']
    if kind == 'two_floor':
        initial_pose = params['initial_pose']
        scenario_request = {
            'idempotency_key': key, 'scenario': 'two_floor', 'case': task['case'],
            'algorithm': params['global'],
            'roles': {'mapping': 'prebuilt_map', 'localization': params['localization'],
                      'global': params['global'], 'local': params['local']},
            'bt_tree': params['bt_tree'], 'mode': 'execute',
            'window_id': task['window_id'], 'port': 11657,
            'visualize': params['visualize'],
            'task_id': task['id'], 'task_label': task['label'], 'task_kind': 'fixed',
        }
        default_pose = next(param['default'] for param in task['params']
                            if param['id'] == 'initial_pose')
        if initial_pose != default_pose:
            scenario_request['initial_pose'] = initial_pose
        return {'flow': 'fixed', 'kind': 'scenario', 'task_id': task['id'],
                'task_label': task['label'], 'scenario_request': scenario_request}
    if kind == 'p4_hdl_suite':
        item = _scenario_defaults(root, 'p4_hdl_suite')
        roles = {}
        for role in ROLE_ORDER:
            options = item['roles'][role]
            roles[role] = next((opt['id'] for opt in options if opt.get('default')), options[0]['id'])
        scenario_request = {
            'idempotency_key': key, 'scenario': 'p4_hdl_suite', 'case': 'suite',
            'algorithm': roles['global'], 'roles': roles,
            'bt_tree': item['bt_trees'][0], 'mode': 'execute',
            'visualize': params['visualize'],
            'task_id': task['id'], 'task_label': task['label'], 'task_kind': 'fixed',
        }
        return {'flow': 'fixed', 'kind': 'scenario', 'task_id': task['id'],
                'task_label': task['label'], 'scenario_request': scenario_request}
    if kind == 'far_scan':
        item = _scenario_defaults(root, 'far_scan')
        roles = {'mapping': params['mapping'], 'localization': params['localization'],
                 'global': params['global'], 'local': params['local']}
        scenario_request = {
            'idempotency_key': key, 'scenario': 'far_scan', 'case': 'm1_official',
            'algorithm': 'far_scan', 'roles': roles,
            'bt_tree': item['bt_trees'][0], 'mode': 'execute',
            'visualize': params['visualize'],
            'task_id': task['id'], 'task_label': task['label'], 'task_kind': 'fixed',
        }
        return {'flow': 'fixed', 'kind': 'scenario', 'task_id': task['id'],
                'task_label': task['label'], 'scenario_request': scenario_request}
    if kind == 'r5_gate':
        return {'flow': 'fixed', 'kind': 'r5_gate', 'task_id': task['id'],
                'task_label': task['label'], 'r5_body': {}}
    if kind == 'r5_matrix':
        generation = params.get('generation')
        try:
            r5_tasks.validate_generation(generation)
        except r5_tasks.R5Error as error:
            raise TaskError(str(error)) from error
        return {'flow': 'fixed', 'kind': 'r5_matrix', 'task_id': task['id'],
                'task_label': task['label'], 'r5_body': {'generation': generation}}
    raise TaskError('unsupported task kind')


def _prepare_free(body, key, root):
    free = free_catalog()
    scene_id = body.get('scene', free['defaults']['scene'])
    scene = next((item for item in free['scenes'] if item['id'] == scene_id), None)
    if scene is None:
        raise TaskError('unknown free scene: %r' % (scene_id,))
    initial_default = scene.get('default_initial_pose', free['defaults']['initial_pose'])
    goal_default = scene.get('default_goal_pose', free['defaults']['goal_pose'])
    initial_pose = _pose(body.get('initial_pose', initial_default), 'initial_pose')
    goal_pose = _pose(body.get('goal_pose', goal_default), 'goal_pose')
    supplied = body.get('algorithms', free['defaults']['algorithms'])
    if not isinstance(supplied, dict):
        raise TaskError('algorithms must be an object')
    unknown = sorted(set(supplied) - set(ROLE_ORDER))
    if unknown:
        raise TaskError('unknown algorithm role(s): ' + ','.join(unknown))
    algorithms = {}
    for role in ROLE_ORDER:
        value = supplied.get(role, free['defaults']['algorithms'][role])
        algorithms[role] = _choice(value, free['algorithms'][role], role)
    bt_tree = _choice(body.get('bt_tree', free['defaults']['bt_tree']),
                      free['bt_trees'], 'bt_tree')
    visualize = _bool(body.get('visualize', free['defaults']['visualize']), 'visualize')
    scenario_request = {
        'idempotency_key': key, 'scenario': 'two_floor', 'case': scene['base_case'],
        'algorithm': algorithms['global'], 'roles': algorithms,
        'bt_tree': bt_tree, 'mode': 'execute',
        'window_id': TWO_FLOOR_WINDOWS[scene['base_case']], 'port': 11657,
        'initial_pose': initial_pose, 'goal_pose': goal_pose,
        'visualize': visualize,
        'task_id': 'free_' + scene['id'], 'task_label': '自由场景测试 / ' + scene['label'],
        'task_kind': 'free',
    }
    return {'flow': 'free', 'kind': 'scenario', 'task_id': scenario_request['task_id'],
            'task_label': scenario_request['task_label'],
            'scenario_request': scenario_request}
