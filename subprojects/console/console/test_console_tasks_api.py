#!/usr/bin/env python3
"""Console fixed test-task and free-scenario catalog/validation tests."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
import test_tasks  # noqa: E402
from console_http_test_support import AgentServerTestCase, request  # noqa: E402

def make_fixed_workspace(base):
    profile = base / '.profiles' / 'x86_sim'
    (base / 'install').mkdir(parents=True)
    profile.mkdir(parents=True)
    (base / 'install' / 'setup.bash').write_text('# fixture\n', encoding='utf-8')
    (profile / 'identity.json').write_text(json.dumps({
        'target': 'x86_sim',
        'paths': {'profile': '/opt/ros1-slam/ws/.profiles/x86_sim',
                  'install': '/opt/ros1-slam/ws/install'},
    }), encoding='utf-8')
    (profile / 'install.ready.json').write_text(
        json.dumps({'identity_sha256': '2' * 64}), encoding='utf-8')


class TestTasksApiTest(AgentServerTestCase):
    @classmethod
    def prepare(cls, root):
        cls.data = root / 'data'
        cls.ws = root / 'ws'
        cls.ws.mkdir(parents=True)
        make_fixed_workspace(cls.ws)

    @classmethod
    def env(cls, root):
        return dict(os.environ, ROS1_SLAM_CONSOLE_RUN=str(root), ROS1_SLAM_CONSOLE_DATA=str(cls.data),
                    R5_WORKSPACE=str(cls.ws))

    def test_catalog_lists_flat_fixed_tasks_and_free_catalog(self):
        code, payload = request('GET', self.base + '/api/tasks/catalog')
        self.assertEqual(code, 200, payload)
        self.assertTrue(payload['ok'])
        fixed = {task['id']: task for task in payload['fixed']}
        self.assertEqual(list(fixed), [
            'two_floor_upstairs', 'two_floor_downstairs', 'two_floor_upper_detour',
            'sim_mapping_auto', 'sim_world_test_yard', 'loc_sim_hdl',
            'r5_gate', 'r5_matrix'])
        detour = fixed['two_floor_upper_detour']
        pose = next(param['default'] for param in detour['params'] if param['id'] == 'initial_pose')
        self.assertEqual(pose, [-4.7, -3., 1.1, 0.])
        upstairs = fixed['two_floor_upstairs']
        self.assertEqual([param['id'] for param in upstairs['params']],
                         ['mapping', 'localization', 'global', 'local', 'initial_pose',
                          'bt_tree', 'visualize'])
        visualize_param = next(param for param in upstairs['params']
                               if param['id'] == 'visualize')
        self.assertTrue(visualize_param['default'])
        self.assertIn('scan_planner', [opt['id'] for opt in upstairs['params'][3]['options']])
        self.assertEqual([opt['id'] for opt in upstairs['params'][0]['options']], ['prebuilt_map'])
        self.assertEqual([opt['id'] for opt in upstairs['params'][2]['options']], ['support', 'pct'])
        self.assertEqual([p['id'] for p in fixed['sim_mapping_auto']['params']],
                         ['world', 'duration_s', 'record_bag'])
        self.assertEqual([opt['id'] for opt in fixed['sim_mapping_auto']['params'][0]['options']],
                         ['m1_world.world', 'm1_world_v2.world'])
        self.assertEqual(fixed['sim_mapping_auto']['params'][0]['default'], 'm1_world.world')
        self.assertEqual([p['id'] for p in fixed['sim_world_test_yard']['params']],
                         ['duration_s', 'record_bag'])
        self.assertEqual([p['id'] for p in fixed['loc_sim_hdl']['params']],
                         ['duration_s', 'record_bag'])
        self.assertEqual([param['id'] for param in fixed['r5_gate']['params']], [])
        self.assertEqual(fixed['r5_matrix']['params'], [])
        free = payload['free']
        self.assertEqual([item['id'] for item in free['test_types']],
                         ['navigation', 'mapping', 'localization'])
        self.assertTrue(all(item['enabled'] for item in free['test_types'][:2]))
        self.assertFalse(free['test_types'][2]['enabled'])
        self.assertIn('暂无适配器', free['test_types'][2]['reason'])
        nav = free['navigation']
        declared = [scene for scene in nav['scenes'] if not scene.get('selfbuilt')]
        self.assertEqual([scene['id'] for scene in declared], ['two_floor_open'])
        for scene in nav['scenes']:
            if scene.get('selfbuilt'):
                self.assertEqual(scene['prior_map_source'], 'selfbuilt_pcd')
        self.assertEqual(set(nav['algorithms']), {'global', 'local'})
        self.assertIn('support', {opt['id'] for opt in nav['algorithms']['global']})
        self.assertIn('scan_planner', {opt['id'] for opt in nav['algorithms']['local']})
        self.assertNotIn('mapping', nav['algorithms'])
        self.assertNotIn('localization', nav['algorithms'])
        self.assertEqual(nav['defaults']['algorithms'],
                         {'global': 'support', 'local': 'local_native'})
        self.assertTrue(nav['defaults']['visualize'])
        self.assertEqual({opt['id'] for opt in nav['algorithms']['local']},
                         {'local_native', 'scan_planner'})
        self.assertEqual(nav['bt_trees'], [{'id': 'navigate_with_planner.xml',
                                            'name': 'navigate_with_planner.xml',
                                            'label': 'navigate_with_planner.xml'}])
        self.assertTrue(nav['initial_points'] and nav['goal_points'])
        default_scene = declared[0]
        self.assertEqual(default_scene['envelope']['robot_radius_m'], 0.35)
        self.assertEqual(default_scene['pcd_map_count'], len(default_scene['pcd_map_names']))
        self.assertEqual(default_scene['prior_map_source'], 'declared_geometry')
        self.assertNotIn('tools', nav)
        self.assertEqual([item['id'] for item in free['mapping']['tools']], ['mapping_save'])
        self.assertEqual(free['mapping']['defaults']['tool'], 'mapping_save')
        self.assertTrue(free['mapping']['defaults']['manual'])
        self.assertNotIn('duration_s', free['mapping']['defaults'])
        self.assertNotIn('goal_pose', free['mapping']['defaults'])
        self.assertFalse(free['localization']['enabled'])
        self.assertIn('暂无适配器', free['localization']['reason'])

    def test_prepare_fixed_two_floor_uses_bt_and_only_declared_params(self):
        prepared = test_tasks.prepare_dispatch({
            'flow': 'fixed', 'idempotency_key': 'key-fixed-up-01',
            'task_id': 'two_floor_upstairs',
            'params': {
                'global': 'PCT 断层（CPU 版）', 'local': 'local_native',
                'localization': 'carrier', 'initial_pose': '5.0,1.0,0.2,0.0',
                'bt_tree': 'navigate_with_planner.xml', 'visualize': True,
            },
        }, root=REPO)
        self.assertEqual(prepared['kind'], 'scenario')
        req = prepared['scenario_request']
        self.assertEqual(req['scenario'], 'two_floor')
        self.assertEqual(req['case'], 'upstairs')
        self.assertEqual(req['algorithm'], 'pct')
        self.assertEqual(req['roles'], {'mapping': 'prebuilt_map', 'localization': 'carrier',
                                        'global': 'pct', 'local': 'local_native'})
        self.assertEqual(req['bt_tree'], 'navigate_with_planner.xml')
        self.assertEqual(req['window_id'], 'T20261219-BT-upstairs')
        self.assertEqual(req['initial_pose'], [5.0, 1.0, 0.2, 0.0])
        self.assertTrue(req['visualize'])
        self.assertEqual(req['task_kind'], 'fixed')
        self.assertRegex(req['traversability_view'], r'^tm-[0-9a-f]{16}$')
        default = test_tasks.prepare_dispatch({
            'flow': 'fixed', 'idempotency_key': 'key-fixed-up-02',
            'task_id': 'two_floor_upstairs',
        }, root=REPO)
        self.assertNotIn('initial_pose', default['scenario_request'])
        self.assertEqual(default['scenario_request']['roles']['global'], 'support')
        self.assertTrue(default['scenario_request']['visualize'])

    def test_prepare_two_floor_scan_local(self):
        prepared = test_tasks.prepare_dispatch({
            'flow': 'fixed', 'idempotency_key': 'key-fixed-scan-up-01',
            'task_id': 'two_floor_upstairs',
            'params': {'global': 'Support 3D 支撑图', 'local': 'scan_planner',
                       'localization': 'carrier', 'mapping': 'prebuilt_map',
                       'bt_tree': 'navigate_with_planner.xml', 'visualize': False},
        }, root=REPO)
        req = prepared['scenario_request']
        self.assertEqual(req['roles']['local'], 'scan_planner')
        self.assertEqual(req['roles']['mapping'], 'prebuilt_map')
        with self.assertRaises(test_tasks.TaskError):
            test_tasks.prepare_dispatch({
                'flow': 'fixed', 'idempotency_key': 'key-fixed-bad-local-01',
                'task_id': 'two_floor_upstairs',
                'params': {'global': 'support', 'local': 'scan_planner',
                           'localization': 'hdl', 'mapping': 'prebuilt_map'},
            }, root=REPO)

    def test_prepare_fixed_and_free_simulation_tools(self):
        fixed_tool = test_tasks.prepare_dispatch({
            'flow': 'fixed', 'idempotency_key': 'key-sim-tool-01',
            'task_id': 'sim_world_test_yard',
            'params': {'duration_s': 20, 'record_bag': True},
        }, root=REPO)
        self.assertEqual(fixed_tool['kind'], 'sim_tool')
        self.assertEqual(fixed_tool['tool_request']['tool'], 'stairstudy')
        self.assertEqual(fixed_tool['tool_request']['duration_s'], 20.0)
        self.assertTrue(fixed_tool['tool_request']['record_bag'])
        self.assertEqual(fixed_tool['tool_request']['task_kind'], 'fixed')
        fixed_auto = test_tasks.prepare_dispatch({
            'flow': 'fixed', 'idempotency_key': 'key-sim-tool-auto-01',
            'task_id': 'sim_mapping_auto',
            'params': {'world': 'm1_world_v2.world', 'duration_s': 20, 'record_bag': True},
        }, root=REPO)
        self.assertEqual(fixed_auto['kind'], 'sim_tool')
        self.assertEqual(fixed_auto['tool_request']['tool'], 'mapping_auto')
        self.assertEqual(fixed_auto['tool_request']['world'], 'm1_world_v2.world')
        self.assertEqual(fixed_auto['tool_request']['manual'], False)
        self.assertEqual(fixed_auto['tool_request']['duration_s'], 20.0)
        self.assertTrue(fixed_auto['tool_request']['record_bag'])
        free_mapping = test_tasks.prepare_dispatch({
            'flow': 'free', 'test_type': 'mapping',
            'idempotency_key': 'key-free-mapping-01',
            'tool': 'mapping_save', 'world': 'm1_world.world',
            'record_bag': True,
        }, root=REPO)
        self.assertEqual(free_mapping['kind'], 'sim_tool')
        self.assertEqual(free_mapping['test_type'], 'mapping')
        self.assertEqual(free_mapping['task_id'], 'free_mapping_mapping_save')
        self.assertEqual(free_mapping['tool_request']['tool'], 'mapping_save')
        self.assertEqual(free_mapping['tool_request']['task_kind'], 'free_mapping')
        self.assertTrue(free_mapping['tool_request']['manual'])
        self.assertIsNone(free_mapping['tool_request']['duration_s'])
        for body in (
            {'flow': 'fixed', 'idempotency_key': 'key-bad-tool-1',
             'task_id': 'sim_world_nist_s020x170',
             'params': {'duration_s': 12, 'record_bag': True}},
            {'flow': 'fixed', 'idempotency_key': 'key-bad-tool-2',
             'task_id': 'sim_world_test_yard', 'params': {'duration_s': 1}},
            {'flow': 'free', 'test_type': 'mapping', 'idempotency_key': 'key-bad-tool-3',
             'tool': 'unknown'},
            {'flow': 'fixed', 'idempotency_key': 'key-bad-tool-2b',
             'task_id': 'sim_mapping_auto',
             'params': {'world': 'open.world', 'duration_s': 12, 'record_bag': True}},
            {'flow': 'free', 'test_type': 'mapping', 'idempotency_key': 'key-bad-tool-4',
             'tool': 'mapping_save', 'duration_s': 4},
            {'flow': 'free', 'test_type': 'mapping', 'idempotency_key': 'key-bad-tool-4b',
             'tool': 'mapping_save', 'manual': False},
            {'flow': 'free', 'test_type': 'mapping', 'idempotency_key': 'key-bad-tool-4c',
             'tool': 'mapping_auto'},
            {'flow': 'free', 'test_type': 'mapping', 'idempotency_key': 'key-bad-tool-5',
             'tool': 'mapping_save', 'record_bag': 'yes'},
            {'flow': 'free', 'test_type': 'mapping', 'idempotency_key': 'key-bad-tool-6',
             'tool': 'mapping_save', 'goal_pose': [-2, -2, 0, 0]},
            {'flow': 'free', 'test_type': 'navigation', 'idempotency_key': 'key-bad-nav-1',
             'duration_s': 12},
            {'flow': 'free', 'test_type': 'localization', 'idempotency_key': 'key-bad-loc-1'},
            {'flow': 'free', 'idempotency_key': 'key-bad-type-1'},
            {'flow': 'free', 'task_type': 'tool', 'idempotency_key': 'key-bad-type-2',
             'tool': 'mapping_save'},
        ):
            with self.assertRaises(test_tasks.TaskError, msg=body):
                test_tasks.prepare_dispatch(body, root=REPO)

    def test_prepare_fixed_r5(self):
        gate = test_tasks.prepare_dispatch({
            'flow': 'fixed', 'idempotency_key': 'key-r5-gate-01', 'task_id': 'r5_gate',
        }, root=REPO)
        self.assertEqual(gate['kind'], 'r5_gate')
        with mock.patch.dict(os.environ, {'R5_WORKSPACE': str(self.ws)}):
            matrix = test_tasks.prepare_dispatch({
                'flow': 'fixed', 'idempotency_key': 'key-r5-mat-01', 'task_id': 'r5_matrix',
            }, root=REPO)
        self.assertEqual(matrix['kind'], 'r5_matrix')
        self.assertEqual(matrix['r5_body'], {})

    def test_free_navigation_mapping_localization_are_fixed_gazebo_bindings(self):
        prepared = test_tasks.prepare_dispatch({
            'flow': 'free', 'test_type': 'navigation', 'idempotency_key': 'key-free-fixed-01',
            'scene': 'two_floor_open',
            'algorithms': {'global': 'support', 'local': 'local_native'},
        }, root=REPO)
        self.assertTrue(prepared['scenario_request']['visualize'])
        self.assertEqual(prepared['scenario_request']['roles'],
                         {'mapping': 'prebuilt_map', 'localization': 'carrier',
                          'global': 'support', 'local': 'local_native'})
        opted_out = test_tasks.prepare_dispatch({
            'flow': 'free', 'test_type': 'navigation', 'idempotency_key': 'key-free-fixed-off-01',
            'scene': 'two_floor_open', 'visualize': False,
        }, root=REPO)
        self.assertFalse(opted_out['scenario_request']['visualize'])
        for role, bad in (('mapping', 'super_lio'), ('localization', 'hdl')):
            with self.assertRaises(test_tasks.TaskError):
                test_tasks.prepare_dispatch({
                    'flow': 'free', 'test_type': 'navigation',
                    'idempotency_key': 'key-free-fixed-bad-' + role,
                    'scene': 'two_floor_open',
                    'algorithms': {'global': 'support', 'local': 'local_native', role: bad},
                }, root=REPO)

    def test_prepare_free_scenario_by_names_and_ids(self):
        prepared = test_tasks.prepare_dispatch({
            'flow': 'free', 'test_type': 'navigation', 'idempotency_key': 'key-free-0001',
            'scene': 'two_floor_open', 'initial_pose': [-6.0, 1.0, 1.1, 0.0],
            'goal_pose': [5.1, 1.1, 0.0, 0.0],
            'algorithms': {'mapping': 'prebuilt_map', 'localization': 'carrier',
                           'global': 'PCT 断层（CPU 版）', 'local': 'local_native'},
            'bt_tree': 'navigate_with_planner.xml', 'visualize': True,
        }, root=REPO)
        req = prepared['scenario_request']
        self.assertEqual(req['task_kind'], 'free_nav')
        self.assertEqual(req['case'], 'upstairs')
        self.assertEqual(req['algorithm'], 'pct')
        self.assertEqual(req['initial_pose'], [-6.0, 1.0, 1.1, 0.0])
        self.assertEqual(req['goal_pose'], [5.1, 1.1, 0.0, 0.0])
        self.assertEqual(req['window_id'], 'T20261219-BT-upstairs')
        self.assertTrue(req['visualize'])
        self.assertRegex(req['traversability_view'], r'^tm-[0-9a-f]{16}$')

    def test_prepare_rejects_bad_requests(self):
        bad = [
            {'flow': 'fixed', 'idempotency_key': 'key-bad-0001', 'task_id': 'missing'},
            {'flow': 'fixed', 'idempotency_key': 'key-bad-0002', 'task_id': 'r5_gate',
             'params': {'unknown': 1}},
            {'flow': 'fixed', 'idempotency_key': 'key-bad-0003', 'task_id': 'two_floor_upstairs',
             'params': {'global': 'missing', 'local': 'local_native', 'localization': 'carrier',
                        'initial_pose': '5,1,0,0', 'bt_tree': 'navigate_with_planner.xml',
                        'visualize': False}},
            {'flow': 'fixed', 'idempotency_key': 'key-bad-0003b', 'task_id': 'retired_task'},
            {'flow': 'fixed', 'idempotency_key': 'key-bad-0004', 'task_id': 'two_floor_upstairs',
             'params': {'initial_pose': '5,1,0'}},
            {'flow': 'free', 'test_type': 'navigation', 'idempotency_key': 'key-bad-0005',
             'scene': 'missing'},
            {'flow': 'free', 'test_type': 'navigation', 'idempotency_key': 'key-bad-0006',
             'scene': 'two_floor_open', 'algorithms': {'global': 'missing'}},
            {'flow': 'free', 'test_type': 'navigation', 'idempotency_key': 'key-bad-0007',
             'scene': 'two_floor_open', 'bt_tree': 'missing.xml'},
            {'flow': 'free', 'test_type': 'navigation', 'idempotency_key': 'key-bad-0007b',
             'scene': 'two_floor_open', 'bt_tree': 'navigate_single_goal.xml'},
            {'flow': 'free', 'test_type': 'localization', 'idempotency_key': 'key-bad-0007d'},
            {'flow': 'fixed', 'idempotency_key': 'key-bad-0007c',
             'task_id': 'two_floor_upstairs',
             'params': {'bt_tree': 'navigate_single_goal.xml'}},
            {'flow': 'fixed', 'idempotency_key': 'key-bad-0008', 'task_id': 'r5_matrix',
             'params': {'generation': 'bad'}},
            {'flow': 'bad', 'idempotency_key': 'key-bad-0009'},
        ]
        for body in bad:
            with self.assertRaises(test_tasks.TaskError, msg=body):
                test_tasks.prepare_dispatch(body, root=REPO)

    def test_api_dispatch_negative_controls_and_run_detail_with_live(self):
        bad = {'flow': 'fixed', 'idempotency_key': 'key-http-0001', 'task_id': 'missing'}
        code, payload = request('POST', self.base + '/api/tasks/dispatch', bad)
        self.assertEqual(code, 400, payload)
        code, _ = request('POST', self.base + '/api/tasks/dispatch',
                          {'flow': 'fixed', 'idempotency_key': 'key-http-0002',
                           'task_id': 'r5_gate'},
                          headers={'Origin': 'http://evil.example'})
        self.assertEqual(code, 403)
        code, _ = request('POST', self.base + '/api/tasks/dispatch',
                          {'flow': 'fixed', 'idempotency_key': 'key-http-0003',
                           'task_id': 'r5_gate'},
                          headers={'Content-Type': 'text/plain'})
        self.assertEqual(code, 415)
        run_id = 'run-20261219-020202-abcdef'
        runs = self.data / 'scenario_runs'
        run_dir = runs / run_id
        run_dir.mkdir(parents=True)
        state = {'ok': True, 'run_id': run_id, 'status': 'running', 'task_kind': 'fixed',
                 'task_id': 'two_floor_upstairs', 'task_label': 'two_floor / upstairs（上楼）',
                 'visualize': True, 'scenario': 'two_floor', 'case': 'upstairs'}
        (runs / (run_id + '.json')).write_text(json.dumps(state), encoding='utf-8')
        (runs / (run_id + '.log')).write_text('task log line\n', encoding='utf-8')
        live = {'schema': 'console_live/v1', 'pose': {'x': 1.0, 'y': 2.0, 'z': 0.0, 'yaw': 0.0},
                'bt_status': 'seq=1 status=RUNNING node=request_path'}
        (run_dir / 'live.json').write_text(json.dumps(live), encoding='utf-8')
        code, payload = request('GET', self.base + '/api/tasks/runs/' + run_id)
        self.assertEqual(code, 200)
        self.assertEqual(payload['run']['task_id'], 'two_floor_upstairs')
        self.assertIn('task log line', payload['log'])
        self.assertEqual(payload['live']['pose']['x'], 1.0)
        code, payload = request('GET', self.base + '/api/tasks/runs/' + run_id + '/live')
        self.assertEqual(code, 200)
        self.assertEqual(payload['live']['bt_status'], live['bt_status'])
        code, _ = request('GET', self.base + '/api/tasks/runs/run-unknown-000001/live')
        self.assertEqual(code, 404)

    def test_command_builder_adds_initial_goal_pose_and_live_metadata(self):
        import agent
        import scenarios
        req = test_tasks.prepare_dispatch({
            'flow': 'free', 'test_type': 'navigation', 'idempotency_key': 'key-builder-free-01',
            'scene': 'two_floor_open', 'initial_pose': [5, 1, 0, 0],
            'goal_pose': [-5.9, 1.1, 1.1, 0],
            'algorithms': {'mapping': 'prebuilt_map', 'localization': 'carrier',
                           'global': 'support', 'local': 'local_native'},
            'bt_tree': 'navigate_with_planner.xml', 'visualize': True,
        }, root=REPO)
        normalized = scenarios.validate_request(req['scenario_request'], root=REPO)
        with tempfile.TemporaryDirectory(prefix='test-tasks-', dir=REPO) as tmp:
            data = Path(tmp) / 'data'
            data.mkdir()
            plan = scenarios.build_dispatch(
                normalized, root=REPO, data_dir=data, run_id='run-20261219-020303-abcdef',
                container_root='/opt/ros1-slam')
        joined = ' '.join(plan['argv'])
        self.assertNotIn('--orchestrator', joined)
        self.assertIn('--initial-pose=5.0,1.0,0.0,0.0', joined)
        self.assertIn('--goal-pose=-5.9,1.1,1.1,0.0', joined)
        self.assertIn('--traversability-view', joined)
        self.assertIn('open.x86_sim.v1.json', joined)
        self.assertIn('--traversability-profile', joined)
        self.assertIn('--traversability-policy', joined)
        self.assertEqual(plan['live']['master_port'], 11657)
        self.assertTrue(plan['visualize'])
        self.assertTrue(plan['live']['container_out'].endswith('/live.json'))

    def test_dispatch_test_task_delegates_scenario_and_r5(self):
        import agent
        scenario_request = {'idempotency_key': 'key-dispatch-0001'}
        with mock.patch.object(agent.test_tasks, 'prepare_dispatch',
                               return_value={'flow': 'fixed', 'kind': 'scenario',
                                             'task_id': 'two_floor_upstairs',
                                             'scenario_request': scenario_request}), \
                mock.patch.object(agent, 'dispatch_scenario',
                                  return_value=(202, {'ok': True, 'run': {'run_id': 'r1'}})) as dispatch:
            code, payload = agent.dispatch_test_task('127.0.0.1', {
                'flow': 'fixed', 'idempotency_key': 'key-dispatch-0001'})
            self.assertEqual(code, 202)
            self.assertEqual(payload['run']['run_id'], 'r1')
            dispatch.assert_called_once_with('127.0.0.1', scenario_request)
        with mock.patch.object(agent.test_tasks, 'prepare_dispatch',
                               return_value={'flow': 'fixed', 'kind': 'r5_gate',
                                             'task_id': 'r5_gate', 'r5_body': {}}), \
                mock.patch.object(agent, 'launch_r5_task',
                                  return_value=(202, {'ok': True, 'run': {'run_id': 'r2'}})) as launch:
            code, payload = agent.dispatch_test_task('127.0.0.1', {
                'flow': 'fixed', 'idempotency_key': 'key-dispatch-0002'})
            self.assertEqual(code, 202)
            launch.assert_called_once_with('127.0.0.1', 'gate', {})
        tool_request = {'idempotency_key': 'key-dispatch-0003', 'tool': 'mapping_save'}
        with mock.patch.object(agent.test_tasks, 'prepare_dispatch',
                               return_value={'flow': 'free', 'kind': 'sim_tool',
                                             'task_id': 'free_mapping_mapping_save',
                                             'tool_request': tool_request}), \
                mock.patch.object(agent, 'launch_sim_tool_task',
                                  return_value=(202, {'ok': True, 'run': {'run_id': 'r3'}})) as tool:
            code, payload = agent.dispatch_test_task('127.0.0.1', {
                'flow': 'free', 'test_type': 'mapping',
                'idempotency_key': 'key-dispatch-0003'})
            self.assertEqual(code, 202)
            self.assertEqual(payload['run']['run_id'], 'r3')
            tool.assert_called_once_with('127.0.0.1', tool_request)


if __name__ == '__main__':
    unittest.main()
