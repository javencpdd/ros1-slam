"""End-to-end static view consumption by global/local planners and SCAN bridge."""
import copy
import math
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / 'navigation/algorithms/common/geometry'))
sys.path.insert(0, str(ROOT / 'navigation/algorithms/planning/global/spatial/support'))
sys.path.insert(0, str(ROOT / 'navigation/algorithms/planning/global/spatial/pct'))
sys.path.insert(0, str(ROOT / 'navigation/algorithms/planning/local/spatial/local_native'))
sys.path.insert(0, str(ROOT / 'navigation/algorithms/planning/local/spatial/scan/scripts'))
sys.path.insert(0, str(ROOT / 'navigation/algorithms/common/local_motion'))
sys.path.insert(0, str(ROOT / 'navigation/algorithms/common/trajectory_validation'))
sys.path.insert(0, str(ROOT / 'navigation/robots/capability'))
sys.path.insert(0, str(ROOT / 'navigation/platform/nav_platform/src'))

from navigation_traversability import map_v1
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


def observation(cells):
    return {'observation_id': 'obs-plan', 'source': 'fixture', 'frame': 'map',
            'map_id': 'trav_map', 'map_version': 1, 'stamp': 999.0,
            'unknown_policy': 'keep_unknown', 'validity': {'max_age_s': 10.0},
            'cells': cells}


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

    def test_local_route_execution_requires_bound_view(self):
        mapping = two_layer_map()
        obs = observation([cell('low', 0, 0, 0.0, step_height_m=.11),
                           cell('high', 0, 0, .11, step_height_m=.11)])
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
        route.update(validity={'valid_from': 0.0, 'valid_until': 100.0})
        shared = {'map': mapping, 'map_version': 1, 'generation': 0, 'goal': None,
                  'mission_id': 0, 'path_revision': 0, 'waypoint_index': 0,
                  'exec_gen': 0, 'revoked_mission': -1, 'reference': None,
                  'last_error': 'ok', 'route_execution': True,
                  'route_capability': route['capability'],
                  'traversability_view': view, 'require_traversability_view': True}
        config = native.Config(max_step_m=.12, max_slope_deg=15.0)
        accepted = route_execution.accept_route(
            shared, route, 50.0, lambda shared, xyz, meta=None: shared.update(goal=xyz) or True,
            config)
        self.assertTrue(accepted, shared.get('reference_error'))
        missing = copy.deepcopy(route)
        missing.pop('traversability')
        shared.update(reference=None, reference_error=None)
        self.assertFalse(route_execution.accept_route(
            shared, missing, 50.0, lambda s, xyz, meta=None: True, config))
        self.assertEqual(shared['reference_error'], 'E_TRAV_VIEW_MISSING')
        bad = copy.deepcopy(route)
        bad['traversability']['content_sha256'] = '0' * 64
        self.assertFalse(route_execution.accept_route(
            shared, bad, 50.0, lambda s, xyz, meta=None: True, config))
        self.assertEqual(shared['reference_error'], 'E_TRAV_DIGEST')
        # Live terrain gate: missing live evidence holds, fresh evidence admits,
        # then a stale evaluation revokes the active route and latches stop.
        shared['require_live_terrain'] = True
        shared.update(active_route=None, reference=None, reference_error=None,
                      route_execution=True)
        self.assertFalse(route_execution.accept_route(
            shared, route, 50.0, lambda s, xyz, meta=None: True, config))
        self.assertEqual(shared['reference_error'], 'E_TRAV_LIVE_MISSING')
        live_obs = {'observation_id': 'live1', 'source': 'fixture', 'frame': 'map',
                    'map_id': 'trav_map', 'map_version': 1, 'stamp': 49.0,
                    'unknown_policy': 'keep_unknown', 'validity': {'max_age_s': 10.0},
                    'cells': [cell('low', 0, 0, 0.0, step_height_m=.11),
                              cell('high', 0, 0, .11, step_height_m=.11)]}
        evaluation = live_evaluate(view, live_obs, now=50.0)
        shared['live_evaluation'] = evaluation
        self.assertTrue(route_execution.accept_route(
            shared, route, 50.0, lambda s, xyz, meta=None: s.update(goal=xyz) or True,
            config), shared.get('reference_error'))
        stale = dict(evaluation, status='hold', reason='observation_expired')
        shared['live_evaluation'] = stale
        self.assertEqual(route_execution.check_active_route(shared, 50.0),
                         'E_TRAV_LIVE_HOLD')
        self.assertTrue(shared['stop_latched'])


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
