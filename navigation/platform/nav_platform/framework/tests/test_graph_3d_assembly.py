#!/usr/bin/env python3
"""Preflight test for the 3D Assembly graph and command arbiter ownership."""
import sys as _sys
from pathlib import Path as _Path

_BASE = _Path(__file__).resolve().parent.parent
for _entry in ('', 'nodes', 'tools', 'smokes'):
    _sys.path.insert(0, str(_BASE / _entry) if _entry else str(_BASE))
import math
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
FRAMEWORK = HERE.parent
sys.path.insert(0, str(FRAMEWORK))
sys.path.insert(0, str((Path(__file__).resolve().parents[2] / 'contracts').resolve()))
sys.path.insert(0, str((Path(__file__).resolve().parents[2] / 'orchestrator').resolve()))
_PKG_SRC = Path(__file__).resolve().parents[2] / 'src'  # 源码树直跑；安装态由 dist-packages 提供
if _PKG_SRC.is_dir() and str(_PKG_SRC) not in sys.path:
    sys.path.insert(0, str(_PKG_SRC))
from nav_platform.assembly import config  # noqa: E402
from nav_platform.assembly import graph  # noqa: E402
from nav_platform.assembly import render  # noqa: E402
from nav_platform.assembly import safety  # noqa: E402


class Graph3DAssemblyTests(unittest.TestCase):
    def setUp(self):
        self.catalog = config.load_components(FRAMEWORK / 'fixtures' / 'manifests')
        self.value = config.load_graph(FRAMEWORK / 'fixtures' / 'graphs' / 'graph_3d_real.yaml')
        self.report = graph.check(self.value, self.catalog)
        self.plan = render.render_plan(self.value, self.catalog, self.report)

    def test_single_3d_command_arbiter_and_feedback_edges(self):
        self.assertEqual(self.report['command_writers']['/cmd_vel'], 'mux3d')
        self.assertEqual(self.report['command_writers']['/nav/local/cmd_vel_3d'], 'local')
        feedback = [edge for edge in self.report['edges'] if edge['feedback']]
        self.assertEqual(len(feedback), 2)
        self.assertTrue(all(edge['policy'] for edge in feedback))

    def test_safety_gate_accepts_assembly(self):
        verdict = safety.check_plan(self.plan, self.catalog)
        self.assertTrue(verdict['ok'])
        self.assertEqual(verdict['command_owner'], 'mux3d')
        self.assertEqual(verdict['advice'], [{'endpoint': 'local.cmd',
                                              'topic': '/nav/local/cmd_vel_3d'}])

    def test_path_goal_and_carrier_are_on_the_loop(self):
        edges = {(edge['from'], edge['to']) for edge in self.report['edges']}
        self.assertIn(('global.path', 'path_goal.path'), edges)
        self.assertIn(('path_goal.goal', 'local.goal'), edges)
        self.assertIn(('carrier.pose', 'local.pose'), edges)


class M2LioContactPoseWiringTests(unittest.TestCase):
    """M2 LIO 图：local 必须吃 T3 接触位姿，不能吃 base_link 高度。"""

    GRAPHS = (
        'graph_3d_m2_lio_bt.yaml',
        'graph_3d_m2_lio_bt_far.yaml',
        'graph_3d_m2_lio_accept_bt.yaml',
    )

    def setUp(self):
        self.catalog = config.load_components(FRAMEWORK / 'fixtures' / 'manifests')

    def test_manifest_exposes_pose_plan_port(self):
        ports = self.catalog['components']['nav.fw.localization_source']['outputs']
        by_name = {p['name']: p for p in ports}
        self.assertIn('pose_plan', by_name)
        self.assertEqual(by_name['pose_plan']['topic'], '/nav/local/pose_plan')

    def test_local_consumes_contact_pose_not_base_pose(self):
        for name in self.GRAPHS:
            with self.subTest(graph=name):
                value = config.load_graph(FRAMEWORK / 'fixtures' / 'graphs' / name)
                report = graph.check(value, self.catalog)
                edges = {(e['from'], e['to']) for e in report['edges']}
                self.assertIn(('loc.pose_plan', 'local.pose'), edges)
                self.assertNotIn(('loc.pose', 'local.pose'), edges)
                loc = value['instances']['loc']['params']
                # R2-03：T2 不再写在图里（那正是双口径的来源）。图只声明
                # "用外参文件派生 + 由本节点发 TF"，数值由 extrinsics 单点给出。
                self.assertEqual(loc['t2_source'], 'extrinsics')
                self.assertTrue(loc['extrinsics_file'].endswith('robot_extrinsics.json'))
                # 仓库相对路径：render.py 会翻成 $(find nav_platform)/…；写死 /opt/ros1-slam
                # 会在换挂载点时变成 E_EXTRINSIC_IO 拒起。
                self.assertFalse(loc['extrinsics_file'].startswith('/'),
                                 '外参路径不得写死绝对路径')
                self.assertTrue(loc['publish_tf'])
                self.assertNotIn('sensor_to_base_xyz', loc)
                self.assertNotIn('sensor_to_base_rpy', loc)
                self.assertNotIn('gt_topic', loc, '生产图不得订阅 GT')
                # 质量默认 unknown（未声明即降级）；生产图必须显式写 converged 并给依据注释，
                # 否则适配层会把整条链判 degraded，Safety 直接撤权。
                self.assertEqual(loc.get('quality'), 'converged',
                                 '生产图必须显式声明 quality 假设')
                # 清单声明 body→base_link 归本组件所有；只对"派生 T2 且发 TF"的图成立，
                # identity_base 的 HDL/委测图不发这条边，故两边必须成对出现。
                ownership = self.catalog['components']['nav.fw.localization_source']['tf_edges']
                self.assertIn({'parent': 'body', 'child': 'base_link'}, ownership)


if __name__ == '__main__':
    unittest.main()
