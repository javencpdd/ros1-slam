#!/usr/bin/env python3
"""Host-side agent for the x86 simulation console (task API + UI).

The web page submits fixed/free task catalog entries or read-only inspection
requests; it cannot pass a command line or start arbitrary stacks. Internal
x86 simulation profiles in stacks.json are executed only by managed task runs
(fixed/free observation and tool tasks) in the ros1-slam-sim-viz container,
with per-run logs, state and automatic stop/cleanup.

The agent also serves the console UI (console/ui) and the Foxglove
layouts (docker/foxglove) on the same port. validate_stacks() fails closed if
stacks.json names an unexpected container or introduces shell metacharacters.
Real-robot profiles are intentionally absent from this x86 simulation console.

Usage:
  python3 apps/sim_console/server.py [--bind 127.0.0.1] [--port 8780]
"""
from __future__ import annotations

import argparse
import ipaddress
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import bt_tree
import capability
import capability_runner
import paths
import patrol
import r5_tasks
import route_planner
import scenarios
import selfbuilt_maps
import sim_tools
import teleop
import test_tasks

ROOT = paths.REPO_ROOT
STACKS_FILE = HERE / 'stacks.json'
OPS_DIR = HERE / 'ops'
DIR = str(paths.RUN_DIR)
LOCK = threading.RLock()
UI_DIR = HERE / 'ui'
FOXGLOVE_DIR = paths.FOXGLOVE_DIR
ALLOWED_CONTAINERS = {'ros1-slam-sim-viz'}
SHELL_META = set(';`$|><&(){}')
MIME = {'.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8',
        '.js': 'application/javascript; charset=utf-8', '.json': 'application/json; charset=utf-8',
        '.svg': 'image/svg+xml', '.png': 'image/png', '.gif': 'image/gif'}

DEFAULT_LOCAL_CIDRS = '127.0.0.0/8,::1/128'


def normalize_ip(value):
    raw = (value or '').split('%')[0]
    try:
        address = ipaddress.ip_address(raw)
    except ValueError:
        return raw
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
        address = address.ipv4_mapped
    return str(address)


def host_ips():
    found = {'127.0.0.1', '::1'}
    try:
        result = subprocess.run(['hostname', '-I'], capture_output=True, text=True, timeout=2)
        found.update(result.stdout.split())
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            found.add(info[4][0])
    except OSError:
        pass
    return {normalize_ip(value) for value in found if value}


def local_cidrs():
    raw = os.environ.get('CONSOLE_LOCAL_CIDRS', DEFAULT_LOCAL_CIDRS)
    networks = []
    for part in raw.split(','):
        part = part.strip()
        if not part:
            continue
        try:
            networks.append(ipaddress.ip_network(part, strict=False))
        except ValueError:
            continue
    return networks


def classify_client(client_ip, known_host_ips=None, cidrs=None):
    address_text = normalize_ip(client_ip)
    try:
        address = ipaddress.ip_address(address_text)
    except ValueError:
        return False, 'invalid'
    if address.is_loopback:
        return True, 'loopback'
    known = known_host_ips if known_host_ips is not None else host_ips()
    if address_text in known:
        return True, 'host-ip'
    for network in (cidrs if cidrs is not None else local_cidrs()):
        if address.version == network.version and address in network:
            return True, 'local-cidr'
    return False, 'lan'


AUDIT_JSONL = 'audit.jsonl'
RUNS_DIR = os.environ.get('ROS1_SLAM_CONSOLE_RUNS_DIR') or str(paths.DATA_DIR / 'tool_runs')
TASKS_DIR_NAME = 'tasks.dir'
TASK_RESULTS = 'tasks_result.jsonl'
TASK_TYPES = ('goal3d', 'start3d')


BENCH_LOCK = threading.RLock()
BENCH_PROCESSES = {}
SCENARIO_LOCK = threading.RLock()
SCENARIO_PROCESSES = {}
SCENARIO_KEYS = {}
SCENARIO_ERRORS = {}
TOOL_RUNS = {}
TOOL_KEYS = {}
TOOL_STOP_EVENTS = {}
RUN_ID_RE = re.compile(r'^run-[A-Za-z0-9-]{8,64}$')
TELEOP_PUBLISHER = teleop.RosbridgePublisher()
TELEOP = teleop.TeleopController(
    TELEOP_PUBLISHER,
    active_run=lambda run_id: active_manual_mapping_run(run_id) == run_id)
R5_LOCK = threading.RLock()
R5_PROCESSES = {}
LIVE_LOCK = threading.RLock()
LIVE_PROCESSES = {}


def _scenario_runs_dir():
    return selfbuilt_maps.runs_directory(ROOT, paths.DATA_DIR)


def _scenario_state_path(run_id):
    if not isinstance(run_id, str) or not RUN_ID_RE.match(run_id):
        return None
    return _scenario_runs_dir() / (run_id + '.json')


def _read_scenario_state(run_id):
    path = _scenario_state_path(run_id)
    if path is None or not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    if not isinstance(payload, dict):
        return None
    if payload.get('scenario') == 'selfbuilt' and 'acceptance_status' not in payload:
        # Older records only reported the process exit status.
        execution_ok = False if payload.get('status') in ('failed', 'cancelled') else None
        payload.update(acceptance_status='not_evaluated', execution_ok=execution_ok,
                       success=execution_ok)
    return payload


def active_manual_mapping_run(run_id=None):
    with SCENARIO_LOCK:
        if run_id is not None:
            candidates = [run_id]
        else:
            candidates = list(TOOL_RUNS)
        for candidate in candidates:
            if candidate not in TOOL_RUNS or candidate not in TOOL_STOP_EVENTS:
                continue
            state = _read_scenario_state(candidate)
            if not isinstance(state, dict):
                continue
            if (state.get('scenario') != 'sim_tool'
                    or state.get('tool') != 'mapping_save'
                    or not state.get('manual')
                    or state.get('task_kind') != 'free_mapping'
                    or state.get('status') not in ('starting', 'running')
                    or state.get('stop_requested')):
                continue
            return candidate
    return None


def reset_teleop_for_run(run_id):
    try:
        TELEOP.reset(run_id)
    except Exception as error:  # noqa: BLE001
        _tool_log(_scenario_runs_dir() / (run_id + '.log'),
                  'teleop reset warning: %r' % (error,))


def list_scenario_runs():
    base = _scenario_runs_dir()
    if not base.is_dir():
        return []
    try:
        files = sorted(base.glob('*.json'), key=lambda item: item.stat().st_mtime, reverse=True)
    except OSError:
        return []
    runs = []
    for path in files[:20]:
        state = _read_scenario_state(path.stem)
        if state is not None:
            runs.append(state)
    return runs


def scenario_log_tail(run_id, lines=80):
    path = _scenario_runs_dir() / (run_id + '.log')
    if not path.is_file():
        return ''
    try:
        text = path.read_text(encoding='utf-8', errors='replace')
    except OSError:
        return ''
    return '\n'.join(text.splitlines()[-int(lines):])


