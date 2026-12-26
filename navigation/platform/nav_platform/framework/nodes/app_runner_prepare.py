#!/usr/bin/env python3
"""app_runner prepare module — façade split (M9); external imports unchanged."""
import argparse
import copy
import json
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
FRAMEWORK = HERE.parent
sys.path.insert(0, str(FRAMEWORK))
sys.path.insert(0, str((Path(__file__).resolve().parents[2] / 'contracts').resolve()))
sys.path.insert(0, str((Path(__file__).resolve().parents[2] / 'orchestrator').resolve()))  # 迁移期：编排器尚未迁入正式包
_PKG_SRC = Path(__file__).resolve().parents[2] / 'src'  # 源码树直跑；安装态由 dist-packages 提供
if _PKG_SRC.is_dir() and str(_PKG_SRC) not in sys.path:
    sys.path.insert(0, str(_PKG_SRC))
from nav_platform import resources  # noqa: E402
from nav_platform.assembly import app_config  # noqa: E402
from nav_platform.assembly import config  # noqa: E402
from nav_platform.assembly import graph as graph_mod  # noqa: E402
from nav_platform.assembly import render  # noqa: E402
from nav_platform.runtime import runtime  # noqa: E402
from nav_platform.assembly import execution  # noqa: E402
from nav_platform.orchestration import mission  # noqa: E402
from nav_platform.assembly import safety  # noqa: E402



def resolve_sim_launch(app, root=None):
    """Launch argv for a simulation carrier, declared by the app.

    The navigation platform never hard-codes a simulator package or path.  The
    app (owned by the simulation/scenario project) names its declaration; the
    platform only validates the world launch against that declaration.
    """
    root = Path(root or app_config.ROOT)
    declared = app.get('carrier', {}).get('simulation_declaration')
    if not declared:
        raise config.FrameworkError('E_EXEC_BACKEND', 'carrier.simulation_declaration is required')
    path = app_config._path(declared, root)
    if not path.is_file():
        raise config.FrameworkError('E_EXEC_BACKEND', 'simulation backend declaration missing: %s' % path)
    declaration, _ = config.load_yaml(path)
    if declaration.get('schema') != 'simulation_backends/v1':
        raise config.FrameworkError('E_EXEC_BACKEND', 'unknown simulation backend schema')
    backend = app.get('carrier', {}).get('backend')
    entry = declaration.get('backends', {}).get(backend)
    if not isinstance(entry, dict):
        raise config.FrameworkError('E_EXEC_BACKEND', 'undeclared simulation backend ' + repr(backend))
    world_launch = app['carrier'].get('world_launch')
    if world_launch:
        candidate = app_config._path(world_launch, root).resolve()
        allowed = [app_config._path(item, root).resolve()
                   for item in entry.get('world_launch_allowlist', [])]
        if candidate not in allowed:
            raise config.FrameworkError('E_EXEC_BACKEND', 'unknown simulation world launch')
        return {'argv': [str(candidate)], 'declared': True}
    default = entry.get('legacy_default')
    if not isinstance(default, dict) or not default.get('package') or not default.get('launch'):
        raise config.FrameworkError('E_EXEC_BACKEND', 'no declared world launch and no legacy default')
    return {'argv': [default['package'], default['launch']], 'declared': False}



CARRIER_COMPONENTS = {'gazebo': 'nav.fw.gazebo_carrier3d',
                      'kinematic': 'nav.fw.carrier3d',
                      'robot': 'nav.fw.carrier'}
_TREE_NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]*\.xml$')
ALGORITHM_COMPONENTS = {'support': 'nav.fw.global3d_topic',
                        'pct': 'nav.fw.global_pct'}
LOCAL_COMPONENTS = {'local_native': 'nav.fw.local_native',
                    'scan_planner': 'nav.fw.scan_local'}
TRAVERSABILITY_PARAM_NAMES = (
    'traversability_view_json', 'traversability_profile_json',
    'traversability_policy_json', 'traversability_scenario',
    'traversability_target', 'execution_domain', 'require_traversability_view',
    'require_live_terrain', 'live_observation_topic', 'live_snapshot_topic')
PCT_GLOBAL_PARAMS = {'map_topic', 'start_topic', 'goal_topic', 'path_topic',
                     'route_topic', 'status_topic', 'map_frame', 'budget',
                     'min_clearance_m', 'robot_radius_m', 'robot_height_m',
                     *TRAVERSABILITY_PARAM_NAMES}


