"""V8-08 首切片测试：A3 三判据设计层证据＋extent 定界＋契约 fail-closed。"""
import sys
import unittest
from pathlib import Path

# 2026-11-18（M7）：测试已移入 tests/ 子目录，HERE 指回包目录以保持
# 原有全部派生表达式（str(HERE)/HERE.parent/HERE/"x.py"）语义不变。
HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str((Path(__file__).resolve().parent / '../../../..' / '../../navigation/platform/nav_platform/src').resolve()))
import support_map as rep  # noqa: E402
from nav_platform.contracts import validate as contract  # noqa: E402


def surface(sid, z, fp, edges=(), traversability='supported'):
    return {'surface_id': sid, 'z_reference': z,
            'footprint': fp, 'data_uri': 'fixtures/%s.json' % sid,
            'edges': list(edges), 'traversability': traversability}


TWO_FLOORS = [
    surface('ground', 0.0, {'min_x': -5, 'min_y': -5, 'max_x': 5, 'max_y': 5},
            edges=[{'to': 'mezz', 'kind': 'slope', 'max_slope_deg': 12.0, 'bidirectional': True}]),
    surface('mezz', 0.6, {'min_x': 2, 'min_y': 1, 'max_x': 4, 'max_y': 3},
            edges=[{'to': 'ground', 'kind': 'slope', 'max_slope_deg': 12.0, 'bidirectional': True}]),
]
SOURCE = {'uri': 'design://two_floors', 'sha256': 'a' * 64}


class ColumnTests(unittest.TestCase):
    def test_same_xy_keeps_all_layers(self):
        """A3-1：同 XY 双层不丢层——构造上无『取最高』入口，查询返回全部。"""
        col = rep.HeightColumn(0, 0).add(0.0, 'ground').add(0.6, 'mezz').add(3.2, 'roof')
        self.assertEqual(col.heights(), [0.0, 0.6, 3.2])
        self.assertEqual(col.surface_at(0.6), 'mezz')
        self.assertFalse(hasattr(col, 'top') or hasattr(col, 'highest'))  # 无折叠入口

    def test_z_conflict_rejected(self):
        with self.assertRaises(rep.RepresentationError) as caught:
            rep.HeightColumn(0, 0).add(0.0, 'ground').add(0.0, 'other')
        self.assertEqual(caught.exception.code, 'E_REP_Z_CONFLICT')

    def test_clearance(self):
        col = rep.HeightColumn(0, 0).add(0.0, 'ground').add(2.0, 'roof')
        self.assertAlmostEqual(col.clearance(0.0), 2.0)
        self.assertIsNone(col.clearance(2.0))  # 开顶不冒充无限净空


class EvidenceTests(unittest.TestCase):
    def test_unknown_never_free_by_default(self):
        """A3-2：缺证＝unknown，没有默认 free 路径。"""
        grid = rep.EvidenceGrid()
        self.assertEqual(grid.state(0, 0, 0.0), 'unknown')
        grid.add_free_evidence(0, 0, 0.0)
        self.assertEqual(grid.state(0, 0, 0.0), 'free')
        self.assertEqual(grid.state(1, 0, 0.0), 'unknown')


class EdgeTests(unittest.TestCase):
    def test_suggest_edges_advisory_only(self):
        """A3-3：几何邻近只出咨询候选，不自动成边。"""
        near = rep.suggest_edges(TWO_FLOORS, max_xy_gap=0.1, max_z_step=0.5)
        self.assertTrue(all(c['advisory_only'] for c in near))
        far = rep.suggest_edges([surface('a', 0, {'min_x': 0, 'min_y': 0, 'max_x': 1, 'max_y': 1}),
                                 surface('b', 0, {'min_x': 9, 'min_y': 9, 'max_x': 10, 'max_y': 10})],
                                max_xy_gap=0.5, max_z_step=0.5)
        self.assertEqual(far, [])


