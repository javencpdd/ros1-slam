"""End-to-end static view consumption by global/local planners and SCAN bridge."""
import copy
import json
import math
import sys
import time
import types
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / 'navigation/algorithms/common/geometry'))
sys.path.insert(0, str(ROOT / 'navigation/algorithms/planning/global/3d/support'))
sys.path.insert(0, str(ROOT / 'navigation/algorithms/planning/global/3d/pct'))
sys.path.insert(0, str(ROOT / 'navigation/algorithms/planning/local/3d/local_native'))
sys.path.insert(0, str(ROOT / 'navigation/algorithms/planning/local/3d/scan_planner/plan_manage/scripts'))
sys.path.insert(0, str(ROOT / 'navigation/algorithms/common/local_motion'))
sys.path.insert(0, str(ROOT / 'navigation/algorithms/common/trajectory_validation'))
sys.path.insert(0, str(ROOT / 'navigation/robots/capability'))
sys.path.insert(0, str(ROOT / 'navigation/platform/nav_platform/src'))

from navigation_traversability import builder, map_v1, live
from navigation_traversability.live import evaluate_live, live_route_check
from navigation_traversability.live import evaluate_live as live_evaluate
import support_map as rep
import support_planner
import pct_planner
import local_native as native
import route_execution
import route_contract
import scan_local_bridge as scan_bridge

PROFILE = ROOT / 'navigation/platform/nav_platform/configs/robot/lite3_robot_v2.json'
POLICY = ROOT / 'navigation/platform/nav_platform/configs/robot/lite3_x86_sim_policy.json'


def two_layer_map():
    return rep.build_support_map(
        'trav_map', .1, [0., 0., 0.],
        [{'surface_id': 'low', 'z_reference': 0.0, 'data_uri': 'low://fixture',
          'footprint': {'min_x': 0., 'max_x': .1, 'min_y': 0., 'max_y': .1},
          'cells': {(0, 0)},
          'edges': [{'to': 'high', 'kind': 'step', 'max_step_height_m': .12,
                     'bidirectional': True}]},
         {'surface_id': 'high', 'z_reference': 0.11, 'data_uri': 'high://fixture',
          'footprint': {'min_x': 0., 'max_x': .1, 'min_y': 0., 'max_y': .1},
          'cells': {(0, 0)},
          'edges': [{'to': 'low', 'kind': 'step', 'max_step_height_m': .12,
                     'bidirectional': True}]}],
        None, {'uri': 'fixture://trav_map', 'sha256': 'a' * 64})


def cell(sid, ix, iy, z, **extra):
    value = {'surface_id': sid, 'ix': ix, 'iy': iy, 'covered': True, 'unknown': False,
             'z_mean': z, 'z_min': z, 'z_max': z, 'step_height_m': 0.0,
             'slope_deg': 0.0, 'roughness_m': 0.0, 'overhead_clearance_m': 1.0,
             'support_width_m': 1.0}
    value.update(extra)
    return value


def observation(cells, validity=None):
    return {'observation_id': 'obs-plan', 'source': 'fixture', 'frame': 'map',
            'map_id': 'trav_map', 'map_version': 1, 'stamp': 999.0,
            'unknown_policy': 'keep_unknown',
            'validity': validity or {'max_age_s': 10.0}, 'cells': cells}


class DetourEnvelopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scene = ROOT / 'subprojects/simulation/ws/src/gazebo_sim/scenarios/two_floor_nav'
        cls.mapping = json.loads((scene / 'maps/open.json').read_bytes())
        cls.view = map_v1.load_view(scene / 'maps/traversability/open.x86_sim.v1.json')
        config = json.loads((scene / 'configs/local.yaml').read_bytes())
        cls.config = native.Config(**config['experimental_config'])
        cls.task = json.loads((scene / 'tasks/upper_detour.json').read_bytes())

    def test_original_start_with_insufficient_rail_clearance_is_rejected(self):
        start = (-4.5, -3., 1.1)
        goal = self.task['goal']['xyz']
        limits = map_v1.horizontal_envelope(self.view)
        self.assertLess(limits.body_radius_m, .4)
        self.assertGreater(limits.obstacle_radius_m, .4)
        for planner in (support_planner, pct_planner):
            with self.subTest(planner=planner.__name__):
                with self.assertRaisesRegex(planner.PlannerError, 'E_PLAN_OBSTACLE'):
                    planner.plan(self.mapping, start, goal, robot_radius_m=.35,
                                 robot_height_m=.5, traversability_map=self.view)
        with self.assertRaisesRegex(native.LocalError, 'upper_rail_south'):
            native.plan(self.mapping, start, (-4.9, -2.5, 1.1),
                        config=self.config, traversability_map=self.view)
        exemptions = map_v1.static_obstacle_exempt_cells(self.view, self.mapping)
        self.assertEqual(scan_bridge.view_path_error(
            self.view, [start], .2, radius=limits.body_radius_m, mapping=self.mapping,
            exempt_cells=exemptions), 'E_TRAV_VIEW_BLOCKED')

    def test_safe_detour(self):
        start, goal = self.task['start']['xyz'], self.task['goal']['xyz']
        for planner in (support_planner, pct_planner):
            result = planner.plan(self.mapping, start, goal, robot_radius_m=.35,
                                  robot_height_m=.5, traversability_map=self.view)
            self.assertGreater(max(p[1] for p in result['path']), -2.2)

    def test_raster_overlap_without_physical_collision(self):
        # The obstacle starts at x=1.4, but its 0.4 m grid cell starts at 1.2.
        mapping = rep.build_support_map(
            'coarse', .4, [0., 0., 0.],
            [{'surface_id': 'floor', 'z_reference': 0., 'data_uri': 'floor://fixture',
              'footprint': {'min_x': 0., 'max_x': 4., 'min_y': 0., 'max_y': 4.},
              'cells': {(x, y) for x in range(10) for y in range(10)}, 'edges': []}],
            None, {'uri': 'fixture://coarse', 'sha256': 'a' * 64},
            obstacles=[{'obstacle_id': 'rail', 'min': [1.4, 0., 0.], 'max': [1.6, 4., 1.]}])
        obs = builder.observation_from_support_geometry(
            mapping, overhead_clearance_m=10., observation_id='near-rail')
        view = map_v1.compile_view(mapping, obs, PROFILE, POLICY, scenario='two_floor_nav')
        near = (.9, 1., 0.)
        radius = map_v1.horizontal_envelope(view).body_radius_m
        self.assertFalse(map_v1.sweep_point_open(
            view, map_v1.ViewIndex(view), near, .4, radius, sid='floor'))
        result = native.plan(mapping, near, (.9, 1.5, 0.),
                             config=self.config, traversability_map=view)
        self.assertEqual(result['reason'], 'arrived')


class GlobalViewTests(unittest.TestCase):
    def setUp(self):
        self.map = two_layer_map()
        self.good_obs = observation([cell('low', 0, 0, 0.0, step_height_m=.11),
                                     cell('high', 0, 0, .11, step_height_m=.11)])
        self.good = map_v1.compile_view(self.map, self.good_obs, PROFILE, POLICY,
                                        scenario='x86_sim_fixture', now=1000.0)

    def test_support_planner_consumes_view_and_reports_identity(self):
        result = support_planner.plan(self.map, (.05, .05, 0.0), (.05, .05, .11),
                                      traversability_map=self.good)
        self.assertEqual(result['path'][0][3], 'low')
        self.assertEqual(result['path'][-1][3], 'high')
        self.assertEqual(result['traversability']['view_id'], self.good['view_id'])
        self.assertEqual(result['traversability']['content_sha256'],
                         self.good['content_sha256'])

    def test_support_planner_refuses_static_unknown_goal(self):
        obs = observation([cell('low', 0, 0, 0.0)])
        view = map_v1.compile_view(self.map, obs, PROFILE, POLICY,
                                   scenario='x86_sim_fixture', now=1000.0)
        with self.assertRaises(support_planner.PlannerError) as raised:
            support_planner.plan(self.map, (.05, .05, 0.0), (.05, .05, .11),
                                 traversability_map=view)
        self.assertEqual(raised.exception.code, 'E_TRAV_VIEW_BLOCKED')

    def test_support_planner_refuses_map_mismatch(self):
        other = copy.deepcopy(self.map)
        other['map_version'] = 2
        obs = copy.deepcopy(self.good_obs)
        obs.update(map_version=2)
        view = map_v1.compile_view(other, obs, PROFILE, POLICY,
                                   scenario='x86_sim_fixture', now=1000.0)
        with self.assertRaises(support_planner.PlannerError) as raised:
            support_planner.plan(self.map, (.05, .05, 0.0), (.05, .05, .11),
                                 traversability_map=view)
        self.assertEqual(raised.exception.code, 'E_TRAV_MAP_MISMATCH')

    def test_pct_planner_consumes_view_and_rejects_unknown_goal(self):
        pct_map = {
            'schema_version': 3, 'map_id': 'pct_trav', 'map_version': 1,
            'frame': 'map', 'resolution': 1.0, 'origin': [0, 0, 0],
            'extent': {'width': 1, 'height': 1}, 'kind': 'support_map',
            'cell_states': ['free', 'occupied', 'unknown'],
            'unknown_policy': 'unknown_not_traversable',
            'multiple_surfaces_per_xy': True,
            'surfaces': [
                {'surface_id': 'low', 'z_reference': 0.0, 'thickness_m': .02,
                 'representation': 'elevation_grid', 'data_uri': 'low://pct',
                 'traversability': 'supported', 'clearance_min_m': .05,
                 'footprint': {'min_x': 0, 'max_x': 1, 'min_y': 0, 'max_y': 1},
                 'edges': [{'to': 'high', 'kind': 'step', 'max_step_height_m': .12,
                            'bidirectional': True}]},
                {'surface_id': 'high', 'z_reference': .11, 'thickness_m': .02,
                 'representation': 'elevation_grid', 'data_uri': 'high://pct',
                 'traversability': 'supported', 'clearance_min_m': .05,
                 'footprint': {'min_x': 0, 'max_x': 1, 'min_y': 0, 'max_y': 1},
                 'edges': [{'to': 'low', 'kind': 'step', 'max_step_height_m': .12,
                            'bidirectional': True}]}],
            'obstacles': [], 'source': {'uri': 'fixture://pct_trav', 'sha256': 'b' * 64},
        }
        obs = {'observation_id': 'obs-pct', 'source': 'fixture', 'frame': 'map',
               'map_id': 'pct_trav', 'map_version': 1, 'stamp': 999.0,
               'unknown_policy': 'keep_unknown', 'validity': {'max_age_s': 10.0},
               'cells': [cell('low', 0, 0, 0.0, step_height_m=.11),
                         cell('high', 0, 0, .11, step_height_m=.11)]}
        view = map_v1.compile_view(pct_map, obs, PROFILE, POLICY,
                                   scenario='x86_sim_fixture', now=1000.0)
        result = pct_planner.plan(pct_map, (.5, .5, 0.0), (.5, .5, .11),
                                  traversability_map=view)
        self.assertEqual(result['backend'], 'pct')
        self.assertEqual(result['traversability']['view_id'], view['view_id'])
        blocked = copy.deepcopy(obs)
        blocked['cells'] = [cell('low', 0, 0, 0.0)]
        view2 = map_v1.compile_view(pct_map, blocked, PROFILE, POLICY,
                                    scenario='x86_sim_fixture', now=1000.0)
        with self.assertRaises(pct_planner.PlannerError) as raised:
            pct_planner.plan(pct_map, (.5, .5, 0.0), (.5, .5, .11),
                             traversability_map=view2)
        self.assertEqual(raised.exception.code, 'E_TRAV_VIEW_BLOCKED')

    def test_route_contract_binds_view_identity(self):
        result = support_planner.plan(self.map, (.05, .05, 0.0), (.05, .05, .11),
                                      traversability_map=self.good)
        identity = {'request_id': 'r1', 'mission_id': 'm1', 'task_id': 't1',
                    'session_id': 's1', 'sender': '/test', 'robot_id': 'lite3',
                    'capability_version': map_v1.digest_bytes(PROFILE.read_bytes()),
                    'map_id': 'trav_map', 'map_version': 1, 'goal_seq': 1,
                    'execution_generation': 1, 'created_at': 1.0,
                    'reference_type': 'path'}
        route = route_contract.support_reference(result, self.map, identity)
        route_contract.validate_reference_route(route)
        self.assertEqual(route['traversability']['view_id'], self.good['view_id'])
        bad = copy.deepcopy(route)
        bad['traversability']['content_sha256'] = '0' * 64
        with self.assertRaises(route_contract.RouteError):
            route_contract.validate_reference_route(bad)