def apply_graph_overrides(graph, root, bt_tree=None, algorithm=None, local=None):
    """Apply console-selected BT tree / global/local algorithm without editing fixtures."""
    root = Path(root)
    if bt_tree is not None:
        name = str(bt_tree)
        if not _TREE_NAME.match(name) or '..' in name:
            raise config.FrameworkError('E_EXEC_BT_TREE', 'invalid BT tree name')
        base = (root / 'navigation/platform/nav_bt/trees').resolve()
        path = (base / name).resolve()
        try:
            path.relative_to(base)
        except ValueError as error:
            raise config.FrameworkError('E_EXEC_BT_TREE', 'tree escapes trees directory') from error
        if not path.is_file():
            raise config.FrameworkError('E_EXEC_BT_TREE', 'BT tree not found: ' + name)
        trees = [inst for inst in graph['instances'].values()
                 if inst.get('component') == 'nav.fw.bt_console']
        if len(trees) != 1:
            raise config.FrameworkError('E_EXEC_BT_TREE', 'app graph has no single bt_console instance')
        trees[0]['params']['tree_file'] = str(path)
    if algorithm is not None:
        target = ALGORITHM_COMPONENTS.get(algorithm)
        if target is None:
            raise config.FrameworkError('E_EXEC_ALGORITHM', 'unknown global algorithm %r' % algorithm)
        globals_ = [inst for inst in graph['instances'].values()
                    if inst.get('id') == 'global'
                    or str(inst.get('component', '')).startswith('nav.fw.global')]
        if len(globals_) != 1:
            raise config.FrameworkError('E_EXEC_ALGORITHM', 'app graph has no single global planner instance')
        instance = globals_[0]
        if algorithm == 'pct':
            if instance.get('component') != target:
                instance['component'] = target
                instance['namespace'] = None
                params = {key: value for key, value in instance.get('params', {}).items()
                          if key in PCT_GLOBAL_PARAMS}
                defaults = {'map_topic': '/nav_support_map', 'route_topic': '/nav/local/route',
                            'path_topic': '/global_path', 'status_topic': '/global_path/status',
                            'goal_topic': '/nav/global/goal', 'start_topic': '/nav/global/start',
                            'map_frame': 'map'}
                for key, value in defaults.items():
                    params.setdefault(key, value)
                instance['params'] = params
        elif instance.get('component') != target:
            raise config.FrameworkError(
                'E_EXEC_ALGORITHM',
                'algorithm %s requires a matching graph fixture (current %s)' %
                (algorithm, instance.get('component')))
    if local is not None:
        target = LOCAL_COMPONENTS.get(local)
        if target is None:
            raise config.FrameworkError('E_EXEC_LOCAL', 'unknown local algorithm %r' % local)
        locals_ = [inst for inst in graph['instances'].values()
                   if inst.get('id') == 'local'
                   or str(inst.get('component', '')).startswith('nav.fw.local')]
        if len(locals_) != 1:
            raise config.FrameworkError('E_EXEC_LOCAL', 'app graph has no single local planner instance')
        instance = locals_[0]
        if local == 'scan_planner':
            if instance.get('component') != target:
                old = instance.get('params') or {}
                allowed = {'frame', 'map_topic', 'pose_topic', 'goal_topic', 'localization_topic',
                           'command_topic', 'twist_topic', 'trajectory_topic', 'status_topic',
                           'cancel_topic', 'cancel_ack_topic', 'cloud_topic',
                           *TRAVERSABILITY_PARAM_NAMES}
                instance['component'] = target
                instance.pop('config', None)
                instance['namespace'] = None
                instance['params'] = {key: value for key, value in old.items() if key in allowed}
        elif not str(instance.get('component', '')).startswith('nav.fw.local_native'):
            raise config.FrameworkError(
                'E_EXEC_LOCAL', 'local algorithm %s requires a matching graph fixture (current %s)' %
                (local, instance.get('component')))
    return graph


