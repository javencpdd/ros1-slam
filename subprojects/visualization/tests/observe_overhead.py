#!/usr/bin/env python3
"""Measure observation overhead in an isolated replay graph (VIS-T06).

Phases: base (0 clients) -> one client -> two clients -> after disconnect.
For each phase it reports container CPU%, loopback/network throughput, and the
RSS of the observed-side processes (roscore, replay, gateway) versus the client
side. The replay runs at --rate 1.5 so the whole run fits in ~25 s of wall time.

usage: observe_overhead.py --input <raw.jsonl[.gz]> --out <dir>
"""
import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
VIZ = os.path.dirname(HERE)


def cpu_total():
    with open('/proc/stat') as handle:
        parts = handle.readline().split()[1:]
    values = [int(v) for v in parts]
    idle = values[3] + (values[4] if len(values) > 4 else 0)
    return sum(values), idle


def net_bytes():
    total = 0
    with open('/proc/net/dev') as handle:
        for line in handle:
            if ':' not in line:
                continue
            total += sum(int(v) for v in line.split(':', 1)[1].split())
    return total


def rss_kb(pid):
    try:
        with open('/proc/%d/status' % pid) as handle:
            for line in handle:
                if line.startswith('VmRSS:'):
                    return int(line.split()[1])
    except OSError:
        return 0
    return 0


def measure(seconds, pids):
    c0, i0 = cpu_total()
    n0 = net_bytes()
    time.sleep(seconds)
    c1, i1 = cpu_total()
    n1 = net_bytes()
    cpu = 100.0 * (1.0 - (i1 - i0) / max(c1 - c0, 1))
    return {'cpu_pct': round(cpu, 2),
            'net_kBps': round((n1 - n0) / 1024.0 / seconds, 1),
            'rss_mb': {name: round(rss_kb(pid) / 1024.0, 1) for name, pid in pids.items()}}


def client_main(url, seconds):
    from autobahn.twisted.websocket import (WebSocketClientFactory,
                                            WebSocketClientProtocol)
    from twisted.internet import reactor
    counts = {}

    class Client(WebSocketClientProtocol):
        def onOpen(self):
            for topic in ('/nav/local/pose', '/nav/3d/global/path', '/nav/safety/status'):
                self.sendMessage(json.dumps({'op': 'subscribe', 'id': topic,
                                             'topic': topic}).encode())
            reactor.callLater(seconds, self.finish)

        def onMessage(self, payload, isBinary):
            try:
                msg = json.loads(payload.decode())
            except ValueError:
                return
            if msg.get('op') == 'publish':
                counts[msg.get('topic')] = counts.get(msg.get('topic'), 0) + 1

        def finish(self):
            print(json.dumps({'client_messages': counts}))
            reactor.stop()

    factory = WebSocketClientFactory(url)
    factory.protocol = Client
    host, port = url.split('//', 1)[1].rsplit(':', 1)
    reactor.connectTCP(host, int(port), factory)
    reactor.run()
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--input')
    ap.add_argument('--out')
    ap.add_argument('--client-mode', nargs=2, metavar=('URL', 'SECONDS'))
    ap.add_argument('--rate', type=float, default=1.5)
    ap.add_argument('--master-port', type=int, default=11463)
    ap.add_argument('--gateway-port', type=int, default=19116)
    ap.add_argument('--phase-seconds', type=float, default=4.0)
    args = ap.parse_args()

    if args.client_mode:
        return client_main(args.client_mode[0], float(args.client_mode[1]))

    os.makedirs(args.out, exist_ok=True)
    session = os.environ.get('VIZ_SESSION_FILE', '/tmp/ros1_slam_viz_session.json')
    env = dict(os.environ)
    start = subprocess.run(
        [sys.executable, os.path.join(VIZ, 'launchers', 'visualization.py'), 'replay',
         '--input', args.input, '--rate', str(args.rate),
         '--master-port', str(args.master_port), '--bridge-port', '0',
         '--no-bridge', '--gateway-port', str(args.gateway_port),
         '--log-dir', os.path.join(args.out, 'logs')],
        capture_output=True, text=True, env=env)
    if start.returncode != 0:
        print(json.dumps({'error': 'replay_start_failed', 'stderr': start.stderr[-400:]}))
        return 2
    with open(session) as handle:
        roles = json.load(handle)['roles']
    pids = {name: pid for name, pid in roles.items()}
    url = 'ws://127.0.0.1:%d' % args.gateway_port

    phases = {}
    phases['base'] = measure(args.phase_seconds, pids)

    clients = []
    clients.append(subprocess.Popen(
        [sys.executable, __file__, '--client-mode', url, str(args.phase_seconds)],
        stdout=subprocess.PIPE, text=True))
    phases['one_client'] = measure(args.phase_seconds, pids)

    clients.append(subprocess.Popen(
        [sys.executable, __file__, '--client-mode', url, str(args.phase_seconds)],
        stdout=subprocess.PIPE, text=True))
    phases['two_clients'] = measure(args.phase_seconds, pids)

    counts = []
    for proc in clients:
        try:
            out, _ = proc.communicate(timeout=10)
            counts.append(json.loads(out.strip().splitlines()[-1]).get('client_messages', {}))
        except Exception:  # noqa: BLE001
            counts.append({'error': 'no_client_output'})
    phases['after_disconnect'] = measure(args.phase_seconds, pids)

    subprocess.run([sys.executable, os.path.join(VIZ, 'launchers', 'visualization.py'),
                    'detach'], capture_output=True, text=True)
    result = {'mode': 'observe_overhead', 'source': os.path.abspath(args.input),
              'rate': args.rate, 'phases': phases, 'client_messages': counts}
    with open(os.path.join(args.out, 'overhead.json'), 'w', encoding='utf-8') as handle:
        json.dump(result, handle, ensure_ascii=False, indent=1)
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())