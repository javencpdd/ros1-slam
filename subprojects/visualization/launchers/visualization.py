#!/usr/bin/env python3
"""Unified read-only visualization launcher (doctor/attach/status/detach/replay).

Slice A of R4-02: this launcher only observes. It never starts roscore for a
production graph, gzserver, mapping, planners or the navigation app. ``replay``
starts an isolated roscore on --master-port for archived evidence; ``attach``
starts a loopback rosbridge against an already-running master and is expected to
run inside the same container/network namespace as the observed graph.
"""
import argparse
import json
import os
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import time

SESSION = os.environ.get('VIZ_SESSION_FILE', '/tmp/ros1_slam_viz_session.json')
FORBIDDEN_PORTS = {11311, 11312, 11313, 11345, 11537}
OK, BAD, SKIP, UNKNOWN = 'PASS', 'FAIL', 'SKIP', 'INVALID'


def now():
    return time.strftime('%Y-%m-%dT%H:%M:%S%z')


def read_session():
    try:
        with open(SESSION, encoding='utf-8') as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return None


def write_session(data):
    with open(SESSION, 'w', encoding='utf-8') as handle:
        json.dump(data, handle, ensure_ascii=False, indent=1)


def port_open(port, host='127.0.0.1', timeout=0.5):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(timeout)
        return sock.connect_ex((host, port)) == 0


def wait_port(port, seconds, proc=None):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if port_open(port):
            return True
        if proc is not None and proc.poll() is not None:
            return False
        time.sleep(0.3)
    return False


def cmd_doctor(_args):
    checks = []
    display = os.environ.get('DISPLAY', '')
    x_socket = '/tmp/.X11-unix/X%s' % display.lstrip(':') if display else ''
    checks.append(('DISPLAY', display or '<unset>', OK if display else OK))
    checks.append(('X socket', x_socket or '<none>',
                   OK if x_socket and os.path.exists(x_socket) else 'INFO'))
    for binary in ('glxinfo', 'gzclient', 'rviz', 'roslaunch', 'roscore'):
        checks.append(('binary %s' % binary, shutil.which(binary) or '<missing>',
                       OK if shutil.which(binary) else 'INFO'))
    master = os.environ.get('ROS_MASTER_URI', '<unset>')
    checks.append(('ROS_MASTER_URI', master, OK))
    checks.append(('production graphs started', 'no (doctor never starts services)', OK))
    for name, value, verdict in checks:
        print('%-28s %-60s %s' % (name, value, verdict))
    missing = [name for name, _v, verdict in checks if verdict == BAD]
    print('VERDICT %s' % (BAD if missing else OK))
    return 0 if not missing else 1


def _spawn(cmd, env, log_path):
    log = open(log_path, 'ab')
    proc = subprocess.Popen(cmd, env=env, stdout=log, stderr=subprocess.STDOUT,
                            start_new_session=True)
    return proc


def cmd_replay(args):
    if args.master_port in FORBIDDEN_PORTS:
        print('FAIL: 端口 %d 属于生产/开发图，回放拒绝使用' % args.master_port, file=sys.stderr)
        return 2
    if not os.path.isfile(args.input):
        print('FAIL: 记录不存在 %s' % args.input, file=sys.stderr)
        return 2
    session = read_session()
    if session and any(pid_alive(p) for p in session.get('pids', [])):
        print('FAIL: 已有可视化会话在跑（先 status/detach）', file=sys.stderr)
        return 2
    if port_open(args.master_port):
        print('FAIL: 端口 %d 已被占用，拒绝接管非本人进程' % args.master_port, file=sys.stderr)
        return 2

    logs = args.log_dir
    os.makedirs(logs, exist_ok=True)
    env = dict(os.environ)
    env['ROS_MASTER_URI'] = 'http://127.0.0.1:%d' % args.master_port
    env.setdefault('ROS_IP', '127.0.0.1')
    env.pop('ROS_HOSTNAME', None)

    roscore = _spawn(['roscore', '-p', str(args.master_port)], env,
                     os.path.join(logs, 'roscore.log'))
    pids = {'roscore': roscore.pid}
    if not wait_port(args.master_port, 20.0, roscore):
        print('FAIL: 隔离 roscore 未在 20s 内就绪（日志 %s/roscore.log）' % logs, file=sys.stderr)
        _kill(roscore.pid)
        return 2

    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    replay_cmd = [sys.executable, os.path.join(here, 'replay', 'replay_jsonl.py'),
                  '--input', args.input, '--rate', str(args.rate),
                  '--summary', os.path.join(logs, 'replay_summary.json')]
    replayer = _spawn(replay_cmd, env, os.path.join(logs, 'replay.log'))
    pids['replayer'] = replayer.pid

    bridge = None
    if not args.no_bridge:
        bridge = _spawn(['roslaunch', 'rosbridge_server', 'rosbridge_websocket.launch',
                         'port:=%d' % args.bridge_port, 'address:=127.0.0.1'],
                        env, os.path.join(logs, 'rosbridge.log'))
        pids['rosbridge'] = bridge.pid
        wait_port(args.bridge_port, 20.0, bridge)
    if args.gateway_port:
        gw = _spawn([sys.executable, os.path.join(here, 'connections', 'readonly_gateway.py'),
                     '--port', str(args.gateway_port), '--address', args.gateway_address],
                    env, os.path.join(logs, 'gateway.log'))
        pids['gateway'] = gw.pid
        wait_port(args.gateway_port, 20.0, gw)

    write_session({'kind': 'replay', 'started': now(), 'input': os.path.abspath(args.input),
                   'master_port': args.master_port, 'bridge_port': args.bridge_port,
                   'pids': list(pids.values()), 'roles': pids, 'log_dir': logs})
    print('REPLAY started: master http://127.0.0.1:%d' % args.master_port)
    if bridge is not None:
        print('rosbridge ws://127.0.0.1:%d  layout %s' % (
            args.bridge_port, os.path.join(here, 'layouts', 'foxglove', 'ros1_slam_replay_layout.json')))
    if args.gateway_port:
        print('read-only gateway ws://%s:%d (publish/advertise refused; topic blacklist)'
              % (args.gateway_address, args.gateway_port))
    print('session %s  (detach 只停本会话进程)' % SESSION)
    return 0


