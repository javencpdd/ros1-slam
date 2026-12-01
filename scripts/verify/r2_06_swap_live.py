#!/usr/bin/env python3
"""R2-06 生产换选实跑：外置 Safety + body 装配真实换选。

前提：Safety 外壳已由 `v8_platform/safety_shell.launch` 常驻启动。
本脚本用 `runtime.Assembly` 启动 body 图（不含 safety），发目标取得 ACTIVE，
再用 `Assembly.swap → guarded_swap` 换到同一 body 的新装配，验证：
  撤许可 → 实测停稳 → 旧件退净 → 代次前进 → 重新申请 → 新任务运动。
"""
import argparse
import json
import math
import os
import sys
import time

import rospy
from geometry_msgs.msg import PoseStamped, Twist
from std_msgs.msg import String

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
FRAMEWORK = os.path.join(REPO, 'ws', 'src', '90_platform', 'v8_platform', 'framework')
sys.path.insert(0, FRAMEWORK)

import config  # noqa: E402
import graph as graph_mod  # noqa: E402
import render  # noqa: E402
import runtime  # noqa: E402
import hotswap  # noqa: E402
from safety_bridge import RosSafetyGate  # noqa: E402


def load_plan(path):
    catalog = config.load_components(os.path.join(FRAMEWORK, 'fixtures', 'manifests'))
    plan = config.load_graph(path, catalog)
    report = graph_mod.check(plan, catalog)
    return render.render_plan(plan, catalog, report), catalog


class Sampler(object):
    def __init__(self):
        self.pose = None
        self.status = ''
        self.cmd = 0.0
        self.poses = []
        rospy.Subscriber('/v8/local/pose_plan', PoseStamped, self.on_pose, queue_size=50)
        rospy.Subscriber('/v8/safety/status', String, self.on_status, queue_size=20)
        rospy.Subscriber('/cmd_vel', Twist, self.on_cmd, queue_size=20)

    def on_pose(self, msg):
        self.pose = (msg.pose.position.x, msg.pose.position.y, msg.pose.position.z)
        self.poses.append((time.monotonic(), self.pose))

    def on_status(self, msg):
        self.status = msg.data

    def on_cmd(self, msg):
        self.cmd = (msg.linear.x ** 2 + msg.linear.y ** 2) ** 0.5


def publish_goal(x, y, z=0.0):
    msg = PoseStamped()
    msg.header.frame_id = 'map'
    msg.header.stamp = rospy.Time.now()
    msg.pose.position.x, msg.pose.position.y, msg.pose.position.z = x, y, z
    msg.pose.orientation.w = 1.0
    rospy.Publisher('/v8/bt/goal', PoseStamped, queue_size=1).publish(msg)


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
        plan, catalog = load_plan(args.graph)
        assembly = runtime.Assembly(plan, catalog, ready_timeout=45.)
        assembly.start()
        if not assembly.ready():
            raise RuntimeError('body assembly not ready')
        x, y = [float(v) for v in args.goal.split(',')]
        publish_goal(x, y)
        if not wait_state(sampler, lambda s: 'ACTIVE' in s.status, 30):
            raise RuntimeError('no ACTIVE before swap: %s' % sampler.status)
        start_pose = sampler.pose
        # 确认换选前确有运动命令（不是“停在原地也算活跃”）
        if not wait_state(sampler, lambda s: s.cmd > 0.05, 10):
            raise RuntimeError('no motion before swap')
        record = hotswap.validate_record({
            'schema_version': 1, 'task_id': 'r2-06-live', 'instance_id': 'body',
            'old_component': 'v8.fw.local_native', 'new_component': 'v8.fw.local_native',
            'state': {}, 'epoch': gate.state()[1], 'preconditions': {},
            'postconditions': {}})
        result['generation_before'] = gate.state()[1]
        result['pose_before'] = start_pose
        record, new_assembly = assembly.swap(catalog, record, plan, gate,
                                             ready_timeout=45., stop_timeout=15.)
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
        result['ok'] = bool(moved and record['postconditions'].get('permit_regranted'))
        result['reason'] = None if result['ok'] else 'new task did not move'
    except Exception as error:                       # noqa: BLE001
        result['reason'] = '%s: %s' % (type(error).__name__, error)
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
