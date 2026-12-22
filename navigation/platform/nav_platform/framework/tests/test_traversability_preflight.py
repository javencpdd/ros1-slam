"""Runner preflight: exact static view binding, simulation-only and fail-closed."""
import copy
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[5]
PLATFORM = REPO / 'navigation/platform/nav_platform'
FRAMEWORK = PLATFORM / 'framework'
sys.path.insert(0, str(FRAMEWORK / 'nodes'))
sys.path.insert(0, str(PLATFORM / 'src'))
sys.path.insert(0, str(REPO / 'navigation/maps/nav_maps'))
sys.path.insert(0, str(REPO / 'navigation/robots/capability'))
sys.path.insert(0, str(REPO / 'navigation/robots/capability/robots_capability'))
sys.path.insert(0, str(REPO / 'navigation/interfaces'))
sys.path.insert(0, str(REPO / 'navigation/algorithms/common/traversability'))
sys.path.insert(0, str(REPO / 'navigation/algorithms/common/geometry'))

from app_runner_prepare import apply_traversability_view, apply_graph_overrides  # noqa: E402
from nav_platform.assembly.config import FrameworkError, load_components, load_graph  # noqa: E402
from nav_platform.assembly import graph as graph_mod  # noqa: E402
from nav_platform.assembly import render  # noqa: E402
from navigation_traversability import map_v1  # noqa: E402
import support_map as rep  # noqa: E402

PROFILE = PLATFORM / 'configs/robot/lite3_robot_v2.json'
POLICY = PLATFORM / 'configs/robot/lite3_x86_sim_policy.json'


def build_view(tmp):
    mapping = rep.build_support_map(
        'pf_map', .1, [0., 0., 0.],
        [{'surface_id': 's', 'z_reference': 0.0, 'data_uri': 's://fixture',
          'footprint': {'min_x': 0., 'max_x': .1, 'min_y': 0., 'max_y': .1},
          'cells': {(0, 0)}, 'edges': []}],
        None, {'uri': 'fixture://pf_map', 'sha256': 'c' * 64})
    obs = {'observation_id': 'pf-obs', 'source': 'fixture', 'frame': 'map',
           'map_id': 'pf_map', 'map_version': 1, 'stamp': 999.0,
           'unknown_policy': 'keep_unknown', 'validity': {'max_age_s': 10.0},
           'cells': [{'surface_id': 's', 'ix': 0, 'iy': 0, 'covered': True,
                      'unknown': False, 'z_mean': 0.0, 'z_min': 0.0, 'z_max': 0.0,
                      'step_height_m': 0.0, 'slope_deg': 0.0, 'roughness_m': 0.0,
                      'overhead_clearance_m': 1.0, 'support_width_m': 1.0}]}
    view = map_v1.compile_view(mapping, obs, PROFILE, POLICY,
                               scenario='x86_sim_fixture', now=1000.0)
    map_path = tmp / 'map.json'
    map_path.write_text(json.dumps(mapping), encoding='utf-8')
    view_path = tmp / 'view.json'
    view_path.write_bytes(map_v1.canonical_bytes(view))
    return mapping, view, map_path, view_path


def graph_for(map_path, view, component='nav.fw.local_native', route=True):
    profile = json.loads(PROFILE.read_text(encoding='utf-8'))
    local_params = {'route_execution': True, 'robot_id': profile['robot_id'],
                    'capability_version': view['capability']['capability_version']}
    edges = [{'from': 'global.path', 'to': 'local.goal'}]
    if route:
        edges.append({'from': 'global.route', 'to': 'local.route'})
    return {'execution_mode': 'simulation', 'instances': {
        'map': {'id': 'map', 'component': 'nav.fw.map_file',
                'params': {'map_json': str(map_path)}},
        'global': {'id': 'global', 'component': 'nav.fw.global3d_topic', 'params': {}},
        'local': {'id': 'local', 'component': component, 'params': local_params}},
        'edges': edges}


