"""Whitelisted scenario dispatch catalog and command builder (no ROS/shell eval)."""
from __future__ import annotations

import json
import math
import os
import re
import shlex
import sys
from pathlib import Path

import algorithm_catalog
import paths
import scenario_adapters

SCHEMA = 'console_scenarios/v1'
ROLE_ORDER = algorithm_catalog.ROLE_ORDER
_NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]*$')
_TREE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]*\.xml$')
_RUN_ID = re.compile(r'^run-[A-Za-z0-9-]{8,64}$')
_WINDOW = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$')
_RESERVED_PORTS = {11310, 11311, 11312}
_VIEW_ID = re.compile(r'^tm-[0-9a-f]{16}$')
_PROFILE_REL = 'navigation/platform/nav_platform/configs/robot/lite3_robot_v2.json'
_POLICY_REL = 'navigation/platform/nav_platform/configs/robot/lite3_x86_sim_policy.json'


def _pose(value, label):
    if value is None:
        return None
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        raise ScenarioError('%s must be [x,y,z,yaw]' % label)
    out = []
    for item in value:
        if isinstance(item, bool) or not isinstance(item, (int, float)) or not math.isfinite(item):
            raise ScenarioError('%s must contain finite numbers' % label)
        out.append(float(item))
    return out


class ScenarioError(ValueError):
    """Invalid scenario catalog entry or dispatch request."""


def _catalog_path(root=None):
    root = Path(root or paths.REPO_ROOT)
    return root / 'subprojects/console/console/scenarios.json'


def _relative_file(root, value, label):
    if not isinstance(value, str) or not value or value.startswith('/') or '..' in Path(value).parts:
        raise ScenarioError('%s must be a relative repository path' % label)
    path = (root / value).resolve()
    try:
        path.relative_to(root.resolve())
    except ValueError as error:
        raise ScenarioError('%s escapes repository' % label) from error
    if not path.is_file():
        raise ScenarioError('%s missing: %s' % (label, value))
    return path


def load_catalog(root=None):
    root = Path(root or paths.REPO_ROOT)
    try:
        data = json.loads(_catalog_path(root).read_text(encoding='utf-8'))
    except (OSError, ValueError) as error:
        raise ScenarioError('scenario catalog unreadable: %s' % error) from error
    if not isinstance(data, dict) or data.get('schema') != SCHEMA:
        raise ScenarioError('scenario catalog schema mismatch')
    items = data.get('scenarios')
    if not isinstance(items, list) or not items:
        raise ScenarioError('scenario catalog is empty')
    seen = set()
    for item in items:
        if not isinstance(item, dict) or not _NAME.match(str(item.get('id', ''))):
            raise ScenarioError('invalid scenario id')
        if item['id'] in seen:
            raise ScenarioError('duplicate scenario id: ' + item['id'])
        seen.add(item['id'])
        if not item.get('label') or not item.get('description'):
            raise ScenarioError('scenario %s missing label/description' % item['id'])
        if not _NAME.match(str(item.get('container', ''))):
            raise ScenarioError('scenario %s invalid container' % item['id'])
        _relative_file(root, item.get('runner'), 'scenario %s runner' % item['id'])
        for key in ('cases', 'algorithms', 'bt_trees', 'modes'):
            if not isinstance(item.get(key), list) or not item[key]:
                raise ScenarioError('scenario %s missing %s' % (item['id'], key))
        case_ids = set()
        for case in item['cases']:
            if (not isinstance(case, dict) or not _NAME.match(str(case.get('id', '')))
                    or not case.get('label')):
                raise ScenarioError('scenario %s invalid case' % item['id'])
            if case['id'] in case_ids:
                raise ScenarioError('scenario %s duplicate case' % item['id'])
            case_ids.add(case['id'])
        if 'orchestrators' in item or any('orchestrators' in case for case in item['cases']):
            raise ScenarioError('scenario %s orchestrators removed (BT-only)' % item['id'])
        if not set(item['modes']) <= {'plan', 'execute'}:
            raise ScenarioError('scenario %s invalid mode' % item['id'])
        for alg in item['algorithms']:
            if (not isinstance(alg, dict) or not _NAME.match(str(alg.get('id', '')))
                    or not alg.get('label')):
                raise ScenarioError('scenario %s invalid algorithm' % item['id'])
            if 'graph' in alg:
                _relative_file(root, alg['graph'], 'scenario %s graph' % item['id'])
        defaults = item.get('default_roles')
        if defaults is not None:
            if not isinstance(defaults, dict) or not set(defaults) <= set(ROLE_ORDER):
                raise ScenarioError('scenario %s invalid default_roles' % item['id'])
            for role, value in defaults.items():
                if not isinstance(value, str) or value not in algorithm_catalog.ids(role, root):
                    raise ScenarioError('scenario %s invalid default role %s/%s'
                                        % (item['id'], role, value))
        item['roles'] = algorithm_catalog.catalog(root)
        item['traversability_view'] = scenario_adapters.view_spec(item['id'])
        trees_base = (root / 'navigation/platform/nav_bt/trees').resolve()
        for tree in item['bt_trees']:
            if not _TREE.match(str(tree)) or '..' in str(tree):
                raise ScenarioError('scenario %s invalid BT tree name' % item['id'])
            path = (trees_base / tree).resolve()
            try:
                path.relative_to(trees_base)
            except ValueError as error:
                raise ScenarioError('scenario %s tree escapes' % item['id']) from error
            if not path.is_file():
                raise ScenarioError('scenario %s tree missing: %s' % (item['id'], tree))
    return data


