#!/usr/bin/env python3
"""Plan/check a complete two-floor scene; all navigation runs use BT orchestration."""
import argparse
import csv
import json
import math
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'navigation' / 'maps' / 'nav_maps'))
SIM_ROOT = ROOT / 'subprojects' / 'simulation' / 'ws'
SCENE = SIM_ROOT / 'src/gazebo_sim/scenarios/two_floor_nav'
sys.path.insert(0, str(SCENE))
import scene
import validation


def parse_pose(text):
    if text is None:
        return None
    parts = str(text).split(',')
    if len(parts) != 4:
        raise ValueError('pose must be x,y,z,yaw')
    values = tuple(float(part) for part in parts)
    if not all(math.isfinite(value) for value in values):
        raise ValueError('pose coordinates must be finite')
    return values


def validate_window(root, window_id, case):
    """Check the original receipt, never create or modify a registration."""
    if not window_id:
        raise ValueError('--execute requires a registered --window-id')
    root = Path(root).resolve()
    receipt = root / 'scripts/verify/_window_receipt.tsv'
    with receipt.open(encoding='utf-8', newline='') as stream:
        rows = [row for row in csv.reader(stream, delimiter='\t')
                if row and not row[0].lstrip().startswith('#') and row[0] == window_id]
    if len(rows) != 1 or len(rows[0]) != 4:
        raise ValueError('window ID must match exactly one four-column receipt')
    row = rows[0]
    if row[2] != 'sim':
        raise ValueError('window is not a simulation registration')
    declared = Path(row[1])
    if declared.is_absolute() or '..' in declared.parts:
        raise ValueError('window directory must be relative without escape')
    directory = (root / declared).resolve()
    try:
        directory.relative_to(root)
    except ValueError as error:
        raise ValueError('window directory resolves outside repository') from error
    if not directory.is_dir():
        raise ValueError('registered window directory does not exist')
    if not re.search(r'\btwo_floor_nav\b', row[3]) or not re.search(r'\bcase=' + re.escape(case) + r'(?:\s|$)', row[3]):
        raise ValueError('window receipt must name two_floor_nav and the selected case')
    if not re.search(r'\borchestrator=bt\b', row[3]):
        raise ValueError('window receipt must name orchestrator=bt')
    return {'id': window_id, 'directory': str(declared), 'kind': row[2], 'content': row[3]}


def ports_idle(port):
    if type(port) is not int or not 1024 <= port <= 65534 or port in (11310, 11311, 11312):
        raise ValueError('invalid/production ROS master port')
    for selected in (port, port + 1):
        with socket.socket() as probe:
            probe.settimeout(.2)
            if probe.connect_ex(('127.0.0.1', selected)) == 0:
                raise ValueError('requested port already has a listener: ' + str(selected))


def app_path_for(case):
    path = SCENE / 'apps' / (case + '_bt.yaml')
    if not path.is_file():
        raise ValueError('BT app config missing: ' + str(path))
    return path


BT_TREES = ('navigate_with_planner.xml',)


def validate_bt_tree(bt_tree):
    if bt_tree is None:
        return None
    name = str(bt_tree)
    if name not in BT_TREES:
        raise ValueError('unsupported --bt-tree: %s (only %s)' % (name, ', '.join(BT_TREES)))
    base = (ROOT / 'navigation/platform/nav_bt/trees').resolve()
    path = (base / name).resolve()
    try:
        path.relative_to(base)
    except ValueError as error:
        raise ValueError('--bt-tree escapes trees directory') from error
    if not path.is_file():
        raise ValueError('--bt-tree not found: ' + name)
    return name


def _abs_repo_path(value):
    path = Path(str(value))
    return path if path.is_absolute() else (ROOT / path).resolve()


def _goal_surface(case, z_value):
    map_value = scene.scene_map()
    matches = [item for item in map_value.get('surfaces', [])
               if abs(float(item['z_reference']) - float(z_value)) <= 0.06]
    if not matches:
        raise ValueError('goal z must match a scene support surface')
    preferred = [item for item in matches if item['surface_id'] in ('ground_floor', 'upper_floor')]
    return (preferred or matches)[0]['surface_id']


def _custom_task(case, initial_pose, goal_pose):
    task = scene.task(case)
    if initial_pose is not None:
        task['start'] = {'xyz': [initial_pose[0], initial_pose[1], initial_pose[2]],
                         'yaw': initial_pose[3]}
    if goal_pose is not None:
        task['goal']['xyz'] = [goal_pose[0], goal_pose[1], goal_pose[2]]
        task['goal']['yaw'] = goal_pose[3]
        task['goal']['surface_hint'] = _goal_surface(case, goal_pose[2])
        task['goal']['surface_disambiguation'] = 'explicit_hint'
        task['task_id'] = 'two_floor_' + case + '_custom'
    return task


