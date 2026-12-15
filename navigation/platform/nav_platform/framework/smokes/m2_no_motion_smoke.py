#!/usr/bin/env python3
"""R2-01 no-motion assembly check for the R0 M2 EST graph.

Starts the ten platform/algorithm nodes on a private roscore, records readiness,
ROS topics/nodes, selected parameters and config identity, proves no motion
command is published, then stops everything. It never publishes a goal.
"""
import sys as _sys
from pathlib import Path as _Path

_BASE = _Path(__file__).resolve().parent.parent
for _entry in ('', 'nodes', 'tools', 'smokes'):
    _sys.path.insert(0, str(_BASE / _entry) if _entry else str(_BASE))
import argparse
import hashlib
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
FRAMEWORK = HERE.parent
sys.path.insert(0, str(FRAMEWORK))
sys.path.insert(0, str((Path(__file__).resolve().parents[2] / 'contracts').resolve()))
sys.path.insert(0, str((Path(__file__).resolve().parents[2] / 'orchestrator').resolve()))
_PKG_SRC = Path(__file__).resolve().parents[2] / 'src'  # 源码树直跑；安装态由 dist-packages 提供
if _PKG_SRC.is_dir() and str(_PKG_SRC) not in sys.path:
    sys.path.insert(0, str(_PKG_SRC))
from nav_platform.assembly import config  # noqa: E402
from nav_platform.assembly import graph as graph_mod  # noqa: E402
from nav_platform.assembly import render  # noqa: E402
from nav_platform.runtime import runtime  # noqa: E402
from nav_platform.assembly import safety  # noqa: E402
from nav_platform.runtime.process_runner import ProcessRunner  # noqa: E402

MOTION_TOPICS = ('/cmd_vel', '/nav/local/cmd_vel_3d')
DEVEL_LIB = Path('/opt/ros1-slam/ws/devel/lib')


