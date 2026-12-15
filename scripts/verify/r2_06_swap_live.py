#!/usr/bin/env python3
"""R2-06 生产换选实跑：外置 Safety + body 装配真实换选。

前提：Safety 外壳已由 `nav_platform/safety_shell.launch` 常驻启动。
本脚本用 `runtime.Assembly` 启动 body 图（不含 safety），发目标取得 ACTIVE，
再用 `Assembly.swap → guarded_swap` 换到同一 body 的新装配，验证：
  撤许可 → 实测停稳 → 旧件退净 → 代次前进 → 重新申请 → 新任务运动。
"""
import argparse
import json
import math
import os
import signal
import subprocess
import sys
import time

import rospy
from geometry_msgs.msg import PoseStamped, Twist
from std_msgs.msg import String

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
FRAMEWORK = os.path.join(REPO, 'navigation', 'platform', 'nav_platform', 'framework')
sys.path.insert(0, FRAMEWORK)

import config  # noqa: E402
import graph as graph_mod  # noqa: E402
import render  # noqa: E402
import runtime  # noqa: E402
import hotswap  # noqa: E402
from safety_bridge import RosSafetyGate  # noqa: E402


def load_plan(path):
    catalog = config.load_components(os.path.join(FRAMEWORK, 'fixtures', 'manifests'))
    graph = config.load_graph(path, catalog)
    report = graph_mod.check(graph, catalog)
    return graph, render.render_plan(graph, catalog, report), catalog, report


class _Runner(object):
    def __init__(self, proc):
        self.proc = proc

    def is_alive(self):
        return self.proc.poll() is None


class LaunchAssembly(object):
    """用真实 roslaunch 当装配：runners 只反映进程存活，ready 看节点是否在线。"""

    def __init__(self, launch_path, log_path, required, ready_timeout=45.0):
        self.launch_path = launch_path
        self.log_path = log_path
        self.required = set(required)
        self.ready_timeout = ready_timeout
        self.proc = None
        self.started = False
        self.runners = {}

    def _online(self):
        try:
            state = rospy.get_master().getSystemState()[2]
        except Exception:                            # noqa: BLE001
            return set()
        names = set()
        for group in state:
            for _topic, nodes in group:
                names.update(nodes)
        return names

    def start(self):
        self.proc = subprocess.Popen(['roslaunch', self.launch_path],
                                     start_new_session=True,
                                     stdout=open(self.log_path, 'w'),
                                     stderr=subprocess.STDOUT)
        self.started = True
        self.runners = {'roslaunch': _Runner(self.proc)}
        deadline = time.monotonic() + self.ready_timeout
        while time.monotonic() < deadline:
            if self.ready():
                return
            time.sleep(0.2)
        raise RuntimeError('ready timeout: missing %s' % sorted(self.required - self._online()))

    def ready(self):
        return bool(self.proc and self.proc.poll() is None
                    and self.required <= self._online())

    def stop(self):
        if self.proc and self.proc.poll() is None:
            try:
                os.killpg(os.getpgid(self.proc.pid), signal.SIGINT)
            except ProcessLookupError:
                pass
            try:
                self.proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                os.killpg(os.getpgid(self.proc.pid), signal.SIGKILL)
                self.proc.wait(timeout=5)
        self.started = False


class Sampler(object):
    def __init__(self):
        self.pose = None
        self.status = ''
        self.cmd = 0.0
        self.bt = ''
        self.global_status = ''
        self.local_status = ''
        self.poses = []
        rospy.Subscriber('/nav/3d/global/status', String, self.on_global, queue_size=20)
        rospy.Subscriber('/nav/local/status', String, self.on_local, queue_size=20)
        rospy.Subscriber('/nav/bt/status', String, self.on_bt, queue_size=20)
        rospy.Subscriber('/nav/local/pose_plan', PoseStamped, self.on_pose, queue_size=50)
        rospy.Subscriber('/nav/safety/status', String, self.on_status, queue_size=20)
        rospy.Subscriber('/cmd_vel', Twist, self.on_cmd, queue_size=20)

    def on_pose(self, msg):
        self.pose = (msg.pose.position.x, msg.pose.position.y, msg.pose.position.z)
        self.poses.append((time.monotonic(), self.pose))

    def on_status(self, msg):
        self.status = msg.data

    def on_bt(self, msg):
        self.bt = msg.data

    def on_global(self, msg):
        self.global_status = msg.data

    def on_local(self, msg):
        self.local_status = msg.data

    def on_cmd(self, msg):
        self.cmd = (msg.linear.x ** 2 + msg.linear.y ** 2) ** 0.5


_GOAL_PUB = {'pub': None}


def publish_goal(x, y, z=0.0):
    msg = PoseStamped()
    msg.header.frame_id = 'map'
    msg.header.stamp = rospy.Time.now()
    msg.pose.position.x, msg.pose.position.y, msg.pose.position.z = x, y, z
    msg.pose.orientation.w = 1.0
    if _GOAL_PUB['pub'] is None:
        # latch：body 刚起来，订阅者可能还没连上；一次性 publish 会丢。
        _GOAL_PUB['pub'] = rospy.Publisher('/nav/bt/goal', PoseStamped,
                                           queue_size=1, latch=True)
        rospy.sleep(1.0)
    _GOAL_PUB['pub'].publish(msg)