def _write_custom_inputs(case, task, directory):
    directory = Path(directory)
    if not directory.is_dir():
        raise ValueError('custom input directory must already exist')
    task_path = directory / 'task.json'
    app_path = directory / 'app.yaml'
    if any(path.exists() or path.is_symlink() for path in (task_path, app_path)):
        raise ValueError('custom input files must be new; preserve previous evidence')
    task_path.write_text(json.dumps(task, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    app = json.loads(app_path_for(case).read_text(encoding='utf-8'))
    for key in ('graph', 'map_registry'):
        if key in app:
            app[key] = str(_abs_repo_path(app[key]))
    app['task'] = str(task_path.resolve())
    carrier = app.get('carrier') or {}
    for key in ('model_path', 'world', 'world_launch', 'simulation_declaration'):
        if key in carrier:
            carrier[key] = str(_abs_repo_path(carrier[key]))
    app['carrier'] = carrier
    app['name'] = app.get('name', 'two_floor_' + case + '_bt')
    app_path.write_text(json.dumps(app, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    scene.acl(task_path)
    scene.acl(app_path)
    return app_path


def input_kind(app_path, initial_pose, goal_pose):
    """Classify explicit-app and pose-override inputs without conflating them."""
    external_app = app_path is not None
    pose_override = initial_pose is not None or goal_pose is not None
    if external_app and pose_override:
        raise ValueError('--app-path cannot be combined with --initial-pose/--goal-pose')
    return external_app or pose_override, pose_override, external_app


def plan_case(case, algorithm='support', bt_tree=None, initial_pose=None, goal_pose=None,
              app_path=None, local='scan_planner', traversability_view=None,
              traversability_profile=None, traversability_policy=None,
              traversability_scenario=None):
    different = scene.check_artifacts()
    if different:
        raise ValueError('scene artifacts differ from source: ' + ', '.join(different))
    if algorithm not in ('support', 'pct'):
        raise ValueError('unsupported global algorithm: ' + str(algorithm))
    if local not in ('scan_planner',):
        raise ValueError('unsupported local algorithm: ' + str(local))
    bt_tree = validate_bt_tree(bt_tree)
    custom, _pose_override, _external_app = input_kind(
        app_path, initial_pose, goal_pose)
    temp = None
    if custom and app_path is None:
        temp = tempfile.TemporaryDirectory(prefix='two-floor-inputs-')
        task_obj = _custom_task(case, initial_pose, goal_pose)
        app_path = _write_custom_inputs(case, task_obj, temp.name)
    elif app_path is None:
        app_path = app_path_for(case)
    elif not Path(app_path).is_file():
        raise ValueError('custom app config missing: ' + str(app_path))
    sys.path.insert(0, str(scene.PLATFORM / 'framework'))
    sys.path.insert(0, str(scene.PLATFORM / 'framework' / 'nodes'))
    from nodes import app_runner
    import support_planner
    try:
        prepared = app_runner.prepare_execution(
            Path(app_path), with_gazebo=True, algorithm=algorithm, bt_tree=bt_tree,
            local=local, traversability_view=traversability_view,
            traversability_profile=traversability_profile,
            traversability_policy=traversability_policy,
            traversability_scenario=traversability_scenario)
    finally:
        if temp is not None:
            temp.cleanup()
    task = prepared['resolved']['task_resolved']
    map_value = prepared['resolved']['map_value']
    instances = prepared['graph'].get('instances') or {}
    global_node = next((item for item in instances.values() if item.get('id') == 'global'), {})
    local_node = next((item for item in instances.values() if item.get('id') == 'local'), {})
    route_edge = any(str(edge.get('from', '')).endswith('.route')
                     and str(edge.get('to', '')).endswith('.route')
                     for edge in prepared['graph'].get('edges') or [])
    route_delivery = bool(
        (global_node.get('params') or {}).get('require_route_binding') is True
        or (local_node.get('params') or {}).get('route_execution') is True
        or prepared['plan'].get('traversability_view'))
    if route_delivery and not route_edge:
        raise ValueError('route delivery is configured without a global.route -> local.route edge')
    result = {'ok': True, 'scope': 'offline configuration/global planning only; no ROS or Gazebo started',
              'case': case, 'app': str(app_path), 'map_sha256': prepared['resolved']['map_sha256'],
              'execution_mode': prepared['plan']['execution_mode'], 'robot_id': prepared['plan']['robot_id'],
              'algorithm': algorithm, 'local': local, 'bt_tree': bt_tree,
              'custom': custom,
              'initial_pose': list(initial_pose) if initial_pose is not None else None,
              'goal_pose': list(goal_pose) if goal_pose is not None else None,
              'task': task, 'four_foot_physics': 'NOT_TESTED',
              'route_execution': route_delivery,
              'global_route_delivery': (
                  'configured: global route binding and local route execution consume the route; runtime trace validation required'
                  if route_delivery else 'not configured: local route execution is disabled')}
    planner_error = None
    if algorithm == 'pct':
        sys.path.insert(0, str(ROOT / 'navigation/algorithms/planning/global/3d/pct'))
        import pct_planner as support_planner
    planner_error = support_planner.PlannerError
    view_value = None
    view_meta = prepared['plan'].get('traversability_view')
    if traversability_view:
        sys.path.insert(0, str(ROOT / 'navigation/algorithms/common/traversability'))
    try:
        if view_meta is not None:
            sys.path.insert(0, str(ROOT / 'navigation/algorithms/common/traversability'))
            from navigation_traversability.map_v1 import load_view, verify_view_for_map
            scenario = traversability_scenario or str(prepared['resolved']['map_entry'].get('map_id') or '')
            profile_p = traversability_profile or str(
                ROOT / 'navigation/platform/nav_platform/configs/robot/lite3_robot_v2.json')
            policy_p = traversability_policy or str(
                ROOT / 'navigation/platform/nav_platform/configs/robot/lite3_x86_sim_policy.json')
            view_value = load_view(traversability_view, profile_path=profile_p,
                                   policy_path=policy_p, scenario=scenario)
            verify_view_for_map(view_value, map_value)
        goals = task.get('goals') or [task['goal']]
        routes = []
        route_start = task['start']['xyz']
        for goal in goals:
            route = support_planner.plan(map_value, route_start, goal['xyz'], budget=50000,
                        robot_radius_m=scene.RADIUS + scene.CLEARANCE, robot_height_m=scene.HEIGHT,
                        min_clearance_m=scene.HEIGHT + scene.CLEARANCE,
                        traversability_map=view_value)
            routes.append(route)
            route_start = goal['xyz']
        result['global_route'] = routes[0]
        result['global_routes'] = routes
    except planner_error:
        raise
    if view_meta is not None:
        result['traversability_view'] = view_meta
    return result


def _preflight_env():
    """Alias root for the preflight only; the run keeps the canonical workspace.

    rospack must see /home/ros1-slam for item [4], but rosrun finds duplicate
    executables when both repo aliases sit in ROS_PACKAGE_PATH.  Keep the alias
    override local to the preflight subprocess.
    """
    env = dict(os.environ)
    alias = os.environ.get('FORMAL_ALIAS_ROOT')
    if alias:
        env['ROS_PACKAGE_PATH'] = alias + '/ws/src:/opt/ros/noetic/share'
        env['ISO_ALLOW'] = alias + ':/opt/ros1-slam:/opt/ros/noetic:/usr:/opt/3rdparty:/etc'
    return env


def execute_case(case, output, port=11657, timeout_s=None, gui=False, interactive=False,
                 rviz=False, window_id=None, algorithm='support', bt_tree=None,
                 initial_pose=None, goal_pose=None, local='scan_planner',
                 traversability_view=None, traversability_profile=None,
                 traversability_policy=None, traversability_scenario=None,
                 app_path=None, observe=False, crossing=False, disconnect_bt=False):
    # All fail-closed checks precede process creation; plan is allowed anywhere.
    output = Path(output).absolute()
    if not output.parent.is_dir():
        raise ValueError('output parent directory must already exist')
    custom, pose_override, external_app = input_kind(app_path, initial_pose, goal_pose)
    paths = {'summary': output, 'app': output.with_suffix('.app.json'),
             'trace': output.with_suffix('.trace.json'), 'preflight': output.with_suffix('.preflight.log')}
    if (crossing or disconnect_bt) and not observe:
        raise ValueError('fault injection requires observation')
    if observe:
        if interactive or rviz:
            raise ValueError('observation requires a bounded run')
        for name in ('events.jsonl', 'projection.json'):
            paths[name] = output.parent / name
    input_dir = None
    if pose_override:
        input_dir = output.parent / (output.name + '.inputs')
        paths['input_task'] = input_dir / 'task.json'
        paths['input_app'] = input_dir / 'app.yaml'
    if len(set(paths.values())) != len(paths) or any(p.exists() or p.is_symlink() for p in paths.values()):
        raise ValueError('output files must be new, distinct paths; preserve previous evidence')
    receipt = validate_window(ROOT, window_id, case)
    ports_idle(port)
    for name in ('roscore', 'roslaunch', 'gzserver'):
        if shutil.which(name) is None:
            raise ValueError('prepared x86 ROS1/Gazebo environment missing: ' + name)
    timeout_s = 180. if timeout_s is None else timeout_s
    if isinstance(timeout_s, bool) or not math.isfinite(timeout_s) or timeout_s <= 0:
        raise ValueError('timeout must be positive finite seconds')
    preflight = ROOT / 'scripts/verify/nav_window_preflight.sh'
    checked = subprocess.run(['bash', str(preflight)], cwd=ROOT, text=True, env=_preflight_env(),
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
    paths['preflight'].write_text(checked.stdout, encoding='utf-8'); scene.acl(paths['preflight'])
    if checked.returncode:
        raise ValueError('original v8 preflight refused: rc=%d; see %s' % (checked.returncode, paths['preflight']))
    # Recheck after the preflight to reject a new competing listener.
    ports_idle(port)
    if input_dir is not None:
        if input_dir.exists() or input_dir.is_symlink():
            raise ValueError('output inputs directory exists; preserve previous evidence')
        input_dir.mkdir(parents=True)
        task_obj = _custom_task(case, initial_pose, goal_pose)
        app_path = _write_custom_inputs(case, task_obj, input_dir)
    elif app_path is None:
        app_path = app_path_for(case)
    elif not Path(app_path).is_file():
        raise ValueError('custom app config missing: ' + str(app_path))
    # Pose overrides, when requested, are already materialized into the input
    # app/task above; the app path must never be overwritten by plan_case.
    # The preview and the live process must select the same engine, even
    # if the external CUDA mount is absent. Fail before starting Gazebo.
    if algorithm == 'pct':
        os.environ.setdefault('NAV_PCT_ENGINE', 'native')
    plan = plan_case(case, algorithm, bt_tree, initial_pose=None, goal_pose=None,
                     app_path=app_path, local=local,
                     traversability_view=traversability_view,
                     traversability_profile=traversability_profile,
                     traversability_policy=traversability_policy,
                     traversability_scenario=traversability_scenario)
    runner = (ROOT / 'targets/gazebo/operations/online.py' if observe else
              scene.PLATFORM / 'framework/nodes/app_runner.py')
    command = [sys.executable, str(runner),
               '--app', str(app_path), '--execute',
               '--out', str(paths['app']), '--trace-out', str(paths['trace']),
               '--port', str(port), '--timeout-s', str(timeout_s)]
    if crossing:
        command.append('--crossing')
    if disconnect_bt:
        command.append('--disconnect-bt')
    command += ['--algorithm', algorithm]
    command += ['--local', local]
    if bt_tree:
        command += ['--bt-tree', bt_tree]
    if gui:
        command.append('--gui')
    if interactive:
        command.append('--interactive')
    if rviz:
        command.append('--rviz')
    for option, value in (
            ('--traversability-view', traversability_view),
            ('--traversability-profile', traversability_profile),
            ('--traversability-policy', traversability_policy),
            ('--traversability-scenario', traversability_scenario)):
        if value:
            command += [option, str(value)]
    process = subprocess.Popen(command, cwd=ROOT, start_new_session=True)
    try:
        app_rc = process.wait()
    except KeyboardInterrupt:
        import signal
        os.killpg(process.pid, signal.SIGINT)
        app_rc = process.wait(timeout=90)
    for key in ('app', 'trace'):
        if paths[key].is_file():
            scene.acl(paths[key])
    app_result = json.loads(paths['app'].read_text(encoding='utf-8'))
    trace = json.loads(paths['trace'].read_text(encoding='utf-8'))
    result = {'schema': 'two_floor_run/v1', 'case': case, 'window': receipt, 'ok': False,
              'preflight_rc': checked.returncode, 'app_rc': app_rc,
              'files': {key: str(value) for key, value in paths.items()},
              'offline_plan': {'map_sha256': plan['map_sha256'], 'task': plan['task']}}
    if algorithm == 'pct':
        result['offline_plan']['tomograms'] = [r['tomogram'] for r in plan['global_routes']]
    try:
        if app_rc != 0:
            raise validation.ValidationError('unexpected app subprocess return code: ' + str(app_rc))
        view = None
        if traversability_view:
            from navigation_traversability.map_v1 import load_view
            view = load_view(traversability_view)
            if view['content_sha256'] != plan['traversability_view']['content_sha256']:
                raise validation.ValidationError('traversability view changed during run')
            result['offline_plan']['traversability_view'] = plan['traversability_view']
        result['validation'] = validation.validate_trace(
            trace, case, app_result, interactive or rviz, task=plan.get('task'), custom=custom,
            traversability_view=view, route_identity=plan.get('route_execution') is True)
        result['ok'] = result['validation']['ok']
    except (validation.ValidationError, KeyError, TypeError, ValueError) as error:
        result['validation_error'] = str(error)
    output.write_bytes(scene.json_bytes(result)); scene.acl(output)
    return result


def _normalize_pose_argv(argv):
    out = []
    index = 0
    while index < len(argv):
        item = argv[index]
        if item in ('--initial-pose', '--goal-pose') and index + 1 < len(argv):
            out.append(item + '=' + argv[index + 1])
            index += 2
            continue
        out.append(item)
        index += 1
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    faults = parser.add_mutually_exclusive_group()
    faults.add_argument('--disconnect-bt', action='store_true', help='exercise loss of the BT observer link')
    faults.add_argument('--crossing', action='store_true', help='exercise a crossing obstacle on upper -X travel')
    parser.add_argument('--observe', action='store_true', help='record native Gazebo BT events')
    parser.add_argument('--case', choices=scene.CASES, default='upstairs')
    parser.add_argument('--execute', action='store_true', help='requires registered window, prepared x86 env and original preflight rc0')
    parser.add_argument('--out', type=Path)
    parser.add_argument('--port', type=int, default=11657)
    parser.add_argument('--timeout-s', type=float)
    parser.add_argument('--window-id')
    parser.add_argument('--algorithm', choices=('support', 'pct'), default='support')
    parser.add_argument('--local', choices=('scan_planner',), default='scan_planner')
    parser.add_argument('--traversability-view', default=None)
    parser.add_argument('--traversability-profile', default=None)
    parser.add_argument('--traversability-policy', default=None)
    parser.add_argument('--traversability-scenario', default=None)
    parser.add_argument('--bt-tree', help='optional BT tree file name under nav_bt/trees')
    parser.add_argument('--initial-pose', metavar='x,y,z,yaw', help='initial localization/start pose override')
    parser.add_argument('--goal-pose', metavar='x,y,z,yaw', help='free-scenario goal pose override')
    parser.add_argument('--app-path', type=Path, help='use a generated map/task application config')
    parser.add_argument('--gui', action='store_true')
    parser.add_argument('--interactive', action='store_true')
    parser.add_argument('--rviz', action='store_true', help='implies interactive')
    args = parser.parse_args(_normalize_pose_argv(sys.argv[1:]))
    try:
        initial_pose = parse_pose(args.initial_pose)
        goal_pose = parse_pose(args.goal_pose)
        if args.execute:
            if args.out is None:
                raise ValueError('--execute requires a new --out path')
            result = execute_case(args.case, args.out, args.port, args.timeout_s, args.gui,
                                  args.interactive, args.rviz, args.window_id,
                                  args.algorithm, args.bt_tree, initial_pose, goal_pose,
                                  local=args.local,
                                  traversability_view=args.traversability_view,
                                  traversability_profile=args.traversability_profile,
                                  traversability_policy=args.traversability_policy,
                                  traversability_scenario=args.traversability_scenario,
                                  app_path=args.app_path, observe=args.observe, crossing=args.crossing,
                                  disconnect_bt=args.disconnect_bt)
        else:
            if args.crossing or args.disconnect_bt or args.observe or args.gui or args.interactive or args.rviz or args.window_id or args.timeout_s is not None:
                raise ValueError('runtime options require --execute')
            result = plan_case(args.case, args.algorithm, args.bt_tree, initial_pose, goal_pose,
                               app_path=args.app_path,
                               local=args.local,
                               traversability_view=args.traversability_view,
                               traversability_profile=args.traversability_profile,
                               traversability_policy=args.traversability_policy,
                               traversability_scenario=args.traversability_scenario)
            if args.out:
                if args.out.exists() or args.out.is_symlink(): raise ValueError('output already exists')
                args.out.write_bytes(scene.json_bytes(result)); scene.acl(args.out)
        print(json.dumps({'ok': result['ok'], 'case': args.case, 'scope': result.get('scope', 'observed Gazebo run'),
                          'expected_refusal': result.get('expected_refusal'),
                          'validation_error': result.get('validation_error'),
                          'output': str(args.out) if args.out else None}, ensure_ascii=False))
        return 0 if result['ok'] else 6
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as error:
        sys.stderr.write('ERROR: %s\n' % error)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
