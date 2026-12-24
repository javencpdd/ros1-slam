import hashlib
import json
import math
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import two_floor_mapping as mapping


def write_ascii_pcd(path, points):
    rows = '\n'.join('%.8f %.8f %.8f 1' % tuple(point) for point in points)
    path.write_text(
        '# .PCD v0.7 - Point Cloud Data file format\n'
        'VERSION 0.7\nFIELDS x y z intensity\nSIZE 4 4 4 4\n'
        'TYPE F F F F\nCOUNT 1 1 1 1\n'
        'WIDTH %d\nHEIGHT 1\nVIEWPOINT 0 0 0 1 0 0 0\nPOINTS %d\nDATA ascii\n%s\n'
        % (len(points), len(points), rows), encoding='ascii')


def mapped_support_map():
    geometry = mapping.install_graph()
    goals = [(-5.1, 1.1), (-7.1, 1.1), (-7.1, -3.9),
             (-4.7, -3.9), (-4.7, 1.1)]
    cells = {(geometry.cell_snap(x, .2), geometry.cell_snap(y, .2)) for x, y in goals}
    upper = {'surface_id': 'm20', 'z_reference': 1.100754, 'traversability': 'supported',
             'footprint': {'min_x': -7.3, 'min_y': -4.1, 'max_x': -4.5, 'max_y': 1.3},
             'cells': {'encoding': 'rle', 'runs': geometry.encode_cells(cells)}, 'edges': []}
    ground = {'surface_id': 'm0', 'z_reference': 0.0, 'traversability': 'supported',
              'footprint': {'min_x': -8.0, 'min_y': -6.0, 'max_x': 8.0, 'max_y': 6.0},
              'cells': {'encoding': 'rle', 'runs': geometry.encode_cells({(0, 0)})},
              'edges': []}
    edge = {'to': 'm20', 'kind': 'step', 'max_step_height_m': 1.1, 'bidirectional': True}
    ground['edges'].append(edge)
    upper['edges'].append({'to': 'm0', 'kind': 'step', 'max_step_height_m': 1.1,
                           'bidirectional': True})
    return {'schema_version': 3, 'map_id': mapping.MAP_ID,
            'map_version': mapping.MAP_VERSION, 'frame': 'map', 'kind': 'support_map',
            'resolution': .2, 'origin': [-8.0, -6.0, 0.0],
            'extent': {'width': 80, 'height': 60}, 'cell_states': ['free', 'occupied', 'unknown'],
            'unknown_policy': 'unknown_not_traversable', 'multiple_surfaces_per_xy': True,
            'source': {}, 'surfaces': [ground, upper], 'obstacles': []}


def prepare_evidence(root, min_band_points=2):
    low = [(0.0, 0.0, -.4660254), (0.0, 0.0, -.4660254)]
    high = [(0.0, 0.0, .6730254), (0.0, 0.0, .6730254)]
    write_ascii_pcd(root / 'map.pcd', low + high)
    (root / 'scan_rig.urdf').write_text('<robot/>\n', encoding='utf-8')
    mapping.dump(root / 'frame.json', {
        'schema': 'mapping_frame_declaration/v1', **mapping.FRAME,
        'urdf_sha256': mapping.digest(root / 'scan_rig.urdf')})
    report = {
        'schema': 'super_lio_two_floor_acquisition/v1', 'ok': True,
        'algorithm': 'super_lio', 'truth_used_by_estimator': False,
        'pcd_sha256': mapping.digest(root / 'map.pcd'),
        'pcd_bytes': (root / 'map.pcd').stat().st_size,
        'counts': {'imu': 1000, 'input_cloud': 100, 'raw_odom': 100, 'registered': 100},
        'subscriber_graph': [
            ['/livox/imu', ['/super_lio_online']],
            ['/rslidar_points_velo', ['/super_lio_online']],
        ],
    }
    mapping.dump(root / 'acquisition.json', report)
    return report