def wait_state(sampler, predicate, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate(sampler):
            return True
        rospy.sleep(0.05)
    return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--graph', default=os.path.join(
        FRAMEWORK, 'fixtures/graphs/graph_3d_m2_lio_est_body.yaml'))
    parser.add_argument('--goal', default='4.6,2.35')
    parser.add_argument('--out', default='')
    args = parser.parse_args()
    rospy.init_node('r2_06_swap_live', anonymous=True, disable_signals=True)
    sampler = Sampler()
    result = {'ok': False, 'steps': [], 'reason': None}
    assembly = None
    new_assembly = None
    gate = RosSafetyGate(timeout_s=6.0)
    try:
        os.chdir(REPO)          # 组件参数里的 data/… 与 tree_file 都按仓库根解析
        graph, plan, catalog, report = load_plan(args.graph)
        base = os.path.dirname(os.path.abspath(args.out or os.path.join(REPO, 'swap_live.json')))
        os.makedirs(base, exist_ok=True)
        # ★生产入口★：runtime.Assembly（不是 roslaunch harness），换选走 Assembly.swap。
        assembly = runtime.Assembly(plan, catalog, ready_timeout=60.)
        assembly.start()
        if not assembly.ready():
            raise RuntimeError('body assembly not ready')
        import time as _time; _time.sleep(5.0)  # 等地图/全局先出首帧，避免局部在空地图上锁存
        if args.goal == 'auto':
            if not wait_state(sampler, lambda s: s.pose is not None, 15):
                raise RuntimeError('no pose before goal')
            # 固定 abs 目标很容易落在到达半径内（实测 0.17 m），换选前误判“没运动”；
            # auto 按当前位置前推 1.2 m，保证有真实运动段。
            x, y = sampler.pose[0] + 1.2, sampler.pose[1]
        else:
            x, y = [float(v) for v in args.goal.split(',')]
        # BT 节点在线 ≠ BT 已初始化；先等它发过状态，否则 goal 会掉在空窗里。
        if not wait_state(sampler, lambda s: bool(s.bt), 20):
            raise RuntimeError('bt status never published')
        publish_goal(x, y)
        if not wait_state(sampler, lambda s: 'ACTIVE' in s.status, 30):
            raise RuntimeError('no ACTIVE before swap: %s | bt=%s | pose=%s'
                               % (sampler.status, sampler.bt[:160], sampler.pose))
        start_pose = sampler.pose
        # 确认换选前确有运动命令（不是“停在原地也算活跃”）
        if not wait_state(sampler, lambda s: s.cmd > 0.05, 30):
            raise RuntimeError('no motion before swap | pose=%s | bt=%s | global=%s | local=%s'
                               % (sampler.pose, sampler.bt[:120],
                                  sampler.global_status[:200], sampler.local_status[:400]))
        record = hotswap.validate_record({
            'schema_version': 1, 'task_id': 'r2-06-live', 'instance_id': 'local',
            'old_component': 'nav.fw.local_native', 'new_component': 'nav.fw.local_native',
            'state': {}, 'epoch': gate.state()[1], 'preconditions': {},
            'postconditions': {}})
        result['generation_before'] = gate.state()[1]
        result['pose_before'] = start_pose
        record, new_assembly = assembly.swap(catalog, record, plan, gate,
                                             ready_timeout=60., stop_timeout=20.)
        result['generation_after'] = record['postconditions']['generation']
        result['permit_regranted'] = record['postconditions']['permit_regranted']
        result['postconditions'] = record['postconditions']
        if not new_assembly.ready():
            raise RuntimeError('new body assembly not ready')
        # 新任务：换选不复活旧目标，必须重新下发
        publish_goal(x + 0.02, y)
        moved = wait_state(sampler, lambda s: (
            sampler.pose and start_pose and
            math.dist(sampler.pose, start_pose) > 0.05), 30)
        result['moved_after_swap'] = bool(moved)
        result['pose_after'] = sampler.pose
        result['moved_m_after'] = (round(math.dist(sampler.pose, start_pose), 4)
                                   if sampler.pose and start_pose else None)
        result['safety_after'] = sampler.status
        result['ok'] = bool(moved and record['postconditions'].get('permit_regranted'))
        result['reason'] = None if result['ok'] else 'new task did not move'
    except Exception as error:                       # noqa: BLE001
        import traceback
        result['reason'] = '%s: %s' % (type(error).__name__, error)
        result['traceback'] = traceback.format_exc()[-1500:]
    finally:
        for item in (new_assembly, assembly):
            if item is not None:
                try:
                    item.stop()
                except Exception:                    # noqa: BLE001
                    pass
        text = json.dumps(result, ensure_ascii=False, indent=1, default=str)
        print(text)
        if args.out:
            open(args.out, 'w', encoding='utf-8').write(text + '\n')
    return 0 if result['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