def bind_selfbuilt_planners(graph, map_entry, task):
    """Route through BT before a local planner can receive a motion reference."""
    instances = graph['instances']
    bt = instances['bt']['params']
    bt['goal_task_topic'] = '/nav/bt/goal_task'
    planner = instances['global']['params']
    planner['goal_task_topic'] = bt['goal_task_topic']
    local = instances['local']
    if local['component'] != 'nav.fw.local_native':
        return
    # A self-built map has no declared Lite3 capability view. The binding
    # identifies the existing Gazebo kinematic configuration used in this run.
    identity = {'robot_id': graph['robot_id'], 'capability_version': 'selfbuilt_gazebo_kinematic_v1'}
    bt.update(identity, map_id=map_entry['map_id'], map_version=int(map_entry['version']))
    planner.update(require_route_binding=True, route_validity_s=60.0)
    local['params'].update(identity, route_execution=True, route_min_goal_m=0.4)
    # The controller must satisfy the task tolerance before it latches arrival.
    local['params']['experimental_config/goal_tolerance_m'] = min(
        [0.20] + [float((goal.get('tolerance') or {}).get('position_m', 0.20))
                  for goal in mission.goals(task)])
    edges = graph['edges']
    if not any(edge['from'] == 'global.route' and edge['to'] == 'local.route' for edge in edges):
        edges.append({'from': 'global.route', 'to': 'local.route',
                      'feedback': False, 'policy': {}, 'index': len(edges)})


TRAVERSABILITY_PARAMS = ('traversability_view_json', 'traversability_profile_json',
                        'traversability_policy_json', 'traversability_scenario',
                        'traversability_target', 'execution_domain')


def _scan_envelope_from_view(view):
    """Derive two-cylinder SCAN footprint and body height from the profile bounds."""
    cap = view.get('capability') or {}
    limits = cap.get('limits') or {}
    footprint = limits.get('footprint') or {}
    height = float(limits.get('height_m') or 0.0)
    if footprint.get('type') == 'polygon':
        pts = [(float(p[0]), float(p[1])) for p in footprint.get('points') or []]
        half_x = max(abs(x) for x, _ in pts)
        half_y = max(abs(y) for _, y in pts)
    elif footprint.get('type') == 'circle':
        radius = float(footprint.get('radius_m') or 0.0)
        half_x = half_y = radius
    else:
        raise config.FrameworkError('E_TRAV_VIEW_INVALID', 'profile footprint missing')
    # Minimal two equal circles centered at +/- offset covering the bounding box.
    import math
    offset = half_x / 2.0
    radius = math.ceil(math.hypot(offset, half_y) * 100.0) / 100.0
    offset = math.ceil(offset * 100.0) / 100.0
    body_height = math.ceil(height * 100.0) / 100.0
    return {'double_cylinder_radius': radius, 'double_cylinder_offset': offset,
            'body_height': body_height}


