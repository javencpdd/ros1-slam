"""R3-03 S3：快照不可变、内容身份漂移、派生视图追溯、delta base→target 记录。"""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

# 2026-12-05（R3-03C）：随 map_service 迁入 navigation/maps/navigation_maps_service。
HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / 'navigation/algorithms/common/geometry'))
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / 'navigation/interfaces'))
import map_service as svc  # noqa: E402
import support_map as rep  # noqa: E402

SOURCE = {'uri': 'design://two_floors', 'sha256': 'a' * 64}


def two_floors():
    return rep.build_support_map(
        'svc_map', 0.1, [-5.0, -5.0, 0.0],
        [{'surface_id': 'ground', 'z_reference': 0.0, 'data_uri': 'g.json',
          'footprint': {'min_x': -5, 'min_y': -5, 'max_x': 5, 'max_y': 5},
          'edges': [{'to': 'mezz', 'kind': 'slope', 'max_slope_deg': 12.0,
                     'bidirectional': True}]},
         {'surface_id': 'mezz', 'z_reference': 0.6, 'data_uri': 'm.json',
          'footprint': {'min_x': 2, 'min_y': 1, 'max_x': 4, 'max_y': 3},
          'edges': [{'to': 'ground', 'kind': 'slope', 'max_slope_deg': 12.0,
                     'bidirectional': True}]}],
        None, SOURCE)


def raised_mezz():
    value = copy.deepcopy(two_floors())
    for surface in value['surfaces']:
        if surface['surface_id'] == 'mezz':
            surface['z_reference'] = 0.8
            surface['edges'] = [{'to': 'ground', 'kind': 'slope',
                                 'max_slope_deg': 12.0, 'bidirectional': True}]
    return value


def mezz_delta(base_version=1, delta_id='d1', uri='delta://d1'):
    value = raised_mezz()
    mezz = [surface for surface in value['surfaces']
            if surface['surface_id'] == 'mezz'][0]
    return {'schema_version': 1, 'map_id': 'svc_map',
            'base_version': base_version, 'delta_id': delta_id,
            'source': {'uri': uri, 'sha256': 'b' * 64},
            'ops': [{'op': 'upsert_surface', 'surface': mezz}]}


class ImmutabilityTests(unittest.TestCase):
    def test_publish_keeps_its_own_snapshot(self):
        value = two_floors()
        service = svc.MapService('svc_map')
        service.publish(value)
        value['surfaces'][0]['z_reference'] = 9.0
        self.assertEqual(service.current['surfaces'][0]['z_reference'], 0.0)
        self.assertEqual(service.history[-1][1],
                         svc.content_digest(service.current, service.evidence))

    def test_update_keeps_its_own_snapshot(self):
        service = svc.MapService('svc_map')
        service.publish(two_floors())
        value = raised_mezz()
        service.update(value)
        value['surfaces'][1]['z_reference'] = 9.0
        self.assertEqual(service.current['surfaces'][1]['z_reference'], 0.8)


class ContentIdentityTests(unittest.TestCase):
    def test_same_version_but_changed_content_is_rejected(self):
        service = svc.MapService('svc_map')
        service.publish(two_floors())
        consumer = copy.deepcopy(service.current)
        consumer['surfaces'][0]['z_reference'] = 0.2
        with self.assertRaises(svc.MapServiceError) as caught:
            service.check_version(consumer)
        self.assertEqual(caught.exception.code, 'E_MAPSERVICE_STALE')

    def test_empty_evidence_has_same_digest_as_none(self):
        value = two_floors()
        self.assertEqual(svc.content_digest(value, {}), svc.content_digest(value, None))
        self.assertEqual(svc.content_digest(value, {'a': 1}),
                         svc.content_digest(value, {'a': 1}))

    def test_identical_copy_passes(self):
        service = svc.MapService('svc_map')
        service.publish(two_floors())
        self.assertTrue(service.check_version(copy.deepcopy(service.current)))


class ViewTests(unittest.TestCase):
    def test_views_keep_same_xy_layers_and_bind_source(self):
        service = svc.MapService('svc_map')
        service.publish(two_floors())
        view_2d = service.derive_view('2d')
        self.assertEqual(view_2d['source_digest'], service.history[-1][1])
        self.assertEqual(len(view_2d['surfaces']), 2)
        self.assertEqual({surface['z_reference'] for surface in view_2d['surfaces']},
                         {0.0, 0.6})
        self.assertEqual(len(view_2d['view_digest']), 64)
        layered = service.derive_view('layered')
        self.assertEqual([surface['z_reference'] for surface in layered['surfaces']],
                         [0.0, 0.6])

    def test_view_digest_changes_with_map_content(self):
        service = svc.MapService('svc_map')
        service.publish(two_floors())
        before = service.derive_view('3d')['view_digest']
        service.update(raised_mezz())
        after = service.derive_view('3d')['view_digest']
        self.assertNotEqual(before, after)

    def test_unknown_view_is_rejected(self):
        service = svc.MapService('svc_map')
        service.publish(two_floors())
        with self.assertRaises(svc.MapServiceError) as caught:
            service.derive_view('isometric')
        self.assertEqual(caught.exception.code, 'E_MAPSERVICE_VIEW')


class DeltaTraceTests(unittest.TestCase):
    def test_delta_records_base_and_target_and_survives_reload(self):
        service = svc.MapService('svc_map')
        service.publish(two_floors())
        self.assertEqual(service.propose_delta(mezz_delta()), 2)
        record = service.applied_deltas['d1']
        self.assertEqual(record['base_version'], 1)
        self.assertEqual(record['target_version'], 2)
        self.assertEqual(service.propose_delta(mezz_delta()), 2)  # 幂等重放
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'svc_map.json'
            service.save(path)
            restored = svc.MapService.load(path)
        self.assertEqual(restored.applied_deltas['d1']['target_version'], 2)

    def test_stale_base_and_replay_conflict(self):
        service = svc.MapService('svc_map')
        service.publish(two_floors())
        with self.assertRaises(svc.MapServiceError) as caught:
            service.propose_delta(mezz_delta(base_version=2, delta_id='d2'))
        self.assertEqual(caught.exception.code, 'E_MAPSERVICE_STALE')
        service.propose_delta(mezz_delta())
        with self.assertRaises(svc.MapServiceError) as caught:
            service.propose_delta(mezz_delta(delta_id='d1', uri='delta://other'))
        self.assertEqual(caught.exception.code, 'E_DELTA_REPLAY_CONFLICT')


if __name__ == '__main__':
    unittest.main()
