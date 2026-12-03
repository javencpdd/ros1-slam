#!/usr/bin/env python3
"""第一层装配探针：跑一次 nist_sensor_3d，并把运行中的可观测量落盘。

为什么要有它：app_runner 的结果 JSON 只给 checks，节点自己的订阅/发布、定位标志、
TF、轨迹频率这些"为什么没到"的证据都在运行的几十秒里，跑完就没了。这个探针在正跑的时候
抓一轮，写进 evidence 目录，避免每次靠手工 rostopic 猜。
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

DEFAULT_APP = ('navigation/platform/nav_platform/framework/fixtures/apps/'
               'nist_sensor_3d.yaml')


def detect_master_port(default=11537):
    """app_runner 自己起的 master 端口从他自己的进程表读，别假设还是默认值。"""
    try:
        out = subprocess.run(['pgrep', '-af', 'rosmaster --core -p'],
                             capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return default
    for line in out.splitlines():
        parts = line.split('-p')
        if len(parts) > 1:
            digits = parts[1].strip().split()[0]
            if digits.isdigit():
                return int(digits)
    return default


def run(cmd, master, timeout=8):
    env = dict(os.environ, ROS_MASTER_URI=master)
    try:
        out = subprocess.run(cmd, shell=True, capture_output=True, text=True,
                             timeout=timeout, env=env)
        return (out.stdout or '').strip()
    except subprocess.TimeoutExpired:
        return '<timeout>'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', default='/opt/ros1-slam')
    ap.add_argument('--app', default=DEFAULT_APP)
    ap.add_argument('--port', type=int, default=11537)
    ap.add_argument('--timeout', type=float, default=90.)
    ap.add_argument('--out', default='/tmp/layer1_probe.json')
    ap.add_argument('--evidence', default=None)
    args = ap.parse_args()

    repo = Path(args.repo)
    runner = repo / 'navigation/platform/nav_platform/framework/nodes/app_runner.py'
    master = 'http://127.0.0.1:%d' % args.port
    result_path = Path('/tmp/layer1_runner.json')
    log_path = Path('/tmp/layer1_runner.log')
    proc = subprocess.Popen(
        [sys.executable or 'python3', str(runner), '--app', str(repo / args.app),
         '--out', str(result_path), '--execute', '--port', str(args.port),
         '--timeout-s', str(args.timeout)],
        stdout=log_path.open('wb'), stderr=subprocess.STDOUT, start_new_session=True)

    probe = {}
    deadline = time.time() + 240
    time.sleep(45)
    port = detect_master_port(args.port)
    master = 'http://127.0.0.1:%d' % port
    probe['master'] = master
    while time.time() < deadline and proc.poll() is None:
        probe = {
            'ts': time.strftime('%H:%M:%S'),
            'nodes': run('rosnode list', master),
            'topics': run('rostopic list', master),
            'localization_ok': run('rostopic echo -n1 /v8/local/localization_ok', master, 6),
            'trajectory_hz': run('rostopic hz /v8/local/trajectory', master, 6),
            'cmd_hz': run('rostopic hz /v8/local/cmd_vel_3d', master, 6),
            'pose': run('rostopic echo -n1 /v8/local/pose', master, 6),
            'local_ports': run('rosnode info /v8/3d/local/local', master, 8),
        }
        if probe['trajectory_hz'] and probe['trajectory_hz'] != '<timeout>':
            break
        time.sleep(6)

    try:
        proc.wait(timeout=180)
    except subprocess.TimeoutExpired:
        proc.kill()
    payload = {'probe': probe}
    if result_path.is_file():
        payload['runner'] = json.loads(result_path.read_text())
    text = json.dumps(payload, ensure_ascii=False, indent=1)
    Path(args.out).write_text(text + '\n')
    if args.evidence:
        Path(args.evidence).parent.mkdir(parents=True, exist_ok=True)
        Path(args.evidence).write_text(text + '\n')
    print(text[:1200])
    ok = bool(payload.get('runner', {}).get('ok'))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
