#!/usr/bin/env python3
"""app_runner execute module — façade split (M9); external imports unchanged."""
import argparse
import copy
import http.client
import math
import json
import os
import signal
import subprocess
import sys
import threading
import time
import xmlrpc.client
from pathlib import Path
from xml.parsers.expat import ExpatError

HERE = Path(__file__).resolve().parent
FRAMEWORK = HERE.parent
sys.path.insert(0, str(FRAMEWORK))
sys.path.insert(0, str((Path(__file__).resolve().parents[2] / 'contracts').resolve()))
sys.path.insert(0, str((Path(__file__).resolve().parents[2] / 'orchestrator').resolve()))  # 迁移期：编排器尚未迁入正式包
_PKG_SRC = Path(__file__).resolve().parents[2] / 'src'  # 源码树直跑；安装态由 dist-packages 提供
if _PKG_SRC.is_dir() and str(_PKG_SRC) not in sys.path:
    sys.path.insert(0, str(_PKG_SRC))
from nav_platform import resources  # noqa: E402
from nav_platform.assembly import app_config  # noqa: E402
from nav_platform.assembly import config  # noqa: E402
from nav_platform.assembly import graph as graph_mod  # noqa: E402
from nav_platform.assembly import render  # noqa: E402
from nav_platform.runtime import runtime  # noqa: E402
from nav_platform.assembly import execution  # noqa: E402
from nav_platform.orchestration import mission  # noqa: E402
from nav_platform.assembly import safety  # noqa: E402


from app_runner_prepare import _prepare_app, dry_run, resolve_sim_launch, prepare_execution


def _live_protocol_module():
    try:
        from navigation_traversability import live
        return live
    except ModuleNotFoundError:
        for _p in Path(__file__).resolve().parents:
            cand = _p / 'navigation/algorithms/common/traversability'
            if cand.is_dir():
                sys.path.insert(0, str(cand))
                break
        from navigation_traversability import live
        return live


class LiveFixturePublisher:
    """Emit a latched geometry snapshot only on first/changed geometry and a light heartbeat."""

    def __init__(self, protocol, template, publisher_generation,
                 capability_version=None, *, static_geometry=False):
        self.static_geometry = static_geometry
        self.protocol = protocol
        self.template = template
        self.publisher_generation = publisher_generation
        self.capability_version = capability_version
        self.snapshot = None
        self.digest = None
        self.version = 0
        self.seq = 0

    def next_messages(self, stamp):
        # The Gazebo fixture is built once from a fixed view. Its snapshot
        # owns a deep copy. Dynamic publishers still recheck every revision.
        snapshot_message = None
        if self.snapshot is None or (not self.static_geometry and
                                     self.protocol.geometry_digest(self.template) != self.digest):
            self.version += 1
            self.snapshot = self.protocol.build_live_snapshot(
                self.template, self.publisher_generation,
                capability_version=self.capability_version,
                snapshot_version=self.version)
            self.digest = self.snapshot['snapshot_digest']
            snapshot_message = self.snapshot
        self.seq += 1
        heartbeat = self.protocol.build_live_heartbeat(
            self.snapshot, stamp, self.seq, validity=self.template.get('validity'))
        return {'snapshot': snapshot_message, 'heartbeat': heartbeat}


LIVE_READY_WAIT_S = 10.0


def live_ready_status(status):
    """Return the local live-observation diagnostics once ready for dispatch."""
    if not isinstance(status, dict):
        return None
    live = status.get('live')
    if not isinstance(live, dict) or live.get('ready') is not True:
        return None
    seq = live.get('heartbeat_seq')
    if isinstance(seq, bool) or not isinstance(seq, int) or seq < 1:
        return None
    return live


def wait_live_ready(state, publish, timeout_s=LIVE_READY_WAIT_S,
                    clock=time.monotonic, sleep=time.sleep):
    """Bounded state-driven readiness gate before dispatching simulation goals."""
    try:
        limit = float(timeout_s)
    except (TypeError, ValueError):
        limit = LIVE_READY_WAIT_S
    if not math.isfinite(limit) or limit <= 0.0:
        limit = LIVE_READY_WAIT_S
    started = clock()
    last_live = None
    while True:
        publish()
        status = state.get('local_status') if isinstance(state, dict) else None
        if isinstance(status, dict) and isinstance(status.get('live'), dict):
            last_live = dict(status['live'])
        live = live_ready_status(status)
        if live is not None:
            return {'ok': True, 'waited_s': round(clock() - started, 3),
                    'live': dict(live)}
        waited = clock() - started
        if waited >= limit:
            return {'ok': False, 'waited_s': round(waited, 3),
                    'reason': 'live_observation_not_ready',
                    'live': last_live or {}}
        sleep(.05)


def _mission_token(value):
    """任务 id → 合法身份串 [A-Za-z0-9_.:-]{1,64}。

    task_id 常带中文或过长：BT 的身份串规则会直接拒，与其让整条 mission 被
    `E_TASK_REFERENCE_SHAPE` 打回，不如在这里规范化——非法字符换成下划线，
    再按 64 截断，保留可读性。
    """
    text = ''.join(ch if (ch.isascii() and (ch.isalnum() or ch in '_.:-')) else '_'
                   for ch in str(value))
    text = text.strip('_') or 'task'
    return text[:64]


ARRIVAL_Z_TOLERANCE_M = .02


def mission_goal_arrived(state, mission_total, distance_m, z_error_m,
                         position_tolerance_m=.20,
                         z_tolerance_m=ARRIVAL_Z_TOLERANCE_M):
    """Only finish after the final queued leg reaches its declared tolerance."""
    trajectory = state.get('trajectory')
    if not trajectory or trajectory.get('reason') != 'arrived' or state.get('pose') is None:
        return False
    values = (distance_m, z_error_m, position_tolerance_m, z_tolerance_m)
    if any(isinstance(value, bool) or value is None or not math.isfinite(float(value))
           for value in values):
        return False
    if (float(distance_m) > float(position_tolerance_m)
            or float(z_error_m) > float(z_tolerance_m)):
        return False
    if mission_total <= 1:
        return True
    status = state.get('bt_status') or {}
    try:
        index = int(status.get('goal_index', 0))
        total = int(status.get('goals_total', 0))
    except (TypeError, ValueError):
        return False
    try:
        outcome_seq = int(status.get('outcome_seq', 0))
        current_seq = int(status.get('current_seq', -1))
        queue_depth = int(status.get('queue_depth', -1))
    except (TypeError, ValueError):
        return False
    return (total == mission_total and index == mission_total
            and status.get('outcome') == 'reached'
            and outcome_seq == current_seq and queue_depth == 0
            and status.get('leg_active') is False)