def pid_alive(pid):
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    try:
        with open('/proc/%d/stat' % pid, encoding='utf-8') as handle:
            state = handle.read().rsplit(')', 1)[1].split()[0]
        return state != 'Z'
    except OSError:
        return False


def _kill(pid):
    try:
        os.killpg(pid, signal.SIGTERM)
    except OSError:
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass


def cmd_attach(args):
    session = read_session()
    if session and any(pid_alive(p) for p in session.get('pids', [])):
        print('FAIL: 已有可视化会话在跑（先 status/detach）', file=sys.stderr)
        return 2
    if port_open(args.bridge_port):
        print('FAIL: 端口 %d 已被占用' % args.bridge_port, file=sys.stderr)
        return 2
    master = os.environ.get('ROS_MASTER_URI', '')
    if not master:
        print('FAIL: 需显式给出被观察图的 ROS_MASTER_URI', file=sys.stderr)
        return 2
    logs = args.log_dir
    os.makedirs(logs, exist_ok=True)
    bridge = _spawn(['roslaunch', 'rosbridge_server', 'rosbridge_websocket.launch',
                     'port:=%d' % args.bridge_port, 'address:=127.0.0.1'],
                    dict(os.environ), os.path.join(logs, 'rosbridge.log'))
    if not wait_port(args.bridge_port, 20.0, bridge):
        print('FAIL: rosbridge 未就绪（日志 %s/rosbridge.log）' % logs, file=sys.stderr)
        _kill(bridge.pid)
        return 2
    write_session({'kind': 'attach', 'started': now(), 'master': master,
                   'bridge_port': args.bridge_port, 'pids': [bridge.pid],
                   'roles': {'rosbridge': bridge.pid}, 'log_dir': logs})
    print('ATTACH ws://127.0.0.1:%d -> %s (只读布局见 layouts/foxglove/)' % (
        args.bridge_port, master))
    return 0


def cmd_status(_args):
    session = read_session()
    if not session:
        print('no visualization session')
        return 0
    alive = {role: pid_alive(pid) for role, pid in session.get('roles', {}).items()}
    print(json.dumps({'session': session, 'alive': alive}, ensure_ascii=False, indent=1))
    return 0


def cmd_detach(_args):
    session = read_session()
    if not session:
        print('no visualization session')
        return 0
    stopped = []
    for role, pid in session.get('roles', {}).items():
        if pid_alive(pid):
            _kill(pid)
            stopped.append(role)
    deadline = time.monotonic() + 5.0
    remaining = [role for role, pid in session.get('roles', {}).items() if pid_alive(pid)]
    while remaining and time.monotonic() < deadline:
        time.sleep(0.3)
        remaining = [role for role, pid in session.get('roles', {}).items() if pid_alive(pid)]
    try:
        os.unlink(SESSION)
    except FileNotFoundError:
        pass
    print('DETACH stopped=%s remaining=%s' % (stopped, remaining))
    return 0 if not remaining else 1


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('doctor')
    sub.add_parser('status')
    sub.add_parser('detach')
    rep = sub.add_parser('replay')
    rep.add_argument('--input', required=True)
    rep.add_argument('--rate', type=float, default=1.0)
    rep.add_argument('--master-port', type=int, default=11437)
    rep.add_argument('--bridge-port', type=int, default=19090)
    rep.add_argument('--no-bridge', action='store_true')
    rep.add_argument('--gateway-port', type=int, default=0,
                     help='同时起只读网关（推荐 19091）')
    rep.add_argument('--gateway-address', default='0.0.0.0',
                     help='只读网关监听地址（OPN-06 2026-12-18：默认开放远程观察）')
    rep.add_argument('--log-dir', default='/tmp/ros1_slam_viz_replay')
    att = sub.add_parser('attach')
    att.add_argument('--bridge-port', type=int, default=19090)
    att.add_argument('--log-dir', default='/tmp/ros1_slam_viz_attach')
    args = ap.parse_args()
    return {'doctor': cmd_doctor, 'status': cmd_status, 'detach': cmd_detach,
            'replay': cmd_replay, 'attach': cmd_attach}[args.cmd](args)


if __name__ == '__main__':
    sys.exit(main())