"""R3-03：坐标系显式声明、registry frame 校验、地图资产审计（纯层）。"""
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
FRAMEWORK = HERE.parent
sys.path.insert(0, str(FRAMEWORK))
sys.path.insert(0, str(FRAMEWORK / 'tools'))

import map_asset_audit
import map_from_pcd
_PKG_SRC = Path(__file__).resolve().parents[2] / 'src'  # 源码树直跑；安装态由 dist-packages 提供
if _PKG_SRC.is_dir() and str(_PKG_SRC) not in sys.path:
    sys.path.insert(0, str(_PKG_SRC))
from nav_maps import registry as map_registry


class FrameDeclarationTests(unittest.TestCase):
    def test_identity_requires_explicit_acceptance(self):
        points = np.array([[1.0, 2.0, 3.0]])
        with self.assertRaises(SystemExit) as caught:
            map_from_pcd.resolve_pcd_frame(points, 'camera_init', '', False,
                                           registering=True)
        self.assertIn('E_MAP_FRAME_UNDECLARED', str(caught.exception))

    def test_explicit_identity_is_recorded(self):
        points = np.array([[1.0, 2.0, 3.0]])
        out, meta = map_from_pcd.resolve_pcd_frame(
            points, 'camera_init', 'identity', True, registering=True)
        self.assertEqual(meta['transform_source'], 'explicit_identity')
        np.testing.assert_allclose(out, points)

    def test_translation_and_yaw_applied(self):
        points = np.array([[1.0, 0.0, 0.0]])
        out, meta = map_from_pcd.resolve_pcd_frame(
            points, 'camera_init', '2,3,0,90', False, registering=True)
        self.assertEqual(meta['transform_source'], 'declared')
        np.testing.assert_allclose(out[0], [2.0, 4.0, 0.0], atol=1e-9)

    def test_map_frame_rejects_transform(self):
        points = np.array([[0.0, 0.0, 0.0]])
        with self.assertRaises(SystemExit) as caught:
            map_from_pcd.resolve_pcd_frame(points, 'map', '1,0,0,0', True,
                                           registering=True)
        self.assertIn('E_MAP_FRAME_CONFLICT', str(caught.exception))


class PitchFrameTransformTests(unittest.TestCase):
    """2026-12-12（T-20261212-05）：frame-transform 支持 5 段 pitch，4 段零回归。"""

    def test_four_segment_parse_has_zero_pitch(self):
        self.assertEqual(map_from_pcd.parse_frame_transform('2,3,0,90'),
                         (2.0, 3.0, 0.0, math.pi / 2, 0.0))

    def test_four_segment_apply_matches_legacy_formula_bitwise(self):
        points = np.array([[1.0, 2.0, 3.0], [-0.5, 0.25, -0.1], [4.2, -1.3, 0.7]])
        out = map_from_pcd.apply_frame_transform(
            points, map_from_pcd.parse_frame_transform('2,3,0.45,90'))
        cos_v, sin_v = math.cos(math.pi / 2), math.sin(math.pi / 2)
        expected = points.copy()
        expected[:, 0] = cos_v * points[:, 0] - sin_v * points[:, 1] + 2.0
        expected[:, 1] = sin_v * points[:, 0] + cos_v * points[:, 1] + 3.0
        expected[:, 2] = points[:, 2] + 0.45
        np.testing.assert_array_equal(out, expected)

    def test_pitch_fifteen_analytic_expectation(self):
        points = np.array([[1.0, 0.0, 0.0]])
        out, meta = map_from_pcd.resolve_pcd_frame(
            points, 'camera_init', '0,0,0.45,0,15.0', False, registering=True)
        cos_p, sin_p = math.cos(math.radians(15.0)), math.sin(math.radians(15.0))
        np.testing.assert_allclose(out[0], [cos_p, 0.0, 0.45 - sin_p], atol=1e-12)
        self.assertEqual(len(meta['transform']), 5)
        self.assertEqual(meta['transform'][4], 0.261799)
        self.assertEqual(meta['transform_source'], 'declared')

    def test_yaw_applies_after_pitch(self):
        points = np.array([[1.0, 0.0, 0.0]])
        out, _ = map_from_pcd.resolve_pcd_frame(
            points, 'camera_init', '0,0,0,90,15.0', False, registering=True)
        cos_p, sin_p = math.cos(math.radians(15.0)), math.sin(math.radians(15.0))
        np.testing.assert_allclose(out[0], [0.0, cos_p, -sin_p], atol=1e-12)

    def test_five_segment_zero_pitch_equals_four_segment(self):
        points = np.array([[1.0, 2.0, 3.0], [-0.5, 0.25, -0.1]])
        out4 = map_from_pcd.apply_frame_transform(
            points, map_from_pcd.parse_frame_transform('2,3,0.45,90'))
        out5 = map_from_pcd.apply_frame_transform(
            points, map_from_pcd.parse_frame_transform('2,3,0.45,90,0'))
        np.testing.assert_array_equal(out4, out5)

    def test_frame_uri_encodes_pitch(self):
        meta = {'source_frame': 'camera_init', 'target_frame': 'map',
                'transform': [0.0, 0.0, 0.45, 0.0, 0.261799],
                'transform_source': 'declared'}
        self.assertIn('T=0,0,0.45,0,0.261799', map_from_pcd.frame_uri_text(meta))

    def test_empty_and_identity_still_zero_five(self):
        self.assertEqual(map_from_pcd.parse_frame_transform(''), (0.0,) * 5)
        self.assertEqual(map_from_pcd.parse_frame_transform('identity'), (0.0,) * 5)

    def test_six_segments_rejected(self):
        with self.assertRaises(SystemExit) as caught:
            map_from_pcd.parse_frame_transform('1,2,3,4,5,6')
        self.assertIn('E_MAP_FRAME_TRANSFORM', str(caught.exception))

    def test_map_frame_accepts_five_zero_tuple(self):
        points = np.array([[0.0, 0.0, 0.0]])
        out, meta = map_from_pcd.resolve_pcd_frame(
            points, 'map', '0,0,0,0,0', True, registering=True)
        self.assertEqual(meta['transform'], [0.0, 0.0, 0.0, 0.0, 0.0])


