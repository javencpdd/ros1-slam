#!/usr/bin/env python3
"""Real MuJoCo verification backend smoke: in-repo drop world truth channel."""
import sys as _sys
from pathlib import Path as _Path

_BASE = _Path(__file__).resolve().parent.parent
for _entry in ('', 'nodes', 'tools', 'smokes'):
    _sys.path.insert(0, str(_BASE / _entry) if _entry else str(_BASE))
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
FRAMEWORK = HERE.parent
sys.path.insert(0, str(FRAMEWORK))
_PKG_SRC = Path(__file__).resolve().parents[2] / 'src'  # 源码树直跑；安装态由 dist-packages 提供
if _PKG_SRC.is_dir() and str(_PKG_SRC) not in sys.path:
    sys.path.insert(0, str(_PKG_SRC))
from nav_platform.assembly import config  # noqa: E402
from nav_platform.assembly import graph as graph_mod  # noqa: E402
from nav_platform.assembly import launch as launch_mod  # noqa: E402
from nav_platform.assembly import render  # noqa: E402
from nav_platform.runtime import runtime  # noqa: E402
from nav_platform.runtime import verification  # noqa: E402

OUT = Path('/tmp/r1010_smoke.json')
PORT = 11483
os.environ.update(ROS_MASTER_URI='http://127.0.0.1:%d' % PORT,
                  ROS_IP='127.0.0.1', ROS_HOME='/tmp/r1010_ros',
                  ROS_LOG_DIR='/tmp/r1010_logs', PYTHONDONTWRITEBYTECODE='1')
Path('/tmp/r1010_ros').mkdir(exist_ok=True)
Path('/tmp/r1010_logs').mkdir(exist_ok=True)


def start(argv, log):
    # ★2026-11-18：stream 原先没人 close —— 每 start 一次泄漏一个文件句柄。
    # 长跑/反复 start-stop 会一直涨（本项目 ulimit -n 1024，gz 类进程已用百余个）。
    # 挂到 Popen 对象上，由 stop() 统一关闭；进程对象生命周期与句柄一致。
    stream = open(log, 'ab')
    proc = subprocess.Popen(argv, stdout=stream, stderr=subprocess.STDOUT,
                            start_new_session=True, env=dict(os.environ))
    proc._log_stream = stream
    return proc


def stop(process):
    try:
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=5)
    finally:
        # 关闭 start() 里打开的日志流；即便 kill 路径抛异常也要关
        stream = getattr(process, '_log_stream', None)
        if stream is not None and not stream.closed:
            stream.close()


def main():
    catalog = config.load_components(FRAMEWORK / 'fixtures' / 'manifests')
    graph = config.load_graph(FRAMEWORK / 'fixtures' / 'graphs' / 'graph_2d.yaml')
    plan = render.render_plan(graph, catalog, graph_mod.check(graph, catalog))
    spec = verification.load_config(FRAMEWORK / 'fixtures' / 'verification_mujoco.yaml')
    backends = verification.load_backends(FRAMEWORK / 'fixtures' / 'verification_manifests')
    packages = launch_mod.load_index(FRAMEWORK / 'fixtures' / 'package_index.json')
    checked = verification.check(spec, plan, catalog, backends, packages)
    algorithm_topics = {port['topic'] for comp in catalog['components'].values()
                        for port in comp['inputs'] + comp['outputs']
                        if port.get('topic')}
    result = {'checked': checked,
              'truth_in_algorithm_topics': spec['truth_channel'] in algorithm_topics,
              'backend_in_plan': spec['backend'] in
                                 {item['component'] for item in plan['instances']}}
    master = start(['roscore', '-p', str(PORT)], '/tmp/r1010_master.log')
    runner = None
    try:
        time.sleep(3)
        import rospy
        from nav_msgs.msg import Odometry
        rospy.init_node('r1010_smoke', anonymous=True, disable_signals=True)
        backend = backends['components'][spec['backend']]
        argv, marker = runtime.default_command(
            {'id': 'verify', 'params': {}, 'namespace': None}, backend)
        result['command'] = argv
        runs = []

        def run_backend(_spec):
            nonlocal runner
            component_spec = runtime.orch.ComponentSpec(
                'verify', ['simulator'], stop_method='process_group_signal')
            runner = runtime.ProcessRunner(component_spec, argv, ready_marker=marker)
            runner.start()
            frames = [rospy.wait_for_message(spec['truth_channel'], Odometry,
                                             timeout=30)]
            for _ in range(3):
                frames.append(rospy.wait_for_message(spec['truth_channel'],
                                                     Odometry, timeout=10))
            zs = [round(frame.pose.pose.position.z, 4) for frame in frames]
            runs.append({'frames': len(frames), 'z': zs,
                         'frame_id': frames[0].header.frame_id,
                         'child_frame_id': frames[0].child_frame_id})
            return runs[-1]

        outcome = verification.run(spec, checked, run_backend)
        result['run'] = outcome
        runner.stop('process_group_signal')
        runner.reap()
        result['runner_stopped'] = runner.is_stopped()
        time.sleep(.5)
        ps = subprocess.check_output(['ps', '-eo', 'pid,stat,cmd'], text=True)
        rows = [line.split(None, 2) for line in ps.splitlines()[1:]]
        matched = [row for row in rows
                   if ('mujoco_truth.py' in row[2] or 'verification_mujoco.launch' in row[2])
                   and 'r1010_smoke' not in row[2]]
        leftover = [row[2] for row in matched if not row[1].startswith('Z')]
        result['processes_after_stop'] = leftover
        zs = runs[0]['z'] if runs else []
        result['ok'] = (outcome['status'] == 'ok'
                        and len(zs) == 4 and zs[0] > 0.5
                        and zs[-1] < zs[0] - 0.1
                        and runs[0]['frame_id'] == 'world'
                        and runs[0]['child_frame_id'] == 'probe'
                        and not result['truth_in_algorithm_topics']
                        and not result['backend_in_plan']
                        and result['runner_stopped'] and not leftover)
    finally:
        if runner is not None and runner.is_alive():
            runner.stop('process_group_signal')
            runner.reap()
        stop(master)
        OUT.write_text(json.dumps(result, ensure_ascii=False, indent=1) + '\n')
        print(json.dumps(result, ensure_ascii=False, indent=1))
        sys.exit(0 if result.get('ok') else 6)


if __name__ == '__main__':
    raise SystemExit(main())
