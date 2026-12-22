#!/usr/bin/env python3
"""Offline tests for the self-built mapping -> support_map -> navigation pipeline."""
import hashlib
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import paths  # noqa: E402
import selfbuilt_maps  # noqa: E402
import test_tasks  # noqa: E402
from console_http_test_support import AgentServerTestCase, post, request  # noqa: E402

REPO = HERE.parents[2]
TEMPLATE_REL = 'subprojects/simulation/ws/src/gazebo_sim/scenarios/two_floor_nav/apps/upstairs_bt.yaml'


def write_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')


def pcd_bytes(points=3):
    header = (
        '# .PCD v0.7 - Point Cloud Data file format\n'
        'VERSION 0.7\nFIELDS x y z\nSIZE 4 4 4\nTYPE F F F\nCOUNT 1 1 1\n'
        'WIDTH %d\nHEIGHT 1\nPOINTS %d\nDATA binary\n' % (points, points))
    return header.encode('ascii') + b'\0' * (points * 12)


def make_collection_map(root, world_dir='m1_world', world_file='m1_world.world',
                        map_name='map2026122201', points=3, source='super_lio'):
    root = Path(root)
    folder = root / selfbuilt_maps.COLLECTIONS_REL / world_dir / map_name
    folder.mkdir(parents=True, exist_ok=True)
    data = pcd_bytes(points)
    pcd = folder / 'map.pcd'
    pcd.write_bytes(data)
    info = {
        'schema': 'pcd_map_info/v1', 'map_id': '%s/%s' % (world_dir, map_name),
        'map_name': map_name, 'world': world_dir, 'world_file': world_file,
        'world_path': selfbuilt_maps.world_spec(world_file)['path'],
        'pcd': 'map.pcd', 'points': points, 'bytes': len(data),
        'sha256': hashlib.sha256(data).hexdigest(), 'source': source,
        'tool': 'mapping_save', 'duration_s': 15, 'record_bag': False,
        'voxel_stream': False, 'run_id': 'run-fixture',
        'frame': 'camera_init', 'frame_transform': '0,0,0.45,0,15.0',
        'created_at': '2026-12-22T12:00:00',
    }
    write_json(folder / 'info.json', info)
    return folder, '%s/%s' % (world_dir, map_name)


def map_payload(map_id='selfbuilt_unit', version=1):
    return {
        'schema_version': 1, 'map_id': map_id, 'map_version': version,
        'kind': 'support_map', 'frame': 'map', 'resolution': 0.1,
        'origin': [0.0, 0.0, 0.0], 'extent': {'width': 10, 'height': 10},
        'surfaces': [{
            'surface_id': 'floor', 'z_reference': 0.0, 'traversability': 'supported',
            'footprint': {'min_x': 0.0, 'min_y': 0.0, 'max_x': 1.0, 'max_y': 1.0},
            'cells': {'encoding': 'rle', 'runs': []},
        }],
        'obstacles': [{'obstacle_id': 'o0', 'min': [0.4, 0.4, 0.1],
                       'max': [0.5, 0.5, 0.8]}],
    }


def task_payload(map_id='selfbuilt_unit', version=1):
    return {
        'schema_version': 1, 'task_id': '%s_v%d' % (map_id, version),
        'map': {'map_id': map_id, 'map_version': version}, 'frame': 'map',
        'goal_reference': 'support_surface',
        'start': {'xyz': [0.5, 0.5, 0.0], 'yaw': 0},
        'goal': {'xyz': [0.6, 0.6, 0.0], 'yaw': 0,
                 'surface_hint': 'floor', 'surface_disambiguation': 'explicit_hint'},
        'timeout': {'budget_s': 120, 'harness_deadline_s': 180, 'source': 'operator'},
    }


def app_payload(map_id='selfbuilt_unit', version=1, task_rel=''):
    return {
        'schema': 'navigation_app/v1', 'execution_mode': 'simulation',
        'robot_id': 'generic_sim', 'name': map_id + '_bt',
        'graph': 'graph.yaml', 'map': {'id': map_id, 'version': version},
        'task': task_rel, 'localization': {'source': 'carrier'},
    }