# Recovery owns transient planner/arrival faults.  Only terminal recovery or
# admission failures stop the application immediately; otherwise retry/replan
# could be killed before the BT has a chance to enqueue its retry.
BT_MISSION_OUTCOME_FAILURE_EVENTS = frozenset((
    'recovered_skip', 'recovered_abort', 'retry_exhausted',
    'executor_stop_unconfirmed'))
BT_MISSION_DIRECT_FAILURE_EVENTS = frozenset((
    'task_reject', 'cancel_ack_fail', 'cancel_unacked'))
BT_MISSION_FAILURE_EVENTS = (
    BT_MISSION_OUTCOME_FAILURE_EVENTS | BT_MISSION_DIRECT_FAILURE_EVENTS)


def bt_terminal_failure(status):
    """Return a final failure event, excluding recoverable planner/arrival faults."""
    if not isinstance(status, dict):
        return None
    persistent = status.get('terminal_failure')
    if persistent in BT_MISSION_FAILURE_EVENTS:
        try:
            sequence = int(status.get('terminal_failure_seq', 0))
        except (TypeError, ValueError):
            sequence = 0
        if persistent in BT_MISSION_DIRECT_FAILURE_EVENTS or sequence > 0:
            return persistent
    event = status.get('event')
    if event in BT_MISSION_DIRECT_FAILURE_EVENTS:
        return event
    if event in BT_MISSION_OUTCOME_FAILURE_EVENTS and status.get('outcome') == 'failed':
        return event
    return None


def bt_mission_failure(state):
    """Return a terminal failure latch, ignoring transient events and retries."""
    for event in state.get('bt_failures') or []:
        if event in BT_MISSION_FAILURE_EVENTS:
            return 'BT mission failed: %s' % event
    event = bt_terminal_failure(state.get('bt_status'))
    return ('BT mission failed: %s' % event) if event else None


def _terminate(proc, group=False):
    if proc is None or proc.poll() is not None:
        return
    try:
        if group:
            os.killpg(proc.pid, signal.SIGTERM)
        else:
            proc.terminate()
        proc.wait(timeout=8.)
    except Exception:
        try:
            if group:
                os.killpg(proc.pid, signal.SIGKILL)
            else:
                proc.kill()
        except Exception:
        # 宽泛静默（2026-11-18 标注）：此处吞掉任何异常且不留痕。
        # 排查「静默失败」时优先看这一行——日志缺失往往从这里开始。
            pass


def initialize_ros_node(rospy, gazebo_clock=False):
    """Select the owned Gazebo master's clock before rospy subscribes to time."""
    if gazebo_clock:
        rospy.set_param('/use_sim_time', True)
    rospy.init_node('navigation_app_runner', anonymous=True, disable_signals=True)


def path_summary(path):
    if path is None or not path.poses:
        return None
    return {'poses': len(path.poses),
            'last': [path.poses[-1].pose.position.x, path.poses[-1].pose.position.y,
                     path.poses[-1].pose.position.z]}


def quiesce_before_stop(hold_pub, bool_type, real, sleep=time.sleep):
    if not real and hold_pub is not None:
        hold_pub.publish(bool_type(data=True))
        sleep(.15)


def deferred_message_type(raw_type, message_type):
    """Keep ROS type negotiation, decode large frames only after the trace rate gate."""
    class Deferred(raw_type):
        __slots__ = ()
        _type = message_type._type
        _md5sum = message_type._md5sum
        _full_text = message_type._full_text

        def decode(self):
            return message_type().deserialize(self._buff)

    return Deferred


def trace_observer(trace, kind, convert, ros_clock, wall_clock=time.monotonic, period_s=0.):
    """Observe current messages at a bounded rate, without queuing old samples."""
    last_at = [-1e100]
    def callback(message):
        try:
            at = wall_clock()
            if at - last_at[0] < period_s:
                return
            last_at[0] = at
            trace.record(kind, convert(message), ros_clock(), at)
        except Exception as error:
            trace.error(kind, error)
    return callback


LOCAL_FAILFAST_REASONS = frozenset((
    'E_LOCAL_NO_ROUTE', 'E_LOCAL_SUPPORT', 'E_LOCAL_CLEARANCE', 'E_TRAV_VIEW_BLOCKED',
    'E_LOCAL_OBSTACLES_STALE', 'E_LOCAL_OBSTACLES_INVALID'))
LOCAL_FAILFAST_GRACE_S = 2.0


def local_failfast(tracker, status, now, grace_s=LOCAL_FAILFAST_GRACE_S):
    """Turn a persistent local refusal into an early task failure."""
    if not isinstance(status, dict):
        tracker.update(reason='', since=0.0)
        return None
    reason = str(status.get('reason') or '')
    reference = str(status.get('reference_error') or '')
    pending = bool(status.get('reference_pending'))
    key = ''
    detail = None
    label = reason
    if reason in LOCAL_FAILFAST_REASONS and status.get('stop'):
        key = reason
        detail = status.get('detail')
    elif reference and status.get('stop') and not pending:
        key = 'reference:' + reference
        label = reference
        detail = (status.get('reference_error_detail') or status.get('detail')
                  or status.get('last_error'))
    if not key:
        tracker.update(reason='', since=0.0)
        return None
    if tracker.get('reason') != key:
        tracker.update(reason=key, since=now)
        return None
    if now - float(tracker.get('since') or 0.0) < grace_s:
        return None
    error = 'local planner refused: %s%s' % (label, (' | ' + str(detail)) if detail else '')
    live = status.get('live') if isinstance(status.get('live'), dict) else None
    if live:
        parts = []
        for field in ('subreason', 'error', 'heartbeat_seq', 'evaluation_ms'):
            if live.get(field) is not None:
                parts.append('%s=%s' % (field, live.get(field)))
        if parts:
            error += ' | live ' + ' '.join(parts)
    return error


