"""V8-07 适配器契约面测试：消息级匹配、外部输入白名单、后端交换（A6）证据。

3D 在册组合（faster_lio＋localization＋map_file＋global3d_topic＋local_native＋safety）
应全接线闭合；缺全局规划器＝local_native 的 v9.route/1 无源（负例）；hdl⇄lite3 同接口换后端（A6 面）。
"""
import sys
import unittest
from pathlib import Path

# 2026-11-18（M7）：测试已移入 tests/，HERE 指回包目录以保持派生语义。
HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str((Path(__file__).resolve().parents[2] / 'composer').resolve()))
_PKG_SRC = Path(__file__).resolve().parents[2] / 'src'  # 测试直跑时定位正式包
if _PKG_SRC.is_dir() and str(_PKG_SRC) not in sys.path:
    sys.path.insert(0, str(_PKG_SRC))
from nav_platform.assembly import composer as comp  # noqa: E402
from nav_platform.adapters import io_match  # noqa: E402

_PKG = HERE.parent if HERE.name == 'adapters' else HERE.parents[1]  # 包根（nav_platform）
MDIR = HERE.parent / 'registry' / 'data' / 'manifests'
SEVEN = ['nav.odometry.faster_lio', 'nav.global_localization', 'nav.fw.map_file',
         'nav.fw.global3d_topic', 'nav.fw.local_native', 'nav.safety_arbiter']
EIGHT = SEVEN  # 保留旧别名以兼容调用点


class IoMatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = comp.load(MDIR)

    def test_msg_type_parse(self):
        self.assertEqual(io_match.msg_type('nav_msgs/Path（全局路径）'),
                         ('nav_msgs/Path', '全局路径'))
        self.assertEqual(io_match.msg_type('sensor_msgs/PointCloud2'),
                         ('sensor_msgs/PointCloud2', ''))

    def test_seven_stack_wiring_closed(self):
        wires = io_match.wiring(self.store, EIGHT)
        by_input = {(w['component'], w['input']): w for w in wires}
        # local_native 的 route 由 Support topic 全局规划器按 v9.route/1 供给
        route = [w for w in wires if w['component'] == 'nav.fw.local_native'
                 and w.get('schema') == 'v9.route/1'][0]
        self.assertEqual(route['providers'], ['nav.fw.global3d_topic'])
        # local_native 的 support_map 由 map_file 供给
        map_wire = [w for w in wires if w['component'] == 'nav.fw.local_native'
                    and w.get('schema') == 'support_map/v1'][0]
        self.assertEqual(map_wire['providers'], ['nav.fw.map_file'])
        # 点云输入有真实生产者（faster_lio 配准云）
        scan_cloud = by_input[('nav.global_localization', 'sensor_msgs/PointCloud2')]
        self.assertIn('nav.odometry.faster_lio', scan_cloud['providers'])
        # safety 的运动输入来自 local_native 的 Twist 镜像
        twist = by_input[('nav.safety_arbiter', 'geometry_msgs/Twist')]
        self.assertIn('nav.fw.local_native', twist['providers'])

    def test_missing_global_planner_negative(self):
        """去掉全局规划器＝local_native 的 v9.route/1 无源——消息级匹配真负例。"""
        six = [cid for cid in EIGHT if cid != 'nav.fw.global3d_topic']
        with self.assertRaises(io_match.AdapterError) as caught:
            io_match.wiring(self.store, six)
        self.assertEqual(caught.exception.code, 'E_ADAPTER_NO_SOURCE')
        self.assertIn('nav.fw.local_native', caught.exception.detail)

    def test_localization_backend_swap_a6(self):
        """A6 面：hdl⇄lite3 同任务接口换后端——接线结构同形、锁摘要仅因该组件而异。"""
        with_hdl = [cid if cid != 'nav.global_localization'
                    else 'nav.global_localization.hdl' for cid in EIGHT]
        wires_lite = io_match.wiring(self.store, EIGHT)
        wires_hdl = io_match.wiring(self.store, with_hdl)
        norm = lambda s: (s.replace('nav.global_localization.hdl', 'LOC')
                           .replace('nav.global_localization', 'LOC'))
        strip = lambda ws: sorted((norm(w['component']), w['input'],
                                   tuple(sorted(norm(x) for x in w.get('providers', []))))
                                  for w in ws)
        self.assertEqual(strip(wires_lite), strip(wires_hdl))  # 接线同形
        self.assertNotEqual(comp.lock(self.store, EIGHT)['digest'],
                            comp.lock(self.store, with_hdl)['digest'])  # 锁面可区分

    def test_unknown_id(self):
        with self.assertRaises(io_match.AdapterError) as caught:
            io_match.wiring(self.store, EIGHT + ['nav.no.such'])
        self.assertEqual(caught.exception.code, 'E_ADAPTER_UNKNOWN_ID')

    def test_cli(self):
        import subprocess
        result = subprocess.run([sys.executable, '-B', str(io_match.__file__),
                                 'wiring', str(MDIR), '--select=' + ','.join(EIGHT)],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        import json
        verdict = json.loads(result.stdout)
        self.assertTrue(verdict['ok'])
        self.assertGreaterEqual(len(verdict['wires']), 15)
        result = subprocess.run([sys.executable, '-B', str(io_match.__file__)],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 9)


if __name__ == '__main__':
    unittest.main(verbosity=2)
