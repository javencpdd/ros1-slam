#!/usr/bin/env python3
"""Real ROS smoke: plugin (nodelet standalone) through graph/preflight/Assembly.

Starts the graph_plugin_nodelet graph with the default command builder, checks
parameters and Float64 in->out, then stops and verifies the node is gone.
"""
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
from nav_platform.assembly import render  # noqa: E402
from nav_platform.runtime import runtime  # noqa: E402

OUT = Path('/tmp/r1005_smoke.json')
PORT = 11474
os.environ.update(ROS_MASTER_URI='http://127.0.0.1:%d' % PORT,
                  ROS_IP='127.0.0.1', ROS_HOME='/tmp/r1005_ros',
                  ROS_LOG_DIR='/tmp/r1005_logs', PYTHONDONTWRITEBYTECODE='1')
Path('/tmp/r1005_ros').mkdir(exist_ok=True)
Path('/tmp/r1005_logs').mkdir(exist_ok=True)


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
    graph = config.load_graph(FRAMEWORK / 'fixtures' / 'graphs' / 'graph_plugin_nodelet.yaml')
    report = graph_mod.check(graph, catalog)
    plan = render.render_plan(graph, catalog, report)
    result = {'startup_order': report['startup_order'], 'digest': report['digest']}
    master = start(['roscore', '-p', str(PORT)], '/tmp/r1005_master.log')
    assembly = None
    try:
        time.sleep(3)
        import rospy
        from std_msgs.msg import Float64
        rospy.init_node('r1005_smoke', anonymous=True, disable_signals=True)
        assembly = runtime.Assembly(plan, catalog, ready_timeout=20)
        assembly.start()
        result['started'] = assembly.started
        result['safety'] = runtime.safety.check_plan(plan, catalog)
        deadline = time.monotonic() + 15
        value_param = None
        while time.monotonic() < deadline:
            value_param = rospy.get_param('/nav_plugin_smoke/plus/value', None)
            if value_param == 2.5:
                break
            time.sleep(.2)
        result['value_param'] = value_param
        publisher = rospy.Publisher('/nav_plugin_smoke/plus/in', Float64,
                                    queue_size=1, latch=True)
        deadline = time.monotonic() + 20
        output = None
        while time.monotonic() < deadline:
            publisher.publish(Float64(data=3.0))
            try:
                output = rospy.wait_for_message('/nav_plugin_smoke/plus/out',
                                                Float64, timeout=2).data
                break
            except rospy.ROSException:
                continue
        result['input'] = 3.0
        result['output'] = output
        result['node_name'] = '/nav_plugin_smoke/plus' if output is not None else None
        assembly.stop()
        result['stopped'] = all(r.is_stopped() for r in assembly.runners.values())
        # SIGTERM does not run ROS shutdown handlers, so master registrations may
        # stay stale; assert on processes, not on getSystemState.
        time.sleep(1.0)
        ps = subprocess.check_output(['ps', '-eo', 'pid,cmd'], text=True)
        leftover = [line.strip() for line in ps.splitlines()
                    if 'nodelet_tutorial_math/Plus' in line and 'grep' not in line]
        result['processes_after_stop'] = leftover
        result['process_gone'] = not leftover
        result['ok'] = (result['started'] and result['safety']['command_owner'] is None
                        and result['value_param'] == 2.5
                        and output is not None and abs(output - 5.5) < 1e-9
                        and result['stopped'] and result['process_gone'])
    finally:
        if assembly is not None and assembly.started:
            assembly.stop()
        stop(master)
        OUT.write_text(json.dumps(result, ensure_ascii=False, indent=1) + '\n')
        print(json.dumps(result, ensure_ascii=False, indent=1))
        sys.exit(0 if result.get('ok') else 6)


if __name__ == '__main__':
    raise SystemExit(main())