class LocalViewTests(unittest.TestCase):
    def flat_view(self, block_cells=False):
        from fixtures import flat
        mapping = flat()
        cells = []
        res = mapping['resolution']
        fp = mapping['surfaces'][0]['footprint']
        for ix in range(int(math.floor(fp['min_x'] / res)), int(math.ceil(fp['max_x'] / res))):
            for iy in range(int(math.floor(fp['min_y'] / res)), int(math.ceil(fp['max_y'] / res))):
                if block_cells and ix == int(round(1.0 / res)) and iy == 0:
                    continue
                cells.append(cell(mapping['surfaces'][0]['surface_id'], ix, iy, 0.0))
        obs = {'observation_id': 'obs-local', 'source': 'fixture', 'frame': 'map',
               'map_id': mapping['map_id'], 'map_version': mapping['map_version'],
               'stamp': 999.0, 'unknown_policy': 'keep_unknown',
               'validity': {'max_age_s': 10.0}, 'cells': cells}
        return mapping, map_v1.compile_view(mapping, obs, PROFILE, POLICY,
                                            scenario='x86_sim_fixture', now=1000.0)

    def test_local_native_consumes_view_and_rejects_blocked_goal(self):
        mapping, view = self.flat_view()
        result = native.plan(mapping, (0.0, 0.0, 0.0), (1.0, 0.0, 0.0),
                             traversability_map=view)
        self.assertTrue(result['ok'])
        self.assertEqual(result['traversability']['view_id'], view['view_id'])
        with self.assertRaises(native.LocalError) as raised:
            native.plan(mapping, (0.0, 0.0, 0.0), (1.0, 0.0, 0.0),
                        config=native.Config(max_speed_mps=0.7),
                        traversability_map=view)
        self.assertEqual(raised.exception.code, 'E_TRAV_BRAKE_BOUNDARY')
        self.assertIsNone(scan_bridge.runtime_speed_error(view, 0.4))
        self.assertEqual(scan_bridge.runtime_speed_error(view, 0.7),
                         'E_TRAV_BRAKE_BOUNDARY')
        class BlockedEdges:
            def edge_passable(self, *args):
                return False
        self.assertFalse(native.view_edge_ok(
            BlockedEdges(), .1, 'low', (.05, .05, 0.0), 'high', (.15, .05, .11)))
        self.assertTrue(native.view_edge_ok(
            None, .1, 'low', (.05, .05, 0.0), 'high', (.15, .05, .11)))
        mapping2, blocked = self.flat_view(block_cells=True)
        with self.assertRaises(native.LocalError) as raised:
            native.plan(mapping2, (0.0, 0.0, 0.0), (1.0, 0.0, 0.0),
                        traversability_map=blocked)
        self.assertEqual(raised.exception.code, 'E_TRAV_VIEW_BLOCKED')

    def test_overlapping_layers_do_not_mask_rle_hole(self):
        mapping = two_layer_map()
        obs = observation([cell('low', 0, 0, 0.0, step_height_m=.11),
                           cell('high', 0, 0, .11, step_height_m=.11)],
                          validity={'max_age_s': 1000.0})
        view = map_v1.compile_view(mapping, obs, PROFILE, POLICY,
                                   scenario='x86_sim_fixture', now=1000.0)
        hole = copy.deepcopy(view)
        for layer in hole['layers']:
            if layer['surface_id'] == 'low':
                layer['cells'] = []
        index = map_v1.ViewIndex(hole, validate=False)
        self.assertFalse(map_v1.sweep_point_open(
            hole, index, (.05, .05, 0.0), .1, 0.0, sid='low'))

    def test_local_route_execution_requires_bound_view(self):
        mapping = two_layer_map()
        obs = observation([cell('low', 0, 0, 0.0, step_height_m=.11),
                           cell('high', 0, 0, .11, step_height_m=.11)],
                          validity={'max_age_s': 1000.0})
        view = map_v1.compile_view(mapping, obs, PROFILE, POLICY,
                                   scenario='x86_sim_fixture', now=1000.0)
        route = route_contract.support_reference(
            support_planner.plan(mapping, (.05, .05, 0.0), (.05, .05, .11),
                                 traversability_map=view),
            mapping,
            {'request_id': 'r1', 'mission_id': 'm1', 'task_id': 't1',
             'session_id': 's1', 'sender': '/test', 'robot_id': 'lite3',
             'capability_version': view['capability']['capability_version'],
             'map_id': 'trav_map', 'map_version': 1, 'goal_seq': 1,
             'execution_generation': 1, 'created_at': 1.0,
             'reference_type': 'path'})
        route.update(validity={'valid_from': 0.0, 'valid_until': 2000.0})
        shared = {'map': mapping, 'map_version': 1, 'generation': 0, 'goal': None,
                  'mission_id': 0, 'path_revision': 0, 'waypoint_index': 0,
                  'exec_gen': 0, 'revoked_mission': -1, 'reference': None,
                  'last_error': 'ok', 'route_execution': True,
                  'route_capability': route['capability'],
                  'traversability_view': view, 'require_traversability_view': True}
        config = native.Config(max_step_m=.12, max_slope_deg=15.0)
        accepted = route_execution.accept_route(
            shared, route, 1000.5, lambda shared, xyz, meta=None: shared.update(goal=xyz) or True,
            config)
        self.assertTrue(accepted, shared.get('reference_error'))
        missing = copy.deepcopy(route)
        missing.pop('traversability')
        shared.update(reference=None, reference_error=None)
        self.assertFalse(route_execution.accept_route(
            shared, missing, 1000.5, lambda s, xyz, meta=None: True, config))
        self.assertEqual(shared['reference_error'], 'E_TRAV_VIEW_MISSING')
        bad = copy.deepcopy(route)
        bad['traversability']['content_sha256'] = '0' * 64
        self.assertFalse(route_execution.accept_route(
            shared, bad, 1000.5, lambda s, xyz, meta=None: True, config))
        self.assertEqual(shared['reference_error'], 'E_TRAV_DIGEST')
        # Live terrain gate: missing live evidence holds, fresh evidence admits,
        # then a stale evaluation revokes the active route and latches stop.
        shared['require_live_terrain'] = True
        shared.update(active_route=None, reference=None, reference_error=None,
                      route_execution=True)
        self.assertFalse(route_execution.accept_route(
            shared, route, 1000.5, lambda s, xyz, meta=None: True, config))
        self.assertEqual(shared['reference_error'], 'E_TRAV_LIVE_MISSING')
        live_obs = {'observation_id': 'live1', 'source': 'fixture', 'frame': 'map',
                    'map_id': 'trav_map', 'map_version': 1, 'stamp': 1000.0,
                    'unknown_policy': 'keep_unknown', 'validity': {'max_age_s': 10.0},
                    'cells': [cell('low', 0, 0, 0.0, step_height_m=.11),
                              cell('high', 0, 0, .11, step_height_m=.11)]}
        evaluation = live_evaluate(view, live_obs, now=1000.5)
        shared['live_evaluation'] = evaluation
        self.assertTrue(route_execution.accept_route(
            shared, route, 1000.5, lambda s, xyz, meta=None: s.update(goal=xyz) or True,
            config), shared.get('reference_error'))
        self.assertEqual(route_execution.check_active_route(shared, 1011.0),
                         'E_TRAV_LIVE_HOLD')
        self.assertTrue(shared['stop_latched'])



    def test_live_snapshot_feed_reuses_geometry_but_fault_still_latches_route(self):
        mapping = two_layer_map()
        obs = observation([cell('low', 0, 0, 0.0, step_height_m=.11),
                           cell('high', 0, 0, .11, step_height_m=.11)],
                          validity={'max_age_s': 1000.0})
        view = map_v1.compile_view(mapping, obs, PROFILE, POLICY,
                                   scenario='x86_sim_fixture', now=1000.0)
        identity = {'request_id': 'r1', 'mission_id': 'm1', 'task_id': 't1',
                    'session_id': 's1', 'sender': '/test', 'robot_id': 'lite3',
                    'capability_version': view['capability']['capability_version'],
                    'map_id': 'trav_map', 'map_version': 1, 'goal_seq': 1,
                    'execution_generation': 1, 'created_at': 1.0,
                    'reference_type': 'path'}
        route = route_contract.support_reference(
            support_planner.plan(mapping, (.05, .05, 0.0), (.05, .05, .11),
                                 traversability_map=view),
            mapping, identity)
        route.update(validity={'valid_from': 0.0, 'valid_until': 2000.0})
        geometry = {'observation_id': 'live-feed', 'source': 'fixture',
                    'frame': 'map', 'map_id': 'trav_map', 'map_version': 1,
                    'unknown_policy': 'keep_unknown',
                    'tf': {'source_frame': 'map', 'target_frame': 'map'},
                    'cells': [cell('low', 0, 0, 0.0, step_height_m=.11),
                              cell('high', 0, 0, .11, step_height_m=.11)]}
        snapshot = live.build_live_snapshot(
            geometry, 'gen-local',
            capability_version=view['capability']['capability_version'],
            snapshot_version=1)
        feed = live.LiveObservationFeed(view)
        feed.on_snapshot(snapshot)
        first = feed.on_heartbeat(live.build_live_heartbeat(
            snapshot, 1000.0, 1, validity={'max_age_s': 10.0}), 1000.5)
        self.assertEqual(first['evaluation']['status'], 'ready')
        config = native.Config(max_step_m=.12, max_slope_deg=15.0)
        shared = {'map': mapping, 'map_version': 1, 'generation': 0, 'goal': None,
                  'mission_id': 0, 'path_revision': 0, 'waypoint_index': 0,
                  'exec_gen': 0, 'revoked_mission': -1, 'reference': None,
                  'last_error': 'ok', 'route_execution': True,
                  'route_capability': route['capability'],
                  'traversability_view': view,
                  'require_traversability_view': True,
                  'require_live_terrain': True,
                  'live_evaluation': first['evaluation'],
                  'live_wall_at': time.monotonic(), 'live_wall_lease': 10.0}
        self.assertTrue(route_execution.accept_route(
            shared, route, 1000.5, lambda s, xyz, meta=None: s.update(goal=xyz) or True,
            config), shared.get('reference_error'))
        self.assertIsNone(route_execution.check_active_route(shared, 1000.6))
        reused = feed.on_heartbeat(live.build_live_heartbeat(
            snapshot, 1000.7, 2, validity={'max_age_s': 10.0}), 1000.7)
        self.assertTrue(reused['reused'])
        shared['live_evaluation'] = reused['evaluation']
        self.assertIsNone(route_execution.check_active_route(shared, 1000.8))
        faulted = feed.on_heartbeat(live.build_live_heartbeat(
            snapshot, 1000.9, 3, validity={'max_age_s': 10.0},
            fault={'packet_lost': True, 'fault_reason': 'packet_gap'}), 1000.9)
        self.assertEqual(faulted['evaluation']['status'], 'hold')
        shared['live_evaluation'] = faulted['evaluation']
        self.assertEqual(route_execution.check_active_route(shared, 1001.0),
                         'E_TRAV_LIVE_HOLD')
        self.assertTrue(shared['stop_latched'])
        self.assertEqual(feed.evaluate_calls, 1)


