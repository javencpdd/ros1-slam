#!/usr/bin/env python3
"""Managed x86 simulation tool task tests (offline, mocked stacks, no ROS)."""
import importlib.util
import json
import os
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sim_tools  # noqa: E402
import test_tasks  # noqa: E402
from console_http_test_support import AgentServerTestCase, request  # noqa: E402

REPO = HERE.parents[2]


class SimToolExecutionTest(unittest.TestCase):
    def setUp(self):
        self.stacks = {
            'sim_m1': {'name': 'sim_m1'},
            'mapping_save': {'name': 'mapping_save'},
            'mapping_drive': {'name': 'mapping_drive'},
            'stairstudy': {'name': 'stairstudy'},
            'loc_sim_hdl': {'name': 'loc_sim_hdl'},
            'bag_record': {'name': 'bag_record'},
            'voxel_stream': {'name': 'voxel_stream'},
        }

    def test_mapping_save_order_with_optional_tools(self):
        calls = []

        def start(stack, selected_world=None):
            calls.append('start:' + stack['name'] + (':' + selected_world if selected_world else ''))
            return True, 'started'

        def stop(stack, cascade=True):
            calls.append('stop:' + stack['name'])
            return True, 'stopped'

        result = sim_tools.execute_tool(
            {'tool': 'mapping_save', 'duration_s': 5, 'record_bag': True,
             'voxel_stream': True},
            self.stacks, start, stop, lambda stack, tail: 'log-' + stack['name'],
            lambda message: None, lambda seconds: calls.append('sleep:%s' % seconds))
        self.assertTrue(result['ok'])
        self.assertEqual(result['stacks'],
                         ['sim_m1', 'mapping_save', 'mapping_drive', 'bag_record',
                          'voxel_stream'])
        self.assertEqual(calls, [
            'start:sim_m1:m1_world.world', 'start:mapping_save', 'start:mapping_drive',
            'start:bag_record', 'start:voxel_stream', 'sleep:5.0', 'stop:voxel_stream',
            'stop:bag_record', 'stop:mapping_drive', 'stop:mapping_save', 'stop:sim_m1'])
        self.assertEqual(result['logs']['mapping_save'], 'log-mapping_save')
        self.assertEqual(result['failures'], [])

    def test_mapping_drive_only_for_corridor_worlds(self):
        calls = []

        def start(stack, selected_world=None):
            calls.append('start:' + stack['name'] + (':' + selected_world if selected_world else ''))
            return True, 'started'

        result = sim_tools.execute_tool(
            {'tool': 'mapping_save', 'duration_s': 5, 'world': 'open.world'},
            self.stacks, start, lambda stack, cascade=True: (True, 'stopped'),
            lambda stack, tail: '', lambda message: None,
            lambda seconds: calls.append('sleep:%s' % seconds))
        self.assertTrue(result['ok'])
        self.assertEqual(result['world'], 'open.world')
        self.assertEqual(result['stacks'], ['sim_m1', 'mapping_save'])
        self.assertNotIn('start:mapping_drive', calls)

    def test_manual_mapping_wait_and_validation(self):
        import threading
        calls = []
        stop_event = threading.Event()
        stop_event.set()

        def start(stack, selected_world=None):
            calls.append('start:' + stack['name'] + (':' + selected_world if selected_world else ''))
            return True, 'started'

        result = sim_tools.execute_tool(
            {'tool': 'mapping_save', 'manual': True, 'world': 'm1_world.world'},
            self.stacks, start,
            lambda stack, cascade=True: calls.append('stop:' + stack['name']) or (True, 'stopped'),
            lambda stack, tail: '', lambda message: None,
            lambda seconds: self.fail('manual mode must not sleep'),
            manual_event=stop_event)
        self.assertTrue(result['ok'])
        self.assertTrue(result['manual'])
        self.assertIsNone(result['duration_s'])
        self.assertEqual(result['stacks'], ['sim_m1', 'mapping_save', 'mapping_drive'])
        self.assertEqual(calls, [
            'start:sim_m1:m1_world.world', 'start:mapping_save', 'start:mapping_drive',
            'stop:mapping_drive', 'stop:mapping_save', 'stop:sim_m1'])
        for bad in (
            {'tool': 'mapping_save', 'manual': True, 'duration_s': 10},
            {'tool': 'mapping_save', 'manual': 'yes'},
            {'tool': 'stairstudy', 'manual': True},
        ):
            with self.assertRaises(ValueError, msg=bad):
                sim_tools.validate_tool_request(bad)
        prepared = test_tasks.prepare_dispatch({
            'flow': 'free', 'test_type': 'mapping', 'tool': 'mapping_save',
            'idempotency_key': 'key-manual-map-01', 'manual': True,
            'world': 'm1_world.world',
        }, root=REPO)
        self.assertTrue(prepared['tool_request']['manual'])
        self.assertIsNone(prepared['tool_request']['duration_s'])
        with self.assertRaises(test_tasks.TaskError):
            test_tasks.prepare_dispatch({
                'flow': 'free', 'test_type': 'mapping', 'tool': 'mapping_save',
                'idempotency_key': 'key-manual-map-02', 'manual': True,
                'duration_s': 15,
            }, root=REPO)

    def test_failure_still_stops_and_reports(self):
        started = []

        def start(stack, selected_world=None):
            started.append(stack['name'])
            if stack['name'] == 'mapping_save':
                return False, 'boom'
            return True, 'started'

        result = sim_tools.execute_tool(
            {'tool': 'mapping_save', 'duration_s': 5,
             'record_bag': False, 'voxel_stream': False},
            self.stacks, start,
            lambda stack, cascade=True: (True, 'stopped'),
            lambda stack, tail: '', lambda message: None,
            lambda seconds: self.fail('must not sleep after start failure'))
        self.assertFalse(result['ok'])
        self.assertTrue(any('start mapping_save failed' in item for item in result['failures']))
        self.assertEqual(started, ['sim_m1', 'mapping_save'])
        self.assertEqual([item['stack'] for item in result['stop_results']], ['sim_m1'])

    def test_tool_validation_rejects_real_support_and_bad_duration(self):
        for request in (
            {'tool': 'scan_real', 'duration_s': 10},
            {'tool': 'mapping_save', 'duration_s': 4},
            {'tool': 'mapping_save', 'duration_s': 301},
            {'tool': 'stairstudy', 'duration_s': 10, 'voxel_stream': 'yes'},
        ):
            with self.assertRaises(ValueError, msg=request):
                sim_tools.validate_tool_request(request)

    def test_catalog_tools_cover_removed_capabilities(self):
        catalog = test_tasks.catalog()
        self.assertEqual([item['id'] for item in catalog['free']['mapping']['tools']], ['mapping_save'])
        tool = catalog['free']['mapping']['tools'][0]
        self.assertTrue(tool['supports_bag'])
        self.assertEqual([w['id'] for w in catalog['free']['mapping']['worlds']],
                         ['m1_world.world', 'm1_world_v2.world', 'demo_two_floor.world', 'open.world'])
        self.assertEqual(catalog['free']['mapping']['defaults']['world'], 'm1_world.world')
        self.assertTrue(tool['supports_voxel'])
        specs = sim_tools.TOOL_SPECS
        self.assertEqual(set(specs), {'mapping_save', 'stairstudy', 'loc_sim_hdl'})


    def test_launch_sim_tool_task_writes_run_state(self):
        import agent
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(agent.paths, 'DATA_DIR', Path(tmp)), \
                    mock.patch.object(agent, 'SCENARIO_PROCESSES', {}), \
                    mock.patch.object(agent, 'TOOL_RUNS', {}), \
                    mock.patch.object(agent, 'TOOL_KEYS', {}), \
                    mock.patch.object(agent.sim_tools, 'execute_tool',
                                      return_value={'ok': True, 'tool': 'mapping_save',
                                                    'duration_s': 5.0, 'record_bag': False,
                                                    'voxel_stream': False, 'failures': [],
                                                    'logs': {}, 'stop_results': []}):
                code, payload = agent.launch_sim_tool_task('127.0.0.1', {
                    'idempotency_key': 'key-tool-launch-01',
                    'tool': 'mapping_save', 'duration_s': 5,
                    'record_bag': False, 'voxel_stream': False,
                    'task_kind': 'free_mapping', 'task_id': 'free_mapping_mapping_save',
                    'task_label': '自由建图测试 / mapping_save',
                })
                self.assertEqual(code, 202, payload)
                run_id = payload['run']['run_id']
                deadline = time.time() + 5
                state = None
                while time.time() < deadline:
                    state = agent._read_scenario_state(run_id) or state
                    if state and state.get('status') == 'done':
                        break
                    time.sleep(0.05)
                self.assertIsNotNone(state)
                self.assertEqual(state['status'], 'done', state)
                self.assertEqual(state['tool'], 'mapping_save')
                self.assertEqual(state['task_kind'], 'free_mapping')
                self.assertTrue(Path(state['output_path']).is_file())
                self.assertFalse(agent.TOOL_RUNS)
                code2, payload2 = agent.launch_sim_tool_task('127.0.0.1', {
                    'idempotency_key': 'key-tool-launch-01',
                    'tool': 'mapping_save', 'duration_s': 5,
                    'record_bag': False, 'voxel_stream': False,
                    'task_kind': 'free_mapping', 'task_id': 'free_mapping_mapping_save',
                    'task_label': '自由建图测试 / mapping_save',
                })
                self.assertEqual(code2, 200)
                self.assertTrue(payload2['duplicate'])
                self.assertEqual(payload2['run']['run_id'], run_id)


