import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / 'navigation/algorithms/common/traversability'))
sys.path.insert(0, str(REPO / 'navigation/algorithms/common/geometry'))
from nav_maps import registry  # noqa: E402
from navigation_traversability import map_v1  # noqa: E402
import support_map as rep  # noqa: E402

PROFILE = REPO / 'navigation/platform/nav_platform/configs/robot/lite3_robot_v2.json'
POLICY = REPO / 'navigation/platform/nav_platform/configs/robot/lite3_x86_sim_policy.json'


class ViewRegistryTests(unittest.TestCase):
    def make(self, tmp):
        mapping = rep.build_support_map(
            'vr_map', .1, [0., 0., 0.],
            [{'surface_id': 's', 'z_reference': 0.0, 'data_uri': 's://fixture',
              'footprint': {'min_x': 0., 'max_x': .1, 'min_y': 0., 'max_y': .1},
              'cells': {(0, 0)}, 'edges': []}],
            None, {'uri': 'fixture://vr', 'sha256': 'd' * 64})
        obs = {'observation_id': 'o', 'source': 'fixture', 'frame': 'map',
               'map_id': 'vr_map', 'map_version': 1, 'stamp': 999.0,
               'unknown_policy': 'keep_unknown', 'validity': {'max_age_s': 10.0},
               'cells': [{'surface_id': 's', 'ix': 0, 'iy': 0, 'covered': True,
                          'unknown': False, 'z_mean': 0., 'z_min': 0., 'z_max': 0.,
                          'step_height_m': 0., 'slope_deg': 0., 'roughness_m': 0.,
                          'overhead_clearance_m': 1., 'support_width_m': 1.}]}
        view = map_v1.compile_view(mapping, obs, PROFILE, POLICY,
                                   scenario='x86_sim_fixture', now=1000.0)
        path = tmp / 'view.json'
        payload = map_v1.canonical_bytes(view)
        path.write_bytes(payload)
        import hashlib
        entry = {'view_id': view['view_id'], 'path': 'view.json',
                 'sha256': hashlib.sha256(payload).hexdigest(),
                 'content_sha256': view['content_sha256'], 'map_id': 'vr_map',
                 'map_version': 1,
                 'capability_version': view['capability']['capability_version'],
                 'scenario': 'x86_sim_fixture'}
        reg = {'schema': registry.VIEW_REGISTRY_SCHEMA, 'views': [entry]}
        reg_path = tmp / 'views.json'
        reg_path.write_text(json.dumps(reg), encoding='utf-8')
        return view, reg_path

    def test_repository_two_floor_views_registry_resolves(self):
        reg_path = (REPO / 'subprojects/simulation/ws/src/gazebo_sim/scenarios/two_floor_nav/'
                    'maps/traversability/views.json')
        reg = registry.load_view_registry(reg_path)
        entry = registry.resolve_view_entry(
            reg, view_id='tm-ceab888e5f5f1869', map_id='two_floor_nav',
            map_version=1, scenario='two_floor_nav')
        loaded, path, sha = registry.load_view_entry(entry, REPO)
        self.assertEqual(loaded['view_id'], 'tm-ceab888e5f5f1869')
        self.assertEqual(loaded['source']['support_map']['map_id'], 'two_floor_nav')
        self.assertEqual(loaded['execution_domain'], 'simulation')
        self.assertEqual(loaded['real_robot'], 'prohibited')
        self.assertIs(loaded['grants_motion'], False)
        self.assertTrue(str(path).endswith('open.x86_sim.v1.json'))
        self.assertEqual(len(sha), 64)

    def test_exact_resolve_load_and_reject_tamper(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            view, reg_path = self.make(tmp)
            reg = registry.load_view_registry(reg_path)
            entry = registry.resolve_view_entry(
                reg, view_id=view['view_id'], map_id='vr_map', map_version=1,
                scenario='x86_sim_fixture')
            loaded, path, sha = registry.load_view_entry(entry, tmp)
            self.assertEqual(loaded['view_id'], view['view_id'])
            with self.assertRaises(registry.RegistryError) as raised:
                registry.resolve_view_entry(reg, view_id='tm-missing', map_id='vr_map')
            self.assertEqual(raised.exception.code, 'E_VIEW_NOT_FOUND')
            with self.assertRaises(registry.RegistryError) as raised:
                registry.resolve_view_entry(reg, map_id='vr_map', map_version=1)
            self.assertEqual(raised.exception.code, 'E_VIEW_NOT_FOUND')
            bad = copy.deepcopy(entry)
            bad['content_sha256'] = '0' * 64
            with self.assertRaises(registry.RegistryError) as raised:
                registry.load_view_entry(bad, tmp)
            self.assertEqual(raised.exception.code, 'E_VIEW_CONTENT')
            (tmp / 'view.json').write_bytes((tmp / 'view.json').read_bytes() + b' ')
            with self.assertRaises(registry.RegistryError) as raised:
                registry.load_view_entry(entry, tmp)
            self.assertEqual(raised.exception.code, 'E_VIEW_SHA')


if __name__ == '__main__':
    unittest.main()