def _prefer_built(command):
    """rosrun resolves duplicate source spaces interactively; use the built binary."""
    if len(command) >= 3 and command[0] == 'rosrun':
        candidate = DEVEL_LIB / command[1] / command[2]
        if candidate.is_file() and os.access(str(candidate), os.X_OK):
            return [str(candidate)] + list(command[3:])
    return command


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--graph', default=str(FRAMEWORK / 'fixtures/graphs/graph_3d_m2_lio_bt.yaml'))
    parser.add_argument('--out', default='/tmp/r201_no_motion.json')
    parser.add_argument('--port', type=int, default=11541)
    parser.add_argument('--ready-timeout', type=float, default=12.)
    parser.add_argument('--quiet-s', type=float, default=2.)
    args = parser.parse_args()
    out = Path(args.out).resolve()
    os.environ.update(ROS_MASTER_URI='http://127.0.0.1:%d' % args.port,
                      ROS_IP='127.0.0.1',
                      ROS_HOME='/tmp/r201_ros', ROS_LOG_DIR='/tmp/r201_logs',
                      PYTHONDONTWRITEBYTECODE='1')
    # devel/setup 会把源码根塞进 ROS_PACKAGE_PATH；R4-07I 后源码根是
    # /opt/ros1-slam/navigation（旧 ws/src 仅作兼容回退）。运行库仍由
    # PYTHONPATH/LD_LIBRARY_PATH 从 devel 提供。
    src_roots = [p for p in (Path('/opt/ros1-slam/navigation'),
                             Path('/opt/ros1-slam/ws/src')) if p.is_dir()]
    far_overlay = Path('/opt/ros1-slam/tooling/far_overlay')
    if src_roots:
        paths = [str(p) for p in src_roots]
        prefixes = ['/opt/ros/noetic']
        if (far_overlay / 'devel').is_dir():
            paths.append(str(far_overlay / 'src'))
            prefixes.insert(0, str(far_overlay / 'devel'))
            for key, value in (
                    ('LD_LIBRARY_PATH', far_overlay / 'devel/lib'),
                    ('PYTHONPATH',
                     far_overlay / 'devel/lib/python3/dist-packages')):
                if value.is_dir():
                    os.environ[key] = str(value) + (
                        ':' + os.environ[key] if os.environ.get(key) else '')
        paths.append('/opt/ros/noetic/share')
        os.environ['ROS_PACKAGE_PATH'] = ':'.join(paths)
        os.environ['CMAKE_PREFIX_PATH'] = ':'.join(prefixes)
    for path in ('/tmp/r201_ros', '/tmp/r201_logs'):
        Path(path).mkdir(exist_ok=True)

    catalog = config.load_components(FRAMEWORK / 'fixtures/manifests')
    graph = config.load_graph(Path(args.graph).resolve())
    report = graph_mod.check(graph, catalog)
    plan = render.render_plan(graph, catalog, report)
    result = {
        'graph': str(Path(args.graph).resolve()),
        'digest': report['digest'],
        'startup_order': report['startup_order'],
        'configs': {k: {'path': v['path'], 'sha256': v['sha256']}
                    for k, v in report.get('configs', {}).items()},
        'safety': safety.check_plan(plan, catalog),
        'goal_published': False,
        'motion_topics': {topic: {'frames': 0, 'nonzero': 0}
                          for topic in MOTION_TOPICS},
    }
    counts = result['motion_topics']
    motion = {'nonzero': 0}
    runners, specs, commands = {}, {}, {}
    master = subprocess.Popen(
        ['roscore', '-p', str(args.port)], stdout=subprocess.DEVNULL,
        stderr=subprocess.STDOUT, start_new_session=True, env=dict(os.environ))
    try:
        time.sleep(3)
        import rospy
        import rosnode
        print('[smoke] roscore pid=%s; init rospy' % master.pid, flush=True)
        rospy.init_node('r201_no_motion', anonymous=True, disable_signals=True)
        print('[smoke] rospy ready', flush=True)
        specs = {item.id: item for item in runtime.build_specs(plan, catalog)}
        errors = {}
        for instance in plan['instances']:
            iid = instance['id']
            try:
                command, marker = runtime.default_command(
                    instance, catalog['components'][instance['component']])
                command = _prefer_built(command)
            except Exception as error:  # noqa: BLE001 - recorded, not hidden
                errors[iid] = repr(error)
                continue
            commands[iid] = command
            runner = ProcessRunner(specs[iid], command, ready_marker=marker)
            runner.start()
            runners[iid] = runner
            time.sleep(.3)
        deadline = time.monotonic() + args.ready_timeout
        while time.monotonic() < deadline:
            if all(r.ready() for r in runners.values()):
                break
            time.sleep(.2)
        result['plan_instances'] = len(plan['instances'])
        result['started'] = len(runners)
        result['ready'] = {iid: r.ready() for iid, r in runners.items()}
        result['alive'] = {iid: r.is_alive() for iid, r in runners.items()}
        result['command_errors'] = errors
        print('[smoke] ready=%s' % result['ready'], flush=True)
        result['nodes'] = sorted(rosnode.get_node_names())
        result['topics'] = sorted(rospy.get_published_topics())
        print('[smoke] nodes=%d topics=%d' % (len(result['nodes']),
                                              len(result['topics'])), flush=True)
        params = {}
        for name in rospy.get_param_names():
            if not any(key in name for key in ('config', 'topic', 'path')):
                continue
            try:
                params[name] = rospy.get_param(name)
            except Exception:  # noqa: BLE001 - parameter can vanish
                continue
        result['params'] = params
        config_hits = {name: value for name, value in params.items()
                       if isinstance(value, str) and value.endswith('.yaml')}
        result['config_params'] = {}
        for name, value in config_hits.items():
            path = Path(value)
            if not path.is_file():
                continue
            result['config_params'][name] = {
                'path': str(path),
                'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
        from geometry_msgs.msg import Twist, TwistStamped

        def observe(key, fields):
            def callback(message):
                counts[key]['frames'] += 1
                value = message.twist if hasattr(message, 'twist') else message
                peak = max(abs(getattr(value.linear, axis)) for axis in 'xyz')
                peak = max(peak, max(abs(getattr(value.angular, axis))
                                     for axis in 'xyz'))
                if peak > fields:
                    counts[key]['nonzero'] += 1
                    motion['nonzero'] += 1
            return callback

        rospy.Subscriber('/cmd_vel', Twist, observe('/cmd_vel', 1e-9),
                         queue_size=10)
        rospy.Subscriber('/nav/local/cmd_vel_3d', TwistStamped,
                         observe('/nav/local/cmd_vel_3d', 1e-9), queue_size=10)
        time.sleep(args.quiet_s)
        result['motion_commands'] = motion['nonzero']
        result['zero_hold_frames'] = sum(
            item['frames'] - item['nonzero'] for item in counts.values())
        result['topics_after'] = sorted(rospy.get_published_topics())
        actual_types = dict(result['topics_after'])
        command_ports = []
        for instance in plan['instances']:
            component = catalog['components'][instance['component']]
            for port in component['outputs']:
                topic = port.get('command_topic')
                if not topic:
                    continue
                command_ports.append({
                    'instance': instance['id'], 'port': port['name'],
                    'topic': topic, 'expected_type': port['type'],
                    'actual_type': actual_types.get(topic),
                    'match': actual_types.get(topic) == port['type']})
        result['command_ports'] = command_ports
        print('[smoke] command_ports=%s'
              % [(p['topic'], p['match']) for p in command_ports], flush=True)
        local_cfg = report.get('configs', {}).get('local')
        if local_cfg:
            expected = yaml.safe_load(
                Path(local_cfg['path']).read_text(encoding='utf-8'))
            expected = expected.get('experimental_config', expected)
            actual = {name.rsplit('/', 1)[-1]: value
                      for name, value in params.items()
                      if '/experimental_config/' in name}
            mismatch = {key: [value, actual.get(key)]
                        for key, value in expected.items()
                        if actual.get(key) != value}
            result['config_match'] = {
                'path': local_cfg['path'], 'sha256': local_cfg['sha256'],
                'keys': len(expected), 'actual_keys': len(actual),
                'mismatch': mismatch}
        print('[smoke] nonzero=%d zero_hold=%d config_match=%s; stopping'
              % (result['motion_commands'], result['zero_hold_frames'],
                 result.get('config_match', {}).get('mismatch')), flush=True)
    except Exception as error:  # noqa: BLE001 - report the failure
        import traceback
        result['error'] = repr(error)
        result['traceback'] = traceback.format_exc()
    finally:
        for iid in reversed(plan['startup_order']):
            runner = runners.get(iid)
            if runner is None:
                continue
            runner.stop(specs[iid].stop_method)
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline and not runner.is_stopped():
                time.sleep(.1)
            if not runner.is_stopped():
                runner.force()
        result['stopped'] = bool(runners) and all(
            item.is_stopped() for item in runners.values())
        os.killpg(master.pid, signal.SIGTERM)
        master.wait(timeout=10)
        time.sleep(.3)
        ps = subprocess.check_output(['ps', '-eo', 'pid,stat,cmd'], text=True)
        rows = [line.split(None, 2) for line in ps.splitlines()[1:]]
        names = {Path(cmd[-1]).name for cmd in commands.values()
                 if cmd and cmd[0] not in ('roslaunch', 'rosrun')}
        leftover = [row[2] for row in rows
                    if any(name and name in row[2] for name in names)
                    and 'r201_no_motion' not in row[2]
                    and not row[1].startswith('Z')]
        result['processes_after_stop'] = leftover
        result['ok'] = (result.get('safety', {}).get('ok') is True
                        and not result.get('error')
                        and not result.get('command_errors')
                        and result.get('started') == result.get('plan_instances')
                        and all(result.get('ready', {}).values())
                        and result.get('command_ports')
                        and all(p['match'] for p in result['command_ports'])
                        and result.get('motion_commands') == 0
                        and result.get('stopped') and not leftover)
        out.write_text(json.dumps(result, ensure_ascii=False, indent=1) + '\n')
        print(json.dumps({k: result.get(k) for k in
                          ('ok', 'digest', 'ready', 'motion_commands',
                           'config_params', 'stopped', 'processes_after_stop',
                           'error')}, ensure_ascii=False, indent=1))
        sys.exit(0 if result.get('ok') else 6)


if __name__ == '__main__':
    raise SystemExit(main())