def _start_live_relay(run_id, plan):
    live = plan.get('live') or {}
    if not plan.get('visualize') or not live:
        return None
    container = live.get('container')
    master = live.get('master_port')
    container_out = live.get('container_out')
    tag = live.get('tag') or run_id
    if not container or not master or not container_out:
        return None
    pid_file = str(container_out) + '.pid'
    script = (
        'source /opt/ros/noetic/setup.bash >/dev/null 2>&1 || true; '
        'export ROS_MASTER_URI=http://127.0.0.1:%d; '
        'exec python3 /opt/ros1-slam/apps/sim_console/live_telemetry.py '
        '--master http://127.0.0.1:%d --out %s --tag %s --pid-file %s'
        % (int(master), int(master), shlex.quote(str(container_out)), shlex.quote(str(tag)),
           shlex.quote(pid_file)))
    if plan.get('timeout_s'):
        script += ' --max-seconds %d' % (int(plan['timeout_s']) + 180)
    try:
        process = subprocess.Popen(
            ['docker', 'exec', container, 'bash', '-lc', script],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        return None
    with LIVE_LOCK:
        LIVE_PROCESSES[run_id] = (process, container, pid_file)
    return process


def _stop_live_relay(run_id):
    with LIVE_LOCK:
        entry = LIVE_PROCESSES.pop(run_id, None)
    if not entry:
        return
    process, container, pid_file = entry
    try:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
    except OSError:
        pass
    try:
        q = shlex.quote(pid_file)
        script = ('if [ -f %s ]; then p=$(cat %s); '
                  'kill -TERM "$p" 2>/dev/null || true; sleep 0.2; '
                  'kill -KILL "$p" 2>/dev/null || true; rm -f %s; fi'
                  % (q, q, q))
        subprocess.run(
            ['docker', 'exec', container, 'bash', '-lc', script],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
    except (OSError, subprocess.SubprocessError):
        pass


def _replay_page(run_id):
    if not isinstance(run_id, str) or not RUN_ID_RE.fullmatch(run_id):
        return None
    state = _read_scenario_state(run_id)
    if (not state or state.get('run_id') != run_id or not state.get('observed')
            or state.get('status') not in ('done', 'failed', 'cancelled')):
        return None
    path = _scenario_runs_dir() / run_id / 'events.jsonl'
    if path.resolve() != path or not path.is_file() or path.stat().st_size > 64 * 1024 * 1024:
        return None
    with path.open(encoding='utf-8') as stream:
        frames = [json.loads(line) for line in stream]
    if not frames or frames[-1].get('terminal') is not True or any(f.get('terminal') for f in frames[:-1]):
        return None
    for i, frame in enumerate(frames, 1):
        if (frame.get('task_session') != run_id or frame.get('domain') != 'gazebo'
                or frame.get('seq') != i or not frame.get('nodes')
                or frame.get('tree_sha256') != frames[0]['tree_sha256']):
            return None
    if state.get('status') == 'cancelled':
        verdict = '任务已取消'
    elif state.get('status') == 'done' and state.get('success') is True:
        verdict = '轨迹验收通过'
    else:
        verdict = '任务未通过 · ' + str(state.get('error') or '缺少验收结果')[:500]
    frames[-1]['validation'] = verdict
    template = HERE.parents[1] / 'navigation/platform/nav_observation/views/timeline.html'
    data = json.dumps(frames, allow_nan=False, ensure_ascii=False).replace('<', '\\u003c')
    return template.read_text().replace('/*FRAMES*/[]', data).encode('utf-8')


def _read_live(run_id):
    if not isinstance(run_id, str) or not RUN_ID_RE.match(run_id):
        return None
    path = _scenario_runs_dir() / run_id / 'live.json'
    def read_object(file):
        try:
            data = json.loads(file.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    payload = read_object(path)
    payload.pop('projection', None)
    frame = read_object(path.with_name('projection.json'))
    if frame.get('domain') == 'gazebo' and frame.get('task_session') == run_id:
        now = int(time.time() * 1000)
        if frame.get('terminal') is True or (
                type(frame.get('time_ms')) is int and type(frame.get('expires_ms')) is int
                and frame['time_ms'] <= now < frame['expires_ms']):
            payload['projection'] = frame
            payload['server_ms'] = now
        else:
            payload.update(projection={'observation': 'expired'}, bt_status='', local_status=None)
    return payload or None


LOCAL_REFUSAL_RE = re.compile(r'\b(?:E_TRAV_VIEW_BLOCKED|E_LOCAL_COLLISION)\b[^\r\n]*')
LOCAL_TERMINAL_REFUSALS = frozenset((
    'E_LOCAL_COLLISION', 'E_LOCAL_VIEW_BLOCKED', 'E_LOCAL_NO_ROUTE'))


def _scenario_local_failure_reason(run_id, live=None):
    """Return a terminal local-planner refusal from runtime logs or live status."""
    run_dir = _scenario_runs_dir() / run_id
    runtime = run_dir / 'result.trace.json.runtime'
    candidates = list(runtime.glob('ros_logs/*/*.log')) + list(runtime.glob('ros_logs/*.log'))
    for path in sorted(candidates):
        try:
            text = path.read_text(encoding='utf-8', errors='ignore')
        except OSError:
            continue
        for line in text.splitlines():
            match = LOCAL_REFUSAL_RE.search(line)
            if match:
                value = re.sub(r'\x1b\[[0-9;]*m', '', match.group(0)).strip()
                value = re.sub(r'^(E_TRAV_VIEW_BLOCKED):\s*\1:\s*', r'\1: ', value)
                return value[-500:]
    if live is None:
        live = _read_live(run_id)
    status = live.get('local_status') if isinstance(live, dict) else None
    if (isinstance(status, dict) and status.get('stop') is True
            and status.get('latched') is True):
        reason = str(status.get('reason') or '')
        if reason in LOCAL_TERMINAL_REFUSALS or reason.startswith('E_TRAV_VIEW_'):
            return reason[:500]
    return None


def _scenario_local_watch(run_id, process, state_path, poll_s=0.25):
    """Fail a scenario quickly when its local planner latches a refusal."""
    while process.poll() is None:
        detail = _scenario_local_failure_reason(run_id)
        if not detail:
            time.sleep(poll_s)
            continue
        error = 'local planner refused: ' + detail
        state = _read_scenario_state(run_id) or {'ok': True, 'run_id': run_id}
        with SCENARIO_LOCK:
            if run_id in SCENARIO_PROCESSES:
                SCENARIO_ERRORS[run_id] = error
        ok, signal_detail = _signal_scenario_run(run_id, state, process)
        if not ok:
            try:
                os.killpg(process.pid, signal.SIGINT)
                signal_detail = 'SIGINT host process group'
            except OSError:
                try:
                    process.terminate()
                    signal_detail = 'terminate host process'
                except OSError as exc:
                    signal_detail = str(exc)
        now = time.strftime('%Y-%m-%dT%H:%M:%S')
        with SCENARIO_LOCK:
            latest = _read_scenario_state(run_id) or state
            if not latest.get('stop_requested'):
                latest.update(status='failed', success=False, error=error,
                              local_failure=detail, local_failure_signal=signal_detail,
                              finished_at=now, updated_at=now)
                if latest.get('scenario') == 'selfbuilt':
                    latest['execution_ok'] = False
                try:
                    capability.write_json_atomic(Path(state_path), latest)
                except OSError:
                    pass
        return


def _scenario_watch(run_id, process, state_path, output_path, *, expected_scenario):
    code = process.wait()
    with SCENARIO_LOCK:
        local_error = SCENARIO_ERRORS.pop(run_id, None)
        state = _read_scenario_state(run_id)
        if (not state or state.get('run_id') != run_id
                or state.get('scenario') != expected_scenario):
            state = {'ok': True, 'run_id': run_id, 'scenario': expected_scenario,
                     'status': 'failed', 'success': False,
                     'error': 'run state unavailable at runner exit'}
        elif state.get('stop_requested'):
            state['status'] = 'cancelled'
            state['success'] = False
            state['stopped'] = True
            state['error'] = 'stopped by user'
        elif local_error:
            state['status'] = 'failed'
            state['success'] = False
            state['error'] = local_error
            state['local_failure'] = state.get('local_failure') or local_error
        else:
            state['status'] = 'done' if code == 0 else 'failed'
            state['success'] = code == 0
            if code != 0:
                state['error'] = 'runner exited with code %s' % code
        if state.get('observed'):
            terminal = (_read_live(run_id) or {}).get('projection') or {}
            stopped = terminal.get('terminal') is True and terminal.get('confirmed') is True
            state['stopped'] = stopped
            state['stop_reason'] = terminal.get('stop_reason')
            if not stopped:
                state.update(status='failed', success=False, error='未收到停车确认')
            elif state.get('stop_requested') and terminal.get('stage') != 'cancelled':
                state.update(status='failed', success=False, error='已停车，未收到取消确认')
            elif not state.get('stop_requested'):
                # Reaching a waypoint and passing the independent trace
                # validator are separate exit conditions.
                try:
                    verdict = json.loads(Path(output_path).read_text(encoding='utf-8'))
                except (OSError, TypeError, ValueError):
                    verdict = {}
                if not isinstance(verdict, dict):
                    verdict = {}
                if terminal.get('stage') != 'arrived':
                    state.update(status='failed', success=False,
                                 error=str(state['stop_reason'] or '未确认到达')[:500])
                elif verdict.get('ok') is not True or code != 0:
                    state.update(status='failed', success=False,
                                 error=str(verdict.get('validation_error') or '未通过轨迹验收')[:500])
        if state.get('patrol'):
            patrol.finish(state, Path(output_path).with_name('result.app.json'), _read_live(run_id))
        if expected_scenario == 'selfbuilt':
            if state['status'] == 'done':
                try:
                    result = json.loads(Path(output_path).read_text(encoding='utf-8'))
                except (OSError, ValueError):
                    result = None
                if isinstance(result, dict) and result.get('ok') is True:
                    state['success'] = None
                else:
                    state.update(status='failed', success=False,
                                 error='app runner did not write a successful result')
            state['execution_ok'] = state['status'] == 'done'
            state['acceptance_status'] = 'not_evaluated'
        state['returncode'] = code
        state['finished_at'] = time.strftime('%Y-%m-%dT%H:%M:%S')
        state['updated_at'] = state['finished_at']
        if output_path and Path(output_path).is_file():
            state['output_ready'] = True
        try:
            capability.write_json_atomic(state_path, state)
        except OSError:
            pass
        SCENARIO_PROCESSES.pop(run_id, None)
    _stop_live_relay(run_id)


class ScenarioConflictError(RuntimeError):
    pass


def dispatch_scenario(client, body):
    try:
        catalog = scenarios.load_catalog(ROOT)
        request = scenarios.validate_request(body, catalog=catalog, root=ROOT)
    except scenarios.ScenarioError as error:
        audit_json(client, 'scenario_dispatch', result='reject', detail=str(error))
        return 400, {'ok': False, 'error': str(error)}
    key = request['idempotency_key']
    signature = canonical(body)
    with SCENARIO_LOCK:
        previous = SCENARIO_KEYS.get(key)
        if previous is not None:
            if previous[0] == signature:
                state = _read_scenario_state(previous[1]) or {'run_id': previous[1]}
                audit_json(client, 'scenario_dispatch', key=key, result='duplicate')
                return 200, {'ok': True, 'duplicate': True, 'run': state}
            audit_json(client, 'scenario_dispatch', key=key, result='conflict',
                       detail='same key different payload')
            return 409, {'ok': False, 'error': 'idempotency key reused with different payload'}
        for active_id, process in list(SCENARIO_PROCESSES.items()):
            if process.poll() is None:
                audit_json(client, 'scenario_dispatch', key=key, result='conflict',
                           detail='active scenario run %s' % active_id)
                return 409, {'ok': False, 'error': 'scenario run already active: %s' % active_id}
            SCENARIO_PROCESSES.pop(active_id, None)
        for active_id in list(TOOL_RUNS):
            audit_json(client, 'scenario_dispatch', key=key, result='conflict',
                       detail='active tool run %s' % active_id)
            return 409, {'ok': False, 'error': 'scenario run already active: %s' % active_id}
        run_id = 'run-' + time.strftime('%Y%m%d-%H%M%S') + '-' + uuid.uuid4().hex[:6]
        try:
            plan = scenarios.build_dispatch(
                request, root=ROOT, data_dir=paths.DATA_DIR, run_id=run_id,
                container_root=paths.CONTAINER_ROOT, python_executable=sys.executable)
        except scenarios.ScenarioError as error:
            audit_json(client, 'scenario_dispatch', key=key, result='reject', detail=str(error))
            return 400, {'ok': False, 'error': str(error)}
        host_dir = Path(plan['host_dir'])
        try:
            host_dir.mkdir(parents=True, exist_ok='patrol' not in request)
            if 'patrol' in request:
                patrol.prepare_inputs(ROOT, host_dir, run_id, request)
                plan['timeout_s'] = request['timeout_s']
        except (ValueError, KeyError, TypeError) as error:
            audit_json(client, 'scenario_dispatch', key=key, result='reject', detail=str(error))
            return 400, {'ok': False, 'error': str(error)}
        except OSError as error:
            return 503, {'ok': False, 'error': 'cannot create run directory: %s' % error}
        now = time.strftime('%Y-%m-%dT%H:%M:%S')
        state = {
            'ok': True, 'run_id': run_id, 'status': 'starting',
            'scenario': request['scenario'], 'case': request['case'],
            'algorithm': request['algorithm'],
            'roles': request.get('roles'),
            'bt_tree': request['bt_tree'], 'mode': request['mode'],
            'window_id': request.get('window_id'), 'port': request.get('port'),
            'timeout_s': request.get('timeout_s'),
            'install_prefix': plan.get('install_prefix'),
            'task_kind': request.get('task_kind') or 'scenario',
            'task_id': request.get('task_id') or '',
            'task_label': request.get('task_label') or '',
            'initial_pose': request.get('initial_pose'),
            'goal_pose': request.get('goal_pose'),
            'patrol': request.get('patrol'),
            'visualize': bool(request.get('visualize')),
            'observed': bool(plan.get('observed')),
            'command': plan['preview'], 'output_path': plan['output_path'],
            'log_path': str(plan['log_path']),
            'created_at': now, 'updated_at': now, 'started_at': now,
            'finished_at': None, 'returncode': None, 'error': '',
        }
        state_path = Path(plan['state_path'])
        try:
            capability.write_json_atomic(state_path, state)
            with open(plan['log_path'], 'wb') as log_handle:
                process = subprocess.Popen(
                    plan['argv'], cwd=plan['cwd'], stdout=log_handle, stderr=subprocess.STDOUT,
                    start_new_session=True)
        except OSError as error:
            state.update(status='failed', error='cannot start scenario runner: %s' % error,
                         finished_at=time.strftime('%Y-%m-%dT%H:%M:%S'))
            try:
                capability.write_json_atomic(state_path, state)
            except OSError:
                pass
            audit_json(client, 'scenario_dispatch', key=key, result='fail', detail=str(error))
            return 503, {'ok': False, 'error': state['error'], 'run': state}
        state.update(status='running', pid=process.pid,
                     updated_at=time.strftime('%Y-%m-%dT%H:%M:%S'))
        capability.write_json_atomic(state_path, state)
        SCENARIO_PROCESSES[run_id] = process
        SCENARIO_KEYS[key] = (signature, run_id)
        _start_live_relay(run_id, plan)
        threading.Thread(target=_scenario_watch,
                         args=(run_id, process, state_path, plan['output_path']),
                         kwargs={'expected_scenario': request['scenario']},
                         daemon=True).start()
        if not plan.get('observed'):
            threading.Thread(target=_scenario_local_watch,
                             args=(run_id, process, state_path), daemon=True).start()
        audit_json(client, 'scenario_dispatch', key=key, result='ok',
                   detail='%s/%s/%s' % (request['scenario'], request['case'], request['mode']))
        return 202, {'ok': True, 'duplicate': False, 'run': state}


def dispatch_mapped_app(client, request):
    try:
        selfbuilt_maps.runs_directory(ROOT, paths.DATA_DIR, managed=True)
    except ValueError as error:
        return 400, {'ok': False, 'error': str(error)}
    key = request.get('idempotency_key')
    roles = request['roles']
    signature = canonical({k: v for k, v in request.items() if k != 'idempotency_key'})
    with SCENARIO_LOCK:
        previous = SCENARIO_KEYS.get(key)
        if previous is not None:
            if previous[0] == signature:
                state = _read_scenario_state(previous[1]) or {'run_id': previous[1]}
                audit_json(client, 'task_dispatch', key=key, result='duplicate')
                return 200, {'ok': True, 'duplicate': True, 'run': state}
            audit_json(client, 'task_dispatch', key=key, result='conflict',
                       detail='same key different payload')
            return 409, {'ok': False, 'error': 'idempotency key reused with different payload'}
        for active_id, process in list(SCENARIO_PROCESSES.items()):
            if process.poll() is None:
                audit_json(client, 'task_dispatch', key=key, result='conflict',
                           detail='active scenario run %s' % active_id)
                return 409, {'ok': False, 'error': 'scenario run already active: %s' % active_id}
            SCENARIO_PROCESSES.pop(active_id, None)
        for active_id in list(TOOL_RUNS):
            audit_json(client, 'task_dispatch', key=key, result='conflict',
                       detail='active tool run %s' % active_id)
            return 409, {'ok': False, 'error': 'scenario run already active: %s' % active_id}
        run_id = 'run-' + time.strftime('%Y%m%d-%H%M%S') + '-' + uuid.uuid4().hex[:6]
        host_dir = _scenario_runs_dir() / run_id
        log_path = _scenario_runs_dir() / (run_id + '.log')
        state_path = _scenario_state_path(run_id)
        output_path = host_dir / 'result.app.json'
        try:
            host_dir.mkdir(parents=True, exist_ok=False)
            prepare = patrol.prepare_inputs if 'patrol' in request else selfbuilt_maps.prepare_run_inputs
            task_rel, app_rel = prepare(ROOT, host_dir, run_id, request)
        except (OSError, ValueError, KeyError, TypeError, selfbuilt_maps.SelfbuiltMapError) as error:
            host_dir.rmdir() if host_dir.is_dir() and not any(host_dir.iterdir()) else None
            audit_json(client, 'task_dispatch', key=key, result='reject', detail=str(error))
            return 400, {'ok': False, 'error': str(error)}
        container_root = paths.CONTAINER_ROOT.rstrip('/')
        port = 11657
        out_rel = 'data/gazebo/runs/%s/result.app.json' % run_id
        trace_rel = 'data/gazebo/runs/%s/result.trace.json' % run_id
        inner_args = [
            'python3', '-B',
            container_root + '/navigation/platform/nav_platform/framework/nodes/app_runner.py',
            '--app', container_root + '/' + app_rel,
            '--algorithm', roles['global'], '--local', roles['local'],
            '--bt-tree', request['bt_tree'],
            '--execute', '--out', container_root + '/' + out_rel,
            '--trace-out', container_root + '/' + trace_rel,
            '--port', str(port), '--timeout-s', str(request.get('timeout_s', 120)),
        ]
        inner = 'cd %s && exec %s' % (shlex.quote(container_root), shlex.join(inner_args))
        argv = ['docker', 'exec', 'ros1-slam-sim-viz', 'bash', '-lc', inner]
        plan = {
            'argv': argv, 'cwd': str(ROOT), 'preview': shlex.join(argv),
            'output_path': str(output_path),
            'visualize': bool(request.get('visualize')),
        }
        if plan['visualize']:
            live_host = host_dir / 'live.json'
            try:
                live_rel = live_host.resolve().relative_to(ROOT.resolve()).as_posix()
            except ValueError as error:
                audit_json(client, 'task_dispatch', key=key, result='reject',
                           detail=str(error))
                return 400, {'ok': False, 'error': 'visualize data dir must be inside repository'}
            plan['live'] = {
                'container': 'ros1-slam-sim-viz', 'master_port': port,
                'host_out': str(live_host), 'container_out': container_root + '/' + live_rel,
                'tag': request.get('task_id') or 'selfbuilt_nav',
            }
        now = time.strftime('%Y-%m-%dT%H:%M:%S')
        state = {
            'ok': True, 'run_id': run_id, 'status': 'starting',
            'scenario': 'selfbuilt', 'case': request['scene'],
            'execution_ok': None, 'success': None, 'acceptance_status': 'not_evaluated',
            'algorithm': roles['global'], 'roles': roles,
            'bt_tree': request['bt_tree'], 'mode': 'execute',
            'window_id': None, 'port': port, 'timeout_s': request.get('timeout_s', 120),
            'install_prefix': os.environ.get('NAV_INSTALL_PREFIX') or None,
            'task_kind': 'free_nav', 'task_id': request['task_id'],
            'task_label': request['task_label'],
            'initial_pose': request['initial_pose'], 'goal_pose': request.get('goal_pose'),
            'patrol': request.get('patrol'),
            'visualize': bool(request.get('visualize')),
            'map_id': request.get('map_id'), 'map_version': request.get('map_version'),
            'map_capture': request.get('map_capture'),
            'command': plan['preview'], 'output_path': str(output_path),
            'log_path': str(log_path), 'created_at': now, 'updated_at': now,
            'started_at': now, 'finished_at': None, 'returncode': None, 'error': '',
        }
        try:
            capability.write_json_atomic(state_path, state)
            with open(log_path, 'wb') as log_handle:
                process = subprocess.Popen(
                    argv, cwd=str(ROOT), stdout=log_handle, stderr=subprocess.STDOUT,
                    start_new_session=True)
        except OSError as error:
            state.update(status='failed', execution_ok=False, success=False,
                         error='cannot start mapped app runner: %s' % error,
                         finished_at=time.strftime('%Y-%m-%dT%H:%M:%S'))
            try:
                capability.write_json_atomic(state_path, state)
            except OSError:
                pass
            audit_json(client, 'task_dispatch', key=key, result='fail', detail=str(error))
            return 503, {'ok': False, 'error': state['error'], 'run': state}
        state.update(status='running', pid=process.pid,
                     updated_at=time.strftime('%Y-%m-%dT%H:%M:%S'))
        capability.write_json_atomic(state_path, state)
        SCENARIO_PROCESSES[run_id] = process
        SCENARIO_KEYS[key] = (signature, run_id)
        if 'patrol' in request:
            plan['timeout_s'] = request['timeout_s']
        _start_live_relay(run_id, plan)
        threading.Thread(target=_scenario_watch,
                         args=(run_id, process, state_path, str(output_path)),
                         kwargs={'expected_scenario': 'selfbuilt'},
                         daemon=True).start()
        threading.Thread(target=_scenario_local_watch,
                         args=(run_id, process, state_path), daemon=True).start()
        audit_json(client, 'task_dispatch', key=key, result='ok',
                   detail='selfbuilt/%s' % request.get('map_id', ''))
        return 202, {'ok': True, 'duplicate': False, 'run': state}


def dispatch_test_task(client, body):
    try:
        prepared = test_tasks.prepare_dispatch(body, root=ROOT)
    except test_tasks.TaskError as error:
        key = body.get('idempotency_key', '') if isinstance(body, dict) else ''
        audit_json(client, 'task_dispatch', key=key, result='reject', detail=str(error))
        return 400, {'ok': False, 'error': str(error)}
    key = body.get('idempotency_key', '')
    if prepared['kind'] == 'scenario':
        code, payload = dispatch_scenario(client, prepared['scenario_request'])
    elif prepared['kind'] == 'mapped_app':
        code, payload = dispatch_mapped_app(client, prepared['mapped_request'])
    elif prepared['kind'] == 'sim_tool':
        code, payload = launch_sim_tool_task(client, prepared['tool_request'])
    else:
        kind = 'gate' if prepared['kind'] == 'r5_gate' else 'matrix'
        code, payload = launch_r5_task(client, kind, prepared.get('r5_body') or {})
    audit_json(client, 'task_dispatch', key=key,
               result='ok' if code in (200, 202) else 'fail',
               detail='%s code=%s' % (prepared.get('task_id', ''), code))
    return code, payload


def _tool_log(log_path, message):
    try:
        Path(log_path).parent.mkdir(parents=True, exist_ok=True)
        with open(log_path, 'a', encoding='utf-8') as handle:
            handle.write('[%s] %s\n' % (time.strftime('%Y-%m-%dT%H:%M:%S'), message))
    except OSError:
        pass


def _sim_tool_worker(run_id, request, state_path, log_path, output_path,
                     stop_event=None):
    def log(message):
        _tool_log(log_path, message)

    def save_state(**updates):
        with SCENARIO_LOCK:
            state = _read_scenario_state(run_id) or {'ok': True, 'run_id': run_id}
            state.update(updates)
            state['updated_at'] = time.strftime('%Y-%m-%dT%H:%M:%S')
            capability.write_json_atomic(Path(state_path), state)

    try:
        save_state(status='running', updated_at=time.strftime('%Y-%m-%dT%H:%M:%S'))
        result = sim_tools.execute_tool(
            request, STACKS,
            lambda stack, selected_world=None: start_stack(
                stack, selected_world=selected_world, allow_stale=True),
            stop_stack, stack_log, log, time.sleep,
            manual_event=stop_event if request.get('manual') else None,
            stop_event=stop_event)
        if request.get('tool') in ('mapping_save', 'mapping_auto'):
            collection_maps = []
            for item in result.get('stop_results') or []:
                message = item.get('message') or ''
                if 'saved ' not in message:
                    continue
                saved_rel = message.split('saved ', 1)[1].strip()
                try:
                    info = selfbuilt_maps.save_mapping_capture(
                        ROOT, saved_rel, request, run_id=run_id)
                except selfbuilt_maps.SelfbuiltMapError as error:
                    log('collection map save failed: %s' % error)
                    result.setdefault('failures', []).append(
                        'collection map save failed: %s' % error)
                    result['ok'] = False
                    continue
                item['message'] = message.replace(saved_rel, info['path'])
                collection_maps.append(info)
                log('collection map saved: %s (%s)' % (info['map_id'], info['path']))
            result['collection_maps'] = collection_maps
        ok = bool(result.get('ok'))
        stopped = bool(stop_event is not None and stop_event.is_set())
        manual_mapping = bool(request.get('manual') and request.get('tool') == 'mapping_save')
        cancelled = stopped and not manual_mapping
        if cancelled:
            result['cancelled'] = True
        capability.write_json_atomic(Path(output_path), result)
        if cancelled:
            status = 'cancelled'
            success = False
            error = 'stopped by user' if ok else '; '.join(result.get('failures') or ['tool failed'])
        else:
            status = 'done' if ok else 'failed'
            success = ok
            error = '' if ok else '; '.join(result.get('failures') or ['tool failed'])
        log('tool %s finished: %s' % (
            request['tool'], 'cancelled' if cancelled else ('ok' if ok else 'failed')))
        save_state(status=status, success=success,
                   returncode=0 if ok else 1,
                   error=error, stopped=stopped, cancelled=cancelled,
                   output_ready=True,
                   finished_at=time.strftime('%Y-%m-%dT%H:%M:%S'))
    except Exception as error:  # noqa: BLE001
        log('tool worker error: %r' % (error,))
        try:
            save_state(status='failed', success=False, returncode=1,
                       error=str(error),
                       finished_at=time.strftime('%Y-%m-%dT%H:%M:%S'))
        except OSError:
            pass
    finally:
        if request.get('tool') == 'mapping_save' and request.get('manual'):
            reset_teleop_for_run(run_id)
        with SCENARIO_LOCK:
            TOOL_RUNS.pop(run_id, None)
            TOOL_STOP_EVENTS.pop(run_id, None)


def launch_sim_tool_task(client, request):
    try:
        _scenario_runs_dir()
        validated = sim_tools.validate_tool_request(request)
    except ValueError as error:
        audit_json(client, 'tool_dispatch', key=request.get('idempotency_key', ''),
                   result='reject', detail=str(error))
        return 400, {'ok': False, 'error': str(error)}
    key = request.get('idempotency_key', '')
    signature = canonical({k: v for k, v in request.items()
                           if k not in ('idempotency_key', 'task_label')})
    with SCENARIO_LOCK:
        previous = TOOL_KEYS.get(key)
        if previous is not None:
            if previous[0] == signature:
                state = _read_scenario_state(previous[1]) or {'run_id': previous[1]}
                audit_json(client, 'tool_dispatch', key=key, result='duplicate')
                return 200, {'ok': True, 'duplicate': True, 'run': state}
            audit_json(client, 'tool_dispatch', key=key, result='conflict',
                       detail='same key different payload')
            return 409, {'ok': False, 'error': 'idempotency key reused with different payload'}
        for active_id, process in list(SCENARIO_PROCESSES.items()):
            if process.poll() is None:
                return 409, {'ok': False, 'error': 'scenario run already active: %s' % active_id}
            SCENARIO_PROCESSES.pop(active_id, None)
        for active_id in list(TOOL_RUNS):
            return 409, {'ok': False, 'error': 'scenario run already active: %s' % active_id}
        run_id = 'run-' + time.strftime('%Y%m%d-%H%M%S') + '-' + uuid.uuid4().hex[:6]
        host_dir = _scenario_runs_dir() / run_id
        log_path = _scenario_runs_dir() / (run_id + '.log')
        state_path = _scenario_state_path(run_id)
        output_path = host_dir / 'result.json'
        now = time.strftime('%Y-%m-%dT%H:%M:%S')
        state = {
            'ok': True, 'run_id': run_id, 'status': 'starting',
            'scenario': 'sim_tool', 'case': validated['tool'],
            'algorithm': validated['tool'], 'roles': {}, 'bt_tree': '',
            'mode': 'execute', 'window_id': None, 'port': None,
            'timeout_s': validated['duration_s'],
            'manual': validated['manual'],
            'task_kind': request.get('task_kind') or 'free',
            'task_id': request.get('task_id') or '',
            'task_label': request.get('task_label') or '',
            'tool': validated['tool'], 'world': validated.get('world') or '',
            'duration_s': validated['duration_s'],
            'record_bag': validated['record_bag'],
            'teleop_capable': bool(
                validated['manual'] and validated['tool'] == 'mapping_save'
                and (request.get('task_kind') or '') == 'free_mapping'),
            'visualize': False,
            'command': 'internal sim_tool %s (%s)' % (
                validated['tool'],
                'manual start/stop' if validated['manual']
                else '%ss' % validated['duration_s']),
            'output_path': str(output_path), 'log_path': str(log_path),
            'created_at': now, 'updated_at': now, 'started_at': now,
            'finished_at': None, 'returncode': None, 'error': '',
        }
        try:
            host_dir.mkdir(parents=True, exist_ok=True)
            capability.write_json_atomic(state_path, state)
        except OSError as error:
            return 503, {'ok': False, 'error': 'cannot create run directory: %s' % error}
        TOOL_RUNS[run_id] = True
        TOOL_KEYS[key] = (signature, run_id)
        stop_event = threading.Event()
        TOOL_STOP_EVENTS[run_id] = stop_event
    threading.Thread(target=_sim_tool_worker,
                     args=(run_id, dict(request), str(state_path), str(log_path),
                           str(output_path), stop_event), daemon=True).start()
    audit_json(client, 'tool_dispatch', key=key, result='ok',
               detail='%s/%s' % (
                   validated['tool'],
                   'manual' if validated['manual'] else validated['duration_s']))
    return 202, {'ok': True, 'duplicate': False, 'run': state}


def _r5_runs_dir():
    return r5_tasks.runs_dir(paths.DATA_DIR)


def _r5_state_path(run_id):
    if not isinstance(run_id, str) or not r5_tasks.RUN_ID_RE.fullmatch(run_id):
        return None
    return _r5_runs_dir() / (run_id + '.json')


def _read_r5_state(run_id):
    path = _r5_state_path(run_id)
    if path is None or not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    return payload if isinstance(payload, dict) else None


def _container_run_pids(pattern):
    try:
        result = docker(['exec', 'ros1-slam-sim-viz', 'pgrep', '-f', pattern], timeout=10)
    except (OSError, subprocess.SubprocessError) as error:
        return [], str(error)
    if result.returncode == 1:
        return [], ''
    if result.returncode != 0:
        return [], (result.stderr or result.stdout or 'pgrep rc=%s' % result.returncode).strip()
    pids = [token for token in (result.stdout or '').split() if token.isdigit()]
    return pids, ''


def _signal_scenario_run(run_id, state, process):
    if state.get('observed'):
        try:
            (_scenario_runs_dir() / run_id / 'cancel.request').touch(exist_ok=True)
        except OSError as error:
            return False, str(error)
        return True, 'cancel requested'
    run_token = re.escape(run_id)
    command = state.get('command') or ''
    if state.get('scenario') == 'selfbuilt' or 'app_runner.py' in command:
        pattern = r'^(/usr/bin/)?python3 .*app_runner\.py .*%s' % run_token
    else:
        pattern = r'^(/usr/bin/)?python3 .*two_floor_nav\.py .*%s' % run_token
    pids, error = _container_run_pids(pattern)
    if pids:
        try:
            result = docker(['exec', 'ros1-slam-sim-viz', 'kill', '-INT'] + pids, timeout=10)
        except (OSError, subprocess.SubprocessError) as exc:
            return False, str(exc)
        if result.returncode != 0:
            return False, (result.stderr or result.stdout or 'kill rc=%s' % result.returncode).strip()
        return True, 'SIGINT container pid(s) %s' % ','.join(pids)
    if error:
        return False, error
    try:
        os.killpg(process.pid, signal.SIGINT)
    except OSError as exc:
        return False, 'container process missing; host signal failed: %s' % exc
    return True, 'SIGINT host process group (container pid not found)'


def stop_task_run(client, run_id):
    def finish(code, payload, result, detail=''):
        audit_json(client, 'task_stop', key=str(run_id or ''), result=result, detail=detail)
        return code, payload

    state = _read_scenario_state(run_id)
    kind = None
    if state is not None:
        kind = 'sim_tool' if state.get('scenario') == 'sim_tool' else 'scenario'
    else:
        state = _read_r5_state(run_id)
        if state is not None:
            kind = 'r5'
    if state is None:
        return finish(404, {'ok': False, 'error': 'unknown task run'},
                      'reject', 'unknown task run')
    if state.get('status') in ('done', 'failed', 'cancelled'):
        return finish(409, {'ok': False, 'error': 'run already finished'},
                      'reject', 'already finished: %s' % state.get('status'))
    if state.get('stop_requested'):
        return finish(202, {'ok': True, 'stopping': True, 'already_requested': True,
                            'run': state}, 'ok', 'already_requested')
    if kind == 'sim_tool':
        with SCENARIO_LOCK:
            event = TOOL_STOP_EVENTS.get(run_id)
            if event is None:
                error = ('manual mapping run is not active'
                         if state.get('tool') == 'mapping_save' and state.get('manual')
                         else 'tool run is not active')
                return finish(409, {'ok': False, 'error': error}, 'reject', error)
            latest = _read_scenario_state(run_id) or state
            if latest.get('stop_requested'):
                return finish(202, {'ok': True, 'stopping': True, 'already_requested': True,
                                    'run': latest}, 'ok', 'already_requested')
            latest['stop_requested'] = True
            latest['updated_at'] = time.strftime('%Y-%m-%dT%H:%M:%S')
            path = _scenario_state_path(run_id)
            if path is not None:
                try:
                    capability.write_json_atomic(path, latest)
                except OSError as error:
                    detail = 'cannot update run state: %s' % error
                    return finish(503, {'ok': False, 'error': detail}, 'fail', detail)
        if state.get('tool') == 'mapping_save' and state.get('manual'):
            reset_teleop_for_run(run_id)
        event.set()
        return finish(202, {'ok': True, 'stopping': True, 'run': latest},
                      'ok', 'sim_tool/%s' % state.get('tool'))
    if kind == 'scenario':
        with SCENARIO_LOCK:
            process = SCENARIO_PROCESSES.get(run_id)
            if process is None or process.poll() is not None:
                return finish(409, {'ok': False, 'error': 'scenario run is not active'},
                              'reject', 'scenario run is not active')
            latest = _read_scenario_state(run_id) or state
            if latest.get('stop_requested'):
                return finish(202, {'ok': True, 'stopping': True, 'already_requested': True,
                                    'run': latest}, 'ok', 'already_requested')
            latest['stop_requested'] = True
            latest['updated_at'] = time.strftime('%Y-%m-%dT%H:%M:%S')
            path = _scenario_state_path(run_id)
            if path is not None:
                try:
                    capability.write_json_atomic(path, latest)
                except OSError as error:
                    detail = 'cannot update run state: %s' % error
                    return finish(503, {'ok': False, 'error': detail}, 'fail', detail)
        ok, detail = _signal_scenario_run(run_id, latest, process)
        if not ok:
            with SCENARIO_LOCK:
                current = _read_scenario_state(run_id) or latest
                current.pop('stop_requested', None)
                current['updated_at'] = time.strftime('%Y-%m-%dT%H:%M:%S')
                path = _scenario_state_path(run_id)
                if path is not None:
                    try:
                        capability.write_json_atomic(path, current)
                    except OSError:
                        pass
            return finish(503, {'ok': False, 'error': 'cannot stop scenario run: %s' % detail},
                          'fail', detail)
        return finish(202, {'ok': True, 'stopping': True, 'run': latest, 'signal': detail},
                      'ok', detail)
    with R5_LOCK:
        process = R5_PROCESSES.get(run_id)
        if process is None or process.poll() is not None:
            return finish(409, {'ok': False, 'error': 'R5 run is not active'},
                          'reject', 'R5 run is not active')
        latest = _read_r5_state(run_id) or state
        if latest.get('stop_requested'):
            return finish(202, {'ok': True, 'stopping': True, 'already_requested': True,
                                'run': latest}, 'ok', 'already_requested')
        latest['stop_requested'] = True
        latest['updated_at'] = time.strftime('%Y-%m-%dT%H:%M:%S')
        path = _r5_state_path(run_id)
        if path is not None:
            try:
                capability.write_json_atomic(path, latest)
            except OSError as error:
                detail = 'cannot update run state: %s' % error
                return finish(503, {'ok': False, 'error': detail}, 'fail', detail)
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except OSError:
            try:
                process.terminate()
            except OSError as error:
                if path is not None:
                    latest.pop('stop_requested', None)
                    latest['updated_at'] = time.strftime('%Y-%m-%dT%H:%M:%S')
                    try:
                        capability.write_json_atomic(path, latest)
                    except OSError:
                        pass
                detail = 'cannot stop R5 run: %s' % error
                return finish(503, {'ok': False, 'error': detail}, 'fail', detail)
    return finish(202, {'ok': True, 'stopping': True, 'run': latest},
                  'ok', 'r5/%s' % state.get('task'))


def list_r5_runs():
    base = _r5_runs_dir()
    if not base.is_dir():
        return []
    try:
        files = sorted(base.glob('*.json'), key=lambda item: item.stat().st_mtime, reverse=True)
    except OSError:
        return []
    runs = []
    for path in files[:20]:
        state = _read_r5_state(path.stem)
        if state is not None:
            runs.append(state)
    return runs


def r5_log_tail(run_id, lines=120):
    path = _r5_runs_dir() / (run_id + '.log')
    if not path.is_file():
        return ''
    try:
        text = path.read_text(encoding='utf-8', errors='replace')
    except OSError:
        return ''
    return '\n'.join(text.splitlines()[-int(lines):])


def _r5_watch(run_id, process, state_path):
    code = process.wait()
    with R5_LOCK:
        state = _read_r5_state(run_id) or {'ok': True, 'run_id': run_id}
        state['returncode'] = code
        if state.get('stop_requested'):
            state['status'] = 'cancelled'
            state['success'] = False
            state['stopped'] = True
            state['error'] = 'stopped by user'
        else:
            state['status'] = 'done' if code == 0 else 'failed'
            state['success'] = code == 0
            if code != 0:
                state['error'] = 'runner exited with code %s' % code
        state['finished_at'] = time.strftime('%Y-%m-%dT%H:%M:%S')
        state['updated_at'] = state['finished_at']
        try:
            capability.write_json_atomic(state_path, state)
        except OSError:
            pass
        R5_PROCESSES.pop(run_id, None)


def launch_r5_task(client, kind, body):
    if not isinstance(body, dict):
        body = {}
    with R5_LOCK:
        for active_id, process in list(R5_PROCESSES.items()):
            if process.poll() is None:
                audit_json(client, 'r5_' + kind, result='conflict',
                           detail='active R5 task %s' % active_id)
                return 409, {'ok': False, 'error': 'R5 task already active: %s' % active_id}
            R5_PROCESSES.pop(active_id, None)
        run_id = 'r5-' + time.strftime('%Y%m%d-%H%M%S') + '-' + uuid.uuid4().hex[:6]
        try:
            if kind == 'gate':
                plan = r5_tasks.build_gate_plan(ROOT, paths.DATA_DIR, run_id)
            elif kind == 'matrix':
                plan = r5_tasks.build_matrix_plan(ROOT, paths.DATA_DIR, run_id)
            else:
                raise r5_tasks.R5Error('unsupported R5 task')
        except r5_tasks.R5Error as error:
            audit_json(client, 'r5_' + kind, result='reject', detail=str(error))
            return 400, {'ok': False, 'error': str(error)}
        state_path = Path(plan['state_path'])
        log_path = Path(plan['log_path'])
        now = time.strftime('%Y-%m-%dT%H:%M:%S')
        state = {
            'ok': True, 'run_id': run_id, 'task': kind, 'status': 'starting',
            'workspace': plan.get('workspace') or '',
            'workspace_path': plan.get('workspace_path') or '',
            'evidence_dir': plan.get('evidence_dir') or '',
            'output_path': plan.get('output_path') or '',
            'command': plan.get('preview') or '',
            'created_at': now, 'updated_at': now, 'started_at': now,
            'finished_at': None, 'returncode': None, 'error': '',
        }
        try:
            state_path.parent.mkdir(parents=True, exist_ok=True)
            Path(plan['host_dir']).mkdir(parents=True, exist_ok=True)
            capability.write_json_atomic(state_path, state)
            with open(log_path, 'wb') as log_handle:
                process = subprocess.Popen(
                    plan['argv'], cwd=plan['cwd'], stdout=log_handle,
                    stderr=subprocess.STDOUT, start_new_session=True)
        except OSError as error:
            state.update(status='failed', error='cannot start R5 task: %s' % error,
                         finished_at=time.strftime('%Y-%m-%dT%H:%M:%S'))
            try:
                capability.write_json_atomic(state_path, state)
            except OSError:
                pass
            audit_json(client, 'r5_' + kind, result='fail', detail=str(error))
            return 503, {'ok': False, 'error': state['error'], 'run': state}
        state.update(status='running', pid=process.pid,
                     updated_at=time.strftime('%Y-%m-%dT%H:%M:%S'))
        capability.write_json_atomic(state_path, state)
        R5_PROCESSES[run_id] = process
        threading.Thread(target=_r5_watch,
                         args=(run_id, process, state_path), daemon=True).start()
        detail = run_id + (' ' + plan['workspace'] if plan.get('workspace') else '')
        audit_json(client, 'r5_' + kind, result='ok', detail=detail)
        return 202, {'ok': True, 'run': state}


def _bench_runs_dir():
    return capability.runs_dir()


def _bench_state_path(run_id):
    if not isinstance(run_id, str) or not capability_runner.RUN_ID_RE.match(run_id):
        return None
    return _bench_runs_dir() / (run_id + '.json')


def _read_bench_state(run_id):
    path = _bench_state_path(run_id)
    if path is None or not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    return payload if isinstance(payload, dict) else None


def list_bench_runs():
    base = _bench_runs_dir()
    if not base.is_dir():
        return []
    try:
        files = sorted(base.glob('*.json'), key=lambda item: item.stat().st_mtime, reverse=True)
    except OSError:
        return []
    runs = []
    for path in files[:20]:
        state = _read_bench_state(path.stem)
        if state is not None:
            runs.append(state)
    return runs


def _bench_watch(run_id, process):
    code = process.wait()
    with BENCH_LOCK:
        state = _read_bench_state(run_id)
        if state is None:
            state = {'ok': True, 'run_id': run_id, 'status': 'failed' if code else 'done',
                     'error': 'runner exited without state (code %s)' % code,
                     'finished_at': time.strftime('%Y-%m-%dT%H:%M:%S')}
        elif state.get('status') in ('starting', 'running'):
            state['status'] = 'failed' if code else 'done'
            state['error'] = state.get('error') or ('runner exited with code %s' % code)
            state['finished_at'] = 0
            state['finished_at'] = time.strftime('%Y-%m-%dT%H:%M:%S')
            state['updated_at'] = state['finished_at']
        if state.get('status') in ('failed', 'done') and _bench_state_path(run_id) is not None:
            try:
                capability.write_json_atomic(_bench_state_path(run_id), state)
            except OSError:
                pass
        BENCH_PROCESSES.pop(run_id, None)


class BenchConflictError(RuntimeError):
    pass


def launch_bench(body):
    options = capability_runner.validate_options(body, check_assets=True)
    python = capability_runner.default_python()
    if not Path(python).is_file():
        raise capability_runner.RunnerError(
            'MuJoCo python not found: %s (set LITE3_DEMO_PY)' % python)
    with BENCH_LOCK:
        for active_id, process in list(BENCH_PROCESSES.items()):
            if process.poll() is None:
                raise BenchConflictError('benchmark already running: %s' % active_id)
            BENCH_PROCESSES.pop(active_id, None)
        run_id = time.strftime('%Y%m%d-%H%M%S-') + uuid.uuid4().hex[:6]
        state_path = _bench_state_path(run_id)
        total_trials = (len(options['terrains']) * len(options['speeds'])
                        * options['trials_per_cell'])
        starting = {
            'ok': True, 'run_id': run_id, 'status': 'starting',
            'started_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
            'updated_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
            'finished_at': None, 'robot_id': options['robot_id'],
            'policy': options['policy'], 'speeds': options['speeds'],
            'terrains': options['terrains'],
            'trials_per_cell': options['trials_per_cell'],
            'total_trials': total_trials, 'completed_trials': 0,
            'passed': 0, 'failed': 0, 'current': {}, 'error': '',
        }
        capability.write_json_atomic(state_path, starting)
        argv = capability_runner.build_argv(python, options, run_id=run_id)
        log_path = _bench_runs_dir() / (run_id + '.log')
        try:
            with open(log_path, 'wb') as log_handle:
                process = subprocess.Popen(
                    argv, cwd=str(ROOT), stdout=log_handle, stderr=subprocess.STDOUT,
                    start_new_session=True)
        except OSError as error:
            starting.update(status='failed', error=str(error),
                            finished_at=time.strftime('%Y-%m-%dT%H:%M:%S'))
            capability.write_json_atomic(state_path, starting)
            raise capability_runner.RunnerError('cannot start benchmark: %s' % error) from error
        BENCH_PROCESSES[run_id] = process
        threading.Thread(target=_bench_watch, args=(run_id, process), daemon=True).start()
        return _read_bench_state(run_id) or starting


def audit_json(client, action, task_id='', key='', result='ok', detail=''):
    """D4.1 append-only JSONL audit (0600); stack actions also land here."""
    try:
        Path(DIR).mkdir(parents=True, exist_ok=True)
        record = {
            'ts': time.strftime('%Y-%m-%dT%H:%M:%S'),
            'client': normalize_ip(client),
            'local': classify_client(client)[0],
            'action': action,
            'task_id': task_id or '',
            'idempotency_key': key or '',
            'result': result,
            'detail': (detail or '')[:300],
        }
        path = Path(DIR) / AUDIT_JSONL
        with LOCK:
            fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            with os.fdopen(fd, 'a', encoding='utf-8') as handle:
                handle.write(json.dumps(record, ensure_ascii=False) + '\n')
            try:
                os.chmod(str(path), 0o600)
            except OSError:
                pass
    except OSError:
        pass


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=False)


TASKS = {}
MISSION = {'next': 1}
TASK_LOCK = threading.RLock() if False else None  # placeholder; LOCK is shared below


def task_id_for(key, body=None):
    digest = hashlib.sha256(key.encode('utf-8')).hexdigest()
    return 'task-' + digest[:12]


def validate_task(body):
    if not isinstance(body, dict):
        return 'body must be an object'
    if body.get('type') not in TASK_TYPES:
        return 'unsupported task type'
    key = body.get('idempotency_key')
    if not isinstance(key, str) or not (8 <= len(key) <= 128):
        return 'idempotency_key required (8..128 chars)'
    map_info = body.get('map') or {}
    if not isinstance(map_info.get('id'), str) or not map_info.get('id'):
        return 'map.id required'
    if map_info.get('version') in (None, ''):
        return 'map.version required'
    generation = body.get('generation')
    if not isinstance(generation, int) or generation < 1:
        return 'generation must be a positive integer'
    if body.get('type') == 'goal3d':
        goal = body.get('goal')
        if not isinstance(goal, dict):
            return 'goal required'
        for axis in ('x', 'y'):
            if not isinstance(goal.get(axis), (int, float)):
                return 'goal.%s must be numeric' % axis
        if not goal.get('surface_id'):
            return 'goal.surface_id required'
    start = body.get('start')
    if start is not None:
        if not isinstance(start, dict):
            return 'start must be an object'
        for axis in ('x', 'y'):
            if not isinstance(start.get(axis), (int, float)):
                return 'start.%s must be numeric' % axis
    if body.get('type') == 'start3d' and start is None:
        return 'start required for start3d'
    return None


def submit_task(client, body):
    """Create or replay a task; returns (code, payload)."""
    problem = validate_task(body)
    if problem:
        audit_json(client, 'task_submit', result='reject', detail=problem)
        return 400, {'ok': False, 'error': problem}
    key = body['idempotency_key']
    task_id = task_id_for(key, body)
    with LOCK:
        existing = TASKS.get(task_id)
        if existing is not None:
            if canonical(existing['request']) == canonical(body):
                audit_json(client, 'task_submit', task_id=task_id, key=key,
                           result='duplicate')
                return 200, {'ok': True, 'duplicate': True,
                             'task': public_task(existing)}
            audit_json(client, 'task_submit', task_id=task_id, key=key,
                       result='conflict', detail='same key different payload')
            return 409, {'ok': False, 'error': 'idempotency key reused with different payload'}
        mission_id = MISSION['next']
        MISSION['next'] += 1
        record = {'task_id': task_id, 'request': body, 'state': 'accepted',
                  'cancel_requested': False, 'created': time.time(),
                  'mission_id': mission_id}
        TASKS[task_id] = record
        Path(DIR).mkdir(parents=True, exist_ok=True)
        queue = Path(DIR) / TASKS_DIR_NAME
        queue.mkdir(exist_ok=True)
        payload = {'task_id': task_id, 'request': body, 'state': 'accepted'}
        path = queue / (task_id + '.json')
        with open(path, 'w', encoding='utf-8') as handle:
            json.dump(payload, handle, ensure_ascii=False)
        try:
            os.chmod(str(path), 0o600)
        except OSError:
            pass
        audit_json(client, 'task_submit', task_id=task_id, key=key, result='ok')
        return 200, {'ok': True, 'duplicate': False, 'task': public_task(record)}



def run_spec_digest(suite_ids):
    # mirrors navigation/verification/verification/spec.py digest rule
    return hashlib.sha1(','.join(suite_ids).encode('utf-8')).hexdigest()[:12]


def summarize_run(bundle):
    spec = bundle.get('run_spec') or {}
    records = bundle.get('records') or []
    suite_ids = list(spec.get('suite_ids') or [])
    criteria_ids = list(spec.get('criteria_ids') or [])
    problems = []
    if not spec.get('spec_id') or not spec.get('plan_id') or not suite_ids:
        problems.append('run_spec incomplete')
    else:
        digest = run_spec_digest(suite_ids)
        if not str(spec.get('spec_id')).endswith(digest):
            problems.append('spec digest mismatch')
    seen = {}
    for record in records:
        suite = record.get('suite_id')
        seen.setdefault(suite, []).append(record)
    duplicates = [k for k, v in seen.items() if len(v) > 1]
    missing = [s for s in suite_ids if s not in seen]
    extra = [k for k in seen if k not in suite_ids]
    if duplicates:
        problems.append('duplicate: %s' % duplicates[:3])
    if missing:
        problems.append('missing: %s' % missing[:3])
    if extra:
        problems.append('extra: %s' % extra[:3])
    counts = {}
    for record in records:
        status = record.get('status')
        counts[status] = counts.get(status, 0) + 1
    denominator = len(suite_ids)
    expected = len(criteria_ids) if criteria_ids else denominator
    verdict = 'INVALID' if problems else (
        'PASS' if denominator and counts.get('PASS', 0) == denominator else 'FAIL')
    return {
        'spec_id': spec.get('spec_id'), 'plan_id': spec.get('plan_id'),
        'scenario_id': spec.get('scenario_id'),
        'digest': run_spec_digest(suite_ids) if suite_ids else None,
        'denominator': denominator, 'criteria': expected,
        'counts': counts, 'verdict': verdict,
        'problems': problems,
    }


def list_runs():
    folder = Path(RUNS_DIR)
    items = []
    if not folder.is_dir():
        return items
    for path in sorted(folder.glob('*.json'))[:50]:
        try:
            bundle = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            items.append({'file': path.name, 'verdict': 'INVALID',
                          'problems': ['unreadable']})
            continue
        summary = summarize_run(bundle)
        summary['file'] = path.name
        summary['mtime'] = int(path.stat().st_mtime)
        items.append(summary)
    return items


def active_task_guard():
    with LOCK:
        for record in TASKS.values():
            if record.get('state') in ('accepted', 'running'):
                return 'active task %s; map change refused' % record['task_id']
    return None


def public_task(record):
    body = record['request']
    return {'task_id': record['task_id'], 'state': record['state'],
            'generation': body.get('generation'), 'type': body.get('type'),
            'map': body.get('map'), 'goal': body.get('goal'),
            'cancel_requested': record['cancel_requested'],
            'created': round(record['created'], 3)}


def load_stacks():
    data = json.loads(STACKS_FILE.read_text(encoding='utf-8'))
    return {item['name']: item for item in data.get('stacks', [])}


STACKS = load_stacks()


def validate_stacks(stacks=None):
    """Fail closed when stacks.json leaves the whitelist or grows shell syntax."""
    for name, stack in (stacks or STACKS).items():
        container = stack.get('container')
        if container not in ALLOWED_CONTAINERS:
            raise ValueError('stack %s: container %r is not allowed' % (name, container))
        cmd = stack.get('cmd') or ''
        bad = sorted(set(cmd) & SHELL_META)
        if bad:
            raise ValueError('stack %s: cmd contains shell metacharacters %r' % (name, bad))
    return True


def audit(client, action, stack, ok, message):
    try:
        Path(DIR).mkdir(parents=True, exist_ok=True)
        line = '%s\t%s\t%s\t%s\t%s\t%s\n' % (
            time.strftime('%Y-%m-%dT%H:%M:%S'), normalize_ip(client), action, stack,
            'ok' if ok else 'fail', (message or '').replace('\n', ' ')[:300])
        with LOCK:
            with open(Path(DIR) / 'audit.log', 'a', encoding='utf-8') as handle:
                handle.write(line)
    except OSError:
        pass


def docker(args, timeout=20):
    return subprocess.run(['docker'] + args, capture_output=True, text=True,
                          timeout=timeout)


def stack_paths(name):
    return '%s/%s.pid' % (DIR, name), '%s/%s.log' % (DIR, name)


def simulation_setup_prefix():
    for key in ('SIM_INSTALL_PREFIX', 'HDL_INSTALL_PREFIX'):
        value = os.environ.get(key, '').strip()
        if value:
            return value.rstrip('/')
    value = os.environ.get('NAV_INSTALL_PREFIX', '').strip()
    if value:
        return value.rstrip('/')
    data_root = Path(os.environ.get('ROS1_SLAM_DATA_ROOT') or '/data/ros1-slam')
    if (data_root / 'ws' / 'install' / 'setup.bash').is_file():
        return paths.CONTAINER_ROOT.rstrip('/') + '/ws/install'
    return ''


def dependent_order(name, stacks=None):
    """Return stop order: dependents first, target last. Raises on a cycle."""
    stacks = stacks or STACKS
    order, visiting, visited = [], set(), set()

    def visit(current):
        if current in visiting:
            raise ValueError('dependency cycle at %s' % current)
        if current in visited:
            return
        visiting.add(current)
        current_stack = stacks.get(current) or {}
        for other in stacks.values():
            if current in (other.get('requires') or []):
                visit(other['name'])
            elif other.get('requires_world') and current_stack.get('world_stack'):
                visit(other['name'])
        visiting.remove(current)
        visited.add(current)
        order.append(current)

    visit(name)
    return order


def stack_state(stack):
    name = stack['name']
    container = stack['container']
    pidfile, _log = stack_paths(name)
    marker = stack.get('pid_match') or stack['cmd'].split()[0]
    script = (
        'if [ -f %s ]; then pid=$(cat %s); '
        'if kill -0 -- -$pid 2>/dev/null; then '
        'if [ -r /proc/$pid/cmdline ] && tr "\\0" " " < /proc/$pid/cmdline | grep -Fq -- %s; '
        'then echo "running $pid"; else echo "stale $pid"; fi; '
        'else echo "stale $pid"; fi; else echo stopped; fi'
        % (shlex.quote(pidfile), shlex.quote(pidfile), shlex.quote(marker)))
    try:
        result = docker(['exec', container, 'bash', '-lc', script], timeout=8)
    except (OSError, subprocess.SubprocessError) as error:
        return 'error', None, str(error)
    out = (result.stdout or '').strip()
    if out.startswith('running'):
        return 'running', out.split()[1], None
    if out.startswith('stale'):
        return 'stale', out.split()[1], None
    return 'stopped', None, None


def build_stack_command(stack, selected_world=None):
    choices = {item['file']: item for item in (stack.get('world_choices') or [])}
    if selected_world:
        if selected_world not in choices:
            return None, None, 'world 不在白名单：%s' % selected_world
        value = choices[selected_world].get('path') or selected_world
        if not re.fullmatch(r'[A-Za-z0-9_./-]{1,256}', value) or '..' in value:
            return None, None, 'world 路径不合法'
        template = stack.get('cmd_template')
        if not template or '{world}' not in template:
            return None, None, '该栈没有 world 模板'
        return template.replace('{world}', value), selected_world, None
    if stack.get('name') == 'loc_sim_hdl':
        try:
            prior = selfbuilt_maps.localization_prior(ROOT, stack['world'])
        except (ValueError, OSError) as error:
            return None, None, str(error)
        return stack['cmd'] + ' map_name:=' + shlex.quote(prior), stack['world'], None
    return stack['cmd'], stack.get('world'), None


def cmdline_matches(cmdline, marker):
    return bool(cmdline) and bool(marker) and marker in cmdline


def parse_master_url(master):
    parsed = urllib.parse.urlparse(str(master or ''))
    if parsed.scheme != 'http' or not parsed.hostname:
        return None
    if not re.fullmatch(r'[A-Za-z0-9_.-]{1,128}', parsed.hostname):
        return None
    try:
        port = parsed.port or 80
    except ValueError:
        return None
    if not 1 <= port <= 65535:
        return None
    return parsed.hostname, port


def probe_master(stack, timeout=4):
    parsed = parse_master_url(stack.get('master'))
    if parsed is None:
        return False, 'invalid ROS master: %r' % stack.get('master')
    host, port = parsed
    script = ('timeout %d bash -c "cat < /dev/null > /dev/tcp/%s/%d" >/dev/null 2>&1'
              % (max(1, int(timeout) - 1), host, port))
    try:
        result = docker(['exec', stack['container'], 'bash', '-lc', script],
                        timeout=timeout + 2)
    except (OSError, subprocess.SubprocessError) as error:
        return False, 'ROS master probe failed: %s' % error
    if result.returncode != 0:
        return False, 'ROS master unreachable: http://%s:%d' % (host, port)
    return True, 'ok'


def _wait_message_topics(stack, topics, deadline):
    for topic in topics:
        while True:
            remaining = deadline - time.time()
            if remaining <= 0:
                return topic
            wait_s = min(2.0, max(0.2, remaining))
            master = stack.get('master') or 'http://roscore:11312'
            script = (
                'source /opt/ros/noetic/setup.bash >/dev/null 2>&1 || true; '
                'source %s/ws/devel/setup.bash >/dev/null 2>&1 || true; '
                'export ROS_MASTER_URI=%s; ROS_HOSTNAME=$(hostname); '
                'timeout 4 python3 -c %s %s %s 2>/dev/null'
                % (paths.CONTAINER_ROOT, shlex.quote(master),
                   shlex.quote('import sys, rospy, rostopic\n'
                               'rospy.init_node("console_wait_msg", anonymous=True, disable_signals=True)\n'
                               'topic, timeout = sys.argv[1], float(sys.argv[2])\n'
                               'resolved = rostopic.get_topic_class(topic, blocking=True)\n'
                               'cls = resolved[0] if isinstance(resolved, tuple) else resolved\n'
                               'if cls is None:\n    sys.exit(2)\n'
                               'rospy.wait_for_message(topic, cls, timeout=timeout)'),
                   shlex.quote(topic), '%.2f' % wait_s))
            try:
                result = docker(['exec', stack['container'], 'bash', '-lc', script],
                                timeout=6)
                if result.returncode == 0:
                    break
            except (OSError, subprocess.SubprocessError):
                pass
            time.sleep(0.3)
    return None


def wait_stack_ready(stack, timeout=None):
    topics = list(stack.get('ready_topics') or [])
    message_topics = list(stack.get('ready_message_topics') or [])
    if not topics and not message_topics:
        return True, 'no ready topics'
    timeout = float(timeout if timeout is not None else stack.get('ready_timeout_s', 30))
    master = stack.get('master') or 'http://roscore:11312'
    deadline = time.time() + max(0.1, timeout)
    script = (
        'source /opt/ros/noetic/setup.bash >/dev/null 2>&1 || true; '
        'source %s/ws/devel/setup.bash >/dev/null 2>&1 || true; '
        'export ROS_MASTER_URI=%s; timeout 3 rostopic list 2>/dev/null'
        % (paths.CONTAINER_ROOT, shlex.quote(master)))
    missing = topics
    while True:
        try:
            result = docker(['exec', stack['container'], 'bash', '-lc', script], timeout=6)
            listed = set((result.stdout or '').split())
        except (OSError, subprocess.SubprocessError):
            listed = set()
        missing = [topic for topic in topics if topic not in listed]
        if not missing:
            break
        if time.time() >= deadline:
            return False, 'not ready (missing topics: %s)' % ','.join(missing)
        time.sleep(0.5)
    if message_topics:
        pending = _wait_message_topics(stack, message_topics, deadline)
        if pending:
            return False, 'not ready (no message on: %s)' % pending
    return True, 'ready'


def revoke_active_tasks(reason='stack_stop'):
    revoked = []
    with LOCK:
        queue = Path(DIR) / TASKS_DIR_NAME
        for task_id, record in list(TASKS.items()):
            if record.get('state') not in ('accepted', 'running'):
                continue
            record['cancel_requested'] = True
            record['state'] = 'cancel_requested'
            queue.mkdir(parents=True, exist_ok=True)
            marker = queue / (task_id + '.cancel')
            with open(marker, 'w', encoding='utf-8') as handle:
                json.dump({'task_id': task_id, 'requested': time.time(),
                           'reason': reason}, handle)
            try:
                os.chmod(str(marker), 0o600)
            except OSError:
                pass
            revoked.append(task_id)
    return revoked


def start_stack(stack, selected_world=None, allow_stale=False):
    name = stack['name']
    state, pid, error = stack_state(stack)
    if error:
        return False, error
    if state == 'running':
        return True, 'already running (pid %s)' % pid
    if state == 'stale':
        if not allow_stale:
            return False, ('stale pidfile (pid %s)：进程身份不符或已退出；'
                           '先 stop/手工清场再启动' % pid)
        if not pid or not str(pid).isdigit():
            return False, 'stale pidfile invalid pid %r；拒绝自动清理' % (pid,)
        try:
            probe = docker(['exec', stack['container'], 'bash', '-lc',
                            'if kill -0 -- -%s 2>/dev/null; then echo alive; else echo dead; fi'
                            % pid], timeout=5)
            alive = (probe.stdout or '').strip() == 'alive'
        except (OSError, subprocess.SubprocessError) as error:
            return False, 'stale pidfile probe failed: %s' % error
        if alive:
            return False, ('stale pidfile (pid %s) 进程组仍存活；拒绝自动清理，'
                           '请人工确认后清场' % pid)
        try:
            pidfile, _log = stack_paths(name)
            docker(['exec', stack['container'], 'bash', '-lc',
                    'rm -f %s' % shlex.quote(pidfile)], timeout=5)
        except (OSError, subprocess.SubprocessError):
            pass
        state, pid = 'stopped', None
    required_world = stack.get('requires_world')
    if required_world:
        caps = required_world if isinstance(required_world, list) else []
        candidates = []
        for other in STACKS.values():
            if not other.get('world_stack'):
                continue
            other_state, _other_pid, other_error = stack_state(other)
            if other_error or other_state != 'running':
                continue
            have = other.get('world_capabilities') or []
            if all(capability in have for capability in caps):
                candidates.append(other)
        if not candidates:
            need = ' + '.join(caps) if caps else '一个 Gazebo world'
            return False, '先启动提供 %s 的 world 栈' % need
    requires = stack.get('requires') or []
    for required in requires:
        other = STACKS.get(required)
        if not other:
            return False, 'requires unknown stack %s' % required
        rstate, _rpid, rerr = stack_state(other)
        if rerr or rstate != 'running':
            return False, '先启动 %s（requires %s）' % (other.get('label', required), required)
    if stack.get('world_stack'):
        for other in STACKS.values():
            if other['name'] == name or not other.get('world_stack'):
                continue
            rstate, _rpid, rerr = stack_state(other)
            if not rerr and rstate == 'running':
                return False, '先停止 %s（同一时间只起一个 Gazebo world）' % other.get('label', other['name'])
    master_ok, master_message = probe_master(stack)
    if not master_ok:
        return False, master_message
    cmd, effective_world, error = build_stack_command(stack, selected_world)
    if error:
        return False, error
    dirs = list(stack.get('ensure_dirs') or [])
    save_rel = stack.get('save_map')
    if save_rel:
        dirs.append(str(Path(save_rel).parent))
    for rel in dirs:
        try:
            selfbuilt_maps.local(ROOT, rel).mkdir(parents=True, exist_ok=True)
        except (ValueError, OSError) as error:
            return False, str(error)
    pidfile, logfile = stack_paths(name)
    master = stack.get('master') or 'http://roscore:11312'
    prefix = simulation_setup_prefix()
    if prefix:
        sources = ('source /opt/ros/noetic/setup.bash; '
                   'source %s/setup.bash; ' % shlex.quote(prefix))
    else:
        sources = (
            'source /opt/ros/noetic/setup.bash; '
            'source %s/ws/devel/setup.bash; '
            '[ -f %s/subprojects/simulation/ws/devel/setup.bash ] && '
            'source %s/subprojects/simulation/ws/devel/setup.bash --extend; '
            % (paths.CONTAINER_ROOT, paths.CONTAINER_ROOT, paths.CONTAINER_ROOT))
    setup = (
        sources +
        'export ROS_MASTER_URI=%s; export ROS_HOSTNAME=$(hostname); '
        'cd %s; exec %s'
        % (shlex.quote(master), paths.CONTAINER_ROOT, cmd))
    outer = (
        'mkdir -p %s; setsid nohup bash -lc %s > %s 2>&1 < /dev/null & '
        'echo $! > %s'
        % (shlex.quote(DIR), shlex.quote(setup), shlex.quote(logfile),
           shlex.quote(pidfile)))
    try:
        result = docker(['exec', '-d', stack['container'], 'bash', '-lc', outer],
                        timeout=10)
    except (OSError, subprocess.SubprocessError) as error:
        return False, str(error)
    if result.returncode != 0:
        return False, (result.stderr or result.stdout or 'docker exec failed').strip()
    time.sleep(1.5)
    state, pid, error = stack_state(stack)
    if error:
        return False, error
    if state != 'running':
        try:
            pidfile, _log = stack_paths(name)
            docker(['exec', stack['container'], 'bash', '-lc',
                    'rm -f %s' % shlex.quote(pidfile)], timeout=5)
        except (OSError, subprocess.SubprocessError):
            pass
        return False, '启动后未保持运行；看日志：%s' % logfile
    ready_ok, ready_message = wait_stack_ready(stack)
    if not ready_ok:
        stop_stack(stack, cascade=False)
        return False, '启动后未就绪：%s；已停止；看日志：%s' % (ready_message, logfile)
    if stack.get('world_choices') and effective_world:
        try:
            Path(DIR).mkdir(parents=True, exist_ok=True)
            (Path(DIR) / (name + '.world')).write_text(effective_world, encoding='utf-8')
        except OSError:
            pass
    return True, 'started (pid %s)' % pid


def finalize_saved_map(stack):
    """Stage the raw LIO PCD captured under the console data dir for a tool run.

    The mapping_save task worker then moves it into
    data/gazebo/collections/<world>/<mapYYYYMMDDNN>/ with info.json; the
    staging directory is not a planning map directory.
    """
    save_rel = stack.get('save_map')
    if not save_rel:
        return None
    sample = ROOT / save_rel
    if not (sample.exists() and sample.stat().st_size > 0):
        return None
    archive = sample.parent / 'archive'
    archive.mkdir(parents=True, exist_ok=True)
    name = 'map_' + time.strftime('%Y%m%d_%H%M%S') + '.pcd'
    shutil.move(str(sample), str(archive / name))
    return 'saved ' + str(Path(save_rel).parent / 'archive' / name)


def stop_stack(stack, cascade=True):
    name = stack['name']
    container = stack['container']
    revoked = revoke_active_tasks('stack_stop:' + name)
    stopped_dependents = []
    errors = []
    if cascade:
        try:
            order = dependent_order(name)
        except ValueError as error:
            return False, str(error)
        for other_name in order[:-1]:
            other = STACKS.get(other_name)
            if not other:
                continue
            other_state, _other_pid, other_error = stack_state(other)
            if other_error:
                errors.append('%s: %s' % (other_name, other_error))
                continue
            if other_state != 'running':
                continue
            ok, message = stop_stack(other, cascade=False)
            if ok:
                stopped_dependents.append(other_name)
            else:
                errors.append('%s: %s' % (other_name, message))
    pidfile, _log = stack_paths(name)
    state, pid, error = stack_state(stack)
    if error:
        return False, error
    if state != 'running':
        try:
            docker(['exec', container, 'bash', '-lc', 'rm -f %s' % shlex.quote(pidfile)],
                   timeout=5)
        except (OSError, subprocess.SubprocessError):
            pass
        saved = finalize_saved_map(stack)
        suffix = ''
        if revoked:
            suffix += '；停前撤权取消 %d 个任务' % len(revoked)
        if stopped_dependents:
            suffix += '；级联停止 ' + ', '.join(stopped_dependents)
        if errors:
            suffix += '；依赖错误 ' + '; '.join(errors)
        return not errors, 'not running' + suffix + ('；' + saved if saved else '')
    marker = stack.get('pid_match') or stack['cmd'].split()[0]
    try:
        ident = docker(['exec', container, 'bash', '-lc',
                        'tr "\\0" " " < /proc/%s/cmdline 2>/dev/null || true' % pid],
                       timeout=5)
        cmdline = (ident.stdout or '')
    except (OSError, subprocess.SubprocessError) as error:
        cmdline = ''
    if not cmdline_matches(cmdline, marker):
        return False, ('pid %s 的 cmdline 不含 pid_match=%r；拒绝发送信号（防误杀）'
                       % (pid, marker))
    timeout = float(stack.get('stop_timeout', 10))
    stages = [('INT', timeout), ('TERM', 5), ('KILL', 2)]
    for sig, wait in stages:
        try:
            docker(['exec', container, 'bash', '-lc',
                    'kill -%s -- -%s 2>/dev/null || true' % (sig, pid)], timeout=5)
        except (OSError, subprocess.SubprocessError):
            pass
        deadline = time.time() + wait
        while time.time() < deadline:
            state, _pid, error = stack_state(stack)
            if error or state != 'running':
                break
            time.sleep(0.3)
        if state != 'running':
            break
    try:
        docker(['exec', container, 'bash', '-lc', 'rm -f %s' % shlex.quote(pidfile)],
               timeout=5)
    except (OSError, subprocess.SubprocessError):
        pass
    state, _pid, _error = stack_state(stack)
    suffix = ''
    if revoked:
        suffix += '；停前撤权取消 %d 个任务' % len(revoked)
    if stopped_dependents:
        suffix += '；级联停止 ' + ', '.join(stopped_dependents)
    if errors:
        suffix += '；依赖错误 ' + '; '.join(errors)
    if state == 'running':
        return False, '仍在运行' + suffix + '；请用作业单手工清场'
    saved = finalize_saved_map(stack)
    return not errors, 'stopped' + suffix + ('；' + saved if saved else '')

def stack_log(stack, tail=80):
    _pidfile, logfile = stack_paths(stack['name'])
    tail = max(1, min(500, int(tail)))
    try:
        result = docker(['exec', stack['container'], 'bash', '-lc',
                         'tail -n %d %s' % (tail, shlex.quote(logfile))], timeout=10)
        return (result.stdout or '') + (result.stderr or '')
    except (OSError, subprocess.SubprocessError) as error:
        return 'log unavailable: %s' % error


def run_script(args, timeout=120):
    return subprocess.run(args, cwd=str(ROOT), capture_output=True, text=True,
                          timeout=timeout)


class Handler(BaseHTTPRequestHandler):
    server_version = 'Lite3ConsoleAgent/1.0'

    def _cors(self):
        # same-origin only: echo Origin when it matches Host, never '*'
        origin = self.headers.get('Origin')
        host = self.headers.get('Host')
        if origin and host and origin.split('//', 1)[-1] == host:
            self.send_header('Access-Control-Allow-Origin', origin)
            self.send_header('Vary', 'Origin')
            self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
            self.send_header('Access-Control-Allow-Headers', 'Content-Type')

    def _same_origin(self):
        origin = self.headers.get('Origin')
        host = self.headers.get('Host')
        if not origin:
            return True, 'no-origin'
        if host and origin.split('//', 1)[-1] == host:
            return True, 'same-origin'
        return False, 'cross-origin'

    def _json(self, code, payload):
        body = json.dumps(payload, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self._cors()
        self.end_headers()
        self.wfile.write(body)

    def _binary(self, code, body):
        self.send_response(code)
        self.send_header('Content-Type', 'application/octet-stream')
        self.send_header('Content-Length', str(len(body)))
        self._cors()
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def _static(self, base, rel):
        base = Path(base).resolve()
        path = (base / rel).resolve()
        try:
            path.relative_to(base)
        except ValueError:
            return False
        if not path.is_file():
            return False
        data = path.read_bytes()
        self.send_response(200)
        self.send_header('Content-Type', MIME.get(path.suffix.lower(), 'application/octet-stream'))
        self.send_header('Content-Length', str(len(data)))
        self._cors()
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(data)
        return True

    def _read_json(self, limit=512 * 1024):
        try:
            length = int(self.headers.get('Content-Length') or 0)
        except ValueError:
            return None, 'bad content-length'
        if length < 0 or length > limit:
            return None, 'payload too large'
        raw = self.rfile.read(length) if length else b'{}'
        try:
            body = json.loads(raw.decode('utf-8') or '{}')
        except (UnicodeDecodeError, ValueError):
            return None, 'bad json'
        if not isinstance(body, dict):
            return None, 'json body must be an object'
        return body, None

    def do_OPTIONS(self):
        self._json(200, {'ok': True})

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        parts = [p for p in parsed.path.split('/') if p]
        if parsed.path in ('', '/', '/console.html'):
            if self._static(UI_DIR, 'console.html'):
                return
        if parts[:1] == ['assets'] and len(parts) >= 2:
            if self._static(UI_DIR / 'assets', '/'.join(parts[1:])):
                return
        if parts[:2] == ['docker', 'foxglove'] and len(parts) >= 3:
            if self._static(FOXGLOVE_DIR, '/'.join(parts[2:])):
                return
        if parsed.path == '/api/health':
            self._json(200, {'ok': True, 'sim_tools': len(STACKS)})
            return
        if parts == ['api', 'bt', 'trees']:
            try:
                self._json(200, bt_tree.list_trees())
            except Exception as error:  # noqa: BLE001
                self._json(500, {'ok': False, 'error': str(error)})
            return
        if parts == ['api', 'bt', 'tree']:
            query = urllib.parse.parse_qs(parsed.query)
            name = query.get('name', [bt_tree.DEFAULT_TREE])[0]
            try:
                self._json(200, bt_tree.load_tree(name))
            except bt_tree.TreeError as error:
                code = 404 if 'not found' in str(error) else 400
                self._json(code, {'ok': False, 'error': str(error)})
            return
        if parts == ['api', 'scenarios']:
            try:
                payload = scenarios.public_catalog(ROOT)
            except scenarios.ScenarioError as error:
                self._json(500, {'ok': False, 'error': str(error)})
                return
            payload['runs'] = list_scenario_runs()
            self._json(200, payload)
            return
        if parts == ['api', 'scenarios', 'runs']:
            self._json(200, {'ok': True, 'runs': list_scenario_runs()})
            return
        if parts[:3] == ['api', 'scenarios', 'runs'] and len(parts) == 4:
            state = _read_scenario_state(parts[3])
            if state is None:
                self._json(404, {'ok': False, 'error': 'unknown scenario run'})
                return
            self._json(200, {'ok': True, 'run': state,
                             'log': scenario_log_tail(parts[3])})
            return
        if parts == ['api', 'r5', 'summary']:
            try:
                self._json(200, r5_tasks.summary(ROOT))
            except Exception as error:  # noqa: BLE001
                self._json(500, {'ok': False, 'error': str(error)})
            return
        if parts == ['api', 'r5', 'runs']:
            self._json(200, {'ok': True, 'runs': list_r5_runs()})
            return
        if parts[:3] == ['api', 'r5', 'runs'] and len(parts) == 4:
            state = _read_r5_state(parts[3])
            if state is None:
                self._json(404, {'ok': False, 'error': 'unknown R5 run'})
                return
            self._json(200, {'ok': True, 'run': state,
                             'log': r5_log_tail(parts[3])})
            return
        if parts == ['api', 'tasks', 'catalog']:
            try:
                self._json(200, test_tasks.catalog())
            except Exception as error:  # noqa: BLE001
                self._json(500, {'ok': False, 'error': str(error)})
            return
        if parts == ['api', 'tasks', 'runs']:
            runs = list_scenario_runs() + list_r5_runs()
            runs.sort(key=lambda item: item.get('updated_at') or '', reverse=True)
            self._json(200, {'ok': True, 'runs': runs[:20]})
            return
        if parts[:3] == ['api', 'tasks', 'runs']:
            if len(parts) == 4:
                state = _read_scenario_state(parts[3])
                if state is not None:
                    payload = {'ok': True, 'run': state, 'log': scenario_log_tail(parts[3])}
                    live = _read_live(parts[3])
                    if live is not None:
                        payload['live'] = live
                    self._json(200, payload)
                    return
                state = _read_r5_state(parts[3])
                if state is not None:
                    self._json(200, {'ok': True, 'run': state, 'log': r5_log_tail(parts[3])})
                    return
                self._json(404, {'ok': False, 'error': 'unknown task run'})
                return
            if len(parts) == 5 and parts[4] == 'replay':
                try:
                    page = _replay_page(parts[3])
                except (OSError, ValueError, TypeError, KeyError, AttributeError):
                    page = None
                if not page:
                    self._json(404, {'ok': False, 'error': 'no complete Gazebo recording'})
                    return
                self.send_response(200)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.send_header('Cache-Control', 'no-store')
                self.send_header('Content-Length', str(len(page)))
                self.end_headers()
                self.wfile.write(page)
                return
            if len(parts) == 5 and parts[4] == 'live':
                live = _read_live(parts[3])
                if live is None:
                    self._json(404, {'ok': False, 'error': 'no live telemetry'})
                    return
                self._json(200, {'ok': True, 'live': live})
                return
            self._json(404, {'ok': False, 'error': 'not found'})
            return
        if parts == ['api', 'capability', 'summary']:
            query = urllib.parse.parse_qs(parsed.query)
            robot_id = query.get('robot_id', [None])[0] or None
            self._json(200, capability.summary_payload(robot_id=robot_id))
            return
        if parts == ['api', 'capability', 'trials']:
            query = urllib.parse.parse_qs(parsed.query)
            try:
                limit = max(1, min(500, int(query.get('limit', ['100'])[0])))
            except ValueError:
                limit = 100
            records, invalid = capability.load_trials()
            recent = list(reversed(records[-limit:]))
            self._json(200, {'ok': True, 'trials': recent, 'total': len(records),
                             'invalid_lines': invalid})
            return
        if parts == ['api', 'capability', 'assets']:
            self._json(200, capability_runner.asset_info())
            return
        if parts == ['api', 'capability', 'runs']:
            self._json(200, {'ok': True, 'runs': list_bench_runs()})
            return
        if parts[:3] == ['api', 'capability', 'runs'] and len(parts) == 4:
            state = _read_bench_state(parts[3])
            if state is None:
                self._json(404, {'ok': False, 'error': 'unknown run'})
                return
            self._json(200, {'ok': True, 'run': state})
            return
        if parts == ['api', 'runs']:
            self._json(200, {'ok': True, 'runs': list_runs()})
            return
        if parts[:2] == ['api', 'runs'] and len(parts) > 2:
            self._json(405, {'ok': False,
                             'error': 'run records are read-only (owned by 06 Verification)'})
            return
        if parts[:2] == ['api', 'tasks'] and len(parts) == 3:
            record = TASKS.get(parts[2])
            if record is None:
                self._json(404, {'ok': False, 'error': 'unknown task'})
                return
            events = []
            try:
                results = Path(DIR) / TASK_RESULTS
                if results.exists():
                    for line in results.read_text(encoding='utf-8').splitlines():
                        if not line.strip():
                            continue
                        item = json.loads(line)
                        if item.get('task_id') == record['task_id']:
                            events.append(item)
                    events = events[-20:]
            except (OSError, ValueError):
                events = []
            payload = {'ok': True, 'task': public_task(record), 'events': events}
            self._json(200, payload)
            return
        if parts == ['api', 'maps', 'pcds']:
            self._json(200, {'ok': True, 'pcds': selfbuilt_maps.list_pcds(ROOT)})
            return
        if parts == ['api', 'maps', 'pcd-catalog']:
            self._json(200, {'ok': True, 'worlds': selfbuilt_maps.pcd_catalog(ROOT)})
            return
        if parts == ['api', 'whoami']:
            client = self.client_address[0]
            local, reason = classify_client(client)
            self._json(200, {
                'ok': True,
                'local': local,
                'reason': reason,
                'client': normalize_ip(client),
                'host': socket.gethostname(),
                'capabilities': {'task_api': True, 'teleop': True,
                                 'teleop_transport': 'backend-http->rosbridge',
                                 'note': 'browser direct ROS writes disabled; teleop is backend-mediated and limited to active manual free mapping'},
            })
            return
        if parts == ['api', 'teleop', 'status']:
            active_run = active_manual_mapping_run(None)
            status = TELEOP.status()
            self._json(200, {
                'ok': True,
                'active': active_run is not None,
                'run_id': active_run,
                'estop_latched': status['estop_latched'],
                'last_linear': status['last_linear'],
                'last_angular': status['last_angular'],
                'last_command_at': status['last_command_at'],
                'last_error': status['last_error'],
                'limits': {'max_linear_mps': teleop.MAX_LINEAR_MPS,
                           'max_angular_rps': teleop.MAX_ANGULAR_RPS},
            })
            return
        self._json(404, {'ok': False, 'error': 'not found'})

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        parts = [p for p in parsed.path.split('/') if p]
        if parts[:2] == ['api', 'maps']:
            blocked = active_task_guard()
            if blocked:
                audit_json(self.client_address[0], 'map_write', result='reject',
                           detail=blocked)
                self._json(409, {'ok': False, 'error': blocked})
                return
        if parts[:1] == ['api'] and parts[1:2] == ['runs']:
            self._json(405, {'ok': False,
                             'error': 'run records are read-only (owned by 06 Verification)'})
            return
        same, origin_reason = self._same_origin()
        if not same:
            audit_json(self.client_address[0], 'cross_origin', result='reject',
                       detail='%s %s' % (origin_reason, self.headers.get('Origin', '')))
            self._json(403, {'ok': False, 'error': 'cross-origin write refused'})
            return
        if parts[:2] == ['api', 'scenarios']:
            if parts != ['api', 'scenarios', 'dispatch']:
                self._json(404, {'ok': False, 'error': 'not found'})
                return
            ctype = (self.headers.get('Content-Type') or '').split(';')[0].strip().lower()
            if ctype != 'application/json':
                self._json(415, {'ok': False, 'error': 'Content-Type must be application/json'})
                return
            body, error = self._read_json(64 * 1024)
            if error:
                self._json(400, {'ok': False, 'error': error})
                return
            if isinstance(body, dict) and 'patrol' in body:
                self._json(400, {'ok': False, 'error': '多点巡航请使用 /api/tasks/dispatch'})
                return
            code, payload = dispatch_scenario(self.client_address[0], body)
            self._json(code, payload)
            return
        if parts[:2] == ['api', 'r5']:
            if parts not in (['api', 'r5', 'gate'], ['api', 'r5', 'matrix']):
                self._json(404, {'ok': False, 'error': 'not found'})
                return
            ctype = (self.headers.get('Content-Type') or '').split(';')[0].strip().lower()
            if ctype != 'application/json':
                self._json(415, {'ok': False, 'error': 'Content-Type must be application/json'})
                return
            body, error = self._read_json(16 * 1024)
            if error:
                self._json(400, {'ok': False, 'error': error})
                return
            code, payload = launch_r5_task(self.client_address[0], parts[2], body)
            self._json(code, payload)
            return
        if parts == ['api', 'tasks', 'dispatch']:
            ctype = (self.headers.get('Content-Type') or '').split(';')[0].strip().lower()
            if ctype != 'application/json':
                self._json(415, {'ok': False, 'error': 'Content-Type must be application/json'})
                return
            body, error = self._read_json(64 * 1024)
            if error:
                self._json(400, {'ok': False, 'error': error})
                return
            code, payload = dispatch_test_task(self.client_address[0], body)
            self._json(code, payload)
            return
        if parts[:2] == ['api', 'capability']:
            ctype = (self.headers.get('Content-Type') or '').split(';')[0].strip().lower()
            if ctype != 'application/json':
                self._json(415, {'ok': False, 'error': 'Content-Type must be application/json'})
                return
            if parts == ['api', 'capability', 'trials']:
                body, error = self._read_json()
                if error:
                    self._json(400, {'ok': False, 'error': error})
                    return
                raw = body.get('trials') if 'trials' in body else [body]
                if not isinstance(raw, list) or not raw or len(raw) > 200:
                    self._json(400, {'ok': False, 'error': 'trials must be a non-empty list (<=200)'})
                    return
                try:
                    validated = [capability.validate_record(item) for item in raw]
                except capability.CapabilityError as error:
                    self._json(400, {'ok': False, 'error': str(error)})
                    return
                saved = [capability.append_trial(item) for item in validated]
                audit_json(self.client_address[0], 'capability_trial',
                           result='ok', detail='saved=%d' % len(saved))
                self._json(200, {'ok': True, 'saved': len(saved), 'trials': saved})
                return
            if parts == ['api', 'capability', 'bench']:
                body, error = self._read_json()
                if error:
                    self._json(400, {'ok': False, 'error': error})
                    return
                try:
                    state = launch_bench(body)
                except capability_runner.RunnerError as error:
                    self._json(400, {'ok': False, 'error': str(error)})
                    return
                except BenchConflictError as error:
                    self._json(409, {'ok': False, 'error': str(error)})
                    return
                except Exception as error:  # noqa: BLE001
                    self._json(500, {'ok': False, 'error': str(error)})
                    return
                audit_json(self.client_address[0], 'capability_bench',
                           result='ok', detail='run=%s' % state.get('run_id', ''))
                self._json(202, {'ok': True, 'run': state})
                return
            self._json(404, {'ok': False, 'error': 'not found'})
            return
        if parts == ['api', 'route', 'plan']:
            ctype = (self.headers.get('Content-Type') or '').split(';')[0].strip().lower()
            if ctype != 'application/json':
                self._json(415, {'ok': False, 'error': 'Content-Type must be application/json'})
                return
            body, error = self._read_json(1024 * 1024)
            if error:
                self._json(400, {'ok': False, 'error': error})
                return
            robot_id = body.get('robot_id')
            if not isinstance(robot_id, str) or not robot_id.strip():
                self._json(400, {'ok': False, 'error': 'robot_id is required'})
                return
            robot_id = robot_id.strip()
            lam = body.get('lambda', body.get('lam', 1.0))
            records, invalid = capability.load_trials()
            rows = capability.summarize(records)
            try:
                result = route_planner.plan_route(
                    body.get('network'), rows, robot_id,
                    body.get('start'), body.get('goal'), lam)
            except route_planner.RouteError as error:
                self._json(400, {'ok': False, 'error': str(error)})
                return
            result['capability_trials'] = len(records)
            result['capability_invalid_lines'] = invalid
            self._json(200, result)
            return
        if parts[:2] == ['api', 'teleop']:
            ctype = (self.headers.get('Content-Type') or '').split(';')[0].strip().lower()
            if ctype != 'application/json':
                self._json(415, {'ok': False, 'error': 'Content-Type must be application/json'})
                return
            body, error = self._read_json(8 * 1024)
            if error:
                self._json(400, {'ok': False, 'error': error})
                return
            if parts == ['api', 'teleop', 'cmd']:
                try:
                    payload = TELEOP.command(
                        body.get('run_id'), body.get('linear'), body.get('angular'),
                        seq=body.get('seq'))
                except teleop.TeleopError as error:
                    self._json(error.status, {'ok': False, 'error': error.message})
                    return
                self._json(200, payload)
                return
            if parts == ['api', 'teleop', 'estop']:
                try:
                    payload = TELEOP.estop(body.get('run_id'), body.get('on'))
                except teleop.TeleopError as error:
                    audit_json(self.client_address[0], 'teleop_estop',
                               key=str(body.get('run_id') or ''), result='reject',
                               detail=error.message)
                    self._json(error.status, {'ok': False, 'error': error.message})
                    return
                audit_json(self.client_address[0], 'teleop_estop',
                           key=str(body.get('run_id') or ''),
                           result='ok' if payload.get('estop_latched') else 'released')
                self._json(200, payload)
                return
            self._json(404, {'ok': False, 'error': 'not found'})
            return
        if parts[:2] == ['api', 'tasks']:
            ctype = (self.headers.get('Content-Type') or '').split(';')[0].strip().lower()
            if ctype != 'application/json':
                self._json(415, {'ok': False, 'error': 'Content-Type must be application/json'})
                return
            if len(parts) == 5 and parts[:3] == ['api', 'tasks', 'runs'] and parts[4] == 'stop':
                code, payload = stop_task_run(self.client_address[0], parts[3])
                self._json(code, payload)
                return
            if parts == ['api', 'tasks']:
                length = int(self.headers.get('Content-Length') or 0)
                try:
                    body = json.loads(self.rfile.read(length).decode('utf-8') or '{}')
                except ValueError:
                    self._json(400, {'ok': False, 'error': 'bad json'})
                    return
                code, payload = submit_task(self.client_address[0], body)
                self._json(code, payload)
                return
            if len(parts) == 4 and parts[3] == 'cancel':
                record = TASKS.get(parts[2])
                if record is None:
                    self._json(404, {'ok': False, 'error': 'unknown task'})
                    return
                with LOCK:
                    record['cancel_requested'] = True
                    record['state'] = 'cancel_requested'
                    queue = Path(DIR) / TASKS_DIR_NAME
                    queue.mkdir(parents=True, exist_ok=True)
                    marker = queue / (parts[2] + '.cancel')
                    with open(marker, 'w', encoding='utf-8') as handle:
                        json.dump({'task_id': parts[2],
                                   'requested': time.time()}, handle)
                    try:
                        os.chmod(str(marker), 0o600)
                    except OSError:
                        pass
                audit_json(self.client_address[0], 'task_cancel',
                           task_id=parts[2], result='ok')
                self._json(200, {'ok': True, 'task': public_task(record),
                                 'cancel_ack': None,
                                 'note': 'local ACK and physical stop are recorded by the executor separately'})
                return
            self._json(404, {'ok': False, 'error': 'not found'})
            return
        if parts == ['api', 'maps', 'convert']:
            ctype = (self.headers.get('Content-Type') or '').split(';')[0].strip().lower()
            if ctype != 'application/json':
                self._json(415, {'ok': False, 'error': 'Content-Type must be application/json'})
                return
            body, error = self._read_json(16 * 1024)
            if error:
                self._json(400, {'ok': False, 'error': error})
                return
            try:
                payload = selfbuilt_maps.convert_pcd(
                    ROOT, body.get('pcd'), body.get('world'),
                    map_id=body.get('map_id'))
            except selfbuilt_maps.SelfbuiltMapError as error:
                audit_json(self.client_address[0], 'map_convert', result='reject',
                           detail=str(error))
                self._json(400, {'ok': False, 'error': str(error)})
                return
            index_result = run_script(['python3', str(OPS_DIR / 'build_maps_index.py')], 120)
            payload['maps_index_rc'] = index_result.returncode
            if index_result.returncode != 0:
                payload['maps_index_error'] = ((index_result.stdout or '') +
                                               (index_result.stderr or ''))[-1000:]
            audit_json(self.client_address[0], 'map_convert', result='ok',
                       detail=str(payload.get('map_id')))
            self._json(200, payload)
            return
        if parts == ['api', 'maps', 'refresh']:
            try:
                result = run_script(['python3', str(OPS_DIR / 'build_maps_index.py')], 120)
            except (OSError, subprocess.SubprocessError) as error:
                self._json(500, {'ok': False, 'error': str(error)})
                return
            self._json(200 if result.returncode == 0 else 500, {
                'ok': result.returncode == 0,
                'output': (result.stdout or '')[-2000:] + (result.stderr or '')[-2000:],
            })
            return
        self._json(404, {'ok': False, 'error': 'not found'})

    def log_message(self, fmt, *args):
        print('[agent] ' + (fmt % args), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bind', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8780)
    args = parser.parse_args()
    try:
        validate_stacks()
        _scenario_runs_dir()
    except ValueError as error:
        print('拒绝启动：%s' % error, flush=True)
        raise SystemExit(2)
    Path(DIR).mkdir(parents=True, exist_ok=True)

    def teleop_tick_loop():
        while True:
            time.sleep(teleop.ESTOP_KEEPALIVE_S)
            try:
                TELEOP.tick()
            except Exception:  # noqa: BLE001
                pass

    threading.Thread(target=teleop_tick_loop, daemon=True).start()
    server = ThreadingHTTPServer((args.bind, args.port), Handler)
    print('Lite3 console agent on http://%s:%d ｜ sim_tools=%d' % (
        args.bind, args.port, len(STACKS)), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