class MappingTest(unittest.TestCase):
    def test_smooth_segment(self):
        for t, expected in ((0., [1., 2., 3.]), (2., [3., 4., 5.])):
            p, v = mapping.sample_segment([1., 2., 3.], [3., 4., 5.], t, 2.)
            self.assertEqual(p, expected)
            self.assertEqual(v, [0., 0., 0.])
        p, v = mapping.sample_segment([0., 0., 0.], [4., 0., 0.], 5., 10.)
        self.assertEqual(p, [2., 0., 0.])
        self.assertAlmostEqual(v[0], .75)

    def test_rig_keeps_sensor_and_removes_truth_drive(self):
        xml = '<robot><link name="base"><collision/></link><gazebo><plugin name="drive"/></gazebo><gazebo reference="base"><sensor name="lidar"><plugin name="sensor"/></sensor></gazebo></robot>'
        root = ET.fromstring(mapping.rig_urdf(xml))
        self.assertEqual(root.findall('.//collision'), [])
        self.assertEqual(root.findall('./gazebo/plugin'), [])
        self.assertEqual(len(root.findall('.//sensor/plugin')), 1)
        self.assertEqual(root.find('./gazebo/gravity').text, 'false')

    def test_tour_covers_both_floors_and_closes(self):
        self.assertEqual(mapping.TOUR[0], mapping.TOUR[-1])
        self.assertLess(min(p[2] for p in mapping.TOUR), .2)
        self.assertGreater(max(p[2] for p in mapping.TOUR), 1.1)
        self.assertTrue(all(math.isfinite(v) for p in mapping.TOUR for v in p))

    def test_output_path_must_be_new_and_inside_repository(self):
        with self.assertRaisesRegex(ValueError, 'inside the repository'):
            mapping.validate_output_path('/tmp/outside-ros1-slam-output')
        with self.assertRaisesRegex(ValueError, 'must be new'):
            mapping.validate_output_path(mapping.ROOT / 'data')
        chosen = mapping.ROOT / 'data' / ('t05-output-check-' + str(id(self)))
        self.assertEqual(mapping.validate_output_path(chosen), chosen.resolve())

    def test_truth_dependency_checks_only_estimator_consumers(self):
        graph = [['/livox/imu', ['/super_lio_online']],
                 ['/gazebo/model_states', ['/other_node']]]
        nodes, findings = mapping.truth_dependency(graph)
        self.assertEqual(nodes, ['/super_lio_online'])
        self.assertEqual(findings, [])
        graph.append(['/gazebo/model_states', ['/super_lio_online']])
        _, findings = mapping.truth_dependency(graph)
        self.assertEqual(findings[0]['topic'], '/gazebo/model_states')
        self.assertEqual(mapping.accidental_rig_truth_publishers(
            [['/livox/lidar', ['/gazebo']]]), [])
        accidental = mapping.accidental_rig_truth_publishers(
            [['/quad_0/lidar_pose', ['/gazebo']]])
        self.assertEqual(accidental[0]['topic'], '/quad_0/lidar_pose')

    def test_pcd_summary_requires_nonempty_finite_two_bands(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            points = [(0., 0., -.4660254), (0., 0., -.4660254),
                      (0., 0., .6730254), (0., 0., .6730254)]
            write_ascii_pcd(root / 'valid.pcd', points)
            result = mapping.pcd_summary(root / 'valid.pcd', min_band_points=2)
            self.assertEqual(result['points'], 4)
            self.assertGreaterEqual(result['low_band_points'], 2)
            self.assertGreaterEqual(result['upper_band_points'], 2)
            (root / 'empty.pcd').write_bytes(b'')
            with self.assertRaisesRegex(ValueError, 'missing or empty'):
                mapping.pcd_summary(root / 'empty.pcd', min_band_points=2)
            write_ascii_pcd(root / 'one.pcd', points[:2])
            with self.assertRaisesRegex(ValueError, 'height coverage'):
                mapping.pcd_summary(root / 'one.pcd', min_band_points=2)
            (root / 'bad.pcd').write_text('NOT A PCD\n', encoding='ascii')
            with self.assertRaisesRegex(ValueError, 'unreadable'):
                mapping.pcd_summary(root / 'bad.pcd', min_band_points=2)

    def test_map_coverage_requires_connected_two_floors(self):
        value = mapped_support_map()
        report = mapping.validate_two_floor_map(value)
        self.assertEqual(report['supported_surfaces'], 2)
        self.assertEqual(report['edge_connected_high_surfaces'], ['m20'])
        self.assertEqual(report['cross_floor_traversability'], 'NOT_VERIFIED_BY_MAP_GATE')
        disconnected = mapped_support_map()
        for surface in disconnected['surfaces']:
            surface['edges'] = []
        with self.assertRaisesRegex(ValueError, 'not connected'):
            mapping.validate_two_floor_map(disconnected)
        one_level = mapped_support_map()
        one_level['surfaces'][1]['z_reference'] = .2
        with self.assertRaisesRegex(ValueError, 'lacks low/upper'):
            mapping.validate_two_floor_map(one_level)

    def test_mission_bundle_binds_generated_identities(self):
        value = mapped_support_map()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            evidence = {'pcd': {'path': '/pcd', 'sha256': 'a' * 64},
                        'frame': {'path': '/frame', 'sha256': 'b' * 64}}
            registry = mapping.write_map_registry(root, root / 'map.json', 'c' * 64,
                                                  len(value['surfaces']), evidence)
            bundle = mapping.build_mission_bundle(root, value, root / 'map.json', registry)
            task = json.loads(Path(bundle['task']).read_text())
            app = json.loads(Path(bundle['app']).read_text())
            graph = json.loads(Path(bundle['graph']).read_text())
            self.assertEqual(len(task['goals']), 4)
            self.assertEqual(task['map'], {'map_id': mapping.MAP_ID,
                                           'map_version': mapping.MAP_VERSION})
            self.assertEqual({goal['surface_hint'] for goal in task['goals']}, {'m20'})
            self.assertEqual(app['map_registry'], str(registry.resolve()))
            self.assertEqual(set(bundle['surface_hints']), {'m20'})
            bt = next(item for item in graph['instances'] if item['id'] == 'bt')
            global_node = next(item for item in graph['instances'] if item['id'] == 'global')
            self.assertEqual(bt['params']['recovery_mode'], 'skip')
            self.assertTrue(bt['params']['stop_on_terminal_failure'])
            self.assertTrue(global_node['params']['require_route_binding'])
            self.assertIn({'from': 'global.route', 'to': 'local.route'}, graph['edges'])
            failure = mapping.build_failure_bundle(root, bundle)
            failure_task = json.loads(Path(failure['task']).read_text())
            self.assertEqual(failure_task['goals'][1]['path_timeout_s'], .001)
            self.assertEqual(failure_task['task_id'], 'superlio_two_floor_fail_fast')
            self.assertEqual(json.loads(Path(failure['app']).read_text())['task'],
                             failure['task'])

    def test_failure_evidence_requires_fast_terminal_stop_after_first_goal(self):
        value = mapped_support_map()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            evidence = {'pcd': {'path': '/pcd', 'sha256': 'a' * 64},
                        'frame': {'path': '/frame', 'sha256': 'b' * 64}}
            registry = mapping.write_map_registry(root, root / 'map.json', 'c' * 64,
                                                  len(value['surfaces']), evidence)
            bundle = mapping.build_mission_bundle(root, value, root / 'map.json', registry)
            failure = mapping.build_failure_bundle(root, bundle)
            task = json.loads(Path(failure['task']).read_text())
            goal = task['goals'][0]['xyz']
            summary = {'ok': False, 'app_rc': 6}
            app_result = {
                'error': 'BT mission failed: recovered_skip',
                'carrier_final': goal,
                'carrier_status': {'velocity': [0., 0., 0.]},
                'mission_progress': {
                    'reached_indices': [1],
                    'bt_status': {
                        'terminal_failure': 'recovered_skip',
                        'terminal_failure_seq': 2,
                        'terminal_failure_index': 2, 'terminal_stop_latch': True,
                        'terminal_stop_recoverable': True,
                        'stop_on_terminal_failure': True, 'queue_depth': 0,
                        'leg_active': False, 'outcome': 'failed',
                        'recovery_mode': 'skip',
                    },
                },
            }
            trace = {'capture_ok': True, 'events': [
                {'kind': 'global_path', 'wall_monotonic': 1.,
                 'payload': {'points': [[-5.1, 1.1, 1.1], goal]}},
                {'kind': 'pose', 'wall_monotonic': 1.5,
                 'payload': {'xyz': goal}},
                {'kind': 'command', 'wall_monotonic': 2.,
                 'payload': {'linear': [0., 0., 0.], 'angular': [0., 0., 0.]}},
                {'kind': 'gazebo_model', 'wall_monotonic': 2.05,
                 'payload': {'present': True, 'xyz': [goal[0], goal[1], goal[2] + .3]}},
                {'kind': 'gazebo_model', 'wall_monotonic': 2.15,
                 'payload': {'present': True, 'xyz': [goal[0], goal[1], goal[2] + .3]}},
                {'kind': 'gazebo_model', 'wall_monotonic': 2.25,
                 'payload': {'present': True, 'xyz': [goal[0], goal[1], goal[2] + .3]}},
            ]}
            report = mapping.validate_failure_evidence(summary, app_result, trace, task)
            self.assertTrue(report['ok'])
            self.assertEqual(report['terminal_failure_goal_index'], 2)

            wrong_goal = json.loads(json.dumps(app_result))
            wrong_goal['mission_progress']['reached_indices'] = [1, 2]
            with self.assertRaisesRegex(ValueError, 'unexpected goal sequence'):
                mapping.validate_failure_evidence(summary, wrong_goal, trace, task)

            moving = json.loads(json.dumps(trace))
            next(event for event in moving['events'] if event['kind'] == 'command')['payload']['linear'] = [.2, 0., 0.]
            with self.assertRaisesRegex(ValueError, 'stopped command'):
                mapping.validate_failure_evidence(summary, app_result, moving, task)

            beyond = json.loads(json.dumps(trace))
            beyond['events'][0]['payload']['points'][-1] = task['goals'][2]['xyz']
            with self.assertRaisesRegex(ValueError, 'completed first-leg path|beyond the failed second goal'):
                mapping.validate_failure_evidence(summary, app_result, beyond, task)
            pending = json.loads(json.dumps(app_result))
            pending['mission_progress']['bt_status']['queue_depth'] = 1
            with self.assertRaisesRegex(ValueError, 'terminal stop gate'):
                mapping.validate_failure_evidence(summary, pending, trace, task)
            moving_leg = json.loads(json.dumps(app_result))
            moving_leg['mission_progress']['bt_status']['leg_active'] = True
            with self.assertRaisesRegex(ValueError, 'terminal stop gate'):
                mapping.validate_failure_evidence(summary, moving_leg, trace, task)

    def test_acquisition_finalizer_requires_valid_pcd_truth_and_clean_stop(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            acquisition = prepare_evidence(root)
            report = dict(acquisition)
            report.update(ok=False, error=None)
            report.pop('pcd_sha256')
            report.pop('pcd_bytes')
            report['truth_used_by_estimator'] = False
            mapping.finalize_acquisition_report(root, report, True, [], min_band_points=2)
            self.assertTrue(report['ok'])
            failed = dict(report)
            failed['truth_used_by_estimator'] = True
            mapping.finalize_acquisition_report(root, failed, True, [], min_band_points=2)
            self.assertFalse(failed['ok'])
            stopped = dict(report)
            stopped.pop('validation_error', None)
            mapping.finalize_acquisition_report(root, stopped, True, ['stop'], min_band_points=2)
            self.assertFalse(stopped['ok'])
            (root / 'map.pcd').write_bytes(b'')
            empty = dict(report)
            empty.pop('validation_error', None)
            mapping.finalize_acquisition_report(root, empty, True, [], min_band_points=2)
            self.assertFalse(empty['ok'])
            self.assertIn('validation_error', empty)

    def test_conversion_rejects_unbound_evidence_and_never_leaves_ok_true(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'map.pcd').write_text('', encoding='ascii')
            with self.assertRaises(ValueError):
                mapping.convert_pcd(root)
            report = json.loads((root / 'conversion.json').read_text())
            self.assertFalse(report['ok'])
            self.assertIn('error', report)

    def test_conversion_runs_fixed_parameters_and_binds_every_artifact(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            acquisition = prepare_evidence(root)
            seen = {}

            def fake_runner(command, **kwargs):
                seen['command'] = command
                self.assertEqual(kwargs['cwd'], str(mapping.ROOT))
                for item in ('--resolution', '.20', '--voxel', '.04',
                             '--min-horizontal', '.7', '--min-side', '.4',
                             '--xy-gap', '.3', '--z-quantize', '.05',
                             '--obstacle-band=-.25,2.1', '--obstacle-mode', 'full'):
                    self.assertIn(item, command)
                value = mapped_support_map()
                value['source'] = {
                    'sha256': acquisition['pcd_sha256'],
                    'uri': 'pcd://map.pcd?frame=camera_init>map;decl='
                           + mapping.digest(root / 'frame.json'),
                }
                mapping.dump(root / 'nav_map.json', value)
                task = {'map': {'map_id': mapping.MAP_ID, 'map_version': mapping.MAP_VERSION}}
                app = {'map': {'id': mapping.MAP_ID, 'version': mapping.MAP_VERSION}}
                mapping.dump(root / 'superlio_two_floor_v1_task.json', task)
                mapping.dump(root / 'superlio_two_floor_v1_app.yaml', app)
                return SimpleNamespace(returncode=0, stdout='converted ok\n')

            report = mapping.convert_pcd(root, runner=fake_runner, min_band_points=2)
            self.assertTrue(report['ok'])
            self.assertEqual(report['pcd']['sha256'], acquisition['pcd_sha256'])
            self.assertEqual(report['map']['sha256'], mapping.digest(root / 'nav_map.json'))
            self.assertEqual(len(report['mission']['goals']), 4)
            self.assertEqual(report['coverage']['supported_surfaces'], 2)
            self.assertEqual(json.loads((root / 'conversion.json').read_text())['ok'], True)
            self.assertIn(str((root / 'nav_map.json').resolve()), seen['command'])


if __name__ == '__main__':
    unittest.main()