class TraversabilityPreflightTests(unittest.TestCase):
    def test_binds_exact_view_and_params(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            mapping, view, map_path, view_path = build_view(tmp)
            graph = graph_for(map_path, view)
            loaded = apply_traversability_view(graph, tmp, str(view_path), str(PROFILE),
                                               str(POLICY), 'x86_sim_fixture')
            self.assertEqual(loaded['view_id'], view['view_id'])
            self.assertEqual(graph['instances']['global']['params']['traversability_view_json'],
                             str(view_path.resolve()))
            self.assertTrue(graph['instances']['local']['params']['require_traversability_view'])
            self.assertTrue(graph['instances']['local']['params']['require_live_terrain'])

    def test_binds_scan_local_view_and_rejects_unsupported_global(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            mapping, view, map_path, view_path = build_view(tmp)
            graph = graph_for(map_path, view, component='nav.fw.scan_local', route=False)
            graph['instances']['local']['params'] = {'map_topic': '/nav_support_map'}
            loaded = apply_traversability_view(graph, tmp, str(view_path), str(PROFILE),
                                               str(POLICY), 'x86_sim_fixture')
            self.assertEqual(loaded['view_id'], view['view_id'])
            self.assertEqual(graph['instances']['local']['params']['traversability_scenario'],
                             'x86_sim_fixture')
            params = graph['instances']['local']['params']
            self.assertGreaterEqual(params['double_cylinder_radius'], 0.25)
            self.assertGreaterEqual(params['body_height'], 0.44)
            # Every footprint polygon corner is covered by the union of the two circles.
            radius = params['double_cylinder_radius']
            offset = params['double_cylinder_offset']
            profile = json.loads(PROFILE.read_text(encoding='utf-8'))
            for x, y in profile['footprint']['points']:
                self.assertLessEqual(min(math.hypot(abs(x) - offset, y),
                                         math.hypot(abs(x) + offset, y)), radius + 1e-9)
            graph = graph_for(map_path, view)
            graph['instances']['global']['component'] = 'nav.fw.global2d'
            with self.assertRaises(FrameworkError) as raised:
                apply_traversability_view(graph, tmp, str(view_path), str(PROFILE),
                                          str(POLICY), 'x86_sim_fixture')
            self.assertEqual(raised.exception.code, 'E_TRAV_PREFLIGHT')

    def test_component_override_preserves_traversability_params(self):
        graph = {'instances': {
            'global': {'id': 'global', 'component': 'nav.fw.global3d_topic',
                       'params': {'map_topic': '/nav_support_map', 'budget': 5000,
                                  'traversability_view_json': '/tmp/v.json',
                                  'require_traversability_view': True}},
            'local': {'id': 'local', 'component': 'nav.fw.local_native',
                      'params': {'map_topic': '/nav_support_map',
                                 'traversability_view_json': '/tmp/v.json',
                                 'require_traversability_view': True}}}}
        apply_graph_overrides(graph, Path('/tmp'), algorithm='pct', local='scan_planner')
        self.assertEqual(graph['instances']['global']['component'], 'nav.fw.global_pct')
        self.assertEqual(graph['instances']['global']['params']['traversability_view_json'],
                         '/tmp/v.json')
        self.assertTrue(graph['instances']['global']['params']['require_traversability_view'])
        self.assertEqual(graph['instances']['local']['component'], 'nav.fw.scan_local')
        self.assertEqual(graph['instances']['local']['params']['traversability_view_json'],
                         '/tmp/v.json')
        self.assertTrue(graph['instances']['local']['params']['require_traversability_view'])

    def test_rejects_mismatched_live_observation_topic(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            mapping, view, map_path, view_path = build_view(tmp)
            graph = graph_for(map_path, view)
            graph['instances']['local']['params']['live_observation_topic'] = '/wrong/live'
            with self.assertRaises(FrameworkError) as raised:
                apply_traversability_view(graph, tmp, str(view_path), str(PROFILE),
                                          str(POLICY), 'x86_sim_fixture')
            self.assertEqual(raised.exception.code, 'E_TRAV_PREFLIGHT')

    def test_rejects_mismatched_live_snapshot_topic(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            mapping, view, map_path, view_path = build_view(tmp)
            graph = graph_for(map_path, view)
            graph['instances']['local']['params']['live_snapshot_topic'] = '/wrong/snapshot'
            with self.assertRaises(FrameworkError) as raised:
                apply_traversability_view(graph, tmp, str(view_path), str(PROFILE),
                                          str(POLICY), 'x86_sim_fixture')
            self.assertEqual(raised.exception.code, 'E_TRAV_PREFLIGHT')

    def test_materializes_route_wiring_and_rejects_real_domain(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            mapping, view, map_path, view_path = build_view(tmp)
            graph = graph_for(map_path, view, route=False)
            apply_traversability_view(graph, tmp, str(view_path), str(PROFILE),
                                      str(POLICY), 'x86_sim_fixture')
            self.assertTrue(any(edge.get('from') == 'global.route'
                                and edge.get('to') == 'local.route'
                                for edge in graph['edges']))
            self.assertTrue(graph['instances']['local']['params']['route_execution'])
            graph = graph_for(map_path, view)
            graph['execution_mode'] = 'real_robot'
            with self.assertRaises(FrameworkError) as raised:
                apply_traversability_view(graph, tmp, str(view_path), str(PROFILE),
                                          str(POLICY), 'x86_sim_fixture')
            self.assertEqual(raised.exception.code, 'E_TRAV_DOMAIN')

    def test_rendered_launch_carries_view_params_for_scan_local(self):
        manifests = PLATFORM / 'framework/fixtures/manifests'
        catalog = load_components(str(manifests))
        graph = load_graph(
            REPO / 'subprojects/simulation/ws/src/gazebo_sim/scenarios/two_floor_nav/graphs/navigation_bt.yaml',
            catalog)
        apply_graph_overrides(graph, REPO, local='scan_planner')
        graph['instances']['local'].setdefault('params', {})['map_topic'] = '/nav_support_map'
        view_path = (REPO / 'subprojects/simulation/ws/src/gazebo_sim/scenarios/'
                     'two_floor_nav/maps/traversability/open.x86_sim.v1.json')
        loaded = apply_traversability_view(
            graph, REPO, str(view_path), str(PROFILE), str(POLICY), 'two_floor_nav')
        report = graph_mod.check(graph, catalog)
        xml = render.render_launch(graph, catalog, report)
        self.assertIn('<arg name="traversability_view_json" value="%s"/>' %
                      view_path.resolve(), xml)
        self.assertIn('<arg name="require_traversability_view" value="true"/>', xml)
        self.assertIn('<arg name="double_cylinder_radius" value="0.25"/>', xml)
        self.assertIn('<arg name="body_height" value="0.44"/>', xml)
        self.assertIn('<arg name="require_live_terrain" value="true"/>', xml)
        bt_params = graph['instances']['bt']['params']
        self.assertEqual(bt_params['robot_id'], 'lite3')
        self.assertEqual(bt_params['map_id'], 'two_floor_nav')
        self.assertEqual(bt_params['capability_version'],
                         loaded['capability']['capability_version'])
        self.assertEqual(graph['instances']['global']['params']['goal_task_topic'],
                         '/nav/local/goal_task')

    def test_gait_guard_strict_source_under_view_assembly(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            mapping, view, map_path, view_path = build_view(tmp)
            graph = graph_for(map_path, view)
            graph['instances']['gait'] = {
                'id': 'gait', 'component': 'nav.fw.gait_guard',
                'params': {'gate_source': 'declared', 'strict_gate_source': False}}
            apply_traversability_view(graph, tmp, str(view_path), str(PROFILE),
                                      str(POLICY), 'x86_sim_fixture')
            gait = graph['instances']['gait']['params']
            self.assertTrue(gait['strict_gate_source'])
            self.assertEqual(gait['gate_source'], 'contract')

    def test_rejects_wrong_robot_and_map_digest(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            mapping, view, map_path, view_path = build_view(tmp)
            graph = graph_for(map_path, view)
            graph['instances']['local']['params']['robot_id'] = 'other'
            with self.assertRaises(FrameworkError) as raised:
                apply_traversability_view(graph, tmp, str(view_path), str(PROFILE),
                                          str(POLICY), 'x86_sim_fixture')
            self.assertEqual(raised.exception.code, 'E_TRAV_ROBOT_MISMATCH')
            graph = graph_for(map_path, view)
            changed = copy.deepcopy(mapping)
            changed['map_version'] = 2
            map_path.write_text(json.dumps(changed), encoding='utf-8')
            with self.assertRaises(FrameworkError) as raised:
                apply_traversability_view(graph, tmp, str(view_path), str(PROFILE),
                                          str(POLICY), 'x86_sim_fixture')
            self.assertEqual(raised.exception.code, 'E_TRAV_MAP_MISMATCH')


if __name__ == '__main__':
    unittest.main()