class FixtureInputHeartbeat:
    """Keep explicit simulation obstacle/hold inputs alive outside the monitor loop.

    High-rate trace callbacks can briefly delay the runner's monitor loop. They
    must not starve the empty-obstacle input long enough to trip the local
    planner's fail-closed freshness latch.
    """

    def __init__(self, obstacle_pub, hold_pub, string_type, bool_type,
                 period_s=0.05):
        self.obstacle_json = '[]'
        self.obstacle_pub = obstacle_pub
        self.hold_pub = hold_pub
        self.string_type = string_type
        self.bool_type = bool_type
        self.period_s = float(period_s)
        if not math.isfinite(self.period_s) or self.period_s <= 0:
            raise ValueError('fixture heartbeat period must be positive finite')
        self.stop_event = threading.Event()
        self.thread = threading.Thread(target=self._run,
                                       name='fixture-input-heartbeat', daemon=True)

    def _run(self):
        while not self.stop_event.is_set():
            self.obstacle_pub.publish(self.string_type(data=self.obstacle_json))
            self.hold_pub.publish(self.bool_type(data=False))
            self.stop_event.wait(self.period_s)

    def start(self):
        self.thread.start()

    def stop(self):
        self.stop_event.set()
        if self.thread.is_alive():
            self.thread.join(timeout=1.0)


def carrier_velocity_stopped(status, tolerance_mps=.05):
    velocity = (status or {}).get('velocity') if isinstance(status, dict) else None
    if not isinstance(velocity, (list, tuple)) or len(velocity) != 3:
        return False
    try:
        values = [float(value) for value in velocity]
    except (TypeError, ValueError):
        return False
    return all(math.isfinite(value) and abs(value) <= tolerance_mps for value in values)


def assembly_failed(assembly, result):
    """Retain the first health result; polling can transition the task state."""
    dead = assembly.health()
    if dead:
        # 组件死了必须带出它自己的最后几行输出，否则只剩一个组件名，排障等于重新猜。
        tails = {}
        for name in dead:
            runner = (assembly.runners or {}).get(name)
            if runner is not None and hasattr(runner, 'tail'):
                tails[name] = runner.tail(40)
        result.update(assembly_health=dead, component_tails=tails,
                      error='assembly component failure: %s%s' % (
                          dead, ('\n' + '\n'.join('%s: %s' % kv for kv in tails.items()))
                          if tails else ''))
    return bool(dead)



def _port_busy(port):
    """端口是否已被占用（本地回环探测，只读不改任何东西）。"""
    import socket

    sock = socket.socket()
    try:
        return sock.connect_ex(('127.0.0.1', int(port))) == 0
    finally:
        sock.close()


def _require_free_ports(port):
    """运行会话自建域前先确认端口空闲：两套实例并存会让 gzserver 直接 bind 失败，
    表现为 spawn 服务永远不出现、90s 后超时，看不出真因。"""
    for label, value in (("ROS master", port), ("Gazebo master", port + 1)):
        if _port_busy(value):
            raise config.FrameworkError(
                'E_EXEC_PORT_BUSY',
                '%s port %d already in use: another simulation instance is running' % (label, value))


def _master_pid(port):
    address = http.client.HTTPConnection('127.0.0.1', port, timeout=.5)
    try:
        request = xmlrpc.client.dumps(('/navigation_app_runner',), methodname='getPid')
        address.request('POST', '/RPC2', request, {'Content-Type': 'text/xml'})
        response = address.getresponse()
        if response.status != 200:
            return None
        values, _ = xmlrpc.client.loads(response.read())
        code, _, pid = values[0]
        return pid if code == 1 and isinstance(pid, int) and pid > 1 else None
    except (OSError, ValueError, http.client.HTTPException, xmlrpc.client.Error, ExpatError):
        return None
    finally:
        address.close()


def _is_child_process(pid, owner):
    # roslaunch puts rosmaster in its own process group. Use its parent
    # chain so only a child of this roscore can authorize an isolated run.
    while pid > 1:
        if pid == owner:
            return True
        try:
            fields = Path('/proc/%d/stat' % pid).read_text().rsplit(')', 1)[1].split()
            pid = int(fields[1])
        except (OSError, IndexError, ValueError):
            return False
    return False


def _wait_for_owned_master(master, port, timeout=12.):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline and master.poll() is None:
        pid = _master_pid(port)
        if pid is not None:
            if _is_child_process(pid, master.pid):
                return
            raise config.FrameworkError('E_EXEC_MASTER_OWNER',
                                        'ROS master on port %d is outside this session' % port)
        time.sleep(.1)
    raise config.FrameworkError('E_EXEC_MASTER_OWNER',
                                'owned ROS master on port %d did not start' % port)