def make_selfbuilt_fixture(root, map_id='selfbuilt_unit', version=1,
                           include_selfbuilt_meta=True):
    root = Path(root)
    collection_dir, collection_ref = make_collection_map(root)
    map_rel = '%s/%s_v%d.json' % (selfbuilt_maps.GENERATED_REL, map_id, version)
    task_rel = '%s/%s_v%d_task.json' % (selfbuilt_maps.GENERATED_REL, map_id, version)
    app_rel = '%s/%s_v%d_bt_app.yaml' % (selfbuilt_maps.GENERATED_REL, map_id, version)
    write_json(root / map_rel, map_payload(map_id, version))
    write_json(root / task_rel, task_payload(map_id, version))
    write_json(root / app_rel, app_payload(map_id, version, task_rel))
    entry = {
        'map_id': map_id, 'version': version, 'path': map_rel, 'frame': 'map',
        'surfaces': 1, 'sha256': 'a' * 64, 'label': 'mapped',
    }
    if include_selfbuilt_meta:
        entry.update({
            'selfbuilt': True, 'world': 'm1_world.world',
            'world_path': selfbuilt_maps.world_spec('m1_world.world')['path'],
            'task': task_rel, 'bt_app': app_rel,
            'converted_at': '2026-12-22T00:00:00',
        })
    write_json(root / selfbuilt_maps.REGISTRY_REL, {
        'schema': 'map_registry/v1', 'maps': [entry]})
    return {'map_rel': map_rel, 'task_rel': task_rel, 'app_rel': app_rel,
            'collection_dir': collection_dir, 'collection_ref': collection_ref,
            'collection_pcd': collection_dir / 'map.pcd'}


