"""Owned offline tests. Synthetic observations test checks, never prove Gazebo."""
import copy
import importlib.util
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import xml.etree.ElementTree as ET
import yaml

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import scene
import validation
import support_planner
import local_native
sys.path.insert(0, str(scene.PLATFORM / 'framework' / 'nodes'))
sys.path.insert(0, str(scene.PLATFORM / 'framework'))
sys.path.insert(0, str(scene.PLATFORM / 'src'))
sys.path.insert(0, str(scene.ROOT / 'navigation' / 'maps' / 'nav_maps'))
sys.path.insert(0, str(scene.ROOT / 'navigation' / 'interfaces'))
from nav_platform.runtime.app_trace import Trace, prepare_logs

spec = importlib.util.spec_from_file_location('scene_cli', scene.ROOT / 'scripts/sim/two_floor_nav.py')
cli = importlib.util.module_from_spec(spec); spec.loader.exec_module(cli)


def synthetic(case='upstairs'):
    """Dense command-consistent synthetic control, clearly not engine evidence."""
    m = scene.scene_map(); task = scene.task(case)
    start, goal = (task[k]['xyz'] for k in ('start', 'goal'))
    trace = Trace({'backend': 'gazebo', 'execution_mode': 'simulation', 'model_name': 'app_carrier',
                   'map_sha256': __import__('hashlib').sha256(scene.json_bytes(m)).hexdigest()})
    trace.record('global_status', {'ok': True, 'reason': 'arrived'}, 0, 0)
    route = support_planner.plan(m, start, goal, robot_radius_m=.35, robot_height_m=.5, min_clearance_m=.55)
    path = [list(v[:3]) for v in route['path']]
    trace.record('global_path', {'points': path, 'frame': 'map', 'stamp': 0}, 0, 0)
    points = [start] + path + [goal]
    steps, at = [], 0.
    for a, b in zip(points, points[1:]):
        count = max(1, math.ceil(math.dist(a, b) / .005))
        velocity = [(b[i] - a[i]) / (count * .02) for i in range(3)]
        for j in range(count):
            p = [a[i] + (b[i] - a[i]) * j / count for i in range(3)]
            steps.append((at, p, velocity)); at += .02
    for i in range(20):
        steps.append((at, goal, [0, 0, 0])); at += .02
    control = [path[0], path[len(path) // 3], path[(2 * len(path)) // 3], path[-1]]
    local_payload = {
        'trajectory_kind': 'actual_bspline',
        'trajectory': [list(p) + [0.1 * i] for i, p in enumerate(path)],
        'reference_path': path,
        'route_id': 'route-synthetic',
        'identity': {
            'request_id': 'synthetic-1', 'task_id': 'synthetic-task',
            'map_id': m['map_id'], 'map_version': m['map_version'],
            'goal_seq': 1, 'capability_version': 'synthetic-capability'},
        'traj_id': 1, 'order': 3, 'start_time': 0.0,
        'duration': max(0.1, 0.1 * (len(path) - 1)),
        'control_points': control,
        'knots': [0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0],
        'tracking_error_m': 0.0, 'tracking_error_limit_m': 0.35,
        'safety_gate_reason': 'arrived',
    }
    trace.record('local_trajectory', local_payload, 0, 0)
    trace.record('local_status', {'ok': True, 'reason': 'arrived'}, at, at)
    for at, p, velocity in steps:
        trace.record('pose', {'xyz': list(p), 'frame': 'map', 'stamp': at}, at, at)
        trace.record('gazebo_model', {'present': True, 'model': 'app_carrier', 'xyz': [p[0], p[1], p[2] + .3]}, at, at)
        trace.record('command', {'linear': list(velocity), 'angular': [0, 0, 0]}, at, at)
    return trace.snapshot(), {'ok': True, 'checks': {'assembly_ready': True}}


def synthetic_mission(route_identity=False):
    """Compact four-leg control for strict mission/route ordering checks."""
    m = scene.scene_map(); sha = __import__('hashlib').sha256(scene.json_bytes(m)).hexdigest()
    start = [-5.1, 1.1, 1.100754]
    positions = [
        [-7.1, 1.1, 1.100754],
        [-7.1, -3.9, 1.100754],
        [-4.7, -3.9, 1.100754],
        [-4.7, 1.1, 1.100754],
    ]
    goals = [{'xyz': xyz, 'yaw': 0.0,
              'tolerance': {'position_m': .2, 'yaw_rad': .2}} for xyz in positions]
    task = {
        'schema_version': 1, 'task_id': 'synthetic-four-goal',
        'map': {'map_id': m['map_id'], 'map_version': m['map_version']},
        'frame': 'map', 'start': {'xyz': start, 'yaw': 0.0},
        'goals': goals, 'goal': goals[-1],
    }
    trace = Trace({'backend': 'gazebo', 'execution_mode': 'simulation',
                   'model_name': 'app_carrier', 'map_id': m['map_id'],
                   'map_sha256': sha})
    steps, at = [], 0.0
    route_start = start
    for index, goal in enumerate(positions, 1):
        planned = support_planner.plan(
            m, route_start, goal, robot_radius_m=.35, robot_height_m=.5,
            min_clearance_m=.55)
        path = [list(point[:3]) for point in planned['path']]
        if route_identity:
            trace.record('local_route', {
                'route_id': 'synthetic-%d' % index,
                'identity': {'goal_seq': index},
                'map': {'map_id': m['map_id'], 'map_version': m['map_version']},
                'frame': 'map',
                'validity': {'valid_from': at, 'valid_until': at + 100.0},
                'path': [{'xyz': list(point[:3]), 'surface_id': point[3]}
                         for point in planned['path']],
            }, at, at)
        trace.record('global_path', {'points': copy.deepcopy(path), 'frame': 'map',
                                     'stamp': at}, at, at)
        trace.record('global_status', {'ok': True, 'reason': None, 'goal': goal,
                                      'route_id': 'synthetic-%d' % index}, at, at)
        trace.record('local_trajectory', {
            'trajectory': [list(point) + [.1 * i] for i, point in enumerate(path)],
            'reason': 'tracking', 'created_at': at, 'valid_until': at + 100.0,
            'map_id': m['map_id'], 'map_version': m['map_version']}, at, at)
        points = path + ([goal] if math.dist(path[-1], goal) > 1e-9 else [])
        for a, b in zip(points, points[1:]):
            count = max(1, math.ceil(math.dist(a, b) / .08))
            velocity = [(b[i] - a[i]) / (count * .02) for i in range(3)]
            for j in range(count):
                point = [a[i] + (b[i] - a[i]) * j / count for i in range(3)]
                if j == 0 and at == 0.0:
                    point = list(a)
                steps.append((at, point, velocity)); at += .02
        for _ in range(4):
            steps.append((at, list(goal), [0.0, 0.0, 0.0])); at += .02
        route_start = goal
    trace.record('local_status', {'ok': True, 'reason': 'arrived'}, at, at)
    for at, point, velocity in steps:
        trace.record('pose', {'xyz': list(point), 'frame': 'map', 'stamp': at}, at, at)
        trace.record('gazebo_model', {'present': True, 'model': 'app_carrier',
                                      'xyz': [point[0], point[1], point[2] + .3]}, at, at)
        trace.record('command', {'linear': list(velocity), 'angular': [0, 0, 0]}, at, at)
    relative_map = (scene.HERE / 'maps/open.json').relative_to(scene.ROOT).as_posix()
    app_result = {
        'ok': True, 'checks': {'assembly_ready': True},
        'map': {'id': m['map_id'], 'version': m['map_version'],
                'path': '/opt/ros1-slam/' + relative_map, 'sha256': sha},
        'task_resolved': {'map': {'map_id': m['map_id'],
                                  'map_version': m['map_version']}},
        'mission_progress': {
            'total': len(goals), 'reached_indices': list(range(1, len(goals) + 1)),
            'bt_status': {'goal_index': len(goals), 'goals_total': len(goals),
                          'outcome': 'reached', 'outcome_seq': len(goals),
                          'current_seq': len(goals), 'queue_depth': 0,
                          'leg_active': False}},
    }
    return trace.snapshot(), task, app_result


class SceneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.good, cls.good_result = synthetic()

    def test_committed_artifacts_and_private_registry(self):
        self.assertEqual(scene.check_artifacts(), [])
        from nav_maps import registry as map_registry  # noqa: F401  (public module reachable)
        with tempfile.TemporaryDirectory(prefix='two-floor-no-site-registry-') as t:
            with mock.patch.dict(os.environ, {'NAV_MAP_REGISTRY_PATH':
                                              str(Path(t) / 'missing-registry.json')}):
                for case in scene.CASES:
                    result = cli.plan_case(case)
                    self.assertTrue(result['ok'])

    def test_runtime_fixture_and_transition_config(self):
        graph = yaml.safe_load((scene.HERE / 'graphs/navigation_bt.yaml').read_text())
        instances = {item['id']: item for item in graph['instances']}
        self.assertEqual(instances['bt']['component'], 'nav.fw.bt_console')
        self.assertEqual(instances['carrier']['params']['snap_m'], .12)
        self.assertNotIn('path_goal', instances)
        local = yaml.safe_load(scene.artifact_bytes()['configs/local.yaml'].decode())
        self.assertTrue(local['experimental_config']['contact_projection_enabled'])
        self.assertTrue(local['sim_contact_egress'])
        self.assertFalse((scene.HERE / 'graphs/navigation.yaml').exists())
        for case in scene.CASES:
            app = yaml.safe_load((scene.HERE / ('apps/' + case + '_bt.yaml')).read_text())
            self.assertEqual(app['graph'], scene.RELATIVE + '/graphs/navigation_bt.yaml')
            self.assertEqual(app['goal_topic'], '/nav/bt/goal')
            self.assertTrue(app['layer1_fixture_inputs'], case)
            self.assertFalse((scene.HERE / ('apps/' + case + '.yaml')).exists())

    def test_generated_map_constraints_and_local_route_identity(self):
        trace, task, app_result = synthetic_mission(route_identity=True)
        result = validation.validate_trace(
            trace, 'upstairs', app_result, task=task, custom=True, route_identity=True)
        self.assertEqual(result['local_route_bindings'], 4)
        self.assertGreaterEqual(result['generated_map_constraints']['support_samples'],
                                result['pose_samples'] + result['gazebo_samples'])
        self.assertGreater(result['generated_map_constraints']['obstacle_segments'], 0)
        missing = copy.deepcopy(trace)
        missing['events'] = [event for event in missing['events']
                             if event['kind'] != 'local_route']
        with self.assertRaisesRegex(validation.ValidationError,
                                    'local routes do not cover ordered mission goals'):
            validation.validate_trace(missing, 'upstairs', app_result, task=task,
                                      custom=True, route_identity=True)
        wrong_route = copy.deepcopy(trace)
        route = next(event for event in wrong_route['events']
                     if event['kind'] == 'local_route')
        for point in route['payload']['path']:
            point['xyz'][0] += 1.0
        with self.assertRaisesRegex(validation.ValidationError, 'left its bound route'):
            validation.validate_trace(wrong_route, 'upstairs', app_result, task=task,
                                      custom=True, route_identity=True)
        with self.assertRaisesRegex(validation.ValidationError, 'support/unknown'):
            validation.validate_generated_map_constraints(
                scene.scene_map(), [('unknown-cell', [[50., 50., scene.UPPER_Z]])])
        cabinet = next(box for box in scene.scene_map()['obstacles']
                       if box['obstacle_id'] == 'ground_cabinet')
        center = [(cabinet['min'][0] + cabinet['max'][0]) / 2,
                  (cabinet['min'][1] + cabinet['max'][1]) / 2, 0.0]
        with self.assertRaisesRegex(validation.ValidationError, 'obstacle intersects'):
            validation.validate_generated_map_constraints(
                scene.scene_map(), [('inside-obstacle', [center, center])])

    def test_output_geometry_matches_xml_collision_and_visual(self):
        tree = ET.fromstring(scene.world_xml())
        self.assertFalse(tree.findall('.//include'))
        links = {v.get('name'): v for v in tree.findall('.//link')}
        for value in scene.geometry()['boxes']:
            link = links[value['name']]
            center = list(map(float, link.findtext('pose').split()[:3]))
            for tag in ('collision', 'visual'):
                size = list(map(float, link.findtext(tag + '/geometry/box/size').split()))
                self.assertEqual([round(center[i] - size[i] / 2, 6) for i in range(3)], value['min'])
                self.assertEqual([round(center[i] + size[i] / 2, 6) for i in range(3)], value['max'])

    def test_support_cells_are_real_tops_and_exclude_covered_ground(self):
        m = scene.scene_map(); boxes = {b['name']: b for b in scene.geometry()['boxes']}
        for support in m['surfaces']:
            physical = boxes[support['surface_id']]
            self.assertEqual(support['z_reference'], physical['max'][2])
            for i, j in scene.support_map.surface_cells(support):
                x, y = (i + .5) * scene.RESOLUTION, (j + .5) * scene.RESOLUTION
                self.assertLessEqual(physical['min'][0], x); self.assertLess(x, physical['max'][0])
                self.assertLessEqual(physical['min'][1], y); self.assertLess(y, physical['max'][1])
                if support['surface_id'] == 'ground_floor':
                    self.assertFalse(-4 <= x < 4 and 0 <= y < 2)
        self.assertEqual(m['schema_version'], 3)
        self.assertTrue(m['multiple_surfaces_per_xy'])

    def test_global_same_xy_different_floors_uses_every_step(self):
        m = scene.scene_map()
        route = support_planner.plan(m, [-6, 1, 0], [-6, 1, scene.UPPER_Z], robot_radius_m=.35, robot_height_m=.5)
        self.assertEqual({v[2] for v in route['path']}, {round(i * scene.STEP_RISE, 6) for i in range(scene.STEP_COUNT + 1)})
        self.assertGreater(len(route['transitions']), 10)

    def test_local_replanning_up_down_and_around_box(self):
        m = scene.scene_map()
        cfg = local_native.Config(resolution=.4, tick_s=1.2, horizon_s=8.4, validity_s=20,
                                  max_speed_mps=.6, max_step_m=.2, radius_m=.3, height_m=.5,
                                  clearance_m=.05, goal_tolerance_m=.2)
        for case in ('upstairs', 'downstairs', 'upper_detour'):
            task = scene.task(case); pose = task['start']['xyz']; goal = task['goal']['xyz']
            for n in range(70):
                result = local_native.plan(m, pose, goal, config=cfg, now=n * cfg.tick_s)
                self.assertTrue(result['checker']['ok'])
                if result['reason'] == 'arrived':
                    pose = result['trajectory'][-1][:3]; break
                pose = result['trajectory'][1][:3]
            else: self.fail('offline repeated planning did not reach ' + case)
            self.assertLessEqual(math.dist(pose, goal), .2 + 1e-9)

    def test_trace_positive_controls_are_only_synthetic(self):
        result = validation.validate_trace(self.good, 'upstairs', self.good_result)
        self.assertTrue(result['ok']); self.assertEqual(result['four_foot_physics'], 'NOT_TESTED')
        self.assertLessEqual(result['max_global_route_deviation_m'],
                             validation.OBSERVED_ROUTE_CORRIDOR_M)
        self.assertLessEqual(result['max_local_plan_route_deviation_m'],
                             validation.LOCAL_PLAN_ROUTE_CORRIDOR_M)

    def test_repeated_goals_require_a_separate_visit_in_each_leg(self):
        goals = [{'xyz': [x, 0, 0]} for x in (2, 0, 2, 0)]
        paths = [{'wall_monotonic': t} for t in (1, 2, 3, 4)]
        times = [0, 1.9, 2.9, 3.9, 4.9]
        poses = [[x, 0, 0] for x in (0, 1.82, .18, 1.87, .14)]
        validation.validate_ordered_arrivals(goals, paths, times, poses)
        for missed in range(1, 5):
            altered = copy.deepcopy(poses)
            altered[missed][1] += .21
            with self.assertRaisesRegex(validation.ValidationError, 'goal %d ' % missed):
                validation.validate_ordered_arrivals(goals, paths, times, altered)

    def test_multi_goal_routes_are_bound_to_order_pose_and_goal(self):
        trace, task, app_result = synthetic_mission()
        result = validation.validate_trace(trace, 'upstairs', app_result,
                                           task=task, custom=True)
        self.assertEqual(result['global_paths'], 4)
        path_events = [event for event in trace['events']
                       if event['kind'] == 'global_path']
        goals = task['goals']

        duplicate = copy.deepcopy(trace)
        dup_events = [event for event in duplicate['events']
                      if event['kind'] == 'global_path']
        dup_events[1]['payload']['points'] = copy.deepcopy(
            dup_events[0]['payload']['points'])
        with self.assertRaisesRegex(validation.ValidationError,
                                    'duplicate global route'):
            validation.validate_trace(duplicate, 'upstairs', app_result,
                                      task=task, custom=True)

        reordered = copy.deepcopy(trace)
        reordered_events = [event for event in reordered['events']
                            if event['kind'] == 'global_path']
        reordered_events[0]['payload']['points'], reordered_events[1]['payload']['points'] = (
            copy.deepcopy(reordered_events[1]['payload']['points']),
            copy.deepcopy(reordered_events[0]['payload']['points']))
        with self.assertRaisesRegex(validation.ValidationError,
                                    'global route 1 does not target ordered mission goal'):
            validation.validate_trace(reordered, 'upstairs', app_result,
                                      task=task, custom=True)

        mismatched = copy.deepcopy(trace)
        mismatch_events = [event for event in mismatched['events']
                           if event['kind'] == 'global_path']
        mismatch_events[1]['payload']['points'][-1] = list(goals[2]['xyz'])
        with self.assertRaisesRegex(validation.ValidationError,
                                    'global route 2 does not target ordered mission goal'):
            validation.validate_trace(mismatched, 'upstairs', app_result,
                                      task=task, custom=True)

        wrong_start = copy.deepcopy(trace)
        start_events = [event for event in wrong_start['events']
                        if event['kind'] == 'global_path']
        start_events[1]['payload']['points'][0] = list(task['start']['xyz'])
        with self.assertRaisesRegex(validation.ValidationError,
                                    'global route 2 start does not match contemporaneous pose'):
            validation.validate_trace(wrong_start, 'upstairs', app_result,
                                      task=task, custom=True)

        missing = copy.deepcopy(trace)
        # The copied trace has different event objects; remove one by stable goal endpoint.
        last_goal = path_events[-1]['payload']['points'][-1]
        missing['events'] = [event for event in missing['events']
                             if not (event['kind'] == 'global_path'
                                     and event['payload']['points'][-1] == last_goal)]
        with self.assertRaisesRegex(validation.ValidationError,
                                    'global route count'):
            validation.validate_trace(missing, 'upstairs', app_result,
                                      task=task, custom=True)

    def test_trace_map_asset_identity_and_archived_path_resolution(self):
        trace, task, app_result = synthetic_mission()
        self.assertTrue(validation.validate_trace(
            trace, 'upstairs', app_result, task=task, custom=True)['ok'])
        wrong_id = copy.deepcopy(app_result)
        wrong_id['map']['id'] = 'wrong-map'
        with self.assertRaisesRegex(validation.ValidationError,
                                    'loaded map identity disagrees'):
            validation.validate_trace(trace, 'upstairs', wrong_id,
                                      task=task, custom=True)
        wrong_task = copy.deepcopy(task)
        wrong_task['map']['map_id'] = 'wrong-task-map'
        with self.assertRaisesRegex(validation.ValidationError,
                                    'task map identity disagrees'):
            validation.validate_trace(trace, 'upstairs', app_result,
                                      task=wrong_task, custom=True)

    def test_global_corridor_rejects_safe_local_path_deviation(self):
        trace = copy.deepcopy(self.good)
        event = next(e for e in trace['events'] if e['kind'] == 'local_trajectory')
        for point in event['payload']['trajectory']:
            point[0] += .75
        with self.assertRaisesRegex(validation.ValidationError,
                                    'local trajectory left global route corridor'):
            validation.validate_trace(trace, 'upstairs', self.good_result)

    def test_local_trajectory_actual_bspline_metadata_and_negatives(self):
        good_local = next(e for e in self.good['events'] if e['kind'] == 'local_trajectory')
        # A safe local trajectory differing from the reference path is accepted
        # but still independently swept; the old copied-reference form is not.
        different = copy.deepcopy(self.good)
        event = next(e for e in different['events'] if e['kind'] == 'local_trajectory')
        ref = event['payload']['reference_path']
        event['payload']['trajectory'] = [
            [p[0], p[1], p[2], 0.1 * i] for i, p in enumerate(ref[::2])]
        self.assertTrue(validation.validate_trace(different, 'upstairs', self.good_result)['ok'])

        legacy = copy.deepcopy(self.good)
        event = next(e for e in legacy['events'] if e['kind'] == 'local_trajectory')
        event['payload'].pop('trajectory_kind')
        with self.assertRaisesRegex(validation.ValidationError, 'created_at'):
            validation.validate_trace(legacy, 'upstairs', self.good_result)

        missing_knots = copy.deepcopy(self.good)
        event = next(e for e in missing_knots['events'] if e['kind'] == 'local_trajectory')
        event['payload']['knots'] = event['payload']['knots'][:-1]
        with self.assertRaisesRegex(validation.ValidationError, 'knots'):
            validation.validate_trace(missing_knots, 'upstairs', self.good_result)

        tracking = copy.deepcopy(self.good)
        event = next(e for e in tracking['events'] if e['kind'] == 'local_trajectory')
        event['payload']['tracking_error_m'] = 0.9
        with self.assertRaisesRegex(validation.ValidationError, 'tracking error exceeds'):
            validation.validate_trace(tracking, 'upstairs', self.good_result)

        rejected = copy.deepcopy(self.good)
        event = next(e for e in rejected['events'] if e['kind'] == 'local_trajectory')
        event['payload']['safety_gate_reason'] = 'E_TRAV_LIVE_BLOCKED'
        with self.assertRaisesRegex(validation.ValidationError, 'safety gate'):
            validation.validate_trace(rejected, 'upstairs', self.good_result)

        cut = copy.deepcopy(self.good)
        event = next(e for e in cut['events'] if e['kind'] == 'local_trajectory')
        event['payload']['trajectory'] = [
            [-4.5, -3.0, scene.UPPER_Z, 0.0], [-6.5, -3.0, scene.UPPER_Z, 1.0]]
        with self.assertRaisesRegex(validation.ValidationError, 'upper_detour_box'):
            validation.collision_free([[-4.5, -3.0, scene.UPPER_Z],
                                       [-6.5, -3.0, scene.UPPER_Z]], scene.geometry())
        with self.assertRaisesRegex(validation.ValidationError, 'left global route corridor'):
            validation.validate_trace(cut, 'upstairs', self.good_result)
        self.assertTrue(good_local['payload']['trajectory_kind'] == 'actual_bspline')

        native = copy.deepcopy(self.good)
        event = next(e for e in native['events'] if e['kind'] == 'local_trajectory')
        path = event['payload']['reference_path']
        event['payload'] = {
            'trajectory': [list(p) + [0.1 * i] for i, p in enumerate(path)],
            'reason': 'arrived', 'created_at': 0.0, 'valid_until': 10.0,
            'map_id': 'two_floor_nav', 'map_version': 1}
        self.assertTrue(validation.validate_trace(native, 'upstairs', self.good_result)['ok'])

    def test_declared_stair_snap_is_bounded_and_taller_jump_rejected(self):
        def shifted(dz):
            trace = copy.deepcopy(self.good)
            poses = sorted((e for e in trace['events'] if e['kind'] == 'pose'),
                           key=lambda e: e['wall_monotonic'])
            models = sorted((e for e in trace['events'] if e['kind'] == 'gazebo_model'),
                            key=lambda e: e['wall_monotonic'])
            index = len(poses) // 2
            poses[index]['payload']['xyz'][2] += dz
            models[index]['payload']['xyz'][2] += dz
            return trace
        self.assertTrue(validation.validate_trace(
            shifted(scene.STEP_RISE), 'upstairs', self.good_result)['ok'])
        with self.assertRaisesRegex(validation.ValidationError, 'pose jumped'):
            validation.validate_trace(shifted(.5), 'upstairs', self.good_result)

    def test_wrong_six_axis_command_and_dense_wrong_direction_are_rejected(self):
        bad = copy.deepcopy(self.good)
        for event in bad['events']:
            if event['kind'] == 'command': event['payload']['angular'][2] = 1.
        with self.assertRaises(validation.ValidationError):
            validation.validate_trace(bad, 'upstairs', self.good_result)
        bad = copy.deepcopy(self.good)
        for event in bad['events']:
            if event['kind'] == 'command': event['payload']['linear'] = [.001, 0, 0]
        with self.assertRaisesRegex(validation.ValidationError, 'integral'):
            validation.validate_trace(bad, 'upstairs', self.good_result)

    def test_missing_samples_final_pose_only_nan_and_wrong_goal_rejected(self):
        edits = [lambda v: v.update(events=[]), lambda v: v['events'][0].update(ros_time=float('nan')),
                 lambda v: v.update(overflow=True), lambda v: v.update(errors=[{'error': 'lost input'}])]
        for edit in edits:
            bad = copy.deepcopy(self.good); edit(bad)
            with self.assertRaises(validation.ValidationError): validation.validate_trace(bad, 'upstairs', self.good_result)
        bad = copy.deepcopy(self.good)
        bad['events'] = [v for v in bad['events'] if v['kind'] != 'pose'] + [next(v for v in bad['events'] if v['kind'] == 'pose')]
        with self.assertRaisesRegex(validation.ValidationError, 'insufficient'):
            validation.validate_trace(bad, 'upstairs', self.good_result)
        with self.assertRaises(validation.ValidationError):
            validation.validate_trace(self.good, 'downstairs', self.good_result)

    def test_gazebo_whole_run_coverage_and_numeric_source_clock(self):
        bad = copy.deepcopy(self.good)
        count = 0
        selected = []
        for event in bad['events']:
            if event['kind'] == 'gazebo_model':
                count += 1
                if count > 20: continue
            selected.append(event)
        bad['events'] = selected
        with self.assertRaisesRegex(validation.ValidationError, 'cover the complete'):
            validation.validate_trace(bad, 'upstairs', self.good_result)
        bad = copy.deepcopy(self.good)
        for event in bad['events']:
            if event['kind'] == 'pose': event['payload']['stamp'] = 'not-a-clock'
        with self.assertRaisesRegex(validation.ValidationError, 'source stamp'):
            validation.validate_trace(bad, 'upstairs', self.good_result)

    def test_preflight_refusal_never_calls_engine(self):
        from nodes import app_runner
        with tempfile.TemporaryDirectory(prefix='two-floor-refusal-owned-') as t:
            output = Path(t) / 'result.json'
            with mock.patch.object(cli, 'plan_case', return_value={}), \
                 mock.patch.object(cli, 'validate_window', return_value={'id': 'owned'}), \
                 mock.patch.object(cli, 'ports_idle'), \
                 mock.patch.object(cli.shutil, 'which', return_value='/owned/tool'), \
                 mock.patch.object(cli.subprocess, 'run', return_value=subprocess.CompletedProcess([], 5, 'owned refusal')) as command, \
                 mock.patch.object(app_runner, 'execute') as engine:
                with self.assertRaisesRegex(ValueError, 'preflight refused'):
                    cli.execute_case('upstairs', output, window_id='owned')
                engine.assert_not_called()
                self.assertEqual(command.call_args_list[0][0][0], ['bash', str(scene.ROOT / 'scripts/verify/nav_window_preflight.sh')])
            self.assertFalse(output.exists())
            self.assertTrue(output.with_suffix('.preflight.log').is_file())

    def test_busy_port_rejected(self):
        import socket
        with socket.socket() as listener:
            listener.bind(('127.0.0.1', 0)); listener.listen(1)
            port = listener.getsockname()[1]
            with self.assertRaises(ValueError): cli.ports_idle(port)

    def test_bound_view_rejects_rail_clearance_beyond_generic_envelope(self):
        from navigation_traversability import map_v1
        view = map_v1.load_view(HERE / 'maps/traversability/open.x86_sim.v1.json')
        trace, app = synthetic('upper_detour')
        path = next(e['payload']['points'] for e in trace['events']
                    if e['kind'] == 'global_path')
        path[0] = [-4.5, -3., scene.UPPER_Z]
        validation.collision_free(path, scene.geometry())
        with self.assertRaisesRegex(map_v1.MapError, 'upper_rail_south'):
            validation.validate_trace(trace, 'upper_detour', app, traversability_view=view)

    def test_mission_path_checks_keep_the_bound_view_index(self):
        from navigation_traversability import map_v1
        view = map_v1.load_view(HERE / 'maps/traversability/open.x86_sim.v1.json')
        trace, task, app = synthetic_mission()
        result = validation.validate_trace(trace, 'upstairs', app, task=task,
                                           custom=True, traversability_view=view)
        self.assertEqual(result['global_paths'], 4)

    def test_complete_segment_collision_catches_safe_endpoints(self):
        geo = scene.geometry()
        with self.assertRaisesRegex(validation.ValidationError, 'intersects upper_detour_box'):
            validation.collision_free([[-4.5, -3, scene.UPPER_Z], [-7, -3, scene.UPPER_Z]], geo)

    def test_capture_overflow_invalid_clock_and_fresh_log_allocation(self):
        trace = Trace({}, limit=1); trace.record('x', {}, 0, 0); trace.record('x', {}, 1, 1)
        self.assertFalse(trace.snapshot()['capture_ok'])
        trace = Trace({}); trace.record('x', {}, 'invalid')
        self.assertFalse(trace.snapshot()['capture_ok'])
        with tempfile.TemporaryDirectory(prefix='two-floor-owned-') as t:
            path = Path(t) / 'run.trace.json'
            paths, home, logs = prepare_logs(path)
            self.assertEqual(len(paths), 9)
            self.assertTrue(Path(home).is_dir() and Path(logs).is_dir())
            with self.assertRaises(FileExistsError): prepare_logs(path)

    def test_receipt_exact_identity_case_kind_and_paths(self):
        with tempfile.TemporaryDirectory(prefix='two-floor-receipt-owned-') as t:
            root = Path(t); (root / 'scripts/verify').mkdir(parents=True); (root / 'evidence').mkdir()
            receipt = root / 'scripts/verify/_window_receipt.tsv'
            good = 'R-test\tevidence\tsim\ttwo_floor_nav case=upstairs orchestrator=bt\n'
            receipt.write_text(good)
            self.assertEqual(cli.validate_window(root, 'R-test', 'upstairs')['id'], 'R-test')
            for text in (good + good, good.replace('\tsim\t', '\treal\t'), good.replace('case=upstairs', 'case=downstairs'),
                         good.replace('\tevidence\t', '\t../escape\t'), good.replace('\tevidence\t', '\tmissing\t'),
                         good.replace(' orchestrator=bt', '')):
                receipt.write_text(text)
                with self.assertRaises(ValueError): cli.validate_window(root, 'R-test', 'upstairs')
            receipt.write_text(good)
            with self.assertRaises(ValueError): cli.validate_window(root, None, 'upstairs')

    def test_bt_only_and_custom_pose_plan(self):
        self.assertEqual(cli.app_path_for('upstairs').name, 'upstairs_bt.yaml')
        self.assertEqual(cli.parse_pose('5,1,0,0'), (5.0, 1.0, 0.0, 0.0))
        with self.assertRaises(ValueError):
            cli.parse_pose('1,2,3')
        plan = cli.plan_case('upstairs', algorithm='pct', bt_tree='navigate_with_planner.xml',
                             initial_pose=(-6.0, 1.0, scene.UPPER_Z, 0.0),
                             goal_pose=(5.1, 1.1, 0.0, 0.0))
        self.assertTrue(plan['ok'])
        self.assertEqual(plan['task']['start']['xyz'], [-6.0, 1.0, scene.UPPER_Z])
        self.assertEqual(plan['task']['goal']['xyz'], [5.1, 1.1, 0.0])
        self.assertEqual(plan['task']['goal']['surface_hint'], 'ground_floor')
        with self.assertRaises(ValueError):
            cli._goal_surface('upstairs', 1.36)
        with self.assertRaises(ValueError):
            cli.plan_case('upstairs', bt_tree='navigate_single_goal.xml')
        app = cli.app_path_for('upper_detour')
        custom = cli.plan_case('upper_detour', app_path=app)
        self.assertTrue(custom['custom'])
        self.assertEqual(cli.input_kind(app, None, None), (True, False, True))
        self.assertEqual(cli.input_kind(None, (-6., 1., 1., 0.), None),
                         (True, True, False))
        with self.assertRaisesRegex(ValueError, '--app-path cannot be combined'):
            cli.input_kind(app, (-6.0, 1.0, scene.UPPER_Z, 0.0), None)
        with self.assertRaisesRegex(ValueError, '--app-path cannot be combined'):
            cli.plan_case('upper_detour', app_path=app,
                          initial_pose=(-6.0, 1.0, scene.UPPER_Z, 0.0))

    def _fake_execute_patches(self, output, seen):
        def fake_plan(*args, **kwargs):
            seen['plan'] = (args, kwargs)
            return {'map_sha256': 'a' * 64, 'task': {'map': {'map_id': 'two_floor_nav',
                                                             'map_version': 1}}}
        class FakeProcess:
            pid = 4242
            def wait(self, timeout=None):
                output.with_suffix('.app.json').write_text(json.dumps({'ok': True}))
                output.with_suffix('.trace.json').write_text(json.dumps({'capture_ok': True}))
                return 0
        return [
            mock.patch.object(cli, 'validate_window', return_value={'id': 'R-test'}),
            mock.patch.object(cli, 'ports_idle'),
            mock.patch.object(cli.shutil, 'which', return_value='/usr/bin/x'),
            mock.patch.object(cli.subprocess, 'run', return_value=mock.Mock(returncode=0, stdout='')),
            mock.patch.object(cli.subprocess, 'Popen', return_value=FakeProcess()),
            mock.patch.object(cli, 'plan_case', side_effect=fake_plan),
            mock.patch.object(cli.validation, 'validate_trace', return_value={'ok': True}),
        ]

    def test_execute_app_path_is_not_replaced_by_builtin_task(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / 'run.json'; app = cli.app_path_for('upper_detour'); seen = {}
            patches = self._fake_execute_patches(output, seen)
            for patch in patches:
                patch.start()
            try:
                result = cli.execute_case('upper_detour', output, port=11931,
                                          window_id='R-test', app_path=app)
            finally:
                for patch in reversed(patches):
                    patch.stop()
            self.assertTrue(result['ok'])
            self.assertEqual(seen['plan'][1]['app_path'], app)
            self.assertIsNone(seen['plan'][1]['initial_pose'])
            self.assertIsNone(seen['plan'][1]['goal_pose'])
            self.assertFalse((output.parent / (output.name + '.inputs')).exists())
            self.assertNotIn('input_task', result['files'])

    def test_execute_pose_override_uses_input_app_without_conflicting(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / 'run.json'; seen = {}
            patches = self._fake_execute_patches(output, seen)
            for patch in patches:
                patch.start()
            try:
                result = cli.execute_case(
                    'upper_detour', output, port=11932, window_id='R-test',
                    initial_pose=(-6., 1., scene.UPPER_Z, 0.))
            finally:
                for patch in reversed(patches):
                    patch.stop()
            input_app = output.parent / (output.name + '.inputs') / 'app.yaml'
            self.assertTrue(result['ok'])
            self.assertEqual(seen['plan'][1]['app_path'], input_app)
            self.assertIsNone(seen['plan'][1]['initial_pose'])
            self.assertIsNone(seen['plan'][1]['goal_pose'])
            self.assertTrue(input_app.is_file())
            self.assertIn('input_task', result['files'])

    def test_default_cli_does_not_start_runtime_or_write_files(self):
        with mock.patch.object(cli.subprocess, 'run', side_effect=AssertionError('unexpected subprocess')):
            self.assertTrue(cli.plan_case('upstairs')['ok'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