def registered_windows(root=None):
    root = Path(root or paths.REPO_ROOT)
    receipt = root / 'scripts/verify/_window_receipt.tsv'
    if not receipt.is_file():
        return []
    windows = []
    try:
        for line in receipt.read_text(encoding='utf-8').splitlines():
            if not line.strip() or line.lstrip().startswith('#'):
                continue
            cols = line.split('\t')
            if len(cols) == 4 and _WINDOW.match(cols[0]):
                windows.append({'id': cols[0], 'kind': cols[2], 'content': cols[3]})
    except OSError:
        return []
    return windows


def _resolve_view(root, scenario_id, case, view_id):
    root = Path(root).resolve()
    try:
        map_id = scenario_adapters.view_map_for_case(scenario_id, case)
    except scenario_adapters.AdapterError as error:
        raise ScenarioError(str(error)) from error
    spec = scenario_adapters.view_spec(scenario_id)
    registry_rel = spec.get('registry')
    if not isinstance(registry_rel, str) or not registry_rel or registry_rel.startswith('/') \
            or '..' in Path(registry_rel).parts:
        raise ScenarioError('scenario %s view registry path invalid' % scenario_id)
    map_path = root / 'navigation/maps/nav_maps'
    if str(map_path) not in sys.path:
        sys.path.insert(0, str(map_path))
    try:
        from nav_maps import registry as map_registry
        reg = map_registry.load_view_registry(root / registry_rel)
        entry = map_registry.resolve_view_entry(
            reg, view_id=view_id, map_id=map_id, map_version=1, scenario=map_id)
        value, view_path, view_sha = map_registry.load_view_entry(entry, root)
    except map_registry.RegistryError as error:
        raise ScenarioError(str(error)) from error
    try:
        rel = view_path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError as error:
        raise ScenarioError('view path escapes repository') from error
    return dict(entry, rel_path=rel, view_value=value, view_sha=view_sha)


def public_catalog(root=None):
    catalog = load_catalog(root)
    windows = registered_windows(root)
    return {
        'ok': True,
        'schema': SCHEMA,
        'scenarios': catalog['scenarios'],
        'windows': windows,
    }


