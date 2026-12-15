#!/usr/bin/env python3
"""Host-side whitelist agent for the Lite3 console (P3 stack lifecycle + UI).

The web page can only name a stack listed in stacks.json; it can never pass a
command line. Each stack runs in the ros1-slam-sim-viz container in its own
session/process group, with a per-stack log and PID file under /tmp/v8-console.
Stop sends SIGINT -> SIGTERM -> SIGKILL to the whole group.

The agent also serves the console UI (console/ui) and the Foxglove
layouts (docker/foxglove) on the same port, so the docs site no longer bundles
the task console. validate_stacks() fails closed if stacks.json names an
unexpected container or introduces shell metacharacters; start/stop append a
client/stack/result line to /tmp/v8-console/audit.log.

This is a demo/visualization whitelist. Formal/EVT runs, real-robot launch and
work-order windows stay in the CLI; the agent does not accept arbitrary
commands and binds 127.0.0.1 by default.

Usage:
  python3 console/agent.py [--bind 127.0.0.1] [--port 8780]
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
import socket
import subprocess
import threading
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import paths

ROOT = paths.REPO_ROOT
HERE = Path(__file__).resolve().parent
STACKS_FILE = HERE / 'stacks.json'
OPS_DIR = HERE / 'ops'
VOXEL_DIR = paths.DATA_DIR / 'voxels'
DIR = str(paths.RUN_DIR)
LOCK = threading.RLock()
REGRID_LOCK = threading.Lock()  # 派生互斥：同一时刻只允许一个 regrid
UI_DIR = HERE / 'ui'
FOXGLOVE_DIR = paths.FOXGLOVE_DIR
ALLOWED_CONTAINERS = {'ros1-slam-sim-viz', 'ros1-slam-ros1'}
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
    raw = os.environ.get('LITE3_LOCAL_CIDRS', DEFAULT_LOCAL_CIDRS)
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
RUNS_DIR = os.environ.get('V8_RUN_RECORDS_DIR') or str(ROOT / 'data' / 'console' / 'runs')
TASKS_DIR_NAME = 'tasks.dir'
TASK_RESULTS = 'tasks_result.jsonl'
TASK_TYPES = ('goal3d', 'start3d')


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


def acquire_regrid():
    return REGRID_LOCK.acquire(blocking=False)


def release_regrid():
    REGRID_LOCK.release()


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for block in iter(lambda: handle.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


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
    return stack['cmd'], stack.get('world'), None


def goal_authority_conflict(stack, state_of=None):
    """Return another running stack that already owns 3D goal authority."""
    if stack.get('goal_authority') != '3d':
        return None
    read_state = state_of or stack_state
    for other in STACKS.values():
        if other['name'] == stack['name'] or other.get('goal_authority') != '3d':
            continue
        rstate, _rpid, rerr = read_state(other)
        if not rerr and rstate == 'running':
            return other
    return None


def cmdline_matches(cmdline, marker):
    return bool(cmdline) and bool(marker) and marker in cmdline


def start_stack(stack, selected_world=None):
    name = stack['name']
    state, pid, error = stack_state(stack)
    if error:
        return False, error
    if state == 'running':
        return True, 'already running (pid %s)' % pid
    if state == 'stale':
        return False, ('stale pidfile (pid %s)：进程身份不符或已退出；'
                       '先 stop/手工清场再启动' % pid)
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
    conflict = goal_authority_conflict(stack)
    if conflict:
        return False, '先停止 %s（同一时间只允许一个 3D goal 写入权）' % conflict.get('label', conflict['name'])
    cmd, effective_world, error = build_stack_command(stack, selected_world)
    if error:
        return False, error
    dirs = list(stack.get('ensure_dirs') or [])
    save_rel = stack.get('save_map')
    if save_rel:
        dirs.append(str(Path(save_rel).parent))
    for rel in dirs:
        (ROOT / rel).mkdir(parents=True, exist_ok=True)
    pidfile, logfile = stack_paths(name)
    master = stack.get('master') or 'http://roscore:11312'
    setup = (
        'source /opt/ros/noetic/setup.bash; '
        'source %s/ws/devel/setup.bash; '
        '[ -f %s/sim_ws/devel/setup.bash ] && source %s/sim_ws/devel/setup.bash; '
        'export ROS_MASTER_URI=%s; export ROS_HOSTNAME=$(hostname); '
        'cd %s; exec %s'
        % (paths.CONTAINER_ROOT, paths.CONTAINER_ROOT, paths.CONTAINER_ROOT,
           shlex.quote(master), paths.CONTAINER_ROOT, cmd))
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
        return False, '启动后未保持运行；看日志：%s' % logfile
    if stack.get('world_choices') and effective_world:
        try:
            Path(DIR).mkdir(parents=True, exist_ok=True)
            (Path(DIR) / (name + '.world')).write_text(effective_world, encoding='utf-8')
        except OSError:
            pass
    return True, 'started (pid %s)' % pid


def finalize_saved_map(stack):
    """Archive the raw faster-lio PCD captured under the console data dir.

    Saved captures stay in data/console/saved_maps/archive/ (raw SLAM output,
    not a planning map): data/maps is the managed registry face and holds no
    PCD after T-20261211-05.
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