def apply_traversability_view(graph, root, view_json, profile_json, policy_json,
                              scenario, target='x86_sim'):
    """Bind one exact traverse-assessment view to a simulation graph before launch.

    The view must match the graph's map file, target only x86 simulation, and the
    selected global/local components must be wired to consume it (fail-closed).
    """
    root = Path(root)
    if graph.get('execution_mode') != 'simulation':
        raise config.FrameworkError('E_TRAV_DOMAIN', 'traversability view is simulation-only')
    try:
        from navigation_traversability.map_v1 import load_preflight_view, verify_view_for_map, MapError
    except ModuleNotFoundError:
        for _p in Path(__file__).resolve().parents:
            _c = _p / 'navigation/traversability'
            _c2 = _p / 'navigation/algorithms/common/traversability'
            for cand in (_c2, _c):
                if cand.is_dir():
                    sys.path.insert(0, str(cand))
                    break
            if 'navigation_traversability' in sys.modules:
                break
        try:
            from navigation_traversability.map_v1 import load_preflight_view, verify_view_for_map, MapError
        except ModuleNotFoundError:
            _trav = next((_p / 'navigation/algorithms/common/traversability'
                          for _p in Path(__file__).resolve().parents
                          if (_p / 'navigation/algorithms').is_dir()), None)
            if _trav is not None:
                sys.path.insert(0, str(_trav))
            from navigation_traversability.map_v1 import load_preflight_view, verify_view_for_map, MapError
    if not view_json:
        raise config.FrameworkError('E_TRAV_VIEW_MISSING', 'traversability view path is required')
    try:
        view = load_preflight_view(view_json, profile_path=profile_json,
                                   policy_path=policy_json, scenario=scenario,
                                   execution_domain='simulation', target=target)
    except MapError as error:
        raise config.FrameworkError(error.code, str(error))
    instances = graph.get('instances') or {}
    map_inst = next((inst for inst in instances.values()
                     if inst.get('component') == 'nav.fw.map_file'), None)
    if map_inst is None:
        raise config.FrameworkError('E_TRAV_PREFLIGHT', 'graph has no map_file instance')
    map_value_path = map_inst.get('params', {}).get('map_json')
    if not map_value_path:
        raise config.FrameworkError('E_TRAV_PREFLIGHT', 'map_file has no map_json')
    map_path = app_config._path(map_value_path, root)
    try:
        mapping = json.loads(map_path.read_text(encoding='utf-8'))
        verify_view_for_map(view, mapping)
    except (OSError, ValueError, MapError) as error:
        raise config.FrameworkError(getattr(error, 'code', 'E_TRAV_MAP_MISMATCH'),
                                    str(error))
    globals_ = [inst for inst in instances.values()
                if inst.get('id') == 'global'
                or str(inst.get('component', '')).startswith('nav.fw.global')]
    locals_ = [inst for inst in instances.values()
               if inst.get('id') == 'local'
               or str(inst.get('component', '')).startswith('nav.fw.local')]
    if len(globals_) != 1 or len(locals_) != 1:
        raise config.FrameworkError('E_TRAV_PREFLIGHT', 'graph needs one global and one local instance')
    global_inst = globals_[0]
    if global_inst.get('component') not in (
            'nav.fw.global3d_topic', 'nav.fw.global_pct'):
        raise config.FrameworkError('E_TRAV_PREFLIGHT',
                                    'global component has no traversability view consumer')
    local = locals_[0]
    local_component = str(local.get('component', ''))
    is_native = local_component.startswith('nav.fw.local_native')
    is_scan = local_component == 'nav.fw.scan_local'
    if not (is_native or is_scan):
        raise config.FrameworkError('E_TRAV_PREFLIGHT', 'unsupported local consumer for view')
    local_params = local.get('params', {})
    cap = view.get('capability') or {}
    if is_native:
        if (local_params.get('robot_id') not in (None, cap.get('robot_id'))
                or local_params.get('capability_version') not in (
                    None, cap.get('capability_version'))):
            raise config.FrameworkError('E_TRAV_ROBOT_MISMATCH',
                                        'local node robot/capability identity differs from view')
        local_params['route_execution'] = True
        local_params['robot_id'] = cap.get('robot_id')
        local_params['capability_version'] = cap.get('capability_version')
        local_params.setdefault('route_min_goal_m', 0.4)
        edges = graph.setdefault('edges', [])
        if not any(str(edge.get('from', '')).endswith('.route')
                   and str(edge.get('to', '')).endswith('.route') for edge in edges):
            edges.append({'from': 'global.route', 'to': 'local.route',
                          'feedback': False, 'policy': {}, 'index': len(edges)})
    else:
        local_params.setdefault('map_topic', '/nav_support_map')
        envelope = _scan_envelope_from_view(view)
        local_params.update(envelope)
        edges = graph.setdefault('edges', [])
        if not any(str(edge.get('from', '')).endswith('.route')
                   and str(edge.get('to', '')).endswith('.route') for edge in edges):
            edges.append({'from': 'global.route', 'to': 'local.route',
                          'feedback': False, 'policy': {}, 'index': len(edges)})
    # Bind BT/planner identity to the same map and capability view for both
    # local_native and scan_local consumers so the BT emits reference-bound
    # goal tasks that global planners can turn into verified routes.
    source_map = ((view.get('source') or {}).get('support_map') or {})
    for inst in instances.values():
        if inst.get('component') == 'nav.fw.bt_console':
            bt_params = inst.setdefault('params', {})
            bt_params['robot_id'] = cap.get('robot_id')
            bt_params['capability_version'] = cap.get('capability_version')
            bt_params['map_id'] = source_map.get('map_id')
            bt_params['map_version'] = int(source_map.get('map_version') or 0)
            bt_params.setdefault('reference_type', 'path')
            if bt_params.get('goal_task_topic'):
                global_inst.setdefault('params', {})['goal_task_topic'] = bt_params['goal_task_topic']
            if bt_params.get('goal_meta_topic'):
                global_inst.setdefault('params', {})['goal_meta_from_bt'] = bt_params['goal_meta_topic']
    for inst in instances.values():
        if str(inst.get('component', '')).startswith('nav.fw.gait_guard'):
            params = inst.setdefault('params', {})
            params['strict_gate_source'] = True
            params['gate_source'] = 'contract'
    common = {
        'traversability_view_json': str(Path(view_json).resolve()),
        'traversability_profile_json': str(Path(profile_json).resolve()),
        'traversability_policy_json': str(Path(policy_json).resolve()),
        'traversability_scenario': scenario,
        'traversability_target': target,
        'execution_domain': 'simulation',
        'require_traversability_view': True,
        'require_live_terrain': True,
    }
    globals_[0].setdefault('params', {}).update(common)
    globals_[0]['params']['route_validity_s'] = 600.0
    local.setdefault('params', {}).update(common)
    for inst in instances.values():
        params = inst.get('params') or {}
        topic = params.get('live_observation_topic')
        if topic not in (None, '/nav/local/terrain_observation'):
            raise config.FrameworkError(
                'E_TRAV_PREFLIGHT',
                'live observation topic mismatch: runner publishes '
                '/nav/local/terrain_observation, graph requests %r' % (topic,))
        snapshot_topic = params.get('live_snapshot_topic')
        if snapshot_topic not in (None, '/nav/local/terrain_observation_snapshot'):
            raise config.FrameworkError(
                'E_TRAV_PREFLIGHT',
                'live snapshot topic mismatch: runner publishes '
                '/nav/local/terrain_observation_snapshot, graph requests %r'
                % (snapshot_topic,))
    return view