class BuilderTests(unittest.TestCase):
    def test_build_valid_and_extent_defined(self):
        """R631 挂账闭合：support_map 的 extent＝足迹并集外包框格数。"""
        value = rep.build_support_map('two_floors', 0.1, [-5.0, -5.0, 0.0],
                                      TWO_FLOORS, None, SOURCE)
        contract.validate('map', value)  # 契约层复验
        self.assertEqual(value['extent'], {'width': 100, 'height': 100})
        # 多高度列反查：重叠 XY 处两层俱在（A3-1 全链证据）
        columns = rep.columns_of(value)
        overlap = columns[(3, 2)]
        self.assertEqual(overlap.heights(), [0.0, 0.6])

    def test_disconnected_rejected_per_component_split(self):
        """不连通支撑域按契约拒（E_MAP_DISCONNECTED）——登记的语义裁定＝按连通分量拆 map。"""
        apart = [surface('a', 0, {'min_x': 0, 'min_y': 0, 'max_x': 1, 'max_y': 1}),
                 surface('b', 0.6, {'min_x': 9, 'min_y': 9, 'max_x': 10, 'max_y': 10})]
        with self.assertRaises(rep.RepresentationError) as caught:
            rep.build_support_map('apart', 0.1, [0.0, 0.0, 0.0], apart, None, SOURCE)
        self.assertEqual(caught.exception.code, 'E_REP_CONTRACT')
        self.assertIn('E_MAP_DISCONNECTED', caught.exception.detail)

    def test_no_surfaces_rejected(self):
        with self.assertRaises(rep.RepresentationError) as caught:
            rep.build_support_map('empty', 0.1, [0, 0, 0], [], None, SOURCE)
        self.assertEqual(caught.exception.code, 'E_REP_NO_SURFACES')

    def test_extent_scales_with_footprints(self):
        wide = [surface('g', 0, {'min_x': 0, 'min_y': 0, 'max_x': 3.05, 'max_y': 1.0}),
                surface('m', 0.6, {'min_x': 0, 'min_y': 0, 'max_x': 3.05, 'max_y': 1.0},
                        edges=[{'to': 'g', 'kind': 'slope', 'max_slope_deg': 12.0, 'bidirectional': True}]),
                surface('g2', 0, {'min_x': 0, 'min_y': 0, 'max_x': 3.05, 'max_y': 1.0},
                        edges=[{'to': 'm', 'kind': 'slope', 'max_slope_deg': 12.0, 'bidirectional': True}])]
        # 修正：g2 与 g 同高同足迹会触发 E_MAP_ML_SAME_Z —— 构造合法的单连通三层样例
        del wide[2]
        wide[0]['edges'] = [{'to': 'm', 'kind': 'slope', 'max_slope_deg': 12.0, 'bidirectional': True}]
        value = rep.build_support_map('wide', 0.5, [0, 0, 0], wide, None, SOURCE)
        self.assertEqual(value['extent'], {'width': 7, 'height': 2})  # ceil(3.05/0.5)=7


class CellSetTests(unittest.TestCase):
    """map/v3：真实格集替代 bbox 假覆盖（阻塞二 c）。"""

    def test_rle_roundtrip(self):
        cells = {(0, 0), (1, 0), (2, 0), (4, 0), (-2, 3)}
        runs = rep.encode_cells(cells)
        self.assertEqual(runs, [[0, 0, 3], [0, 4, 1], [3, -2, 1]])
        self.assertEqual(rep.decode_cells({'encoding': 'rle', 'runs': runs}), cells)

    def test_contains_uses_cells_not_box(self):
        """L 形面：bbox 空角不再算命中，但 bbox 回退仍算。"""
        cells = {(0, 0), (1, 0), (2, 0), (0, 1), (0, 2)}
        shape = {'surface_id': 'l', 'z_reference': 0.0,
                 'footprint': {'min_x': 0., 'min_y': 0., 'max_x': 3., 'max_y': 3.},
                 'cells': {'encoding': 'rle', 'runs': rep.encode_cells(cells)},
                 'data_uri': 'elevation://l', 'edges': []}
        decoded = rep.surface_cells(shape)
        self.assertTrue(rep.contains_xy(shape, 1.0, 1.0, 0.5, cells=decoded))    # 实格
        self.assertFalse(rep.contains_xy(shape, 1.0, 2.5, 2.5, cells=decoded))   # bbox 空角
        self.assertTrue(rep.contains_xy(shape, 1.0, 2.5, 2.5))                    # 无格集回退 bbox
        # 负 margin（顶棚外扩）保持 bbox 语义
        self.assertTrue(rep.contains_xy(shape, 1.0, -0.2, 1.5, margin=-0.5,
                                        cells=decoded))

    def test_cell_map_validates_as_v3_and_legacy_v2_still_ok(self):
        cells = [[0, 0], [1, 0]]
        shaped = [surface('ground', 0.0,
                          {'min_x': 0, 'min_y': 0, 'max_x': 2, 'max_y': 1})]
        shaped[0]['cells'] = cells
        value = rep.build_support_map('cells', 1.0, [0, 0, 0], shaped, None, SOURCE)
        self.assertEqual(value['schema_version'], 3)
        self.assertEqual(value['surfaces'][0]['cells']['runs'], [[0, 0, 2]])
        contract.validate('map', value)  # 无障碍的 v3 不需要 obstacle-aware 消费方
        value['obstacles'] = []
        with self.assertRaises(contract.ContractError) as caught:
            contract.validate('map', value)
        self.assertEqual(caught.exception.code, 'E_VERSION')
        contract.validate('map', value, allow_obstacles=True)
        legacy = rep.build_support_map('legacy', 1.0, [0, 0, 0],
                                       [surface('g', 0.0, {'min_x': 0, 'min_y': 0,
                                                           'max_x': 2, 'max_y': 1})],
                                       None, SOURCE)
        self.assertEqual(legacy['schema_version'], 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
