"""地图视图：摘要与逐版比较（只读投影，不解析点云、不参与运行时查询）。"""
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
# 包根有两层同名目录：<repo>/navigation/maps/nav_maps/nav_maps。按 views.py 的实际位置选。
_PKG = HERE.parent if (HERE.parent / 'views.py').is_file() else HERE.parent / 'nav_maps'
sys.path.insert(0, str(_PKG))

import views  # noqa: E402

REPO = HERE.parents[3]


def _map(version=1, surfaces=None):
    base = {
        'schema_version': 3,
        'map_id': 'view_fixture',
        'map_version': version,
        'resolution': 0.2,
        'origin': [-2., -2., 0.],
        'surfaces': surfaces if surfaces is not None else [
            {'surface_id': 'ground', 'z_reference': 0.0, 'traversability': 'supported',
             'footprint': {'min_x': -2., 'max_x': 0.2, 'min_y': -1., 'max_y': 1.},
             'edges': [{'to': 'deck', 'kind': 'step', 'bidirectional': True}]},
            {'surface_id': 'deck', 'z_reference': 0.15, 'traversability': 'supported',
             'footprint': {'min_x': 0., 'max_x': 3., 'min_y': -1., 'max_y': 1.},
             'edges': []},
        ],
        'obstacles': [],
    }
    return base


class ViewTests(unittest.TestCase):
    def test_summary_shape_and_numbers(self):
        view = views.summarize(_map())
        self.assertEqual(view['schema'], 'map_view/v1')
        self.assertEqual(view['surfaces_supported'], 2)
        self.assertEqual(view['z_levels'], [0.0, 0.15])
        self.assertEqual(view['edges_total'], 1)
        self.assertEqual(view['bounds'], {'min_x': -2.0, 'max_x': 3.0,
                                          'min_y': -1.0, 'max_y': 1.0})
        area = {row['surface_id']: row['area_m2'] for row in view['surfaces']}
        self.assertAlmostEqual(area['ground'], 4.4, places=4)   # 2.2 x 2.0
        self.assertAlmostEqual(area['deck'], 6.0, places=4)     # 3.0 x 2.0
        self.assertEqual(view['edges'][0]['height_m'], 0.15)

    def test_compare_reports_added_removed_and_height_change(self):
        left = views.summarize(_map())
        surfaces = _map()['surfaces']
        surfaces[1]['z_reference'] = 0.18
        surfaces.append({'surface_id': 'roof', 'z_reference': 0.9,
                         'traversability': 'supported',
                         'footprint': {'min_x': 0., 'max_x': 1., 'min_y': 0., 'max_y': 1.},
                         'edges': []})
        right = views.summarize(_map(version=2, surfaces=surfaces))
        diff = views.compare(left, right)
        self.assertEqual(diff['added'], ['roof'])
        self.assertEqual(diff['removed'], [])
        self.assertEqual(diff['changed'][0]['surface_id'], 'deck')
        self.assertEqual(diff['changed'][0]['z'], [0.15, 0.18])
        self.assertEqual(diff['version'], [1, 2])

    def test_registered_maps_produce_valid_views(self):
        """仓内已登记的地图都要能出视图（防字段漂移）。"""
        registry_path = REPO / 'data/maps/registry.json'
        if not registry_path.is_file():
            self.skipTest('no registry in this checkout')
        registry = json.loads(registry_path.read_text(encoding='utf-8'))
        checked = 0
        for entry in registry['maps']:
            path = REPO / entry['path']
            if not path.is_file():
                continue
            view = views.summarize(json.loads(path.read_text(encoding='utf-8')))
            self.assertEqual(view['map_id'], entry['map_id'])
            self.assertIsNotNone(view['bounds'])
            checked += 1
        self.assertGreater(checked, 0)


if __name__ == '__main__':
    unittest.main()