def resolve_carrier_mode(app, graph):
    """判定本装配用「内部载体」还是「外部物理载体」，不合法直接抛。

    - 内部：app.carrier.backend 决定必须存在哪个载体实例；
    - 外部（app.carrier.external: true，2026-12-04）：仿真域已经把物理载体起好并驱动，
      图里**不得**再有内部载体（否则两套载体＝双重控制），且图必须声明 external 端口面。
    返回 True 表示外部载体。
    """
    decl = app.get('carrier') or {}
    external = bool(decl.get('external'))
    carrier = graph['instances'].get('carrier')
    if external:
        if carrier is not None:
            raise config.FrameworkError(
                'E_EXEC_BACKEND',
                'external carrier declared but graph also contains an internal carrier')
        if not graph.get('external'):
            raise config.FrameworkError(
                'E_EXEC_BACKEND', 'external carrier requires the graph to declare external ports')
        return True
    expected = CARRIER_COMPONENTS.get(decl.get('backend'))
    if expected is None or carrier is None or carrier['component'] != expected:
        raise config.FrameworkError('E_EXEC_BACKEND', 'app backend and actual graph carrier disagree')
    return False

def layer1_fixture_inputs(app, graph, external, real):
    """Allow synthetic inputs only in the declared private kinematic fixture."""
    enabled = app.get('layer1_fixture_inputs', False)
    if enabled is False:
        return False
    ports = {item['to'] for item in graph['external'] if item['source'] == 'layer1_fixture'}
    if (enabled is not True or real or external or app.get('execution_mode') != 'simulation'
            or app['localization']['source'] != 'carrier'
            or graph['instances'].get('carrier', {}).get('component') != CARRIER_COMPONENTS['gazebo']
            or ports != {'local.obstacles', 'mux3d.hold'}):
        raise config.FrameworkError('E_EXEC_FIXTURE_INPUTS',
                                    'synthetic inputs require the private kinematic fixture')
    return True


