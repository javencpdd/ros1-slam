"""Console fixed test-task and free-scenario catalog / validation (host-only)."""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

import algorithm_catalog
import paths
import patrol
import r5_tasks
import scenario_adapters
import selfbuilt_maps
import sim_tools

ROLE_ORDER = algorithm_catalog.ROLE_ORDER
TWO_FLOOR_WINDOWS = {
    'upstairs': 'T20261229-SCAN-upstairs',
    'downstairs': 'T20261229-SCAN-downstairs',
    'upper_detour': 'T20261229-SCAN-upper_detour',
}
BT_TREES = ('navigate_with_planner.xml',)
def _scenario_options(scenario_id, role):
    allowed = set(scenario_adapters.supported(scenario_id, role))
    options = [item for item in algorithm_catalog.options(role) if item['id'] in allowed]
    if not options:
        raise TaskError('scenario %s has no %s options' % (scenario_id, role))
    return options

GLOBAL_OPTIONS = _scenario_options('two_floor', 'global')
LOCAL_OPTIONS = _scenario_options('two_floor', 'local')
LOCALIZATION_OPTIONS = _scenario_options('two_floor', 'localization')
MAPPING_OPTIONS = _scenario_options('two_floor', 'mapping')
TREE_OPTIONS = [{'id': tree, 'name': tree, 'label': tree} for tree in BT_TREES]

