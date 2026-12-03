"""R3-03：坐标系显式声明、registry frame 校验、地图资产审计（纯层）。"""
import json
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
from nav_platform.assembly import map_registry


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