def validate_request(body, catalog=None, root=None):
    if not isinstance(body, dict):
        raise ScenarioError('body must be an object')
    key = body.get('idempotency_key')
    if not isinstance(key, str) or not (8 <= len(key) <= 128):
        raise ScenarioError('idempotency_key required (8..128 chars)')
    catalog = catalog or load_catalog(root)
    by_id = {item['id']: item for item in catalog['scenarios']}
    scenario_id = body.get('scenario')
    if scenario_id not in by_id:
        raise ScenarioError('unknown scenario')
    scenario = by_id[scenario_id]
    cases = {case['id']: case for case in scenario['cases']}
    if body.get('case') not in cases:
        raise ScenarioError('case not allowed for scenario %s' % scenario_id)
    if body.get('orchestrator') not in (None, 'bt'):
        raise ScenarioError('direct orchestration removed; navigation is BT-only')
    algorithms = {item['id']: item for item in scenario['algorithms']}
    algorithm = body.get('algorithm')
    if algorithm not in algorithms or algorithm not in algorithm_catalog.ids('global', root):
        raise ScenarioError('algorithm not allowed for scenario %s' % scenario_id)
    requested_roles = body.get('roles')
    if requested_roles is None:
        requested_roles = {}
    if not isinstance(requested_roles, dict):
        raise ScenarioError('roles must be an object')
    unknown_roles = sorted(set(requested_roles) - set(ROLE_ORDER))
    if unknown_roles:
        raise ScenarioError('unknown role(s): %s' % ','.join(unknown_roles))
    defaults = dict(algorithm_catalog.DEFAULT_ROLES)
    defaults.update(scenario.get('default_roles') or {})
    roles = {}
    for role in ROLE_ORDER:
        allowed = algorithm_catalog.ids(role, root)
        if role == 'global':
            if role in requested_roles and requested_roles[role] != algorithm:
                raise ScenarioError('global role must match algorithm')
            roles[role] = algorithm
            continue
        selected = requested_roles.get(role, defaults.get(role))
        if selected not in allowed:
            raise ScenarioError('role %s has no algorithm catalog entry %r' % (role, selected))
        roles[role] = selected
    try:
        scenario_adapters.check(scenario_id, roles)
    except scenario_adapters.AdapterError as error:
        raise ScenarioError(str(error)) from error
    bt_tree = body.get('bt_tree')
    if bt_tree not in scenario['bt_trees']:
        raise ScenarioError('bt_tree not allowed for scenario %s' % scenario_id)
    mode = body.get('mode', 'plan' if 'plan' in scenario['modes'] else 'execute')
    if mode not in scenario['modes']:
        raise ScenarioError('mode %r not allowed for scenario %s' % (mode, scenario_id))
    out = {
        'scenario': scenario_id, 'case': body['case'],
        'algorithm': algorithm, 'roles': roles, 'bt_tree': bt_tree, 'mode': mode,
        'idempotency_key': key,
    }
    for key_name in ('initial_pose', 'goal_pose'):
        pose = _pose(body.get(key_name), key_name)
        if pose is not None:
            if scenario_id != 'two_floor':
                raise ScenarioError('%s only allowed for two_floor' % key_name)
            out[key_name] = pose
    if 'visualize' in body:
        if not isinstance(body['visualize'], bool):
            raise ScenarioError('visualize must be a boolean')
        out['visualize'] = body['visualize']
    for key_name in ('task_id', 'task_label', 'task_kind'):
        value = body.get(key_name)
        if value is not None:
            if not isinstance(value, str) or not value.strip() or len(value) > 160:
                raise ScenarioError('invalid ' + key_name)
            out[key_name] = value.strip()
    if body.get('task_kind') == 'free' and scenario_id == 'two_floor' and 'goal_pose' not in out:
        raise ScenarioError('free two_floor task requires goal_pose')
    view_id = body.get('traversability_view')
    if view_id is not None:
        if not isinstance(view_id, str) or not _VIEW_ID.match(view_id):
            raise ScenarioError('invalid traversability_view')
        _resolve_view(root, scenario_id, body['case'], view_id)
        out['traversability_view'] = view_id
    if mode == 'execute' and scenario_id == 'two_floor':
        window = body.get('window_id')
        if not isinstance(window, str) or not _WINDOW.match(window):
            raise ScenarioError('window_id required for two_floor execute')
        known = {item['id'] for item in registered_windows(root)}
        if window not in known:
            raise ScenarioError('window_id is not registered in scripts/verify/_window_receipt.tsv')
        out['window_id'] = window
        port = body.get('port', 11657)
        if isinstance(port, bool) or not isinstance(port, int) or not (1024 <= port <= 65534) \
                or port in _RESERVED_PORTS:
            raise ScenarioError('invalid port')
        out['port'] = port
        timeout = body.get('timeout_s')
        if timeout is not None:
            if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) \
                    or not math.isfinite(timeout) or not (1 <= timeout <= 3600):
                raise ScenarioError('timeout_s must be finite in 1..3600')
            out['timeout_s'] = float(timeout)
    return out