class L1RegressionIntegrationTests(unittest.TestCase):
    def _redigest(self, view):
        value = copy.deepcopy(view)
        value.pop('view_id', None)
        value.pop('content_sha256', None)
        value.pop('artifact_sha256', None)
        digest = map_v1.digest_value(value)
        view['content_sha256'] = digest
        view['view_id'] = 'tm-' + digest[:16]
        return view

    def test_global_planners_require_directed_reverse_view_edge(self):
        mapping = two_layer_map()
        obs = observation([cell('low', 0, 0, 0.0, step_height_m=.11),
                           cell('high', 0, 0, .11, step_height_m=.11)])
        view = map_v1.compile_view(mapping, obs, PROFILE, POLICY,
                                   scenario='x86_sim_fixture', now=1000.0)
        bad = copy.deepcopy(view)
        for edge in bad['edges']:
            if edge.get('direction') == 'reverse':
                edge.update({'class': 'blocked', 'passable': False,
                             'reason': 'test_reverse_blocked',
                             'constraints': ['test_reverse_blocked']})
        self._redigest(bad)
        with self.assertRaises(support_planner.PlannerError):
            support_planner.plan(mapping, (.05, .05, .11), (.05, .05, 0.0),
                                 traversability_map=bad)
        with self.assertRaises(pct_planner.PlannerError):
            pct_planner.plan(mapping, (.05, .05, .11), (.05, .05, 0.0),
                             traversability_map=bad)

    def test_local_planner_cannot_cross_unknown_column_or_far_edge(self):
        surfaces = [{'surface_id': 'flat', 'z_reference': 0.0, 'data_uri': 'flat://fixture',
                     'footprint': {'min_x': 0.0, 'max_x': 1.0, 'min_y': 0.0, 'max_y': 0.1},
                     'cells': {(ix, 0) for ix in range(10)}, 'edges': []}]
        mapping = rep.build_support_map('trav_line', .1, [0., 0., 0.], surfaces, None,
                                        {'uri': 'fixture://line', 'sha256': 'a' * 64})
        cells = [cell('flat', ix, 0, 0.0, overhead_clearance_m=2.0, support_width_m=1.0)
                 for ix in range(10) if ix != 5]
        obs = {'observation_id': 'obs-line', 'source': 'fixture', 'frame': 'map',
               'map_id': 'trav_line', 'map_version': 1, 'stamp': 999.0,
               'unknown_policy': 'keep_unknown', 'validity': {'max_age_s': 10.0},
               'cells': cells}
        view = map_v1.compile_view(mapping, obs, PROFILE, POLICY,
                                   scenario='x86_sim_fixture', now=1000.0)
        cfg = native.Config(resolution=.1, radius_m=.05, clearance_m=.02,
                            height_m=.2, max_step_m=.2, max_slope_deg=30.0,
                            max_speed_mps=.5, tick_s=.5, horizon_s=4.0,
                            goal_tolerance_m=.05, support_assoc_tol_m=.01)
        with self.assertRaises(native.LocalError):
            native.plan(mapping, (.05, .05, 0.0), (.95, .05, 0.0),
                        now=10.0, config=cfg, traversability_map=view)
        self.assertIsNotNone(scan_bridge.view_path_error(
            view, [(.05, .05, 0.0), (.95, .05, 0.0)], .1))

        class FarEdge:
            edges = {('low', (0, 2), 'high', (1, 2)):
                     {'class': 'passable', 'passable': True}}
            def edge_passable(self, *args):
                return False
        self.assertFalse(native.view_edge_ok(
            FarEdge(), .1, 'low', (0.0, 0.0, 0.0), 'high', (2.0, 2.0, 1.0),
            radius=.05))

    def test_local_planner_rejects_missing_rle_cell_in_sweep(self):
        cells = {(ix, iy) for ix in range(20) for iy in range(20)} - {
            (10, iy) for iy in range(20)}
        mapping = rep.build_support_map(
            'trav_plane', .1, [0., 0., 0.],
            [{'surface_id': 'floor', 'z_reference': 0.0,
              'data_uri': 'floor://fixture',
              'footprint': {'min_x': 0., 'max_x': 2., 'min_y': 0., 'max_y': 2.},
              'cells': cells, 'edges': []}],
            None, {'uri': 'fixture://trav_plane', 'sha256': 'd' * 64})
        obs_cells = [cell('floor', ix, iy, 0.0) for ix, iy in sorted(cells)]
        obs = {'observation_id': 'obs-plane', 'source': 'fixture', 'frame': 'map',
               'map_id': 'trav_plane', 'map_version': 1, 'stamp': 999.0,
               'unknown_policy': 'keep_unknown',
               'validity': {'max_age_s': 100000.0}, 'cells': obs_cells}
        view = map_v1.compile_view(mapping, obs, PROFILE, POLICY,
                                   scenario='x86_sim_fixture', now=1000.0)
        index = map_v1.ViewIndex(view)
        radius = float(view['capability']['limits']['circumscribed_radius_m'])
        straight = [(.55, .85, 0.0, 'floor'), (1.45, .85, 0.0, 'floor')]
        self.assertEqual(scan_bridge.view_path_error(
            view, straight, .1, view_index=index, radius=radius),
            'E_TRAV_VIEW_BLOCKED')
        cfg = native.Config(resolution=.1, radius_m=.05, clearance_m=.02,
                            height_m=.2, max_step_m=.3, max_slope_deg=30.0,
                            max_speed_mps=.4, tick_s=.5, horizon_s=4.0,
                            goal_tolerance_m=.05, support_assoc_tol_m=.01)
        try:
            result = native.plan(mapping, (.55, .85, 0.0), (1.45, .85, 0.0),
                                 now=10.0, config=cfg, traversability_map=view)
        except native.LocalError as error:
            self.assertIn(error.code, ('E_TRAV_VIEW_BLOCKED', 'E_LOCAL_NO_ROUTE'))
        else:
            points = [(p[0], p[1], p[2], 'floor') for p in result['trajectory']]
            self.assertIsNone(scan_bridge.view_path_error(
                view, points, .1, view_index=index, radius=radius))

    def test_scan_view_path_checks_edges_and_actual_speed(self):
        mapping = two_layer_map()
        obs = observation([cell('low', 0, 0, 0.0, step_height_m=.11),
                           cell('high', 0, 0, .11, step_height_m=.11)])
        view = map_v1.compile_view(mapping, obs, PROFILE, POLICY,
                                   scenario='x86_sim_fixture', now=1000.0)
        self.assertIsNone(scan_bridge.view_path_error(
            view, [(.05, .05, 0.0, 'low'), (.05, .05, .11, 'high')], .1))
        bad = copy.deepcopy(view)
        for edge in bad['edges']:
            edge.update({'class': 'blocked', 'passable': False,
                         'reason': 'test_blocked', 'constraints': ['test_blocked']})
        self._redigest(bad)
        self.assertEqual(scan_bridge.view_path_error(
            bad, [(.05, .05, 0.0, 'low'), (.05, .05, .11, 'high')], .1),
            'E_TRAV_VIEW_BLOCKED')
        self.assertEqual(scan_bridge.command_speed_error(view, 1.0, .4),
                         'E_TRAV_BRAKE_BOUNDARY')
        self.assertIsNone(scan_bridge.command_speed_error(view, .4, .4))

    def test_kinematics_rejects_16deg_continuous_plane(self):
        import trajectory_validation as tv
        slope = math.radians(16.0)
        plane = [(0., 0., 0., 0.), (0.4, 0., 0.4 * math.tan(slope), 0.5)]
        codes = [v[0] for v in tv.check_kinematics_limits(plane, .12, 15.0, 1.0)]
        self.assertIn('E_TRAJ_SLOPE', codes)
        self.assertEqual(tv.check_kinematics_limits(plane, .12, 15.0, 1.0,
                                                   step_indices={1}), [])

