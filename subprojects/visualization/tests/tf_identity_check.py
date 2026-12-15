#!/usr/bin/env python3
"""VIS-T04 remainder: cancel identity-clear and TF loop/stale negatives.

A) replay publishes a mirror cancel_ack -> clients must receive an empty Path
   (n=0) within 1.5 s (old route cleared on cancel identity change);
B) injecting a 2-cycle (base_link<->map_bad) -> tf_tree_check FAIL (cycles);
C) stopping TF publication -> dynamic edges go stale -> tf_tree_check FAIL.
"""
import argparse
import json
import os
import subprocess
import sys
import time

import rospy
from nav_msgs.msg import Path
from std_msgs.msg import String

HERE = os.path.dirname(os.path.abspath(__file__))
VIZ = os.path.dirname(HERE)
CHECKER = os.path.join(VIZ, 'connections', 'tf_tree_check.py')
INJECT = os.path.join(VIZ, 'connections', 'tf_inject.py')
LAUNCH = os.path.join(VIZ, 'launchers', 'visualization.py')


def start_replay(raw, master, gateway, rate, out):
    return subprocess.run(
        [sys.executable, LAUNCH, 'replay', '--input', raw, '--rate', str(rate),
         '--master-port', str(master), '--bridge-port', '0', '--no-bridge',
         '--gateway-port', str(gateway), '--log-dir', out],
        capture_output=True, text=True)


def detach():
    subprocess.run([sys.executable, LAUNCH, 'detach'], capture_output=True, text=True)


def clear_check(raw, master, gateway, out):
    start = start_replay(raw, master, gateway, 2.0, os.path.join(out, 'clear_logs'))
    if start.returncode != 0:
        return {'pass': False, 'error': start.stderr[-300:]}
    os.environ['ROS_MASTER_URI'] = 'http://127.0.0.1:%d' % master
    seen = {'ack': None, 'clear_at': None}
    paths = []

    def on_path(msg):
        paths.append((time.monotonic(), len(msg.poses)))

    def on_ack(_msg):
        if seen['ack'] is None:
            seen['ack'] = time.monotonic()

    rospy.init_node('identity_clear_check', anonymous=True)
    rospy.Subscriber('/visualization/replay/cancel_ack', String, on_ack)
    rospy.Subscriber('/nav/3d/global/path', Path, on_path)
    deadline = time.time() + 40
    while time.time() < deadline and seen['ack'] is None:
        time.sleep(0.05)
    if seen['ack'] is not None:
        end = time.time() + 2.0
        while time.time() < end:
            time.sleep(0.05)
    rospy.signal_shutdown('done')
    detach()
    clear_at = None
    if seen['ack'] is not None:
        for t, n in paths:
            if t >= seen['ack'] and n == 0 and t - seen['ack'] <= 1.5:
                clear_at = t - seen['ack']
                break
    return {'pass': clear_at is not None, 'ack_seen': seen['ack'] is not None,
            'clear_delay_s': None if clear_at is None else round(clear_at, 3),
            'paths': [n for _, n in paths][:12]}


def checker_run(seconds, max_age, chain='map:base_link'):
    proc = subprocess.run(
        [sys.executable, CHECKER, '--chain', chain, '--seconds', str(seconds),
         '--max-age', str(max_age)], capture_output=True, text=True, timeout=60)
    try:
        return json.loads(proc.stdout)
    except Exception:  # noqa: BLE001
        return {'verdict': 'ERROR', 'rc': proc.returncode,
                'raw': (proc.stdout[-300:] + proc.stderr[-300:])}


def loop_check(raw, master, gateway, out):
    start = start_replay(raw, master, gateway, 2.0, os.path.join(out, 'loop_logs'))
    if start.returncode != 0:
        return {'pass': False, 'error': start.stderr[-300:]}
    os.environ['ROS_MASTER_URI'] = 'http://127.0.0.1:%d' % master
    inj = subprocess.Popen([sys.executable, INJECT, '--child', 'base_link',
                            '--parent', 'map_bad', '--mode', 'loop', '--rate', '4'],
                           env=dict(os.environ), stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL)
    time.sleep(1.0)
    result = checker_run(5, 10)
    inj.terminate()
    detach()
    return {'pass': result.get('verdict') == 'FAIL' and bool(result.get('cycles')),
            'verdict': result.get('verdict'), 'cycles': result.get('cycles'),
            'multi_parent': result.get('multi_parent'),
            'rc': result.get('rc'), 'raw': result.get('raw')}


def stale_check(raw, master, out):
    start = start_replay(raw, master, 0, 8.0, os.path.join(out, 'stale_logs'))
    if start.returncode != 0:
        return {'pass': False, 'error': start.stderr[-300:]}
    os.environ['ROS_MASTER_URI'] = 'http://127.0.0.1:%d' % master
    result = checker_run(18, 4)
    detach()
    return {'pass': result.get('verdict') == 'FAIL' and bool(result.get('stale')),
            'verdict': result.get('verdict'), 'stale': result.get('stale'),
            'edge_count': result.get('edge_count'),
            'rc': result.get('rc'), 'raw': result.get('raw')}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--input', required=True)
    ap.add_argument('--out', required=True)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    raw = os.path.abspath(args.input)
    detach()
    results = {
        'cancel_clear': clear_check(raw, 11487, 19140, args.out),
        'loop_negative': loop_check(raw, 11489, 19142, args.out),
        'stale_negative': stale_check(raw, 11491, args.out),
    }
    ok = all(r.get('pass') for r in results.values())
    payload = {'ok': ok, 'results': results}
    with open(os.path.join(args.out, 'identity_result.json'), 'w', encoding='utf-8') as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=1)
    print(json.dumps(payload, ensure_ascii=False, indent=1))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())