def public_stack(stack):
    state, pid, error = stack_state(stack)
    selected_world = stack.get('world')
    world_file = Path(DIR) / (stack['name'] + '.world')
    if world_file.exists():
        try:
            saved = world_file.read_text(encoding='utf-8').strip()
            if saved:
                selected_world = saved
        except OSError:
            pass
    return {
        'name': stack['name'],
        'label': stack.get('label', stack['name']),
        'description': stack.get('description', ''),
        'category': stack.get('category', 'demo'),
        'container': stack.get('container'),
        'master': stack.get('master'),
        'world': stack.get('world'),
        'goal_authority': stack.get('goal_authority'),
        'selected_world': selected_world,
        'world_choices': stack.get('world_choices') or [],
        'world_stack': bool(stack.get('world_stack')),
        'requires': stack.get('requires') or [],
        'local_only': bool(stack.get('local_only')),
        'notes': stack.get('notes', ''),
        'state': state if not error else 'error',
        'pid': pid,
        'error': error,
    }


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
            self._json(200, {'ok': True, 'stacks': len(STACKS)})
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
        if parts == ['api', 'whoami']:
            client = self.client_address[0]
            local, reason = classify_client(client)
            self._json(200, {
                'ok': True,
                'local': local,
                'reason': reason,
                'client': normalize_ip(client),
                'host': socket.gethostname(),
                'capabilities': {'task_api': True, 'teleop': False,
                                 'note': 'browser writes disabled; teleop needs a separate authorized session'},
            })
            return
        if parts[:2] == ['api', 'stacks'] and len(parts) == 2:
            # 每栈一次 docker exec；并行取状态，避免 17 栈串行超过页面 4 s 轮询窗
            stacks = list(STACKS.values())
            workers = max(1, min(8, len(stacks)))
            with ThreadPoolExecutor(max_workers=workers) as pool:
                items = list(pool.map(public_stack, stacks))
            self._json(200, {'ok': True, 'stacks': items})
            return
        if parts[:2] == ['api', 'stacks'] and len(parts) == 4 and parts[3] == 'log':
            stack = STACKS.get(parts[2])
            if not stack:
                self._json(404, {'ok': False, 'error': 'unknown stack'})
                return
            query = urllib.parse.parse_qs(parsed.query)
            tail = query.get('tail', ['80'])[0]
            self._json(200, {'ok': True, 'log': stack_log(stack, tail)})
            return
        if parts == ['api', 'voxels', 'meta']:
            path = VOXEL_DIR / 'meta.json'
            if not path.exists():
                self._json(404, {'ok': False,
                                 'error': 'no voxel snapshot; start the voxel_stream stack'})
                return
            try:
                payload = json.loads(path.read_text(encoding='utf-8'))
            except (OSError, ValueError) as error:
                self._json(500, {'ok': False, 'error': str(error)})
                return
            self._json(200, payload)
            return
        if parts == ['api', 'voxels', 'latest']:
            path = VOXEL_DIR / 'latest.bin'
            if not path.exists():
                self._json(404, {'ok': False,
                                 'error': 'no voxel snapshot; start the voxel_stream stack'})
                return
            try:
                body = path.read_bytes()
            except OSError as error:
                self._json(500, {'ok': False, 'error': str(error)})
                return
            self._binary(200, body)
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
        if parts[:2] == ['api', 'tasks']:
            ctype = (self.headers.get('Content-Type') or '').split(';')[0].strip().lower()
            if ctype != 'application/json':
                self._json(415, {'ok': False, 'error': 'Content-Type must be application/json'})
                return
            local, reason = classify_client(self.client_address[0])
            if not local:
                audit_json(self.client_address[0], 'task_write', result='reject',
                           detail='remote write refused (%s)' % reason)
                self._json(403, {'ok': False,
                                 'error': 'task API is local-only (%s)' % reason})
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
        if parts == ['api', 'maps', 'edit']:
            length = int(self.headers.get('Content-Length') or 0)
            try:
                body = json.loads(self.rfile.read(length).decode('utf-8') or '{}')
            except ValueError:
                self._json(400, {'ok': False, 'error': 'bad json'})
                return
            map_id = str(body.get('id') or '')
            if not map_id.startswith('console_'):
                self._json(400, {'ok': False, 'error': 'only console_ maps are editable'})
                return
            name = map_id[len('console_'):]
            if not re.fullmatch(r'[A-Za-z0-9_.-]{1,64}', name):
                self._json(400, {'ok': False, 'error': 'bad map id'})
                return
            folder = ROOT / 'data/maps/console' / name
            pgm_path = folder / 'map.pgm'
            if not pgm_path.exists():
                self._json(404, {'ok': False, 'error': 'map.pgm not found'})
                return
            raw = pgm_path.read_bytes()
            # P5 header: magic, "width height", maxval, then binary data
            lines = []
            index = 0
            for _ in range(3):
                end = raw.index(b'\n', index)
                lines.append(raw[index:end].strip())
                index = end + 1
            if lines[0] != b'P5':
                self._json(400, {'ok': False, 'error': 'not a P5 pgm'})
                return
            width, height = [int(v) for v in lines[1].split()]
            data = bytearray(raw[index:])
            changes = body.get('changes') or []
            if len(changes) > 20000:
                self._json(400, {'ok': False, 'error': 'too many changes'})
                return
            applied = 0
            for change in changes:
                try:
                    col, row, value = int(change[0]), int(change[1]), int(change[2])
                except (TypeError, ValueError, IndexError):
                    continue
                if value not in (0, 254):
                    continue
                if 0 <= col < width and 0 <= row < height:
                    data[(height - 1 - row) * width + col] = value
                    applied += 1
            pgm_path.write_bytes(b'P5\n%d %d\n255\n' % (width, height) + bytes(data))
            try:
                refresh = run_script(['python3', str(OPS_DIR / 'build_maps_index.py')], 120)
            except (OSError, subprocess.SubprocessError) as error:
                self._json(500, {'ok': False, 'error': str(error)})
                return
            self._json(200, {'ok': refresh.returncode == 0, 'applied': applied,
                             'output': (refresh.stdout or '')[-1000:]})
            return
        if parts == ['api', 'maps', 'regrid']:
            length = int(self.headers.get('Content-Length') or 0)
            try:
                body = json.loads(self.rfile.read(length).decode('utf-8') or '{}')
            except ValueError:
                self._json(400, {'ok': False, 'error': 'bad json'})
                return
            source = str(body.get('source') or '')
            name = str(body.get('name') or '')
            if not source.startswith('data/maps/') or '..' in source:
                self._json(400, {'ok': False, 'error': 'source must be under data/maps'})
                return
            if not re.fullmatch(r'[A-Za-z0-9_.-]{1,64}', name):
                self._json(400, {'ok': False, 'error': 'bad name'})
                return
            source_path = (ROOT / source).resolve()
            if not str(source_path).startswith(str((ROOT / 'data/maps').resolve())) or not source_path.exists():
                self._json(400, {'ok': False, 'error': 'source not found'})
                return
            expected_hash = str(body.get('source_sha256') or '').lower()
            actual_hash = sha256_file(source_path)
            if expected_hash and expected_hash != actual_hash:
                self._json(409, {'ok': False, 'error': 'source_sha256 mismatch',
                                 'source_sha256': actual_hash})
                return
            try:
                resolution = float(body.get('resolution') or 0.05)
                min_z = float(body.get('min_z', -1.0))
                max_z = float(body.get('max_z', 2.0))
            except (TypeError, ValueError):
                self._json(400, {'ok': False, 'error': 'bad numeric params'})
                return
            if not acquire_regrid():
                audit_json(self.client_address[0], 'map_regrid', result='reject',
                           detail='another regrid is in progress')
                self._json(409, {'ok': False, 'error': 'another regrid is in progress'})
                return
            try:
                result = run_script(['python3', str(ROOT / 'scripts/ops/regrid_map.py'),
                                     '--pcd', str(source_path), '--name', name,
                                     '--resolution', str(resolution),
                                     '--min-z', str(min_z), '--max-z', str(max_z)], 180)
            except (OSError, subprocess.SubprocessError) as error:
                release_regrid()
                self._json(500, {'ok': False, 'error': str(error)})
                return
            try:
                if result.returncode != 0:
                    self._json(500, {'ok': False,
                                     'error': (result.stdout + result.stderr)[-2000:]})
                    return
                try:
                    refresh = run_script(['python3', str(OPS_DIR / 'build_maps_index.py')], 120)
                except (OSError, subprocess.SubprocessError) as error:
                    self._json(500, {'ok': False, 'error': str(error)})
                    return
                self._json(200, {'ok': refresh.returncode == 0,
                                 'map_id': 'console_' + name,
                                 'source_sha256': actual_hash,
                                 'output': (result.stdout + result.stderr)[-2000:] +
                                           (refresh.stdout or '')[-1000:]})
                return
            finally:
                release_regrid()
        if len(parts) != 4 or parts[:2] != ['api', 'stacks'] or parts[3] not in ('start', 'stop'):
            self._json(404, {'ok': False, 'error': 'not found'})
            return
        stack = STACKS.get(parts[2])
        if not stack:
            self._json(404, {'ok': False, 'error': 'unknown stack'})
            return
        if stack.get('local_only'):
            local, reason = classify_client(self.client_address[0])
            if not local:
                self._json(403, {'ok': False,
                                 'error': 'local-only stack; local client required (%s)' % reason})
                return
        selected_world = None
        if parts[3] == 'start':
            length = int(self.headers.get('Content-Length') or 0)
            if length:
                try:
                    body = json.loads(self.rfile.read(length).decode('utf-8') or '{}')
                except ValueError:
                    self._json(400, {'ok': False, 'error': 'bad json'})
                    return
                selected_world = str(body.get('world') or '').strip() or None
        with LOCK:
            if parts[3] == 'start':
                ok, message = start_stack(stack, selected_world)
            else:
                ok, message = stop_stack(stack)
        audit(self.client_address[0], parts[3], stack['name'], ok, message)
        audit_json(self.client_address[0], 'stack_' + parts[3], result='ok' if ok else 'fail',
                   detail='%s: %s' % (stack['name'], message))
        self._json(200 if ok else 500, {
            'ok': ok, 'message': message, 'stack': public_stack(stack),
        })

    def log_message(self, fmt, *args):
        print('[agent] ' + (fmt % args), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bind', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8780)
    args = parser.parse_args()
    try:
        validate_stacks()
    except ValueError as error:
        print('拒绝启动：%s' % error, flush=True)
        raise SystemExit(2)
    Path(DIR).mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer((args.bind, args.port), Handler)
    print('Lite3 console agent on http://%s:%d ｜ stacks=%d' % (
        args.bind, args.port, len(STACKS)), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
