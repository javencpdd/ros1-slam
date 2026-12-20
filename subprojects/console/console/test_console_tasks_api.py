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

GEN = 'a' * 64


def make_generation(base):
    gen = base / GEN
    (gen / 'install').mkdir(parents=True)
    (gen / 'install' / 'setup.bash').write_text('# fixture\n', encoding='utf-8')
    (gen / 'identity.json').write_text('{}', encoding='utf-8')
    (gen / 'install.ready.json').write_text(
        json.dumps({'identity_sha256': '2' * 64}), encoding='utf-8')


class TestTasksApiTest(AgentServerTestCase):
    @classmethod
    def prepare(cls, root):
        cls.data = root / 'data'
        cls.ws = root / 'ws'
        cls.ws.mkdir(parents=True)
        make_generation(cls.ws)

    @classmethod
    def env(cls, root):
        return dict(os.environ, ROS1_SLAM_CONSOLE_RUN=str(root), ROS1_SLAM_CONSOLE_DATA=str(cls.data),
                    WORKSPACES_ROOT=str(cls.ws))

    def test_catalog_lists_flat_fixed_tasks_and_free_catalog(self):
        code, payload = request('GET', self.base + '/api/tasks/catalog')
        self.assertEqual(code, 200, payload)
        self.assertTrue(payload['ok'])
        fixed = {task['id']: task for task in payload['fixed']}
        self.assertEqual(list(fixed), [
            'two_floor_upstairs', 'two_floor_downstairs', 'two_floor_upper_detour',
            'two_floor_blocked', 'p4_hdl_suite', 'far_scan_m1',
            'scan_nav_flat', 'scan_nav_ramp',
            'sim_world_test_yard', 'sim_world_nist_s020x170', 'loc_sim_hdl',
            'r5_gate', 'r5_matrix'])
        upstairs = fixed['two_floor_upstairs']
        self.assertEqual([param['id'] for param in upstairs['params']],
                         ['mapping', 'localization', 'global', 'local', 'initial_pose',
                          'bt_tree', 'visualize'])
        self.assertIn('scan_planner', [opt['id'] for opt in upstairs['params'][3]['options']])
        self.assertIn('faster_lio', [opt['id'] for opt in upstairs['params'][0]['options']])
        self.assertEqual(fixed['p4_hdl_suite']['params'][0]['id'], 'visualize')
        self.assertEqual([p['id'] for p in fixed['sim_world_test_yard']['params']],
                         ['duration_s', 'record_bag'])
        self.assertEqual([p['id'] for p in fixed['sim_world_nist_s020x170']['params']],
                         ['duration_s'])
        self.assertEqual([p['id'] for p in fixed['loc_sim_hdl']['params']],
                         ['duration_s', 'record_bag', 'voxel_stream'])
        self.assertEqual([param['id'] for param in fixed['r5_gate']['params']], [])
        self.assertEqual(fixed['r5_matrix']['params'][0]['default'], GEN)
        free = payload['free']
        self.assertEqual([scene['id'] for scene in free['scenes']],
                         ['two_floor_open', 'two_floor_blocked'])
        blocked = next(scene for scene in free['scenes'] if scene['id'] == 'two_floor_blocked')
        self.assertIn([-2.0, -2.0, 0.0, 0.0], blocked['goal_points'])
        self.assertEqual(blocked['default_goal_pose'], [-2.0, -2.0, 0.0, 0.0])
        self.assertEqual({role for role in free['algorithms']},
                         {'mapping', 'localization', 'global', 'local'})
        self.assertIn('support', {opt['id'] for opt in free['algorithms']['global']})
        self.assertIn('scan_planner', {opt['id'] for opt in free['algorithms']['local']})
        self.assertIn('faster_lio', {opt['id'] for opt in free['algorithms']['mapping']})
        self.assertEqual([item['id'] for item in free['tools']], ['mapping_save'])
        self.assertEqual(free['defaults']['tool'], 'mapping_save')
        self.assertEqual(free['bt_trees'], [{'id': 'navigate_with_planner.xml',
                                             'name': 'navigate_with_planner.xml',
                                             'label': 'navigate_with_planner.xml'}])
        self.assertTrue(free['initial_points'] and free['goal_points'])

    def test_prepare_fixed_two_floor_uses_bt_and_only_declared_params(self):
        prepared = test_tasks.prepare_dispatch({
            'flow': 'fixed', 'idempotency_key': 'key-fixed-up-01',
            'task_id': 'two_floor_upstairs',
            'params': {
                'global': 'PCT 断层（洁净室 CPU）', 'local': 'local_native',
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
        default = test_tasks.prepare_dispatch({
            'flow': 'fixed', 'idempotency_key': 'key-fixed-up-02',
            'task_id': 'two_floor_upstairs',
        }, root=REPO)
        self.assertNotIn('initial_pose', default['scenario_request'])
        self.assertEqual(default['scenario_request']['roles']['global'], 'support')

    def test_prepare_two_floor_scan_local_and_scan_nav(self):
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
        scan = test_tasks.prepare_dispatch({
            'flow': 'fixed', 'idempotency_key': 'key-scan-flat-01',
            'task_id': 'scan_nav_flat',
        }, root=REPO)
        self.assertEqual(scan['scenario_request']['scenario'], 'scan_nav')
        self.assertEqual(scan['scenario_request']['case'], 'flat')
        self.assertEqual(scan['scenario_request']['roles']['local'], 'scan_planner')
        with self.assertRaisesRegex(test_tasks.TaskError, 'no .* adapter'):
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
        self.assertFalse(fixed_tool['tool_request']['voxel_stream'])
        self.assertEqual(fixed_tool['tool_request']['task_kind'], 'fixed')
        nist = test_tasks.prepare_dispatch({
            'flow': 'fixed', 'idempotency_key': 'key-sim-tool-02',
            'task_id': 'sim_world_nist_s020x170', 'params': {'duration_s': 12},
        }, root=REPO)
        self.assertEqual(nist['tool_request']['tool'], 'sim_nist_s020x170')
        self.assertFalse(nist['tool_request']['record_bag'])
        free_tool = test_tasks.prepare_dispatch({
            'flow': 'free', 'task_type': 'tool', 'idempotency_key': 'key-free-tool-01',
            'tool': 'mapping_save', 'duration_s': 12,
            'record_bag': True, 'voxel_stream': True,
        }, root=REPO)
        self.assertEqual(free_tool['kind'], 'sim_tool')
        self.assertEqual(free_tool['task_id'], 'free_tool_mapping_save')
        self.assertEqual(free_tool['tool_request']['tool'], 'mapping_save')
        self.assertEqual(free_tool['tool_request']['task_kind'], 'free')
        for body in (
            {'flow': 'fixed', 'idempotency_key': 'key-bad-tool-1',
             'task_id': 'sim_world_nist_s020x170',
             'params': {'duration_s': 12, 'record_bag': True}},
            {'flow': 'fixed', 'idempotency_key': 'key-bad-tool-2',
             'task_id': 'sim_world_test_yard', 'params': {'duration_s': 1}},
            {'flow': 'free', 'task_type': 'tool', 'idempotency_key': 'key-bad-tool-3',
             'tool': 'unknown'},
            {'flow': 'free', 'task_type': 'tool', 'idempotency_key': 'key-bad-tool-4',
             'tool': 'mapping_save', 'duration_s': 4},
            {'flow': 'free', 'task_type': 'tool', 'idempotency_key': 'key-bad-tool-5',
             'tool': 'mapping_save', 'record_bag': 'yes'},
        ):
            with self.assertRaises(test_tasks.TaskError, msg=body):
                test_tasks.prepare_dispatch(body, root=REPO)

    def test_prepare_fixed_p4_far_and_r5(self):
        p4 = test_tasks.prepare_dispatch({
            'flow': 'fixed', 'idempotency_key': 'key-p4-suite-01',
            'task_id': 'p4_hdl_suite', 'params': {'visualize': False},
        }, root=REPO)
        self.assertEqual(p4['scenario_request']['scenario'], 'p4_hdl_suite')
        far = test_tasks.prepare_dispatch({
            'flow': 'fixed', 'idempotency_key': 'key-far-m1-01',
            'task_id': 'far_scan_m1',
            'params': {'mapping': 'faster_lio', 'localization': 'mcl_3dl',
                       'global': 'far_scan', 'local': 'scan_planner', 'visualize': False},
        }, root=REPO)
        self.assertEqual(far['scenario_request']['roles']['mapping'], 'faster_lio')
        self.assertEqual(far['scenario_request']['scenario'], 'far_scan')
        gate = test_tasks.prepare_dispatch({
            'flow': 'fixed', 'idempotency_key': 'key-r5-gate-01', 'task_id': 'r5_gate',
        }, root=REPO)
        self.assertEqual(gate['kind'], 'r5_gate')
        with mock.patch.dict(os.environ, {'WORKSPACES_ROOT': str(self.ws)}):
            matrix = test_tasks.prepare_dispatch({
                'flow': 'fixed', 'idempotency_key': 'key-r5-mat-01', 'task_id': 'r5_matrix',
                'params': {'generation': GEN},
            }, root=REPO)
        self.assertEqual(matrix['kind'], 'r5_matrix')
        self.assertEqual(matrix['r5_body'], {'generation': GEN})

    def test_prepare_free_scenario_by_names_and_ids(self):
        prepared = test_tasks.prepare_dispatch({
            'flow': 'free', 'idempotency_key': 'key-free-0001',
            'scene': 'two_floor_open', 'initial_pose': [-6.0, 1.0, 1.1, 0.0],
            'goal_pose': [5.1, 1.1, 0.0, 0.0],
            'algorithms': {'mapping': 'prebuilt_map', 'localization': 'carrier',
                           'global': 'PCT 断层（洁净室 CPU）', 'local': 'local_native'},
            'bt_tree': 'navigate_with_planner.xml', 'visualize': True,
        }, root=REPO)
        req = prepared['scenario_request']
        self.assertEqual(req['task_kind'], 'free')
        self.assertEqual(req['case'], 'upstairs')
        self.assertEqual(req['algorithm'], 'pct')
        self.assertEqual(req['initial_pose'], [-6.0, 1.0, 1.1, 0.0])
        self.assertEqual(req['goal_pose'], [5.1, 1.1, 0.0, 0.0])
        self.assertEqual(req['window_id'], 'T20261219-BT-upstairs')
        self.assertTrue(req['visualize'])

    def test_prepare_rejects_bad_requests(self):
        bad = [
            {'flow': 'fixed', 'idempotency_key': 'key-bad-0001', 'task_id': 'missing'},
            {'flow': 'fixed', 'idempotency_key': 'key-bad-0002', 'task_id': 'r5_gate',
             'params': {'unknown': 1}},
            {'flow': 'fixed', 'idempotency_key': 'key-bad-0003', 'task_id': 'two_floor_upstairs',
             'params': {'global': 'far', 'local': 'local_native', 'localization': 'carrier',
                        'initial_pose': '5,1,0,0', 'bt_tree': 'navigate_with_planner.xml',
                        'visualize': False}},
            {'flow': 'fixed', 'idempotency_key': 'key-bad-0004', 'task_id': 'two_floor_upstairs',
             'params': {'initial_pose': '5,1,0'}},
            {'flow': 'free', 'idempotency_key': 'key-bad-0005', 'scene': 'missing'},
            {'flow': 'free', 'idempotency_key': 'key-bad-0006', 'scene': 'two_floor_open',
             'algorithms': {'global': 'missing'}},
            {'flow': 'free', 'idempotency_key': 'key-bad-0007', 'scene': 'two_floor_open',
             'bt_tree': 'missing.xml'},
            {'flow': 'free', 'idempotency_key': 'key-bad-0007b', 'scene': 'two_floor_open',
             'bt_tree': 'navigate_single_goal.xml'},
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
            'flow': 'free', 'idempotency_key': 'key-builder-free-01',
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
                                             'task_id': 'free_tool_mapping_save',
                                             'tool_request': tool_request}), \
                mock.patch.object(agent, 'launch_sim_tool_task',
                                  return_value=(202, {'ok': True, 'run': {'run_id': 'r3'}})) as tool:
            code, payload = agent.dispatch_test_task('127.0.0.1', {
                'flow': 'free', 'task_type': 'tool',
                'idempotency_key': 'key-dispatch-0003'})
            self.assertEqual(code, 202)
            self.assertEqual(payload['run']['run_id'], 'r3')
            tool.assert_called_once_with('127.0.0.1', tool_request)


if __name__ == '__main__':
    unittest.main()