TWO_FLOOR_TASKS = [
    ('two_floor_upstairs', 'upstairs', 'two_floor / upstairs（上楼）', [5.0, 1.0, 0.0, 0.0]),
    ('two_floor_downstairs', 'downstairs', 'two_floor / downstairs（下楼）', [-6.0, 1.0, 1.1, 0.0]),
    ('two_floor_upper_detour', 'upper_detour', 'two_floor / upper_detour（上层绕行）', [-4.7, -3.0, 1.1, 0.0]),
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
        if isinstance(part, bool):
            raise TaskError('%s must contain numbers' % label)
        try:
            number = float(part)
        except (TypeError, ValueError, OverflowError) as error:
            raise TaskError('%s must contain numbers' % label) from error
        if not math.isfinite(number):
            raise TaskError('%s must contain finite numbers' % label)
        values.append(number)
    return values


def _bool(value, label):
    if not isinstance(value, bool):
        raise TaskError('%s must be a boolean' % label)
    return value


def _check_roles(scenario, roles):
    try:
        scenario_adapters.check(scenario, roles)
    except scenario_adapters.AdapterError as error:
        raise TaskError(str(error)) from error


def _default_navigation_view(root, map_id):
    spec = scenario_adapters.view_spec('two_floor')
    registry = spec.get('registry')
    if not isinstance(registry, str) or not registry:
        return None
    try:
        payload = json.loads((Path(root) / registry).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    entries = payload.get('views') if isinstance(payload, dict) else None
    for entry in entries or []:
        if not isinstance(entry, dict):
            continue
        if (entry.get('map_id') == map_id and entry.get('scenario') == map_id
                and int(entry.get('map_version') or 1) == 1):
            view_id = entry.get('view_id')
            if isinstance(view_id, str) and re.fullmatch(r'tm-[0-9a-f]{16}', view_id):
                return view_id
    return None


def _two_floor_params(case, default_pose):
    return [
        {'id': 'mapping', 'label': '建图算法', 'type': 'select',
         'options': MAPPING_OPTIONS, 'default': 'prebuilt_map'},
        {'id': 'localization', 'label': '定位方式', 'type': 'select',
         'options': LOCALIZATION_OPTIONS, 'default': 'carrier'},
        {'id': 'global', 'label': '全局规划算法', 'type': 'select',
         'options': GLOBAL_OPTIONS, 'default': 'support'},
        {'id': 'local', 'label': '局部规划算法', 'type': 'select',
         'options': LOCAL_OPTIONS, 'default': 'scan_planner'},
        {'id': 'initial_pose', 'label': '初始定位位姿（x,y,z,yaw）', 'type': 'pose',
         'default': default_pose, 'help': '不能自动定位的算法以此位姿为初值；可自动定位的算法自动定位'},
        {'id': 'bt_tree', 'label': 'BT 编排树', 'type': 'select',
         'options': TREE_OPTIONS, 'default': 'navigate_with_planner.xml'},
        {'id': 'visualize', 'label': '可视化过程（3D/Gazebo + BT 状态）', 'type': 'bool',
         'default': True},
    ]


def _sim_tool_params(tool):
    spec = sim_tools.TOOL_SPECS[tool]
    params = []
    if spec.get('worlds'):
        options = [{'id': item['id'], 'name': item['id'], 'label': item['label']}
                   for item in spec['worlds']]
        params.append({'id': 'world', 'label': '仿真世界', 'type': 'select',
                       'options': options, 'default': spec['default_world']})
    params.append({'id': 'duration_s', 'label': '运行时长 s', 'type': 'number',
                   'default': spec['default_duration_s'], 'min': 5, 'max': 300, 'step': 1})
    if spec['supports_bag']:
        params.append({'id': 'record_bag', 'label': '同时录制 bag（data/gazebo/bags）',
                       'type': 'bool', 'default': False})
    return params


def _fixed_tasks():
    tasks = []
    for task_id, case, label, default_pose in TWO_FLOOR_TASKS:
        tasks.append({
            'id': task_id, 'label': label, 'kind': 'two_floor', 'case': case,
            'description': 'two_floor 已知地图 BT 编排任务（固定用例）',
            'params': _two_floor_params(case, default_pose),
            'window_id': TWO_FLOOR_WINDOWS[case],
        })
    for task_id, tool in (
            ('sim_mapping_auto', 'mapping_auto'),
            ('sim_world_test_yard', 'stairstudy'),
            ('loc_sim_hdl', 'loc_sim_hdl')):
        spec = sim_tools.TOOL_SPECS[tool]
        tasks.append({
            'id': task_id, 'label': spec['label'], 'kind': 'sim_tool', 'tool': tool,
            'description': spec['description'],
            'params': _sim_tool_params(tool),
        })
    tasks.append({
        'id': 'r5_gate', 'label': 'R5 门禁（dev.py gate）', 'kind': 'r5_gate',
        'description': '后台运行固定门禁串并原样展示成员 rc/日志', 'params': [],
    })
    tasks.append({
        'id': 'r5_matrix', 'label': 'R5 12 计划安装矩阵', 'kind': 'r5_matrix',
        'description': '后台运行固定工作区安装树的 12 计划安装态矩阵',
        'params': [],
    })
    return tasks


FREE_LOCALIZATION_REASON = (
    '自由定位测试暂无适配器：loc_sim_hdl 仅固定观察栈且 R5-01 发散阻塞在册，'
    '待定位测试适配器与判据确认后启用')


TWO_FLOOR_ENVELOPE = {
    'robot_radius_m': 0.35,
    'robot_height_m': 0.5,
    'min_clearance_m': 0.55,
}


def free_catalog(root=None):
    navigation = {
        'scenes': [
            {'id': 'two_floor_open', 'name': 'two_floor_nav',
             'label': 'two_floor_nav / open（两层开放世界）',
             'base_case': 'upstairs', 'map_id': 'two_floor_nav', 'world': 'open.world',
             'initial_points': [[5.0, 1.0, 0.0, 0.0], [-6.0, 1.0, 1.1, 0.0],
                                [-4.7, -3.0, 1.1, 0.0]],
             'goal_points': [[-5.9, 1.1, 1.1, 0.0], [5.1, 1.1, 0.0, 0.0],
                             [-6.9, -2.9, 1.1, 0.0]],
             'default_initial_pose': [5.0, 1.0, 0.0, 0.0],
             'default_goal_pose': [-5.9, 1.1, 1.1, 0.0],
             'envelope': dict(TWO_FLOOR_ENVELOPE)},
        ],
        'algorithms': {
            role: _scenario_options('two_floor', role)
            for role in ('global', 'local')
        },
        'bt_trees': TREE_OPTIONS,
        'initial_points': [[5.0, 1.0, 0.0, 0.0], [-6.0, 1.0, 1.1, 0.0],
                           [-4.7, -3.0, 1.1, 0.0]],
        'goal_points': [[-5.9, 1.1, 1.1, 0.0], [5.1, 1.1, 0.0, 0.0],
                        [-6.9, -2.9, 1.1, 0.0]],
        'defaults': {
            'scene': 'two_floor_open',
            'initial_pose': [5.0, 1.0, 0.0, 0.0],
            'goal_pose': [-5.9, 1.1, 1.1, 0.0],
            'algorithms': {'global': 'support', 'local': 'scan_planner'},
            'bt_tree': 'navigate_with_planner.xml',
            'visualize': True,
        },
    }
    mapping_tools = [item for item in sim_tools.tool_options() if item['id'] == 'mapping_save']
    mapping_spec = sim_tools.TOOL_SPECS['mapping_save']
    mapping = {
        'tools': mapping_tools,
        'worlds': [dict(item) for item in mapping_spec.get('worlds', [])],
        'defaults': {
            'tool': 'mapping_save',
            'world': mapping_spec.get('default_world', 'm1_world.world'),
            'manual': True,
            'record_bag': False,
        },
    }
    localization = {
        'enabled': False,
        'reason': FREE_LOCALIZATION_REASON,
        'algorithms': [],
        'defaults': {},
    }
    catalog_root = root or paths.REPO_ROOT
    navigation['scenes'] = list(navigation['scenes']) + selfbuilt_maps.selfbuilt_scenes(
        catalog_root)
    pcd_by_world = {}
    for item in selfbuilt_maps.list_pcds(catalog_root):
        pcd_by_world.setdefault(item['world_dir'], []).append(item['id'])
    for scene in navigation['scenes']:
        world_file = scene.get('world') or ''
        world_dir = Path(str(world_file)).stem if world_file else ''
        names = sorted(pcd_by_world.get(world_dir, []))
        scene['world_dir'] = world_dir
        scene['pcd_map_count'] = len(names)
        scene['pcd_map_names'] = names
        scene['prior_map_source'] = 'selfbuilt_pcd' if scene.get('selfbuilt') else 'declared_geometry'
    return {
        'test_types': [
            {'id': 'navigation', 'label': '自由导航测试', 'enabled': True,
             'description': '场景/先验地图、初始点/目标点、规划算法与 BT 编排'},
            {'id': 'mapping', 'label': '自由建图测试', 'enabled': True,
             'description': '仅手动遥控建图：开始建图→③仿真机器人遥控驾驶→结束并保存 PCD；可选世界/bag，无自动行驶、无目标点/BT'},
            {'id': 'localization', 'label': '自由定位测试', 'enabled': False,
             'reason': FREE_LOCALIZATION_REASON},
        ],
        'navigation': navigation,
        'mapping': mapping,
        'localization': localization,
    }


def catalog(root=None):
    return {'ok': True, 'fixed': _fixed_tasks(), 'free': free_catalog(root)}


def _idempotency(body):
    key = body.get('idempotency_key')
    if not isinstance(key, str) or not (8 <= len(key) <= 128):
        raise TaskError('idempotency_key required (8..128 chars)')
    return key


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
        elif param['type'] == 'number':
            if isinstance(value, bool):
                raise TaskError('%s must be a number' % param['id'])
            try:
                number = float(value)
            except (TypeError, ValueError) as error:
                raise TaskError('%s must be a number' % param['id']) from error
            if not math.isfinite(number):
                raise TaskError('%s must be finite' % param['id'])
            if number < param.get('min', number) or number > param.get('max', number):
                raise TaskError('%s out of range' % param['id'])
            resolved[param['id']] = number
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
        test_type = body.get('test_type')
        if test_type == 'navigation':
            return _prepare_free_navigation(body, key, root)
        if test_type == 'mapping':
            return _prepare_free_mapping(body, key, root)
        if test_type == 'localization':
            raise TaskError(FREE_LOCALIZATION_REASON)
        if test_type in (None, ''):
            raise TaskError('free test_type required: navigation|mapping|localization')
        raise TaskError('unknown free test_type: %r' % (test_type,))
    if flow != 'fixed':
        raise TaskError('flow must be fixed or free')
    if 'patrol' in body:
        raise TaskError('patrol 仅供自由导航使用')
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
            'roles': {'mapping': params['mapping'], 'localization': params['localization'],
                      'global': params['global'], 'local': params['local']},
            'bt_tree': params['bt_tree'], 'mode': 'execute',
            'window_id': patrol.window_for(params['global'], task['case'], task['window_id']),
            'port': 11657,
            'visualize': params['visualize'],
            'task_id': task['id'], 'task_label': task['label'], 'task_kind': 'fixed',
        }
        default_pose = next(param['default'] for param in task['params']
                            if param['id'] == 'initial_pose')
        if initial_pose != default_pose:
            scenario_request['initial_pose'] = initial_pose
        view_map = (scenario_adapters.view_spec('two_floor').get('cases') or {}).get(task['case'])
        if view_map:
            view_id = _default_navigation_view(root, view_map)
            if view_id:
                scenario_request['traversability_view'] = view_id
        _check_roles(scenario_request['scenario'], scenario_request['roles'])
        return {'flow': 'fixed', 'kind': 'scenario', 'task_id': task['id'],
                'task_label': task['label'], 'scenario_request': scenario_request}
    if kind == 'sim_tool':
        tool = task['tool']
        tool_body = {
            'tool': tool,
            'duration_s': params.get('duration_s'),
            'record_bag': params.get('record_bag', False),
        }
        if 'world' in params:
            tool_body['world'] = params['world']
        try:
            tool_params = sim_tools.validate_tool_request(tool_body)
        except ValueError as error:
            raise TaskError(str(error)) from error
        tool_params.update({
            'idempotency_key': key, 'task_kind': 'fixed',
            'task_id': task['id'], 'task_label': task['label'],
        })
        return {'flow': 'fixed', 'kind': 'sim_tool', 'task_id': task['id'],
                'task_label': task['label'], 'tool_request': tool_params}
    if kind == 'r5_gate':
        return {'flow': 'fixed', 'kind': 'r5_gate', 'task_id': task['id'],
                'task_label': task['label'], 'r5_body': {}}
    if kind == 'r5_matrix':
        try:
            r5_tasks.validate_workspace()
        except r5_tasks.R5Error as error:
            raise TaskError(str(error)) from error
        return {'flow': 'fixed', 'kind': 'r5_matrix', 'task_id': task['id'],
                'task_label': task['label'], 'r5_body': {}}
    raise TaskError('unsupported task kind')


FREE_NAV_FIELDS = frozenset((
    'flow', 'test_type', 'idempotency_key', 'scene', 'initial_pose', 'goal_pose',
    'algorithms', 'bt_tree', 'visualize', 'patrol'))
FREE_MAPPING_FIELDS = frozenset((
    'flow', 'test_type', 'idempotency_key', 'tool', 'world', 'manual', 'record_bag'))


def _reject_free_fields(body, allowed, test_type):
    extra = sorted(set(body) - allowed)
    if extra:
        raise TaskError('%s test does not accept field(s): %s' % (
            test_type, ','.join(extra)))


def _prepare_free_mapping(body, key, root):
    _reject_free_fields(body, FREE_MAPPING_FIELDS, 'mapping')
    free = free_catalog(root)
    mapping = free['mapping']
    tool_ids = {item['id']: item for item in mapping['tools']}
    tool = body.get('tool', mapping['defaults']['tool'])
    if tool not in tool_ids:
        raise TaskError('unknown free mapping tool: %r' % (tool,))
    spec = sim_tools.TOOL_SPECS[tool]
    manual = _bool(body.get('manual', True), 'manual')
    if not manual:
        raise TaskError('free mapping is manual-only (manual=true required)')
    record_bag = _bool(body.get('record_bag', mapping['defaults']['record_bag']), 'record_bag')
    world = body.get('world', mapping['defaults']['world'])
    payload = {
        'tool': tool, 'world': world, 'manual': True,
        'record_bag': record_bag,
    }
    try:
        validated = sim_tools.validate_tool_request(payload)
    except ValueError as error:
        raise TaskError(str(error)) from error
    validated.update({
        'idempotency_key': key, 'task_kind': 'free_mapping',
        'task_id': 'free_mapping_' + tool,
        'task_label': '自由建图测试 / ' + spec['label'],
    })
    return {'flow': 'free', 'kind': 'sim_tool', 'test_type': 'mapping',
            'task_id': validated['task_id'], 'task_label': validated['task_label'],
            'tool_request': validated}


def _prepare_free_navigation(body, key, root):
    _reject_free_fields(body, FREE_NAV_FIELDS, 'navigation')
    free = free_catalog(root)
    nav = free['navigation']
    scene_id = body.get('scene', nav['defaults']['scene'])
    scene = next((item for item in nav['scenes'] if item['id'] == scene_id), None)
    if scene is None:
        raise TaskError('unknown free scene: %r' % (scene_id,))
    initial_default = scene.get('default_initial_pose', nav['defaults']['initial_pose'])
    goal_default = scene.get('default_goal_pose', nav['defaults']['goal_pose'])
    initial_pose = _pose(body.get('initial_pose', initial_default), 'initial_pose')
    if 'patrol' in body:
        if 'goal_pose' in body:
            raise TaskError('不能同时下发单个目标和多点巡航')
        try:
            route = patrol.normalize(body['patrol'])
        except ValueError as error:
            raise TaskError(str(error)) from error
        targets = {'patrol': route, 'timeout_s': patrol.timeout_s(route)}
    else:
        targets = {'goal_pose': _pose(body.get('goal_pose', goal_default), 'goal_pose')}
    supplied = body.get('algorithms', {})
    if not isinstance(supplied, dict):
        raise TaskError('algorithms must be an object')
    unknown = sorted(set(supplied) - set(ROLE_ORDER))
    if unknown:
        raise TaskError('unknown algorithm role(s): ' + ','.join(unknown))
    defaults = nav['defaults']['algorithms']
    fixed_bindings = {'mapping': 'prebuilt_map', 'localization': 'carrier'}
    algorithms = {}
    for role in ROLE_ORDER:
        if role in fixed_bindings:
            fixed = fixed_bindings[role]
            if role in supplied:
                resolved = _choice(supplied[role],
                                   _scenario_options('two_floor', role), role)
                if resolved != fixed:
                    raise TaskError(
                        'free navigation %s is fixed to %s (Gazebo simulation binding)' % (
                            role, fixed))
            algorithms[role] = fixed
        else:
            value = supplied.get(role, defaults[role])
            algorithms[role] = _choice(value, nav['algorithms'][role], role)
    bt_tree = _choice(body.get('bt_tree', nav['defaults']['bt_tree']),
                      nav['bt_trees'], 'bt_tree')
    visualize = _bool(body.get('visualize', nav['defaults']['visualize']), 'visualize')
    if 'patrol' in targets and not visualize:
        raise TaskError('多点巡航需启用可视化过程以跟踪进度')
    if scene.get('selfbuilt'):
        mapped_request = {
            'idempotency_key': key, 'scene': scene['id'], 'map_id': scene['map_id'],
            'map_version': scene.get('map_version', 1), 'world': scene.get('world') or '',
            'app': scene['app'], 'task': scene['task'], 'map_json': scene['map_json'],
            'initial_pose': initial_pose, **targets,
            'visualize': visualize,
            'roles': algorithms, 'bt_tree': bt_tree,
            'map_capture': scene.get('capture'),
            'task_id': 'free_nav_' + scene['id'],
            'task_label': '自由导航测试 / ' + scene['label'],
        }
        return {'flow': 'free', 'kind': 'mapped_app', 'test_type': 'navigation',
                'task_id': mapped_request['task_id'],
                'task_label': mapped_request['task_label'],
                'mapped_request': mapped_request}
    scenario_request = {
        'idempotency_key': key, 'scenario': 'two_floor', 'case': scene['base_case'],
        'algorithm': algorithms['global'], 'roles': algorithms,
        'bt_tree': bt_tree, 'mode': 'execute',
        'window_id': patrol.window_for(algorithms['global'], scene['base_case'],
                                       patrol.WINDOW_ID if 'patrol' in targets else TWO_FLOOR_WINDOWS[scene['base_case']]),
        'port': 11657, 'initial_pose': initial_pose, **targets,
        'visualize': visualize,
        'task_id': 'free_nav_' + scene['id'],
        'task_label': '自由导航测试 / ' + scene['label'],
        'task_kind': 'free_nav',
    }
    view_id = _default_navigation_view(root, scene.get('map_id'))
    if view_id:
        scenario_request['traversability_view'] = view_id
    _check_roles(scenario_request['scenario'], scenario_request['roles'])
    return {'flow': 'free', 'kind': 'scenario', 'test_type': 'navigation',
            'task_id': scenario_request['task_id'],
            'task_label': scenario_request['task_label'],
            'scenario_request': scenario_request}