def _prepare_app(app_path, real=False, with_gazebo=False, root=None, executable=True,
                 bt_tree=None, algorithm=None, local=None,
                 traversability_view=None, traversability_profile=None,
                 traversability_policy=None, traversability_scenario=None):
    """Read/resolve/check only. No environment, directory, process or ROS effects."""
    raw, _ = config.load_yaml(app_path)
    if executable:
        execution.validate_app_request(raw, execution.context(raw), real, with_gazebo)
    root = Path(root or app_config.ROOT)
    source = raw.get('localization', {}).get('source')
    selected_path = raw.get('localization', {}).get('graph') if source != 'carrier' else None
    selected_path = app_config._path(selected_path or raw.get('graph', ''), root)
    # catalog 先加载：role-only 的图要在**加载期**解析组件（否则 role 无法变成组件）。
    catalog = config.load_components(resources.fixtures_dir() / 'manifests')
    graph = config.load_graph(selected_path, catalog)
    if executable:
        resolved_context = execution.merge_context(raw, graph, real)
        execution.validate_app_request(raw, resolved_context, real, with_gazebo)
    else:
        app_context, graph_context = execution.context(raw), execution.context(graph)
        if app_context and graph_context and app_context != graph_context:
            raise config.FrameworkError('E_EXEC_CONTEXT', 'app and graph disagree')
        resolved_context = app_context or graph_context
    origin = 'declared' if resolved_context else 'unclassified'
    if executable and resolved_context is None:
        # The narrow legacy fallback is simulation only, and only positively
        # classified, robot-independent components may enter it.
        for instance in graph['instances'].values():
            component = catalog['components'].get(instance['component'])
            if component is None:
                raise config.FrameworkError('E_EXEC_COMPONENT', instance['component'])
            checked_instance = dict(instance)
            if checked_instance.get('config'):
                checked_instance['config'] = str(app_config._path(checked_instance['config'], selected_path.parent))
            execution.check_component(checked_instance, component, load_yaml=config.load_yaml)
        resolved_context = {'execution_mode': 'simulation', 'robot_id': 'generic_sim'}
        origin = 'legacy_sim'
    if resolved_context:
        graph.update(resolved_context)
    external = resolve_carrier_mode(raw, graph)
    fixture_inputs = layer1_fixture_inputs(raw, graph, external, real)
    if raw['carrier'].get('backend') == 'robot' and raw['carrier'].get('pose_source', 'tf') not in ('tf', 'topic'):
        raise config.FrameworkError('E_EXEC_BACKEND', 'unknown Lite3 pose source')
    sim_launch = (resolve_sim_launch(raw, root)
                  if raw.get('carrier', {}).get('backend') == 'gazebo' else None)
    resolved = app_config.load_app(app_path, root=root)
    task = resolved['task_resolved']
    start = tuple(float(v) for v in task['start']['xyz'])
    # Fill the graph BEFORE check/hash, including selector overrides.
    for instance in graph['instances'].values():
        instance['params'] = copy.deepcopy(instance['params'])
        if instance['id'] == 'map':
            instance['params'].update(map_json=str(resolved['map_path']), map_topic='/nav_support_map')
        if instance['id'] == 'carrier' and not external:
            instance['params'].update(start_x=start[0], start_y=start[1], start_z=start[2])
            if raw['carrier']['backend'] == 'gazebo':
                # app 层是载体物理参数入口：未声明时保留图里已经写好的值，不能用
                # 字面默认覆盖图配置（旧行为让图里的 snap_m/body_radius_m 静默空转）。
                instance['params'].update(
                    model_name=raw['carrier'].get('model_name',
                                                  instance['params'].get('model_name', 'app_carrier')),
                    center_z=raw['carrier'].get('center_z', instance['params'].get('center_z', .1)),
                    snap_m=raw['carrier'].get('snap_m', instance['params'].get('snap_m', .03)),
                    body_radius_m=raw['carrier'].get(
                        'body_radius_m', instance['params'].get('body_radius_m', 0.)),
                    spawn=True)
            if raw['carrier']['backend'] == 'robot':
                for key, default in (('pose_source', 'tf'), ('map_frame', 'map'),
                                     ('base_frame', 'base_link'), ('input_pose_topic', '/odom'),
                                     ('rate_hz', 20.0), ('stale_s', .5)):
                    instance['params'][key] = raw['carrier'].get(key, default)
        if instance['id'] == 'loc':
            instance['params']['source'] = raw['localization']['source']
        if instance['component'] == 'nav.fw.bt_console' and instance['params'].get('tree_file'):
            instance['params']['tree_file'] = str(app_config._path(instance['params']['tree_file'], root))
    apply_graph_overrides(graph, root, bt_tree=bt_tree, algorithm=algorithm, local=local)
    if fixture_inputs and resolved['map_entry'].get('selfbuilt') and not traversability_view:
        bind_selfbuilt_planners(graph, resolved['map_entry'], task)
    view_meta = None
    if traversability_view:
        if real:
            raise config.FrameworkError('E_TRAV_DOMAIN', 'traversability view is simulation-only')
        if not fixture_inputs:
            raise config.FrameworkError(
                'E_TRAV_PREFLIGHT',
                'traversability view requires layer1 fixture live observation producer')
        profile_p = traversability_profile or str(
            root / 'navigation/platform/nav_platform/configs/robot/lite3_robot_v2.json')
        policy_p = traversability_policy or str(
            root / 'navigation/platform/nav_platform/configs/robot/lite3_x86_sim_policy.json')
        scenario = traversability_scenario or str(
            resolved['map_entry'].get('map_id') or '')
        loaded_view = apply_traversability_view(
            graph, root, str(traversability_view), profile_p, policy_p, scenario)
        view_meta = {
            'view_id': loaded_view.get('view_id'),
            'content_sha256': loaded_view.get('content_sha256'),
            'artifact_sha256': loaded_view.get('artifact_sha256'),
            'execution_domain': loaded_view.get('execution_domain'),
            'scenario': scenario,
            'profile_sha256': (loaded_view.get('capability') or {}).get('profile_sha256'),
            'policy_sha256': (loaded_view.get('capability') or {}).get('policy_sha256'),
        }
    report = graph_mod.check(graph, catalog)
    plan = render.render_plan(graph, catalog, report)
    plan['execution_origin'] = origin if origin != 'unclassified' else report['execution_origin']
    if executable:
        execution.check_plan(plan, catalog, config.load_yaml)
    safety_report = safety.check_plan(plan, catalog)
    if fixture_inputs and safety_report['command_owner'] != 'mux3d':
        # 第一层 Safety 夹具：候选流仍由 mux3d 收口，但 /cmd_vel 最终写者是
        # safety_core；只有 app 显式声明 safety_fixture_inputs 且图里确有 safety
        # 实例时才允许，不能把它变成任意 command_owner 的放行口。
        safety_fixture = (raw.get('safety_fixture_inputs') is True
                          and safety_report['command_owner'] == 'safety'
                          and graph['instances'].get('safety', {}).get('component')
                          == 'nav.fw.safety_core')
        if not safety_fixture:
            raise config.FrameworkError('E_EXEC_FIXTURE_INPUTS',
                                        'fixture control topics must terminate at its own mux')
    if view_meta is not None:
        plan['traversability_view'] = view_meta
    return {'resolved': resolved, 'catalog': catalog, 'graph': graph, 'report': report,
            'plan': plan, 'sim_launch': sim_launch, 'layer1_fixture_inputs': fixture_inputs}