def execute(app_path, out_path, port, with_gazebo, gui, timeout_s,
            interactive=False, rviz=False, real=False, trace_path=None,
            bt_tree=None, algorithm=None, local=None,
            traversability_view=None, traversability_profile=None,
            traversability_policy=None, traversability_scenario=None,
            observer_factory=None):
    if observer_factory and (real or not with_gazebo or interactive):
        raise ValueError('run observation requires a bounded Gazebo execution')
    observer = None
    prepared = prepare_execution(app_path, real=real, with_gazebo=with_gazebo,
                                 bt_tree=bt_tree, algorithm=algorithm, local=local,
                                 traversability_view=traversability_view,
                                 traversability_profile=traversability_profile,
                                 traversability_policy=traversability_policy,
                                 traversability_scenario=traversability_scenario)
    resolved, catalog, report, plan = (prepared[key] for key in ('resolved', 'catalog', 'report', 'plan'))
    sim_launch = prepared.get('sim_launch')
    fixture_inputs = prepared['layer1_fixture_inputs']
    log_paths = {name: '/tmp/r1103_' + name + '.log' for name in
                 ('master', 'gazebo', 'viz', 'picker', 'rviz', 'tf_static', 'robot_state', 'joint_state', 'pose_tf')}
    ros_home, ros_logs = '/tmp/r1103_ros', '/tmp/r1103_logs'
    trace = None
    if trace_path is not None:
        from nav_platform.runtime.app_trace import Trace, prepare_logs
        log_paths, ros_home, ros_logs = prepare_logs(trace_path)
        trace = Trace({'app': str(resolved['app_path']),
                       'map_id': resolved['map_entry']['map_id'],
                       'map_sha256': resolved['map_sha256'],
                       'backend': resolved['app']['carrier']['backend'],
                       'model_name': resolved['app']['carrier'].get('model_name', 'app_carrier'),
                       'carrier_center_z': resolved['app']['carrier'].get('center_z', .1),
                       'execution_mode': plan.get('execution_mode'), 'port': port,
                       'gazebo_model_min_period_s': .02})
    graph_path = resolved['graph_path']
    task = resolved['task_resolved']
    app = resolved['app']
    mission_goals = mission.goals(task)
    start = tuple(float(v) for v in task['start']['xyz'])
    final_goal = mission_goals[-1]
    goal = tuple(float(v) for v in final_goal['xyz'])
    goal_tolerance_m = float((final_goal.get('tolerance') or {}).get('position_m', .20))
    if not math.isfinite(goal_tolerance_m) or goal_tolerance_m <= 0.0:
        raise ValueError('final goal position tolerance must be positive finite')
    master = None
    if real:
        # 真机窗口：沿用现场已在位的 master 与传感器；不得另起 roscore。
        os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
    else:
        os.environ.update(ROS_MASTER_URI='http://127.0.0.1:%d' % port,
                          ROS_IP='127.0.0.1', ROS_HOSTNAME='127.0.0.1',
                          ROS_HOME=ros_home, ROS_LOG_DIR=ros_logs,
                          GAZEBO_MASTER_URI='http://127.0.0.1:%d' % (port + 1),
                          # 离线：gzserver 会去 models.gazebosim.org 拉库，无外网时世界加载不完，
                          # spawn_sdf_model 永不注册。运行会话里显式压掉，不依赖调用方 shell。
                          GAZEBO_MODEL_DATABASE_URI='',
                          PYTHONDONTWRITEBYTECODE='1')
        Path(ros_home).mkdir(exist_ok=True)
        Path(ros_logs).mkdir(exist_ok=True)
        _require_free_ports(port)
        master = subprocess.Popen(['roscore', '-p', str(port)], start_new_session=True,
                                  stdout=open(log_paths['master'], 'ab'),
                                  stderr=subprocess.STDOUT, env=dict(os.environ))
    gazebo = None
    viz = None
    picker = None
    rviz_proc = None
    tf_static = None
    robot_state = None
    joint_state = None
    pose_tf = None
    assembly = None
    hold_pub = None
    fixture_input_heartbeat = None
    old_handlers = {}
    arrived = False
    stop_requested = {'value': False}
    result = {'scope': 'navigation_app_execute', 'app': str(resolved['app_path']),
              'layer1_fixture_inputs': fixture_inputs,
              'ok': False, 'map': {'id': resolved['map_entry']['map_id'],
                                   'version': resolved['map_entry']['version'],
                                   'path': str(resolved['map_path']),
                                   'sha256': resolved['map_sha256']},
              'task_resolved': task, 'start': list(start), 'goal': list(goal),
              'goals': [list(float(v) for v in item['xyz']) for item in mission_goals],
              'mission': len(mission_goals) > 1,
              'interactive': bool(interactive), 'rviz': bool(rviz),
              'checks': {}, 'path': None, 'local_trajectory': None,
              'carrier_final': None, 'markers': 0, 'error': None,
              'logs': {}}
    try:
        if master is None:
            time.sleep(3.0)
        else:
            _wait_for_owned_master(master, port)
        import rospy
        from geometry_msgs.msg import PoseStamped, Twist
        from nav_msgs.msg import Path as RosPath
        from std_msgs.msg import Bool, String
        from visualization_msgs.msg import MarkerArray
        initialize_ros_node(rospy, not real and with_gazebo and app['carrier']['backend'] == 'gazebo')
        if not real and with_gazebo and app['carrier']['backend'] == 'gazebo':
            if sim_launch is None:
                raise config.FrameworkError('E_EXEC_BACKEND', 'gazebo carrier without a simulation launch')
            launch_args = list(sim_launch['argv'])
            launch_args.append('gui:=%s' % ('true' if gui else 'false'))
            world = app['carrier'].get('world')
            if world:
                world_path = Path(world)
                if not world_path.is_absolute():
                    world_path = resolved['root'] / world_path
                launch_args.append('world:=%s' % world_path)
            model_path = app['carrier'].get('model_path')
            if model_path and app['carrier'].get('world_launch'):
                model_dir = Path(model_path)
                if not model_dir.is_absolute():
                    model_dir = resolved['root'] / model_dir
                launch_args.append('model_path:=%s' % model_dir)
            gazebo = subprocess.Popen(
                ['roslaunch'] + launch_args,
                start_new_session=True, stdout=open(log_paths['gazebo'], 'ab'),
                stderr=subprocess.STDOUT, env=dict(os.environ))
            # 30s 对纯 CPU 软渲染的世界加载太紧：实测 gzserver 起世界到 gazebo_ros
            # 服务全注册要 25-40s，到点就判失败会把正常启动误杀。给足余量。
            rospy.wait_for_service('/gazebo/spawn_sdf_model',
                                   timeout=float(os.environ.get('NAV_SPAWN_WAIT_S', '90')))
        assembly = runtime.Assembly(plan, catalog, ready_timeout=45.,
                                    run_timeout=timeout_s + 40.)
        assembly.start()
        result['graph'] = {'path': str(graph_path), 'digest': report['digest'],
                           'startup_order': report['startup_order'],
                           'command_writers': report['command_writers']}
        result['checks']['assembly_ready'] = assembly.ready()
        if not assembly.ready():
            raise RuntimeError('assembly not ready')
        # ★生产换选触发点（可选）★：只有 app 显式声明 runtime_swap_topic 才订阅。
        # 换选必须走 hotswap.apply(gate=...)：命令所有者无 gate 会被直接拒绝，
        # 给了 gate 才进 Assembly.swap（撤许可→停稳→退净→新代次→重新申请）。
        swap_topic = app.get('runtime_swap_topic', '')
        if swap_topic:
            from nav_platform.runtime import hotswap
            from safety_bridge import RosSafetyGate
            swap_status = rospy.Publisher(app.get('runtime_swap_status_topic',
                                                  '/nav/runtime/swap_status'),
                                          String, queue_size=4, latch=True)

            def on_swap(message):
                nonlocal assembly
                try:
                    request = json.loads(message.data)
                    record = hotswap.validate_record(request['record'])
                    plan_path = request['plan']
                    if not os.path.isabs(plan_path):
                        plan_path = str(Path(graph_path).parent / plan_path)
                    new_plan = config.load_graph(plan_path, catalog)
                    report = graph_mod.check(new_plan, catalog)
                    if not report.get('ok'):
                        raise config.FrameworkError('E_SWAP_PLAN', report.get('reason'))
                    gate = RosSafetyGate(
                        enable_service=app.get('safety_enable_service',
                                               '/nav/safety_core/safety/enable'))
                    record, new_assembly = hotswap.apply(
                        assembly, catalog, record, new_plan, gate=gate)
                    assembly = new_assembly
                    swap_status.publish(String(data=json.dumps(
                        {'ok': True, 'epoch': record.get('epoch'),
                         'permit_regranted': record.get('postconditions', {}).get(
                             'permit_regranted')})))
                except Exception as error:            # noqa: BLE001
                    swap_status.publish(String(data=json.dumps(
                        {'ok': False, 'error': str(error)})))

            rospy.Subscriber(swap_topic, String, on_swap, queue_size=2)
            result['checks']['runtime_swap_topic'] = swap_topic
        if app.get('visualization', {}).get('markers', True):
            viz = subprocess.Popen(
                ['rosrun', 'nav_platform', 'framework/nodes/nav3d_viz_node.py'],
                start_new_session=True, stdout=open(log_paths['viz'], 'ab'),
                stderr=subprocess.STDOUT, env=dict(os.environ))
        if interactive:
            picker = subprocess.Popen(
                ['rosrun', 'nav_platform', 'framework/nodes/operator_surface_picker.py'],
                start_new_session=True, stdout=open(log_paths['picker'], 'ab'),
                stderr=subprocess.STDOUT, env=dict(os.environ))
        if rviz:
            # 3D app markers/paths use frame_id=map, but the graph has no TF edge.
            # Publish an identity world->map so RViz Fixed Frame=map and Publish
            # Point both resolve; map is otherwise a floating frame.
            tf_static = subprocess.Popen(
                ['rosrun', 'tf2_ros', 'static_transform_publisher',
                 '0', '0', '0', '0', '0', '0', 'world', 'map'],
                start_new_session=True, stdout=open(log_paths['tf_static'], 'ab'),
                stderr=subprocess.STDOUT, env=dict(os.environ))
            urdf = None
            for package_name, relative in (
                    ('description', 'urdf/Lite3.urdf'),
                    ('bringup', 'urdf/Lite3_prim.urdf')):
                try:
                    package = subprocess.check_output(
                        ['rospack', 'find', package_name],
                        env=dict(os.environ)).decode().strip()
                    candidate = Path(package) / relative
                    if candidate.is_file():
                        urdf = candidate
                        break
                except Exception:
                    continue
            if urdf is not None and urdf.is_file():
                rospy.set_param('/robot_description', urdf.read_text())
                robot_state = subprocess.Popen(
                    ['rosrun', 'robot_state_publisher', 'robot_state_publisher'],
                    start_new_session=True,
                    stdout=open(log_paths['robot_state'], 'ab'),
                    stderr=subprocess.STDOUT, env=dict(os.environ))
                joint_state = subprocess.Popen(
                    ['rosrun', 'joint_state_publisher', 'joint_state_publisher'],
                    start_new_session=True,
                    stdout=open(log_paths['joint_state'], 'ab'),
                    stderr=subprocess.STDOUT, env=dict(os.environ))
                pose_tf = subprocess.Popen(
                    ['rosrun', 'nav_platform', 'framework/nodes/pose_tf_broadcaster.py',
                     '_z_offset:=0.18'],
                    start_new_session=True,
                    stdout=open(log_paths['pose_tf'], 'ab'),
                    stderr=subprocess.STDOUT, env=dict(os.environ))
            rviz_proc = subprocess.Popen(
                ['rviz', '-d', str(resources.fixtures_dir() / 'rviz' / 'nav3d.rviz')],
                start_new_session=True, stdout=open(log_paths['rviz'], 'ab'),
                stderr=subprocess.STDOUT, env=dict(os.environ))
        state = {'path': None, 'trajectory': None, 'pose': None, 'markers': 0,
                 'statuses': [], 'local_status': None, 'carrier_status': None,
                 'bt_status': None, 'mission_reached': [], 'bt_failures': []}
        rospy.Subscriber('/nav/3d/global/path', RosPath,
                         lambda m: state.update(path=m), queue_size=2)
        rospy.Subscriber('/nav/local/trajectory', String,
                         lambda m: state.update(trajectory=json.loads(m.data)), queue_size=5)
        rospy.Subscriber('/nav/local/pose', PoseStamped,
                         lambda m: state.update(pose=(m.pose.position.x, m.pose.position.y,
                                                      m.pose.position.z)), queue_size=20)
        def on_local_status(message):
            try:
                payload = json.loads(message.data)
            except (TypeError, ValueError):
                return
            state['statuses'].append(payload)
            state['local_status'] = payload
        rospy.Subscriber('/nav/local/status', String, on_local_status, queue_size=50)
        def on_bt_status(message):
            try:
                payload = json.loads(message.data)
            except (TypeError, ValueError):
                return
            state['bt_status'] = payload
            event = bt_terminal_failure(payload)
            if event and event not in state['bt_failures']:
                state['bt_failures'].append(event)
            if payload.get('outcome') == 'reached':
                try:
                    index = int(payload.get('goal_index', 0))
                    outcome_seq = int(payload.get('outcome_seq', -1))
                    current_seq = int(payload.get('current_seq', -2))
                    if (index > 0 and outcome_seq == current_seq
                            and (not state['mission_reached'] or state['mission_reached'][-1] != index)):
                        state['mission_reached'].append(index)
                except (TypeError, ValueError):
                    pass
        rospy.Subscriber('/nav/bt/status', String, on_bt_status, queue_size=50)
        rospy.Subscriber('/nav/3d/carrier/status', String,
                         lambda m: state.update(carrier_status=json.loads(m.data)), queue_size=20)
        rospy.Subscriber('/nav/3d/viz/markers', MarkerArray,
                         lambda m: state.update(markers=len(m.markers)), queue_size=2)
        if trace is not None:
            def observe(kind, convert, period_s=0.):
                return trace_observer(trace, kind, convert, lambda: rospy.Time.now().to_sec(),
                                      period_s=period_s)
            def pose_value(message):
                return {'xyz': [message.pose.position.x, message.pose.position.y, message.pose.position.z],
                        'frame': message.header.frame_id, 'stamp': message.header.stamp.to_sec()}
            def path_value(message):
                return {'points': [[p.pose.position.x, p.pose.position.y, p.pose.position.z]
                                   for p in message.poses],
                        'frame': message.header.frame_id, 'stamp': message.header.stamp.to_sec()}
            def twist_value(message):
                return {'linear': [message.linear.x, message.linear.y, message.linear.z],
                        'angular': [message.angular.x, message.angular.y, message.angular.z]}
            rospy.Subscriber('/nav/3d/global/path', RosPath, observe('global_path', path_value), queue_size=5)
            rospy.Subscriber('/nav/3d/global/status', String,
                             observe('global_status', lambda m: json.loads(m.data)), queue_size=50)
            rospy.Subscriber('/nav/local/goal_task', String,
                             observe('goal_task', lambda m: json.loads(m.data)), queue_size=50)
            rospy.Subscriber('/nav/local/route', String,
                             observe('local_route', lambda m: json.loads(m.data)), queue_size=50)
            rospy.Subscriber('/nav/3d/global/start', PoseStamped,
                             observe('planner_start', pose_value), queue_size=50)
            rospy.Subscriber('/nav/local/trajectory', String,
                             observe('local_trajectory', lambda m: json.loads(m.data)), queue_size=100)
            rospy.Subscriber('/nav/local/status', String,
                             observe('local_status', lambda m: json.loads(m.data)), queue_size=100)
            rospy.Subscriber('/nav/bt/status', String,
                             observe('bt_status', lambda m: json.loads(m.data)), queue_size=100)
            rospy.Subscriber('/nav/local/pose', PoseStamped, observe('pose', pose_value), queue_size=200)
            rospy.Subscriber('/cmd_vel', Twist, observe('command', twist_value), queue_size=200)
            if with_gazebo and app['carrier']['backend'] == 'gazebo':
                from gazebo_msgs.msg import ModelStates
                from rosgraph_msgs.msg import Clock
                clock_last = {'at': -1e9}
                def on_clock(message):
                    at = time.monotonic()
                    if at - clock_last['at'] >= .05:
                        trace.record('clock', {'stamp': message.clock.to_sec()}, rospy.Time.now().to_sec(), at)
                        clock_last['at'] = at
                rospy.Subscriber('/clock', Clock, on_clock, queue_size=100)
                # /gazebo/model_states can arrive on every physics step. Avoid
                # constructing all world poses and twists for discarded frames.
                raw_states = deferred_message_type(rospy.AnyMsg, ModelStates)

                def model_value(raw):
                    message = raw.decode()
                    name = app['carrier'].get('model_name', 'app_carrier')
                    if name not in message.name:
                        return {'present': False, 'model': name}
                    i = message.name.index(name)
                    pose = message.pose[i]
                    return {'present': True, 'model': name,
                            'xyz': [pose.position.x, pose.position.y, pose.position.z],
                            'linear': [message.twist[i].linear.x, message.twist[i].linear.y,
                                       message.twist[i].linear.z]}
                rospy.Subscriber('/gazebo/model_states', raw_states,
                                 observe('gazebo_model', model_value, period_s=.02), queue_size=1)
        start_pub = rospy.Publisher('/nav/3d/global/start', PoseStamped, queue_size=1, latch=True)
        goal_topic = app.get('goal_topic', '/nav/3d/global/goal')
        goal_pub = rospy.Publisher(goal_topic, PoseStamped, queue_size=1, latch=True)
        mission_topic = app.get('mission_topic', '/nav/bt/goal_mission')
        mission_pub = rospy.Publisher(mission_topic, String, queue_size=16, latch=True)
        # 原子任务通道（v9.1 身份契约）：全局规划与 path_goal 都以它为准，
        # 只有 Path 而没身份时，support 规划器不会发 path_task，下游静止。
        goal_task_pub = rospy.Publisher('/nav/bt/goal_task', String, queue_size=5, latch=True)
        if fixture_inputs:
            obstacle_pub = rospy.Publisher('/nav/local/obstacles', String, queue_size=16)
            hold_pub = rospy.Publisher('/robot/supervisor/hold', Bool, queue_size=16, latch=True)
            fixture_input_heartbeat = FixtureInputHeartbeat(
                obstacle_pub, hold_pub, String, Bool)
            fixture_input_heartbeat.start()
        if observer_factory:
            observer = observer_factory(Path(out_path).parent, prepared['graph'],
                                        fixture_input_heartbeat, resolved['map_value'])
        live_template, live_pub, live_snapshot_pub = None, None, None
        live_protocol = None
        live_generation = None
        live_capability_version = None
        if fixture_inputs and traversability_view:
            try:
                live_protocol = _live_protocol_module()
                view_value = json.loads(Path(traversability_view).read_text(encoding='utf-8'))
                live_cells = []
                for layer in view_value.get('layers') or []:
                    sid = layer.get('surface_id')
                    for cell_v in layer.get('cells') or []:
                        if cell_v.get('class') != 'passable' or not cell_v.get('passable'):
                            continue
                        item = {'surface_id': sid, 'ix': cell_v['ix'], 'iy': cell_v['iy'],
                                'covered': True, 'unknown': False}
                        item.update(cell_v.get('geometry') or {})
                        for key in ('z_min', 'z_max', 'z_mean'):
                            if key in cell_v:
                                item[key] = cell_v[key]
                        live_cells.append(item)
                src_map = ((view_value.get('source') or {}).get('support_map') or {})
                live_capability_version = (view_value.get('capability') or {}).get(
                    'capability_version')
                live_template = {
                    'observation_id': 'simulation-fixture-live',
                    'source': 'simulation_fixture_static_geometry_heartbeat',
                    'frame': src_map.get('frame') or 'map',
                    'map_id': src_map.get('map_id'),
                    'map_version': src_map.get('map_version'),
                    'unknown_policy': 'keep_unknown',
                    'validity': {'max_age_s': 4.0},
                    'tf': {'source_frame': src_map.get('frame') or 'map',
                           'target_frame': src_map.get('frame') or 'map'},
                    'cells': live_cells,
                }
                live_generation = 'app-runner-%d-%d' % (os.getpid(), time.time_ns())
                heartbeat_topic = live_protocol.DEFAULT_LIVE_OBSERVATION_TOPIC
                snapshot_topic = live_protocol.snapshot_topic_for(heartbeat_topic)
                live_pub = rospy.Publisher(heartbeat_topic, String, queue_size=2)
                live_snapshot_pub = rospy.Publisher(snapshot_topic, String,
                                                    queue_size=1, latch=True)
            except Exception as error:  # noqa: BLE001
                raise RuntimeError('live observation fixture unavailable: %s' % error)
        live_last = [0.0]
        live_fixture_publisher = (
            LiveFixturePublisher(live_protocol, live_template, live_generation,
                                 capability_version=live_capability_version,
                                 static_geometry=with_gazebo)
            if live_protocol is not None and live_template is not None else None)
        def publish_live_fixture():
            if live_pub is None or live_fixture_publisher is None:
                return
            now_real = time.monotonic()
            if now_real - live_last[0] < 1.0:
                return
            live_last[0] = now_real
            messages = live_fixture_publisher.next_messages(rospy.Time.now().to_sec())
            if messages['snapshot'] is not None:
                live_snapshot_pub.publish(String(data=json.dumps(
                    messages['snapshot'], ensure_ascii=False, separators=(',', ':'))))
            live_pub.publish(String(data=json.dumps(
                messages['heartbeat'], ensure_ascii=False, separators=(',', ':'))))

        def signed(xyz):
            message = PoseStamped()
            message.header.frame_id, message.header.stamp = 'map', rospy.Time.now()
            message.pose.position.x, message.pose.position.y, message.pose.position.z = xyz
            message.pose.orientation.w = 1.
            return message
        time.sleep(1.0)
        publish_live_fixture()
        if fixture_inputs and traversability_view:
            dispatcher_started = time.monotonic()
            wait_s = os.environ.get('NAV_LIVE_READY_WAIT_S', str(LIVE_READY_WAIT_S))
            readiness = wait_live_ready(state, publish_live_fixture, timeout_s=wait_s)
            readiness['wall_s'] = round(time.monotonic() - dispatcher_started, 3)
            result['live_ready_dispatch'] = readiness
            if not readiness.get('ok'):
                live = readiness.get('live') or {}
                raise RuntimeError(
                    'live terrain observation not ready before dispatch: '
                    'subreason=%s error=%s heartbeat_seq=%s evaluation_ms=%s waited=%.2fs'
                    % (live.get('subreason'), live.get('error'),
                       live.get('heartbeat_seq'), live.get('evaluation_ms'),
                       float(readiness.get('waited_s') or 0.0)))
        if observer:
            observer.before_dispatch()
        start_pub.publish(signed(start))
        if not interactive:
            if len(mission_goals) > 1:
                # 身份随任务一起下发：mission 取任务 id，session 取本次运行的
                # port+时刻（同一 master 内唯一即可），robot 取任务声明或默认机体。
                identity = {
                    'mission': _mission_token(task.get('task_id') or 'task'),
                    'session': 'run-%d-%d' % (port, int(time.time() * 1000) % 1000000),
                    'robot': str(task.get('robot_id') or 'robot'),
                    'generation': 0,
                    'revision': 1,
                }
                for index, item in enumerate(mission_goals, 1):
                    mission_pub.publish(String(data=mission.goal_wire(
                        item, index, len(mission_goals), identity)))
                    time.sleep(0.05)
            else:
                goal_pub.publish(signed(goal))
                # 身份与位姿一条消息下发：mission/revision 由本次运行动态给出，
                # map/robot 取任务与地图登记的真实值，不猜。
                goal_task = {
                    'x': float(goal[0]), 'y': float(goal[1]), 'z': float(goal[2]),
                    'mission_id': 1, 'path_revision': 0, 'waypoint_index': 0,
                    'execution_generation': 1,
                    'session_id': 'run-%d' % port,
                    'robot_id': str(task.get('robot_id') or resolved['app'].get('robot_id') or 'generic_sim'),
                    'map_id': str(resolved['map_entry']['map_id']),
                    'map_version': int(resolved['map_entry']['version']),
                    'reference_type': 'path', 'frame': 'map',
                }
                goal_task_pub.publish(String(data=json.dumps(goal_task, ensure_ascii=False)))
        deadline = time.monotonic() + timeout_s
        if interactive:
            def request_stop(_signum, _frame):
                stop_requested['value'] = True
            for sig in (signal.SIGINT, signal.SIGTERM):
                old_handlers[sig] = signal.signal(sig, request_stop)
            result['checks']['assembly_ready'] = assembly.ready()
            result['checks']['markers_published'] = state['markers'] > 0
            print('INTERACTIVE_READY start=%s; RViz Publish Point 选 3D 目标' % (start,),
                  flush=True)
            try:
                while not rospy.is_shutdown() and not stop_requested['value']:
                    publish_live_fixture()
                    time.sleep(.2)
            except KeyboardInterrupt:
                result['interrupted'] = True
            if stop_requested['value']:
                result['interrupted'] = True
        def quiesce_before_failure_snapshot():
            # Stop the fixture heartbeat first so its hold=false stream cannot
            # overwrite the stop request while we wait for the carrier to report
            # a stopped velocity.
            if fixture_input_heartbeat is not None:
                fixture_input_heartbeat.stop()
            quiesce_before_stop(hold_pub, Bool, real)
            stop_deadline = time.monotonic() + .60
            while time.monotonic() < stop_deadline:
                if carrier_velocity_stopped(state.get('carrier_status')):
                    break
                time.sleep(.05)

        failfast_tracker = {'reason': '', 'since': 0.0}
        while not interactive and time.monotonic() < deadline and not rospy.is_shutdown():
            publish_live_fixture()
            if observer and observer.poll():
                result['error'] = observer.failure
                break
            local_failure = local_failfast(failfast_tracker, state.get('local_status'),
                                           time.monotonic())
            failure = bt_mission_failure(state)
            if failure:
                result['error'] = failure
                quiesce_before_failure_snapshot()
                break
            if local_failure:
                result['error'] = local_failure
                quiesce_before_failure_snapshot()
                break
            trajectory = state['trajectory']
            pose = state['pose']
            path_now = state['path']
            local_goal_now = (goal if path_now is None or not path_now.poses else
                              (path_now.poses[-1].pose.position.x,
                               path_now.poses[-1].pose.position.y,
                               path_now.poses[-1].pose.position.z))
            if trajectory and trajectory.get('reason') == 'arrived' and pose is not None:
                distance = ((pose[0] - local_goal_now[0]) ** 2 +
                            (pose[1] - local_goal_now[1]) ** 2) ** .5
                z_error = abs(pose[2] - local_goal_now[2])
                if mission_goal_arrived(state, len(mission_goals), distance, z_error,
                                        goal_tolerance_m):
                    if not observer or observer.arrival_confirmed():
                        arrived = True
                        break
            if assembly_failed(assembly, result):
                quiesce_before_failure_snapshot()
                break
            time.sleep(.1)
        path = state['path']
        result['path'] = path_summary(path)
        result['local_trajectory'] = None if state['trajectory'] is None else {
            'map_version': state['trajectory'].get('map_version'),
            'reason': state['trajectory'].get('reason'),
            'last': (state['trajectory'].get('trajectory') or [None])[-1]}
        result['carrier_final'] = state['pose']
        result['carrier_status'] = state['carrier_status']
        result['mission_progress'] = {'total': len(mission_goals),
                                      'reached_indices': list(state['mission_reached']),
                                      'bt_status': state.get('bt_status')}
        result['markers'] = state['markers']
        result['start_status'] = rospy.get_param('/nav/3d/global/status', None)
        local_goal = None if result['path'] is None else result['path']['last']
        result['local_goal'] = local_goal
        distance = (None if state['pose'] is None or local_goal is None else
                    ((state['pose'][0] - local_goal[0]) ** 2 +
                     (state['pose'][1] - local_goal[1]) ** 2) ** .5)
        task_distance = (None if state['pose'] is None else
                         ((state['pose'][0] - goal[0]) ** 2 +
                          (state['pose'][1] - goal[1]) ** 2) ** .5)
        result['carrier_distance_to_local_goal_m'] = distance
        result['carrier_distance_to_task_goal_m'] = task_distance
        z_error = (None if state['pose'] is None or local_goal is None
                   else abs(state['pose'][2] - local_goal[2]))
        result['carrier_z_error_m'] = z_error
        result['local_status_tail'] = state['statuses'][-5:]
        local_arrived = bool(state['trajectory'] and state['trajectory'].get('reason') == 'arrived')
        at_local_goal = (distance is not None and distance <= goal_tolerance_m
                         and z_error is not None and z_error <= ARRIVAL_Z_TOLERANCE_M)
        result['checks'].update({
            'map_configured': True,
            'global_path': result['path'] is not None and result['path']['poses'] > 0,
            'local_arrived': local_arrived,
            'carrier_at_local_goal': at_local_goal,
            'markers_published': state['markers'] > 0,
        })
        if interactive:
            result['ok'] = bool(assembly.ready() and state['markers'] > 0)
        else:
            result['ok'] = not result['error'] and all(result['checks'].values())
    except Exception as error:
        import traceback
        result['error'] = repr(error)
        result['traceback'] = traceback.format_exc()
    finally:
        if fixture_input_heartbeat is not None:
            fixture_input_heartbeat.stop()
        try:
            quiesce_before_stop(hold_pub, Bool, real)
            if observer:
                result['observation'] = observer.finish(arrived, result.get('error'))
                if observer.failure:
                    result.update(ok=False, error=observer.failure)
                if not result['observation']['confirmed']:
                    result.update(ok=False, error=result.get('error') or 'stop_unconfirmed')
        except Exception as error:
            if observer:
                result.update(ok=False, error=result.get('error') or 'observation_failed')
            result['stop_error'] = repr(error)
        if assembly is not None:
            try:
                assembly.stop()
            except Exception as error:
                result['stop_error'] = repr(error)
        for sig, handler in old_handlers.items():
            signal.signal(sig, handler)
        _terminate(picker, group=True)
        _terminate(rviz_proc, group=True)
        _terminate(pose_tf, group=True)
        _terminate(joint_state, group=True)
        _terminate(robot_state, group=True)
        _terminate(tf_static, group=True)
        _terminate(viz, group=True)
        _terminate(gazebo, group=True)
        _terminate(master, group=True)
        result['logs'] = dict(log_paths)
    if trace is not None:
        try:
            trace_value = trace.write(trace_path)
            result['trace'] = {'path': str(trace_path), 'events': len(trace_value['events']),
                               'capture_ok': trace_value['capture_ok']}
            if not trace_value['capture_ok']:
                result['ok'] = False
                result['trace_error'] = 'observation overflow or callback error'
        except Exception as error:
            result['ok'] = False
            result['trace_error'] = repr(error)
    if assembly is not None and not result['ok']:
        # 没到目标也把各组件最后几十行交出来：不起来和"起来了但不干活"是两类问题，
        # 只有 stdout 尾部能区分（例如 local 收到 goal 却没出轨迹）。
        tails = {}
        for name, runner in (getattr(assembly, 'runners', None) or {}).items():
            if hasattr(runner, 'tail'):
                line = runner.tail(40)
                if line:
                    tails[name] = line
        result['component_tails'] = tails
    Path(out_path).write_text(json.dumps(result, ensure_ascii=False, indent=1) + '\n')
    print(json.dumps({k: result[k] for k in ('ok', 'checks', 'path', 'local_trajectory',
                                             'carrier_final', 'markers', 'error')},
                     ensure_ascii=False))
    return 0 if result['ok'] else 6