def build_dispatch(normalized, root=None, data_dir=None, run_id=None,
                   container_root='/opt/ros1-slam', python_executable=None):
    root = Path(root or paths.REPO_ROOT).resolve()
    data_dir = Path(data_dir or paths.DATA_DIR).resolve()
    catalog = load_catalog(root)
    by_id = {item['id']: item for item in catalog['scenarios']}
    scenario = by_id.get(normalized['scenario'])
    if scenario is None:
        raise ScenarioError('unknown scenario')
    if not isinstance(run_id, str) or not _RUN_ID.match(run_id):
        raise ScenarioError('invalid run_id')
    host_dir = data_dir / 'scenario_runs' / run_id
    log_path = data_dir / 'scenario_runs' / (run_id + '.log')
    state_path = data_dir / 'scenario_runs' / (run_id + '.json')
    container_root = str(container_root).rstrip('/')
    plan = {
        'run_id': run_id, 'host_dir': host_dir, 'log_path': log_path,
        'state_path': state_path, 'cwd': str(root),
        'scenario': scenario['id'], 'request': dict(normalized),
        'roles': dict(normalized.get('roles') or {}),
    }
    def attach_live(master_port):
        if not normalized.get('visualize'):
            return
        live_host = host_dir / 'live.json'
        try:
            live_rel = live_host.resolve().relative_to(root).as_posix()
        except ValueError as error:
            raise ScenarioError('visualize data dir must be inside the repository') from error
        plan['visualize'] = True
        plan['live'] = {
            'container': scenario['container'], 'master_port': int(master_port),
            'host_out': str(live_host), 'container_out': container_root + '/' + live_rel,
            'tag': normalized.get('task_id') or scenario['id'],
        }

    if scenario['id'] == 'two_floor':
        script = root / 'scripts/sim/two_floor_nav.py'
        pose_args = []
        if normalized.get('initial_pose') is not None:
            pose_args.append('--initial-pose=' + ','.join(str(value) for value in normalized['initial_pose']))
        if normalized.get('goal_pose') is not None:
            pose_args.append('--goal-pose=' + ','.join(str(value) for value in normalized['goal_pose']))
        view_ctx = None
        if normalized.get('traversability_view'):
            view_ctx = _resolve_view(root, scenario['id'], normalized['case'],
                                     normalized['traversability_view'])
            plan['traversability_view'] = {
                key: view_ctx[key] for key in
                ('view_id', 'map_id', 'map_version', 'content_sha256', 'sha256', 'scenario')
            }
        if normalized['mode'] == 'plan':
            out = host_dir / 'plan.json'
            argv = [str(python_executable or 'python3'), str(script),
                    '--case', normalized['case'],
                    '--algorithm', normalized['algorithm'],
                    '--local', (normalized.get('roles') or {}).get('local', 'local_native'),
                    '--bt-tree', normalized['bt_tree'], *pose_args,
                    '--out', str(out)]
            if view_ctx:
                argv += ['--traversability-view', str(root / view_ctx['rel_path']),
                         '--traversability-profile', str(root / _PROFILE_REL),
                         '--traversability-policy', str(root / _POLICY_REL),
                         '--traversability-scenario', view_ctx['scenario']]
            plan.update(argv=argv, preview=shlex.join(argv), output_path=str(out))
            return plan
        out = host_dir / 'result.json'
        try:
            rel = out.resolve().relative_to(root).as_posix()
        except ValueError as error:
            raise ScenarioError('execute mode data dir must be inside the repository') from error
        inner_args = ['python3', container_root + '/scripts/sim/two_floor_nav.py',
                      '--case', normalized['case'],
                      '--algorithm', normalized['algorithm'],
                      '--local', (normalized.get('roles') or {}).get('local', 'local_native'),
                      '--bt-tree', normalized['bt_tree'], *pose_args, '--execute',
                      '--window-id', normalized['window_id'],
                      '--out', container_root + '/' + rel,
                      '--port', str(normalized['port'])]
        if view_ctx:
            inner_args += ['--traversability-view', container_root + '/' + view_ctx['rel_path'],
                           '--traversability-profile', container_root + '/' + _PROFILE_REL,
                           '--traversability-policy', container_root + '/' + _POLICY_REL,
                           '--traversability-scenario', view_ctx['scenario']]
        if 'timeout_s' in normalized:
            inner_args += ['--timeout-s', str(normalized['timeout_s'])]
        inner = 'cd %s && exec %s' % (shlex.quote(container_root), shlex.join(inner_args))
        argv = ['docker', 'exec', scenario['container'], 'bash', '-lc', inner]
        plan.update(argv=argv, preview=shlex.join(argv),
                    output_path=str(out), container=scenario['container'])
        attach_live(normalized['port'])
        return plan
    if scenario['id'] == 'scan_nav':
        if normalized['mode'] != 'execute':
            raise ScenarioError('scan_nav supports execute mode only')
        case = normalized['case']
        if case not in ('flat', 'ramp'):
            raise ScenarioError('unsupported scan_nav case')
        ev_dir = host_dir / 'scan_nav'
        try:
            rel = ev_dir.resolve().relative_to(root).as_posix()
        except ValueError as error:
            raise ScenarioError('execute mode data dir must be inside the repository') from error
        container_ev = container_root + '/' + rel
        roles = normalized.get('roles') or {}
        env_args = [
            'SCAN_BT_PROFILE=' + case,
            'SCAN_BT_RUN=' + container_ev,
            'SCAN_BT_ESTIMATOR=' + roles.get('mapping', 'super_lio'),
        ]
        inner = ('cd %s && exec env %s bash %s'
                 % (shlex.quote(container_root),
                    ' '.join(shlex.quote(item) for item in env_args),
                    shlex.quote(container_root + '/' + scenario['runner'])))
        argv = ['docker', 'exec', scenario['container'], 'bash', '-lc', inner]
        plan.update(argv=argv, preview=shlex.join(argv),
                    output_path=str(ev_dir / 'probe.json'), container=scenario['container'])
        attach_live(11313)
        return plan
    if scenario['id'] == 'p4_hdl':
        if normalized['mode'] != 'execute':
            raise ScenarioError('p4_hdl supports execute mode only')
        graph = None
        for item in scenario['algorithms']:
            if item['id'] == normalized['algorithm']:
                graph = item.get('graph')
                break
        if not graph:
            raise ScenarioError('algorithm has no graph binding')
        ev_dir = host_dir / 'p4'
        try:
            rel = ev_dir.resolve().relative_to(root).as_posix()
        except ValueError as error:
            raise ScenarioError('execute mode data dir must be inside the repository') from error
        container_ev = container_root + '/' + rel
        inner = ('cd %s && exec env EV_ROOT=%s GRAPH=%s bash %s %s'
                 % (shlex.quote(container_root), shlex.quote(container_ev),
                    shlex.quote(container_root + '/' + graph),
                    shlex.quote(container_root + '/scripts/verify/p4_regression.sh'),
                    shlex.quote(normalized['case'])))
        argv = ['docker', 'exec', scenario['container'], 'bash', '-lc', inner]
        plan.update(argv=argv, preview=shlex.join(argv),
                    output_path=str(ev_dir), container=scenario['container'])
        attach_live(11313)
        return plan
    if scenario['id'] == 'p4_hdl_suite':
        if normalized['mode'] != 'execute':
            raise ScenarioError('p4_hdl_suite supports execute mode only')
        ev_dir = host_dir / 'p4_suite'
        try:
            rel = ev_dir.resolve().relative_to(root).as_posix()
        except ValueError as error:
            raise ScenarioError('execute mode data dir must be inside the repository') from error
        container_ev = container_root + '/' + rel
        env_args = [
            'P4_SUITE_ROOT=' + container_root,
            'P4_SUITE_RUN=' + container_ev,
            'P4_SUITE_ROS_PORT=11313',
            'P4_SUITE_GAZEBO_PORT=11355',
        ]
        install_prefix = os.environ.get('HDL_INSTALL_PREFIX', '').strip()
        if install_prefix:
            env_args.append('P4_SUITE_INSTALL_PREFIX=' + install_prefix)
        inner = ('cd %s && exec env %s bash %s'
                 % (shlex.quote(container_root),
                    ' '.join(shlex.quote(item) for item in env_args),
                    shlex.quote(container_root + '/' + scenario['runner'])))
        argv = ['docker', 'exec', scenario['container'], 'bash', '-lc', inner]
        plan.update(argv=argv, preview=shlex.join(argv),
                    output_path=str(ev_dir / 'suite_summary.json'),
                    container=scenario['container'],
                    install_prefix=install_prefix or 'container-default')
        attach_live(11313)
        return plan
    if scenario['id'] == 'far_scan':
        if normalized['mode'] != 'execute':
            raise ScenarioError('far_scan supports execute mode only')
        case = normalized['case']
        if case != 'm1_official':
            raise ScenarioError('unsupported far_scan case')
        ev_dir = host_dir / 'far_scan'
        try:
            rel = ev_dir.resolve().relative_to(root).as_posix()
        except ValueError as error:
            raise ScenarioError('execute mode data dir must be inside the repository') from error
        container_ev = container_root + '/' + rel
        roles = normalized.get('roles') or {}
        estimator = roles.get('mapping') or 'super_lio'
        if estimator not in ('super_lio', 'faster_lio'):
            raise ScenarioError('unsupported far_scan mapping estimator: %s' % estimator)
        env_args = [
            'FAR_SCAN_ROOT=' + container_root,
            'FAR_SCAN_RUN=' + container_ev,
            'FAR_SCAN_ROS_PORT=11323',
            'FAR_SCAN_GAZEBO_PORT=11355',
            'FAR_SCAN_GOAL_X=-0.85',
            'FAR_SCAN_GOAL_Y=-1.25',
            'FAR_SCAN_PROBE_S=70',
            'FAR_SCAN_ESTIMATOR=' + estimator,
        ]
        install_prefix = os.environ.get('FAR_SCAN_INSTALL_PREFIX', '').strip()
        if install_prefix:
            env_args.append('FAR_SCAN_INSTALL_PREFIX=' + install_prefix)
        inner = ('cd %s && exec env %s bash %s'
                 % (shlex.quote(container_root),
                    ' '.join(shlex.quote(item) for item in env_args),
                    shlex.quote(container_root + '/' + scenario['runner'])))
        argv = ['docker', 'exec', scenario['container'], 'bash', '-lc', inner]
        plan.update(argv=argv, preview=shlex.join(argv),
                    output_path=str(ev_dir / 'probe.json'), container=scenario['container'],
                    install_prefix=install_prefix or 'container-default')
        attach_live(11323)
        return plan
    raise ScenarioError('unsupported scenario')
