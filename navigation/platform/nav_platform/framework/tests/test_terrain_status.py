"""`v9.terrain_status/1` 的事实构造与 schema 一致性（纯离线，无 ROS）。"""
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
FRAMEWORK = HERE.parent
sys.path.insert(0, str(FRAMEWORK))

import terrain_status as terrain  # noqa: E402
import navigation_interfaces.validator as contract  # noqa: E402

FIXTURES = FRAMEWORK / 'fixtures'


def _built():
    """两层带台阶的地图夹具（与 local_planner 的 layers() 同几何，字典内联，不依赖包路径）。"""
    return {
        'schema_version': 2,
        'map_id': 'terrain_fixture',
        'map_version': 1,
        'resolution': .2,
        'origin': [-2., -2., 0.],
        'surfaces': [
            {'surface_id': 'ground', 'z_reference': 0.0, 'traversability': 'supported',
             'data_uri': 'fixture://ground',
             'footprint': {'min_x': -2., 'max_x': 0.2, 'min_y': -1., 'max_y': 1.},
             'edges': [{'to': 'deck', 'kind': 'step', 'max_step_height_m': .2,
                        'bidirectional': True}]},
            {'surface_id': 'deck', 'z_reference': .15, 'traversability': 'supported',
             'data_uri': 'fixture://deck',
             'footprint': {'min_x': 0., 'max_x': 3., 'min_y': -1., 'max_y': 1.},
             'edges': []},
        ],
        'obstacles': [],
    }


class TerrainStatusTests(unittest.TestCase):
    def setUp(self):
        self.value = _built()

    def test_payload_matches_registered_schema(self):
        status = terrain.build(self.value, (-1.5, 0., 0.), 10., .5, 1.5, .01, .01, 1.,
                               heading_rad=0.)
        contract.validate('terrain_status', status)
        self.assertEqual(status['type_id'], 'v9.terrain_status/1')
        self.assertEqual(status['state'], 'ok')
        self.assertEqual(status['surface_id'], 'ground')

    def test_step_ahead_reports_direction_and_height(self):
        # 站在 ground 的 x=-1.0，朝 +x 看 1.5 m，能扫到 ground→deck 的台阶。
        status = terrain.build(self.value, (-1.0, 0., 0.), 10., .5, 1.5, .01, .01, 1.,
                               heading_rad=0.)
        self.assertEqual(status['step_direction'], 'up')
        self.assertGreater(status['step_height_m'], .14)
        self.assertEqual(status['step_to_surface'], 'deck')
        self.assertGreaterEqual(status['slope_deg'], 0.)

    def test_no_step_within_lookahead_is_stated_not_guessed(self):
        status = terrain.build(self.value, (1.5, 0., .15), 10., .5, 1.5, .01, .01, 1.,
                               heading_rad=0.)
        self.assertEqual(status['step_direction'], 'none')
        self.assertEqual(status['step_distance_m'], -1.)
        self.assertIn('E_TERRAIN_NO_STEP_WITHIN_LOOKAHEAD', status['reasons'])

    def test_missing_heading_is_stated_not_guessed(self):
        status = terrain.build(self.value, (-1.5, 0., 0.), 10., .5, 1.5, .01, .01, 1.)
        self.assertEqual(status['step_direction'], 'none')
        self.assertIn('E_TERRAIN_NO_HEADING', status['reasons'])

    def test_pose_off_support_is_unknown(self):
        status = terrain.build(self.value, (-1.5, 0., 2.0), 10., .5, 1.5, .01, .01, 1.)
        self.assertEqual(status['state'], 'unknown')
        self.assertIn('E_TERRAIN_POSE_OFF_SUPPORT', status['reasons'])
        self.assertEqual(status['clearance_m'], -1.)

    def test_stale_inputs_win_over_everything(self):
        status = terrain.build(self.value, (-1.5, 0., 0.), 10., .5, 1.5, 2.0, .01, 1.)
        self.assertEqual(status['state'], 'stale')
        self.assertEqual(status['reasons'], ['E_TERRAIN_INPUT_STALE'])

    def test_map_version_and_id_are_carried_through(self):
        status = terrain.build(self.value, (-1.5, 0., 0.), 10., .5, 1.5, .01, .01, 1.,
                               heading_rad=0.)
        self.assertEqual(status['map_id'], self.value['map_id'])
        self.assertEqual(status['map_version'], int(self.value['map_version']))

    def test_not_ready_payload_is_also_schema_valid(self):
        payload = terrain.not_ready(3., .5)
        contract.validate('terrain_status', payload)
        self.assertEqual(payload['state'], 'unknown')
        self.assertEqual(payload['reasons'], ['E_TERRAIN_NOT_READY'])


if __name__ == '__main__':
    unittest.main()