def prepare_execution(app_path, real=False, with_gazebo=False, root=None,
                      bt_tree=None, algorithm=None, local=None,
                      traversability_view=None, traversability_profile=None,
                      traversability_policy=None, traversability_scenario=None):
    return _prepare_app(app_path, real, with_gazebo, root, executable=True,
                        bt_tree=bt_tree, algorithm=algorithm, local=local,
                        traversability_view=traversability_view,
                        traversability_profile=traversability_profile,
                        traversability_policy=traversability_policy,
                        traversability_scenario=traversability_scenario)


def dry_run(app_path, bt_tree=None, algorithm=None, local=None,
            traversability_view=None, traversability_profile=None,
            traversability_policy=None, traversability_scenario=None):
    prepared = _prepare_app(app_path, executable=False, bt_tree=bt_tree, algorithm=algorithm,
                            local=local, traversability_view=traversability_view,
                            traversability_profile=traversability_profile,
                            traversability_policy=traversability_policy,
                            traversability_scenario=traversability_scenario)
    resolved, report, plan = (prepared[key] for key in ('resolved', 'report', 'plan'))
    return {
        'scope': 'navigation_app_resolution', 'ok': True,
        'app': str(resolved['app_path']), 'app_name': resolved['app']['name'],
        'map': {'entry': resolved['map_entry'], 'path': str(resolved['map_path']),
                'sha256': resolved['map_sha256']},
        'task_resolved': resolved['task_resolved'],
        'graph': {'path': str(resolved['graph_path']), 'digest': report['digest'],
                  'startup_order': report['startup_order'],
                  'command_writers': report['command_writers']},
        'execution': execution.context(plan), 'execution_origin': plan['execution_origin'],
        'plan': plan,
    }