def main(observer_factory=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--app', required=True)
    parser.add_argument('--out', default='/tmp/navigation_app.json')
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--no-gazebo', action='store_true')
    parser.add_argument('--gui', action='store_true')
    parser.add_argument('--port', type=int, default=11537)
    parser.add_argument('--timeout-s', type=float, default=90.)
    parser.add_argument('--trace-out', default=None, help='opt-in full observation JSON; capture failure fails this run')
    parser.add_argument('--real', action='store_true',
                        help='use the on-robot ROS master and live sensors; '
                             'no roscore, no gazebo, no harness obstacle/hold publishers')
    parser.add_argument('--interactive', action='store_true',
                        help='keep the 3D stack alive; RViz Publish Point selects goals')
    parser.add_argument('--rviz', action='store_true',
                        help='start RViz with fixtures/rviz/nav3d.rviz (implies interactive)')
    parser.add_argument('--bt-tree', default=None,
                        help='override bt_console tree_file with a validated trees/*.xml name')
    parser.add_argument('--algorithm', choices=('support', 'pct'), default=None,
                        help='override global planner component (support/pct)')
    parser.add_argument('--local', choices=('scan_planner',), default=None,
                        help='override local planner component (scan_planner)')
    parser.add_argument('--traversability-view', default=None,
                        help='exact traversability_map/v1 JSON to bind (x86 simulation only)')
    parser.add_argument('--traversability-profile', default=None)
    parser.add_argument('--traversability-policy', default=None)
    parser.add_argument('--traversability-scenario', default=None)
    args = parser.parse_args()
    if not args.execute:
        result = dry_run(args.app, bt_tree=args.bt_tree, algorithm=args.algorithm,
                         local=args.local,
                         traversability_view=args.traversability_view,
                         traversability_profile=args.traversability_profile,
                         traversability_policy=args.traversability_policy,
                         traversability_scenario=args.traversability_scenario)
        Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=1) + '\n')
        print(json.dumps({'ok': result['ok'], 'task_resolved': result['task_resolved'],
                          'graph': result['graph'], 'map': result['map']},
                         ensure_ascii=False))
        return 0
    return execute(args.app, args.out, args.port, not args.real and not args.no_gazebo, args.gui,
                   args.timeout_s, interactive=args.interactive or args.rviz,
                   rviz=args.rviz, real=args.real, trace_path=args.trace_out,
                   observer_factory=observer_factory,
                   bt_tree=args.bt_tree, algorithm=args.algorithm, local=args.local,
                   traversability_view=args.traversability_view,
                   traversability_profile=args.traversability_profile,
                   traversability_policy=args.traversability_policy,
                   traversability_scenario=args.traversability_scenario)