class TrajectoryLimitTests(unittest.TestCase):
    def test_kinematics_limits_use_view_resolved_values(self):
        import trajectory_validation as tv
        ok = [(0., 0., 0., 0.), (0.1, 0., 0.02, 0.5)]
        self.assertEqual(tv.check_kinematics_limits(ok, .12, 15.0, 1.0), [])
        step = [(0., 0., 0., 0.), (0., 0., .13, 0.5)]
        self.assertIn('E_TRAJ_STEP',
                      [v[0] for v in tv.check_kinematics_limits(step, .12, 15.0, 1.0)])
        stair = [(0., 0., 0., 0.), (0.1, 0., .11, 0.5)]
        self.assertEqual(tv.check_kinematics_limits(stair, .12, 15.0, 1.0), [])
        steep = [(0., 0., 0., 0.), (0.1, 0., 0.03, 0.5)]
        self.assertIn('E_TRAJ_SLOPE',
                      [v[0] for v in tv.check_kinematics_limits(steep, .12, 15.0, 1.0)])
        fast = [(0., 0., 0., 0.), (0.2, 0., 0., 0.01), (0.4, 0., 0., 0.1)]
        self.assertIn('E_TRAJ_DECEL',
                      [v[0] for v in tv.check_kinematics_limits(fast, .12, 15.0, 1.0)])


