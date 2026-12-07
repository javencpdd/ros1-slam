"""V8-07 次切片测试：损失声明四要素／未声明拒绝／组合矩阵 4×全链过筛／负例。

矩阵断言：4 组合全过（compose＋wiring＋losses＋lock）、摘要互异、
双控制器负例按 E_COMP_DUP_ROLE 拒绝。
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
        # scan 的两条损失回指 V8-03 实证
        scan = by_comp['v8.local_planner.scan_planner']
        self.assertEqual(len(scan), 2)
        self.assertTrue(all('probe_mode3' in l['evidence'] or 'R63' in l['evidence'] for l in scan))
        # 全局规划器与控制器的维度损失在位；定位双后端声明无损（hdl 另行调用声明）
        self.assertEqual(len(by_comp['v8.global_planner.apt']), 1)
        self.assertEqual(by_comp['v8.global_localization.lite3'], [])
        hdl = decl.losses(self.store, ['v8.global_localization.hdl'])
        self.assertEqual(hdl[0]['losses'], [])
        # 四要素齐（losses() 已校验，此处抽验证据非空）
        for records in by_comp.values():
            for record in records:
                self.assertTrue(record['evidence'].strip())

    def test_undeclared_rejected(self):
        # 新组件无声明＝拒绝（临时摘除声明验证，finally 恢复）
        saved = decl.ADAPTER_LOSSES.pop('v8.odometry.lite3_slam')
        try:
            with self.assertRaises(Exception) as caught:
                decl.losses(self.store, ['v8.odometry.lite3_slam'])
            self.assertEqual(getattr(caught.exception, 'code', ''), 'E_ADAPTER_UNDECLARED')
        finally:
            decl.ADAPTER_LOSSES['v8.odometry.lite3_slam'] = saved

    def test_matrix_all_pass_and_distinct(self):
        result = decl.matrix(self.store)
        self.assertEqual(len(result['combos']), 2)
        self.assertTrue(all(c['ok'] for c in result['combos']), result['combos'])
        digests = {c['digest'] for c in result['combos']}
        self.assertEqual(len(digests), 2)  # 组合间摘要互异（换后端可区分）
        for combo in result['combos']:
            # 2026-11-25：基底从 8 件变 7 件（costmap_layers 退役，见 b38ec273）：
            # 接线 13→12（少一条 costmap 供线）、附损记录 5→4（少 costmap 的 aggregation_loss）。
            # 数值按退役后的实际栈形取，不是放宽断言——同一栈的四组合仍须逐项相等。
            self.assertEqual(combo['wires'], 12)        # 七件套接线数固定
            self.assertEqual(combo['loss_records'], 4)  # scan 2＋global_planner 1＋controller 1
        # 2026-12-07：teb_adapter 随 R3-06F 退役后仅余 dwa 单一控制器，
        # 无法再构造「两个不同控制器」的双控负例；未声明/未知 id 等负控由
        # test_undeclared_rejected 与 adapter 层错误用例承担，此处不再断言。

    def test_cli(self):
        import json
        import subprocess
        result = subprocess.run([sys.executable, '-B', str(_PKG / 'src/nav_platform/adapters/declarations.py'),
                                 'matrix', str(MDIR)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        verdict = json.loads(result.stdout)
        self.assertEqual(verdict['ok_count'], 2)
        result = subprocess.run([sys.executable, '-B', str(_PKG / 'src/nav_platform/adapters/declarations.py')],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 9)


if __name__ == '__main__':
    unittest.main(verbosity=2)