class SimToolApiTest(AgentServerTestCase):
    @classmethod
    def env(cls, root):
        return dict(os.environ, ROS1_SLAM_CONSOLE_RUN=str(root), ROS1_SLAM_CONSOLE_DATA=str(Path(root) / 'data'))

    def test_invalid_tool_rejected_and_stack_endpoints_removed(self):
        code, payload = request('POST', self.base + '/api/tasks/dispatch', {
            'flow': 'free', 'test_type': 'mapping', 'idempotency_key': 'key-tool-bad-01',
            'tool': 'scan_real', 'duration_s': 10,
        })
        self.assertEqual(code, 400, payload)
        self.assertIn('scan_real', payload['error'])
        self.assertIn('tool', payload['error'])
        for path in ('/api/stacks', '/api/stacks/sim_m1/log'):
            code, payload = request('GET', self.base + path)
            self.assertEqual(code, 404, (path, payload))
        code, payload = request('POST', self.base + '/api/stacks/sim_m1/start', {})
        self.assertEqual(code, 404, payload)
        code, payload = request('GET', self.base + '/api/health')
        self.assertEqual(code, 200)
        self.assertEqual(payload.get('sim_tools'), 7)
        self.assertNotIn('stacks', payload)
        code, payload = request('POST', self.base + '/api/tasks/runs/run-missing-00000000/stop', {})
        self.assertEqual(code, 404, payload)
        runs = Path(self.root) / 'data/scenario_runs'
        runs.mkdir(parents=True, exist_ok=True)
        manual_id = 'run-manual-test-0001'
        (runs / (manual_id + '.json')).write_text(json.dumps({
            'ok': True, 'run_id': manual_id, 'status': 'running',
            'scenario': 'sim_tool', 'tool': 'mapping_save', 'manual': True,
            'task_kind': 'free_mapping',
        }), encoding='utf-8')
        code, payload = request('POST', self.base + '/api/tasks/runs/' + manual_id + '/stop', {})
        self.assertEqual(code, 409, payload)
        self.assertIn('not active', payload['error'])
        (runs / (manual_id + '.json')).write_text(json.dumps({
            'ok': True, 'run_id': manual_id, 'status': 'running',
            'scenario': 'sim_tool', 'tool': 'mapping_save', 'manual': False,
            'task_kind': 'free_mapping',
        }), encoding='utf-8')
        code, payload = request('POST', self.base + '/api/tasks/runs/' + manual_id + '/stop', {})
        self.assertEqual(code, 400, payload)
        self.assertIn('not in manual mode', payload['error'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
