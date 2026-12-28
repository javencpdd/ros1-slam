"""Offline acceptance for the independent Lite3 flat-floor map builder."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'navigation/platform/nav_platform/patrol_console'))
import field
import serve
from navigation.maps.geometry.pointcloud import read_cloud, write_cloud
from navigation.maps.geometry.surfaces import CELL, align_flat_floor, rasterize
from targets.lite3.maps import build, bundle


def plane():
    # Dense measured floor with slope; rows in absolute, signed grid cells.
    return np.array([(x, y, -.08-.02*x+.004*y, 42.)
                     for i in range(-12, 12) for j in range(-12, 12)
                     for x in [(i+d)*CELL for d in (.15, .40, .60, .85)]
                     for y in [(j+d)*CELL for d in (.15, .40, .60, .85)]])


def point(i, j=0):
    return dict(layer='m0', cell=[i, j], yaw_deg=0, dwell_s=0)


class MapTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / 'raw.pcd'
        write_cloud(self.path, plane())
        self.info = dict(schema=bundle.CAPTURE, capture_id='test_survey', units='m',
                         source_frame='survey', floor_hint_m=-.08,
                         bounds_ij=[-12, -12, 12, 12], calibration_sha256=None,
                         raw_sha256=bundle.digest(self.path.read_bytes()))
        self.index = self.root / 'manifest.json'
        self.index.write_bytes(bundle.canonical(self.info))

    def build(self, revision=1):
        return build.build_pair(self.root, self.root, 'lab', revision, '室内样本')[0]

    def test_field_order_ascii_and_nonfinite_xyz(self):
        text = ('FIELDS normal intensity z x y\nSIZE 4 4 4 4 4\nTYPE F F F F F\n'
                'COUNT 2 1 1 1 1\nPOINTS 2\nDATA ascii\n1 1 9 3 1 2\n1 1 8 9 nan 5\n')
        self.path.write_text(text)
        rows, _, dropped = read_cloud(self.path)
        self.assertEqual((rows.tolist(), dropped), ([[1, 2, 3, 9]], 1))
        self.assertEqual(read_cloud(self.path, with_intensity=False)[0].tolist(), [[1, 2, 3]])

    def test_truncated_ambiguous_and_empty_pcd(self):
        raw = self.path.read_bytes()
        for bad in [raw[:-1], raw+b'x', raw.replace(b'x y z', b'x x z'),
                    raw.replace(b'1 1 1 1\nWIDTH', b'2 1 1 1\nWIDTH'),
                    b'DATA binary\n', raw.replace(b'DATA binary', b'DATA binary_compressed')]:
            self.path.write_bytes(bad)
            with self.assertRaises(ValueError):
                read_cloud(self.path)

    def test_rigid_alignment_and_wrong_hint(self):
        cloud = plane()
        original = cloud.copy()
        with self.assertRaises(ValueError):
            align_flat_floor(cloud, 2., self.info['bounds_ij'])
        t = align_flat_floor(cloud, -.08, self.info['bounds_ij'])
        rotation = np.asarray(t['rotation'])
        np.testing.assert_allclose(rotation.T @ rotation, np.eye(3), atol=1e-12)
        self.assertAlmostEqual(np.linalg.det(rotation), 1)
        np.testing.assert_allclose(original[:, :3] @ rotation.T + t['translation_m'],
                                   cloud[:, :3], atol=1e-10)
        np.testing.assert_allclose(cloud[:, 2], 0., atol=1e-10)

    def test_no_filling_holes_no_erasing_legs_or_dropoffs(self):
        cloud = plane()
        cloud[:, 2] = 0
        # Remove a complete cell, add one tall return and a thin low obstacle
        # across a cell boundary. An overhead shelf alone does not block.
        cloud = cloud[~((cloud[:, 0] >= 0) & (cloud[:, 0] < CELL) &
                        (cloud[:, 1] >= 0) & (cloud[:, 1] < CELL))]
        xyz = np.vstack([cloud[:, :3], [[-.05, -.05, .34], [.295, .1, .08],
                        [.305, .1, .09], [.05, .2, -.25], [.25, .25, 1.4]]])
        yes, no = np.ones(len(xyz), bool), np.zeros(len(xyz), bool)
        bounds = self.info['bounds_ij']
        free, blocked, q = rasterize(xyz, no, bounds)
        self.assertEqual(blocked, {(-1, -1), (1, 0), (2, 0)})
        self.assertIn((1, 1), free)
        self.assertNotIn((0, 0), free | blocked)
        self.assertNotIn((0, 1), free | blocked)
        self.assertEqual(q['summary']['legacy_floor'], 0)
        self.assertEqual(rasterize(xyz, yes, bounds)[:2], (free, blocked))
        self.assertEqual(sum(q['summary']['reasons'].values()), 24**2)

    def test_confirmed_neighbour_still_vetoes_across_cell_boundary(self):
        xyz = plane()[:, :3].copy()
        xyz[:, 2] = 0.
        for sign in (-1, 1):
            for neighbour in ([[.155, .10, sign*.121]],
                              [[.155, .10, sign*.105]] * 4):
                points = np.vstack([xyz, [[.145, .10, sign*.105]], neighbour])
                with self.subTest(sign=sign, count=len(neighbour)):
                    free, blocked, q = rasterize(
                        points, np.ones(len(points), bool), self.info['bounds_ij'])
                    self.assertFalse({(0, 0), (1, 0)} & free)
                    if sign > 0:
                        self.assertEqual(blocked, {(0, 0), (1, 0)})
                    else:
                        self.assertEqual(q['summary']['reasons']['lower_return'], 2)

    def test_sparse_duplicates_do_not_make_a_surface(self):
        xyz = np.zeros((32, 3))
        with self.assertRaises(ValueError):
            rasterize(xyz, np.ones(32, bool), [-2, -2, 2, 2])

    def test_prior_and_site_same_frame_and_editor_roundtrip(self):
        folder = self.build()
        self.assertEqual({x.name for x in folder.iterdir()}, set(bundle.FILES) | {'manifest.json'})
        survey = serve.open_pair(self.root, 'lab', 1)
        self.assertFalse(survey.quality['calibration_recorded'])
        prior = read_cloud(folder/'localization.pcd')[0]
        self.assertEqual(len(prior), survey.quality['prior_points'])
        self.assertLess(len(prior), len(plane()))
        np.testing.assert_allclose(prior[:, 2], 0., atol=1e-6)
        np.testing.assert_allclose(prior[:, 3], 42.)
        rows = survey.site['layers'][0]['rows']
        shown = {(i+k, j) for j, i, n in rows for k in range(n)}
        self.assertEqual(shown, {(i,j) for i,j,c,*_ in survey.quality['cells'] if c=='support'})
        self.assertIn((0, 0), shown)
        task = dict(schema=field.PATROL, name='静态循环', site_sha256=survey.digest,
                    start=point(-4), stops=[point(1), point(6)], laps=2)
        self.assertEqual(survey.preview(task)['visits'], 4)
        with self.assertRaisesRegex(ValueError, 'serve-pair'):
            field.Survey(folder/'surface.site.json')
        (folder/'localization.pcd').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, '摘要'):
            survey.preview(task)

    def test_foreign_metadata_and_mixed_sources(self):
        for change in [dict(schema='gazebo.capture/v1'), dict(world='open.world'),
                       dict(raw_sha256='0'*64), dict(units='cm'), dict(source_frame='odom'),
                       dict(bounds_ij=[1, 2, 1, 2]), dict(floor_hint_m=float('nan'))]:
            self.index.write_text(json.dumps(dict(self.info, **change)))
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.build()
        self.assertFalse((self.root/'maps/lab/1').exists())

    def test_no_overwrite_and_failure_cleanup(self):
        path = self.build()
        old = (path/'manifest.json').read_bytes()
        with self.assertRaisesRegex(ValueError, '版本已存在'):
            self.build()
        with mock.patch.object(build, 'write_cloud', side_effect=OSError('disk full')):
            with self.assertRaises(OSError):
                self.build(2)
        self.assertEqual(list(path.parent.iterdir()), [path])
        self.assertEqual((path/'manifest.json').read_bytes(), old)

    def test_pre_fix_pair_cannot_be_opened_for_planning(self):
        folder = self.build()
        # Ordinary hash validation would accept an internally consistent old pair.
        meta = json.loads((folder/'manifest.json').read_bytes())
        for name in ('quality.json', 'surface.site.json'):
            content = json.loads((folder/name).read_bytes())
            if name == 'quality.json':
                del content['neighbour_policy']
            else:
                content['quality_sha256'] = meta['files']['quality.json']
            payload = bundle.canonical(content)
            (folder/name).write_bytes(payload)
            meta['files'][name] = bundle.digest(payload)
        (folder/'manifest.json').write_bytes(bundle.canonical(meta))
        with self.assertRaisesRegex(ValueError, '跨格'):
            serve.open_pair(self.root, 'lab', 1)

    def test_bad_coordinate_transform_rejected_even_if_file_hash_refreshed(self):
        folder = self.build()
        name = 'transform.json'
        payload = json.loads((folder/name).read_bytes())
        payload['translation_m'][0] += 1.
        (folder/name).write_bytes(bundle.canonical(payload))
        index = json.loads((folder/'manifest.json').read_bytes())
        index['files'][name] = bundle.digest((folder/name).read_bytes())
        (folder/'manifest.json').write_bytes(bundle.canonical(index))
        with self.assertRaisesRegex(ValueError, '不匹配'):
            serve.open_pair(self.root, 'lab', 1)

    def test_refuse_symlinks_and_invalid_destination(self):
        for name in ('../lab', 'mapped_demo', 'a/b'):
            with self.assertRaises(ValueError):
                build.build_pair(self.root, self.root, name, 1, 'test')
        folder = self.build()
        prior = folder/'localization.pcd'
        prior.rename(folder/'alt')
        prior.symlink_to('alt')
        with self.assertRaisesRegex(ValueError, '独立文件'):
            serve.open_pair(self.root, 'lab', 1)


if __name__ == '__main__':
    unittest.main()