class ScanBridgeStrictTests(unittest.TestCase):
    def test_no_straight_line_fallback_without_global_path(self):
        self.assertEqual(scan_bridge.reference_points([], (0., 0., 0.), (2., 0., 0.)), [])
        self.assertEqual(scan_bridge.reference_points(
            [(0., 0., 0.)], (0., 0., 0.), (2., 0., 0.)), [])

    def test_reference_is_clipped_stored_global_path(self):
        path = [(0., 0., 0.), (1., 0., 0.), (2., 0., 0.), (3., 0., 0.)]
        points = scan_bridge.reference_points(path, (.9, 0., 0.), (2.1, 0., 0.))
        self.assertEqual(points[0], (.9, 0., 0.))
        self.assertEqual(points[-1], (2.1, 0., 0.))
        self.assertNotIn((3., 0., 0.), points)
        self.assertTrue(all(p != (2.5, 0., 0.) for p in points))

    def test_commands_stop_when_route_missing(self):
        self.assertEqual(scan_bridge.command_velocity(.4, .1, 0., False, True,
                                                      route_ok=False), (0., 0.))
        self.assertEqual(scan_bridge.command_velocity(.4, .1, 0., False, True,
                                                      route_ok=True), (.4, .1))

    def test_same_z_layers_do_not_depend_on_surface_name(self):
        mapping = two_layer_map()
        # step10 and upper_floor share z=1.1; point lies only on upper_floor.
        mapping['surfaces'][1]['surface_id'] = 'step10'
        mapping['surfaces'][1]['z_reference'] = 1.1
        mapping['surfaces'][1]['cells'] = {'encoding': 'rle', 'runs': []}
        mapping['surfaces'][0]['edges'] = [{'to': 'step10', 'kind': 'step',
                                            'max_step_height_m': .11,
                                            'bidirectional': True}]
        mapping['surfaces'].append({
            'surface_id': 'upper_floor', 'z_reference': 1.1,
            'traversability': 'supported',
            'footprint': {'min_x': .1, 'max_x': .2, 'min_y': 0., 'max_y': .1},
            'cells': {'encoding': 'rle', 'runs': [[0, 1, 1]]}, 'edges': []})
        obs = observation([cell('low', 0, 0, 0.0),
                           cell('low', 1, 0, 0.0),
                           cell('upper_floor', 1, 0, 1.1)])
        obs['map_id'] = mapping['map_id']
        view = map_v1.compile_view(mapping, obs, PROFILE, POLICY,
                                   scenario='x86_sim_fixture', now=1000.0)
        self.assertTrue(map_v1.verify_path_points(view, [(.15, .05, 1.1)], .1))
        self.assertIsNone(scan_bridge.view_path_error(view, [(.15, .05, 1.1)], .1))

    def test_bridge_view_and_live_helpers_fail_closed(self):
        mapping = two_layer_map()
        obs = observation([cell('low', 0, 0, 0.0, step_height_m=.11),
                           cell('high', 0, 0, .11, step_height_m=.11)])
        view = map_v1.compile_view(mapping, obs, PROFILE, POLICY,
                                   scenario='x86_sim_fixture', now=1000.0)
        self.assertIsNone(scan_bridge.view_path_error(
            view, [(.05, .05, 0.0), (.05, .05, .11)], .1))
        self.assertEqual(scan_bridge.view_path_error(
            view, [(.15, .05, 0.0)], .1), 'E_TRAV_VIEW_BLOCKED')
        live_ok = evaluate_live(view, obs, now=1000.0)
        self.assertIsNone(scan_bridge.live_path_error(
            view, live_ok, [(.05, .05, 0.0), (.05, .05, .11)], .1))
        held = dict(live_ok, status='hold', reason='observation_expired')
        self.assertEqual(scan_bridge.live_path_error(
            view, held, [(.05, .05, 0.0)], .1), 'E_TRAV_LIVE_HOLD')
        self.assertIsNotNone(scan_bridge.live_path_error(
            view, live_ok, [(.15, .05, 0.0)], .1))

    def test_bspline_helpers_sample_curved_and_active_window(self):
        # Pure helper sanity used by the mock-ROS contract tests.
        self.assertEqual(scan_bridge.sample_bspline_xyz(types.SimpleNamespace(
            order=1, pos_pts=[], knots=[])), [])
        pts = scan_bridge.sample_bspline_xyz(types.SimpleNamespace(
            order=1,
            pos_pts=[types.SimpleNamespace(x=0., y=0., z=0.),
                     types.SimpleNamespace(x=1., y=0., z=0.)],
            knots=[0., 0., 1., 1.]), samples=5)
        self.assertEqual(len(pts), 5)
        self.assertAlmostEqual(pts[0][0], 0.0)
        self.assertAlmostEqual(pts[-1][0], 1.0)
        self.assertAlmostEqual(scan_bridge.bspline_duration(types.SimpleNamespace(
            order=1, pos_pts=types.SimpleNamespace(), knots=[])), 0.0)
        # Declared order must match the knot vector (cubic knots + order=1 invalid).
        bad = types.SimpleNamespace(
            order=1,
            pos_pts=[types.SimpleNamespace(x=0., y=0., z=0.),
                     types.SimpleNamespace(x=1., y=0., z=0.),
                     types.SimpleNamespace(x=2., y=0., z=0.)],
            knots=[0., 0., 0., 1., 1., 1.])
        self.assertEqual(scan_bridge.sample_bspline_xyz(bad, samples=5), [])
        self.assertEqual(scan_bridge.bspline_duration(bad), 0.0)

    def test_static_unknown_stays_locked_under_fresh_live_passable(self):
        mapping = two_layer_map()
        obs = observation([cell('low', 0, 0, 0.0, step_height_m=.11),
                           cell('high', 0, 0, .11, step_height_m=.11)])
        view = map_v1.compile_view(mapping, obs, PROFILE, POLICY,
                                   scenario='x86_sim_fixture', now=1000.0)
        fresh = observation([cell('low', 0, 0, 0.0, step_height_m=.11),
                             cell('high', 0, 0, .11, step_height_m=.11)])
        fresh['stamp'] = 999.0
        live = evaluate_live(view, fresh, now=1000.0)
        self.assertEqual(live['status'], 'ready')
        self.assertTrue(live_route_check(view, live, [('low', 0, 0)])['ok'])
        blocked = copy.deepcopy(fresh)
        blocked['cells'][1]['unknown'] = True
        live_blocked = evaluate_live(view, blocked, now=1000.0)
        self.assertFalse(live_blocked['cells'][('high', 0, 0)]['passable'])
        self.assertEqual(live_blocked['cells'][('high', 0, 0)]['transition'],
                         'live_unknown')


if __name__ == '__main__':
    unittest.main()