class GapFillTests(unittest.TestCase):
    def test_fill_surface_gaps_fills_internal_hole_only(self):
        cells = {(i, j) for i in range(5) for j in range(5)} - {(2, 2)}
        surface = {
            'surface_id': 'm', 'z_reference': 0.0, 'traversability': 'supported',
            'cells': {'encoding': 'rle', 'runs': map_from_pcd.rep.encode_cells(cells)},
            'footprint': {'min_x': 0.0, 'min_y': 0.0, 'max_x': 0.5, 'max_y': 0.5},
        }
        value = {'resolution': 0.1, 'surfaces': [surface]}
        self.assertEqual(map_from_pcd.fill_surface_gaps(value, 0.0), 0)
        added = map_from_pcd.fill_surface_gaps(value, 0.1)
        self.assertEqual(added, 1)
        filled = map_from_pcd.rep.surface_cells(surface)
        self.assertEqual(filled, {(i, j) for i in range(5) for j in range(5)})
        self.assertEqual(surface['footprint'],
                         {'min_x': 0.0, 'min_y': 0.0, 'max_x': 0.5, 'max_y': 0.5})

    def test_fill_surface_gaps_skips_unsupported(self):
        surface = {
            'surface_id': 'm', 'z_reference': 0.0, 'traversability': 'unsupported',
            'cells': {'encoding': 'rle', 'runs': map_from_pcd.rep.encode_cells({(0, 0)})},
            'footprint': {'min_x': 0.0, 'min_y': 0.0, 'max_x': 0.1, 'max_y': 0.1},
        }
        value = {'resolution': 0.1, 'surfaces': [surface]}
        self.assertEqual(map_from_pcd.fill_surface_gaps(value, 0.2), 0)


class RegistryFrameTests(unittest.TestCase):
    def test_missing_frame_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            payload = {'map_id': 'm', 'map_version': 1, 'surfaces': []}
            (root / 'm_v1.json').write_text(json.dumps(payload), encoding='utf-8')
            entry = {'map_id': 'm', 'version': 1, 'path': 'm_v1.json', 'frame': 'map'}
            with self.assertRaises(map_registry.RegistryError) as caught:
                map_registry.load_map(entry, root=root)
            self.assertEqual(caught.exception.code, 'E_MAP_FRAME')

    def test_entry_frame_mismatch_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            payload = {'map_id': 'm', 'map_version': 1, 'frame': 'map', 'surfaces': []}
            (root / 'm_v1.json').write_text(json.dumps(payload), encoding='utf-8')
            entry = {'map_id': 'm', 'version': 1, 'path': 'm_v1.json',
                     'frame': 'camera_init'}
            with self.assertRaises(map_registry.RegistryError) as caught:
                map_registry.load_map(entry, root=root)
            self.assertEqual(caught.exception.code, 'E_MAP_FRAME_ENTRY')


class AssetAuditTests(unittest.TestCase):
    def test_sha_and_tracking_are_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            payload = {'map_id': 'm', 'map_version': 1, 'frame': 'map', 'surfaces': []}
            (root / 'm_v1.json').write_text(json.dumps(payload), encoding='utf-8')
            registry = {'schema': 'map_registry/v1', 'maps': [
                {'map_id': 'm', 'version': 1, 'path': 'm_v1.json',
                 'sha256': '0' * 64, 'frame': 'map'}]}
            (root / 'registry.json').write_text(json.dumps(registry), encoding='utf-8')
            report = map_asset_audit.audit('registry.json', root=root)
            row = report['entries'][0]
            self.assertIn('E_MAP_SHA', row['codes'])
            self.assertIn('W_MAP_LOCAL_ONLY', row['warnings'])
            self.assertFalse(report['ok'])


if __name__ == '__main__':
    unittest.main()
