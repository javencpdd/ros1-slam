"""V8-07 次切片测试：损失声明四要素／未声明拒绝／3D 组合矩阵 2×全链过筛／负例。

矩阵断言：2 组合全过（compose＋wiring＋losses＋lock）、摘要互异；
重复/缺失角色等负例由 composer/registry 层测试承担。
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
from nav_platform.adapters import declarations as decl  # noqa: E402

_PKG = HERE.parent if HERE.name == 'adapters' else HERE.parents[1]  # 包根（nav_platform）
MDIR = HERE.parent / 'registry' / 'data' / 'manifests'


class DeclarationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = comp.load(MDIR)

    def test_losses_grounded(self):
        report = decl.losses(self.store, decl.BASE)
        by_comp = {r['component']: r['losses'] for r in report}
        # SCAN 的两条损失回指 V8-03 实证；3D 底栈各件为显式无损声明
        scan = decl.losses(self.store, ['nav.local_planner.scan_planner'])[0]['losses']
        self.assertEqual(len(scan), 2)
        self.assertTrue(all('probe_mode3' in l['evidence'] or 'R63' in l['evidence'] for l in scan))
        self.assertEqual(by_comp['nav.fw.global3d_topic'], [])
        self.assertEqual(by_comp['nav.global_localization'], [])
        hdl = decl.losses(self.store, ['nav.global_localization.hdl'])
        self.assertEqual(hdl[0]['losses'], [])
        # 四要素齐（losses() 已校验，此处抽验证据非空）
        for records in by_comp.values():
            for record in records:
                self.assertTrue(record['evidence'].strip())

    def test_undeclared_rejected(self):
        # 新组件无声明＝拒绝（临时摘除声明验证，finally 恢复）
        saved = decl.ADAPTER_LOSSES.pop('nav.odometry.slam')
        try:
            with self.assertRaises(Exception) as caught:
                decl.losses(self.store, ['nav.odometry.slam'])
            self.assertEqual(getattr(caught.exception, 'code', ''), 'E_ADAPTER_UNDECLARED')
        finally:
            decl.ADAPTER_LOSSES['nav.odometry.slam'] = saved

    def test_matrix_all_pass_and_distinct(self):
        result = decl.matrix(self.store)
        self.assertEqual(len(result['combos']), 2)
        self.assertTrue(all(c['ok'] for c in result['combos']), result['combos'])
        digests = {c['digest'] for c in result['combos']}
        self.assertEqual(len(digests), 2)  # 组合间摘要互异（换后端可区分）
        for combo in result['combos']:
            self.assertEqual(combo['wires'], 17)        # 3D 底栈接线数固定
            self.assertEqual(combo['loss_records'], 0)  # 3D 在册组件均声明无损
        # 2026-12-16：2D 控制器移除后无第二个同角色组件可构造双控负例；
        # 未声明/未知 id 等负控由 test_undeclared_rejected 与适配器层用例承担。

    def test_cli(self):
        import json
        import subprocess
        result = subprocess.run([sys.executable, '-B', str(decl.__file__),
                                 'matrix', str(MDIR)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        verdict = json.loads(result.stdout)
        self.assertEqual(verdict['ok_count'], 2)
        result = subprocess.run([sys.executable, '-B', str(decl.__file__)],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 9)


if __name__ == '__main__':
    unittest.main(verbosity=2)
