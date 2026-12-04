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
    app_path = repo / args.app
    # 安装态复验必须打安装产物本身：源码 app_runner + 源码 app 配置跑通只能证明
    # 源码可用，不能证明 install 闭包可用。设了 NAV_INSTALL_PREFIX 就优先用它。
    prefix = os.environ.get('NAV_INSTALL_PREFIX', '').rstrip('/')
    if prefix:
        installed = Path(prefix)
        installed_runner = installed / 'share/nav_platform/framework/nodes/app_runner.py'
        installed_app = installed / ('share/nav_platform/framework/fixtures/apps/'
                                     + Path(args.app).name)
        if installed_runner.is_file() and installed_app.is_file():
            runner, app_path = installed_runner, installed_app
    master = 'http://127.0.0.1:%d' % args.port
    result_path = Path('/tmp/layer1_runner.json')
    log_path = Path('/tmp/layer1_runner.log')
    proc = subprocess.Popen(
        [sys.executable or 'python3', str(runner), '--app', str(app_path),
         '--out', str(result_path), '--execute', '--port', str(args.port),
         '--timeout-s', str(args.timeout)],
        stdout=log_path.open('wb'), stderr=subprocess.STDOUT, start_new_session=True)

    probe = {}
    deadline = time.time() + 240
    # 45 s 才能首采会把失败后的锁死态当成唯一现场；零速度要抓“第一次出错时”。
    # 更关键的是 hz 会先白等 6 s，把一次性/短生命消息全错过，所以先把 echo 类字段采完。
    time.sleep(2)
    port = detect_master_port(args.port)
    master = 'http://127.0.0.1:%d' % port
    probe['master'] = master
    probe['nav_install_prefix'] = prefix
    probe['runner'] = str(runner)
    probe['app'] = str(app_path)
    # 先只盯 trajectory：它一出现就采其余短生命状态；hz 字段放最后。
    trajectory = ''
    while time.time() < deadline and proc.poll() is None:
        trajectory = run('rostopic echo -n1 /v8/local/trajectory', master, 3)
        if trajectory and trajectory != '<timeout>':
            break
        time.sleep(1)
    sample = {'trajectory': trajectory or '<timeout>'}
    probe.update({
        'ts': time.strftime('%H:%M:%S'),
        'nodes': run('rosnode list', master),
        'topics': run('rostopic list', master),
        'local_ports': run('rosnode info /v8/3d/local/local', master, 8),
    })
    sample.update({
        # 零速度诊断面：轨迹算出来了却没出速度，必须同时看 planner 结果、
        # local 当帧状态、实际命令与 path_goal 的推进公告，否则只能猜。
        'local_status': run('rostopic echo -n1 /v8/local/status', master, 6),
        'cmd_vel': run('rostopic echo -n1 /v8/local/cmd_vel_3d', master, 6),
        'path_goal_status': run('rostopic echo -n1 /v8/3d/path_goal/status', master, 6),
        'mux_status': run('rostopic echo -n1 /v8/3d/mux/status', master, 6),
        'goal_task': run('rostopic echo -n1 /v8/local/goal_task', master, 6),
        'pose': run('rostopic echo -n1 /v8/local/pose', master, 6),
        'local_params': run(
            'rosparam list | grep -E "max_speed_mps|max_step_m|horizon_s|tick_s|'
            'command_latency_bound_s|goal_tolerance_m|min_goal_m" | while read p; do '
            'printf "%s=" "$p"; rosparam get "$p"; done', master, 8),
        'localization_ok': run('rostopic echo -n1 /v8/local/localization_ok', master, 6),
        'trajectory_hz': run('rostopic hz /v8/local/trajectory', master, 6),
        'cmd_hz': run('rostopic hz /v8/local/cmd_vel_3d', master, 6),
    })
    probe.update(sample)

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