class PcdCollectionTests(unittest.TestCase):
    def test_world_and_collection_reference_validation(self):
        self.assertIn('m1_world.world', [w['id'] for w in selfbuilt_maps.sim_tools.MAPPING_WORLDS])
        with self.assertRaises(selfbuilt_maps.SelfbuiltMapError):
            selfbuilt_maps.world_spec('missing.world')
        with tempfile.TemporaryDirectory() as tmp:
            fixture = make_selfbuilt_fixture(tmp)
            path = selfbuilt_maps.pcd_path(tmp, fixture['collection_ref'])
            self.assertEqual(path, fixture['collection_pcd'].resolve())
            for bad in ('../map_demo.pcd', 'map_demo.txt', '/etc/passwd',
                        'm1_world/map123', 'm1_world/missing/map.pcd',
                        'm1_world/map2026122201/../../x'):
                with self.assertRaises(selfbuilt_maps.SelfbuiltMapError, msg=bad):
                    selfbuilt_maps.pcd_path(tmp, bad)

    def test_save_mapping_capture_names_per_world_day_and_sequential(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            day = time.strftime('%Y%m%d')
            staging_rel = 'data/console/saved_maps/mapping_save.pcd'
            staging = root / staging_rel
            for index in (1, 2):
                staging.parent.mkdir(parents=True, exist_ok=True)
                staging.write_bytes(pcd_bytes(4))
                info = selfbuilt_maps.save_mapping_capture(
                    root, staging_rel,
                    {'world': 'm1_world.world', 'tool': 'mapping_save',
                     'duration_s': 15, 'record_bag': False, 'voxel_stream': True},
                    run_id='run-%d' % index)
                expected = 'm1_world/map%s%02d' % (day, index)
                self.assertEqual(info['map_id'], expected)
                folder = (root / selfbuilt_maps.COLLECTIONS_REL / 'm1_world' /
                          ('map%s%02d' % (day, index)))
                self.assertTrue((folder / 'map.pcd').is_file())
                self.assertFalse(staging.exists())
                saved = json.loads((folder / 'info.json').read_text(encoding='utf-8'))
                self.assertEqual(saved['map_id'], expected)
                self.assertEqual(saved['world'], 'm1_world')
                self.assertEqual(saved['world_file'], 'm1_world.world')
                self.assertEqual(saved['pcd'], 'map.pcd')
                self.assertEqual(saved['points'], 4)
                self.assertEqual(saved['sha256'], hashlib.sha256(pcd_bytes(4)).hexdigest())
                self.assertEqual(saved['run_id'], 'run-%d' % index)
                self.assertTrue(saved['voxel_stream'])
                self.assertEqual(saved['frame_transform'], '0,0,0.45,0,15.0')
                self.assertEqual(info['path'],
                                 'data/maps/collections/m1_world/map%s%02d/map.pcd' % (day, index))
            staging.parent.mkdir(parents=True, exist_ok=True)
            staging.write_bytes(pcd_bytes(4))
            open_info = selfbuilt_maps.save_mapping_capture(
                root, staging_rel, {'world': 'open.world', 'tool': 'mapping_save'},
                run_id='run-open')
            self.assertEqual(open_info['map_id'], 'open/map%s01' % day)
            with self.assertRaises(selfbuilt_maps.SelfbuiltMapError):
                selfbuilt_maps.save_mapping_capture(root, staging_rel,
                                                    {'world': 'm1_world.world'})

    def test_list_pcds_and_catalog_group_by_world(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_json(root / 'subprojects/console/console/world_registry.json', {
                'schema': 'v8-world-registry/v1',
                'worlds': [{'id': 'm1_world', 'label': 'm1 世界（稀障平地）'},
                           {'id': 'open', 'label': 'two_floor_nav open'}],
            })
            make_collection_map(root, 'm1_world', 'm1_world.world', 'map2026122201')
            make_collection_map(root, 'm1_world', 'm1_world.world', 'map2026122202', points=5)
            make_collection_map(root, 'open', 'open.world', 'map2026122201', points=7)
            items = selfbuilt_maps.list_pcds(root)
            self.assertEqual({item['id'] for item in items},
                             {'m1_world/map2026122201', 'm1_world/map2026122202',
                              'open/map2026122201'})
            by_id = {item['id']: item for item in items}
            self.assertEqual(by_id['m1_world/map2026122202']['points'], 5)
            self.assertEqual(by_id['m1_world/map2026122202']['pcd'], 'map.pcd')
            self.assertEqual(by_id['open/map2026122201']['world_dir'], 'open')
            worlds = selfbuilt_maps.pcd_catalog(root)
            groups = {group['world']: group for group in worlds}
            self.assertEqual(list(groups), ['m1_world', 'open'])
            world = groups['m1_world']
            self.assertEqual(world['label'], 'm1 世界（稀障平地）')
            self.assertEqual(world['directory'],
                             str((root / selfbuilt_maps.COLLECTIONS_REL / 'm1_world').resolve()))
            self.assertEqual(world['count'], 2)
            self.assertEqual([item['map_name'] for item in world['pcds']],
                             ['map2026122202', 'map2026122201'])
            self.assertTrue(all(Path(item['path']).is_absolute()
                                for item in world['pcds']))
            self.assertEqual(world['pcds'][0]['points'], 5)
            self.assertEqual(groups['open']['label'], 'two_floor_nav open')


def prepare_convert_root(root, world_dir='m1_world', world_file='m1_world.world',
                         map_name='map2026122201'):
    root = Path(root)
    _folder, ref = make_collection_map(root, world_dir, world_file, map_name)
    template = root / TEMPLATE_REL
    template.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(REPO / TEMPLATE_REL, template)
    return root, ref


class ConvertPcdTests(unittest.TestCase):
    def test_convert_registers_selfbuilt_map_and_bt_app(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, ref = prepare_convert_root(tmp)
            map_id = 'selfbuilt_converted'
            commands = []

            def fake_runner(argv, **kwargs):
                commands.append((argv, kwargs))
                joined = argv[-1]
                self.assertIn('map_from_pcd.py', joined)
                self.assertIn('/data/maps/collections/m1_world/map2026122201/map.pcd', joined)
                for flag in ('--pcd-frame', 'camera_init', '--frame-transform',
                             '0,0,0.45,0,15.0', '--fill-gap-radius', '0.25',
                             '--absorb-near-floor', '0.30', '--start-x', '0',
                             '--start-y', '0', '--fill-start', '0,0',
                             '--obstacle-mode', 'full', '--register'):
                    self.assertIn(flag, joined)
                map_rel = '%s/%s_v1.json' % (selfbuilt_maps.GENERATED_REL, map_id)
                task_rel = '%s/%s_v1_task.json' % (selfbuilt_maps.GENERATED_REL, map_id)
                app_rel = '%s/%s_v1_app.yaml' % (selfbuilt_maps.GENERATED_REL, map_id)
                write_json(root / map_rel, map_payload(map_id))
                write_json(root / task_rel, task_payload(map_id))
                (root / app_rel).write_text('{}\n', encoding='utf-8')
                write_json(root / selfbuilt_maps.REGISTRY_REL, {
                    'schema': 'map_registry/v1',
                    'maps': [{'map_id': map_id, 'version': 1, 'path': map_rel,
                              'frame': 'map', 'surfaces': 1, 'sha256': 'b' * 64,
                              'label': 'mapped from map.pcd'}],
                })
                return type('Result', (), {'returncode': 0, 'stdout': 'converted ok',
                                           'stderr': ''})()

            result = selfbuilt_maps.convert_pcd(
                root, ref, map_id=map_id, runner=fake_runner)
            self.assertTrue(result['ok'])
            self.assertEqual(result['map_id'], map_id)
            self.assertEqual(result['collection_map'], ref)
            self.assertEqual(result['surfaces'], 1)
            self.assertEqual(result['obstacles'], 1)
            self.assertEqual(result['start']['xyz'], [0.5, 0.5, 0.0])
            self.assertEqual(commands[0][0][:3], ['docker', 'exec', selfbuilt_maps.CONTAINER])
            bt_app = json.loads((root / result['app']).read_text(encoding='utf-8'))
            self.assertEqual(bt_app['map'], {'id': map_id, 'version': 1})
            self.assertEqual(bt_app['map_registry'], selfbuilt_maps.REGISTRY_REL)
            self.assertEqual(bt_app['carrier']['world'],
                             selfbuilt_maps.world_spec('m1_world.world')['path'])
            self.assertIn('world_launch', bt_app['carrier'])
            registry = json.loads((root / selfbuilt_maps.REGISTRY_REL).read_text(encoding='utf-8'))
            entry = registry['maps'][0]
            self.assertTrue(entry['selfbuilt'])
            self.assertEqual(entry['world'], 'm1_world.world')
            self.assertEqual(entry['task'], result['task'])
            self.assertEqual(entry['bt_app'], result['app'])
            with self.assertRaises(selfbuilt_maps.SelfbuiltMapError):
                selfbuilt_maps.convert_pcd(root, ref, map_id=map_id, runner=fake_runner)
            with self.assertRaises(selfbuilt_maps.SelfbuiltMapError) as caught:
                selfbuilt_maps.convert_pcd(root, ref, 'open.world',
                                           map_id='selfbuilt_mismatch', runner=fake_runner)
            self.assertIn('belongs to', str(caught.exception))

    def test_open_world_keeps_step_height_absorb(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, ref = prepare_convert_root(
                tmp, world_dir='open', world_file='open.world', map_name='map2026122201')
            map_id = 'selfbuilt_open'
            seen = {}

            def fake_runner(argv, **kwargs):
                joined = argv[-1]
                seen['joined'] = joined
                map_rel = '%s/%s_v1.json' % (selfbuilt_maps.GENERATED_REL, map_id)
                task_rel = '%s/%s_v1_task.json' % (selfbuilt_maps.GENERATED_REL, map_id)
                write_json(root / map_rel, map_payload(map_id))
                write_json(root / task_rel, task_payload(map_id))
                write_json(root / selfbuilt_maps.REGISTRY_REL, {
                    'maps': [{'map_id': map_id, 'version': 1, 'path': map_rel,
                              'frame': 'map', 'surfaces': 1, 'sha256': 'c' * 64}]})
                return type('Result', (), {'returncode': 0, 'stdout': '', 'stderr': ''})()

            selfbuilt_maps.convert_pcd(root, ref, map_id=map_id, runner=fake_runner)
            self.assertIn('--absorb-near-floor 0.10', seen['joined'])
            self.assertIn('--fill-gap-radius 0.25', seen['joined'])


class SceneAndRunTests(unittest.TestCase):
    def test_selfbuilt_scenes_and_prepare_run_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fixture = make_selfbuilt_fixture(root)
            scenes = selfbuilt_maps.selfbuilt_scenes(root)
            self.assertEqual(len(scenes), 1)
            scene = scenes[0]
            self.assertEqual(scene['id'], 'selfbuilt_unit_v1')
            self.assertEqual(scene['map_id'], 'selfbuilt_unit')
            self.assertEqual(scene['default_initial_pose'], [0.5, 0.5, 0.0, 0.0])
            self.assertEqual(scene['default_goal_pose'], [0.6, 0.6, 0.0, 0.0])
            self.assertTrue(scene['selfbuilt'])
            run_id = 'run-unit-01'
            run_dir = root / 'data/console/scenario_runs' / run_id
            run_dir.mkdir(parents=True)
            task_rel, app_rel = selfbuilt_maps.prepare_run_inputs(
                root, run_dir, run_id, {
                    'task': fixture['task_rel'], 'app': fixture['app_rel'],
                    'map_json': fixture['map_rel'],
                    'initial_pose': [0.2, 0.3, 0.0, 90.0],
                    'goal_pose': [0.8, 0.7, 0.0, 45.0],
                    'task_id': 'free_nav_selfbuilt_unit_v1',
                })
            self.assertEqual(task_rel, 'data/console/scenario_runs/%s/task.json' % run_id)
            self.assertEqual(app_rel, 'data/console/scenario_runs/%s/app.yaml' % run_id)
            task = json.loads((run_dir / 'task.json').read_text(encoding='utf-8'))
            self.assertEqual(task['start'], {'xyz': [0.2, 0.3, 0.0], 'yaw': 90.0})
            self.assertEqual(task['goal']['xyz'], [0.8, 0.7, 0.0])
            self.assertEqual(task['goal']['yaw'], 45.0)
            self.assertEqual(task['goal']['surface_hint'], 'floor')
            self.assertEqual(task['goal']['surface_disambiguation'], 'explicit_hint')
            self.assertIn(run_id, task['task_id'])
            app = json.loads((run_dir / 'app.yaml').read_text(encoding='utf-8'))
            self.assertEqual(app['task'], task_rel)
            self.assertIn(run_id, app['name'])
            bad_dir = root / 'data/console/scenario_runs' / 'run-bad'
            bad_dir.mkdir(parents=True)
            with self.assertRaises(selfbuilt_maps.SelfbuiltMapError):
                selfbuilt_maps.prepare_run_inputs(
                    root, bad_dir, 'run-bad', {
                        'task': fixture['task_rel'], 'app': fixture['app_rel'],
                        'map_json': fixture['map_rel'],
                        'initial_pose': [0.2, 0.3, 0.0, 0.0],
                        'goal_pose': [5.0, 5.0, 0.0, 0.0],
                    })

    def test_free_catalog_and_prepare_dispatch_selfbuilt_navigation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_selfbuilt_fixture(root)
            catalog = test_tasks.free_catalog(root)
            scenes = {item['id']: item for item in catalog['navigation']['scenes']}
            self.assertIn('selfbuilt_unit_v1', scenes)
            self.assertTrue(scenes['selfbuilt_unit_v1']['selfbuilt'])
            prepared = test_tasks.prepare_dispatch({
                'flow': 'free', 'test_type': 'navigation',
                'idempotency_key': 'key-selfbuilt-nav-01',
                'scene': 'selfbuilt_unit_v1',
                'algorithms': {'mapping': 'prebuilt_map', 'localization': 'carrier',
                               'global': 'support', 'local': 'local_native'},
            }, root=root)
            self.assertEqual(prepared['kind'], 'mapped_app')
            self.assertEqual(prepared['test_type'], 'navigation')
            self.assertEqual(prepared['task_id'], 'free_nav_selfbuilt_unit_v1')
            mapped = prepared['mapped_request']
            self.assertEqual(mapped['scene'], 'selfbuilt_unit_v1')
            self.assertEqual(mapped['map_id'], 'selfbuilt_unit')
            self.assertEqual(mapped['map_version'], 1)
            self.assertEqual(mapped['world'], 'm1_world.world')
            self.assertEqual(mapped['app'], 'data/maps/generated/selfbuilt_unit_v1_bt_app.yaml')
            self.assertEqual(mapped['initial_pose'], [0.5, 0.5, 0.0, 0.0])
            self.assertEqual(mapped['goal_pose'], [0.6, 0.6, 0.0, 0.0])
            with self.assertRaises(test_tasks.TaskError):
                test_tasks.prepare_dispatch({
                    'flow': 'free', 'test_type': 'navigation',
                    'idempotency_key': 'key-selfbuilt-nav-02',
                    'scene': 'selfbuilt_unit_v1',
                    'algorithms': {'mapping': 'prebuilt_map', 'localization': 'carrier',
                                   'global': 'support', 'local': 'scan_planner'},
                }, root=root)

    def test_repo_catalog_does_not_hardcode_selfbuilt_maps(self):
        # Generated self-built maps live outside git; the repo catalog must stay
        # valid even with no self-built map registered.
        free = test_tasks.free_catalog(paths.REPO_ROOT)
        ids = [item['id'] for item in free['navigation']['scenes']]
        self.assertIn('two_floor_open', ids)
        self.assertTrue(all(not item.get('selfbuilt') or item['map_id'].startswith('selfbuilt_')
                            for item in free['navigation']['scenes']))


class PreviewIndexTests(unittest.TestCase):
    def test_support_preview_handles_asymmetric_origin(self):
        ops_dir = str(HERE / 'ops')
        if ops_dir not in sys.path:
            sys.path.insert(0, ops_dir)
        spec = importlib.util.spec_from_file_location(
            'console_build_maps_index', HERE / 'ops' / 'build_maps_index.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            module.OUT = root / 'assets/maps'
            map_path = root / 'map.json'
            write_json(map_path, {
                'map_id': 'selfbuilt_preview', 'map_version': 1,
                'resolution': 0.1, 'origin': [-1.0, -1.0, 0.0],
                'extent': {'width': 20, 'height': 20},
                'surfaces': [{
                    'surface_id': 'floor', 'z_reference': 0.0,
                    'traversability': 'supported',
                    'footprint': {'min_x': 0.5, 'min_y': 0.5,
                                  'max_x': 0.6, 'max_y': 0.6},
                    'cells': {'encoding': 'rle', 'runs': [[5, 5, 1]]},
                }],
                'obstacles': [],
            })
            info = module.support_preview(map_path, 'selfbuilt_preview')
            self.assertEqual(info['width'], 20)
            self.assertEqual(info['height'], 20)
            points = json.loads((root / 'assets/maps/selfbuilt_preview.points.json')
                                .read_text(encoding='utf-8'))['points']
            self.assertEqual(points, [[0.55, 0.55, 0.0]])


class SelfbuiltApiTest(AgentServerTestCase):
    @classmethod
    def prepare(cls, root):
        make_collection_map(root, 'm1_world', 'm1_world.world', 'map2026122201')

    @classmethod
    def env(cls, root):
        return dict(os.environ, ROS1_SLAM_CONSOLE_RUN=str(root / 'run'),
                    ROS1_SLAM_ROOT=str(root))

    def test_pcd_list_catalog_and_convert_reject_invalid_ref(self):
        code, payload = request('GET', self.base + '/api/maps/pcds')
        self.assertEqual(code, 200, payload)
        self.assertEqual([item['id'] for item in payload['pcds']],
                         ['m1_world/map2026122201'])
        self.assertEqual(payload['pcds'][0]['world'], 'm1_world.world')
        code, payload = request('GET', self.base + '/api/maps/pcd-catalog')
        self.assertEqual(code, 200, payload)
        self.assertEqual([group['world'] for group in payload['worlds']], ['m1_world'])
        self.assertEqual([item['map_name'] for item in payload['worlds'][0]['pcds']],
                         ['map2026122201'])
        self.assertTrue(Path(payload['worlds'][0]['pcds'][0]['path']).is_absolute())
        code, payload = post(self.base + '/api/maps/convert',
                             {'pcd': '../escape.pcd'})
        self.assertEqual(code, 400, payload)
        self.assertIn('invalid PCD map reference', payload['error'])
        code, payload = post(self.base + '/api/maps/convert',
                             {'pcd': 'm1_world/map2099010101'})
        self.assertEqual(code, 400, payload)
        self.assertIn('PCD map folder not found', payload['error'])
        code, payload = post(self.base + '/api/maps/convert',
                             {'pcd': 'm1_world/map2026122201', 'world': 'open.world'})
        self.assertEqual(code, 400, payload)
        self.assertIn('belongs to', payload['error'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
