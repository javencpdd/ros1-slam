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
            'mapping_mux': {'name': 'mapping_mux'},
            'mapping_drive': {'name': 'mapping_drive'},
            'stairstudy': {'name': 'stairstudy'},
            'loc_sim_hdl': {'name': 'loc_sim_hdl'},
            'bag_record': {'name': 'bag_record'},
        }

    def test_mapping_auto_order_with_optional_tools(self):
        calls = []

        def start(stack, selected_world=None):
            calls.append('start:' + stack['name'] + (':' + selected_world if selected_world else ''))
            return True, 'started'

        def stop(stack, cascade=True):
            calls.append('stop:' + stack['name'])
            return True, 'stopped'

        result = sim_tools.execute_tool(
            {'tool': 'mapping_auto', 'duration_s': 5, 'record_bag': True},
            self.stacks, start, stop, lambda stack, tail: ('[mapping_drive] returned to start'
                                                if stack['name'] == 'mapping_drive' else 'log-' + stack['name']),
            lambda message: None, lambda seconds: calls.append('sleep:%s' % seconds))
        self.assertTrue(result['ok'])
        self.assertEqual(result['stacks'],
                         ['sim_m1', 'mapping_save', 'mapping_mux', 'mapping_drive', 'bag_record'])
        self.assertEqual(calls, [
            'start:sim_m1:m1_world.world', 'start:mapping_save', 'start:mapping_mux', 'start:mapping_drive',
            'start:bag_record', 'sleep:5.0', 'stop:bag_record',
            'stop:mapping_drive', 'stop:mapping_mux', 'stop:mapping_save', 'stop:sim_m1'])
        self.assertEqual(result['logs']['mapping_save'], 'log-mapping_save')
        self.assertEqual(result['failures'], [])

    def test_mapping_auto_stop_event_stops_early(self):
        import threading
        calls = []
        stop_event = threading.Event()

        def start(stack, selected_world=None):
            calls.append('start:' + stack['name'])
            return True, 'started'

        def stop(stack, cascade=True):
            calls.append('stop:' + stack['name'])
            return True, 'stopped'

        timer = threading.Timer(0.05, stop_event.set)
        timer.start()
        try:
            result = sim_tools.execute_tool(
                {'tool': 'mapping_auto', 'duration_s': 5},
                self.stacks, start, stop, lambda stack, tail: '', lambda message: None,
                lambda seconds: self.fail('stop_event must interrupt duration wait'),
                stop_event=stop_event)
        finally:
            timer.cancel()
        self.assertTrue(result['ok'], result)
        self.assertTrue(result['stopped'])
        self.assertEqual(result['stacks'], ['sim_m1', 'mapping_save', 'mapping_mux', 'mapping_drive'])
        self.assertEqual(calls[-4:], ['stop:mapping_drive', 'stop:mapping_mux', 'stop:mapping_save', 'stop:sim_m1'])

    def test_mapping_auto_pre_stopped_event_skips_starts(self):
        import threading
        calls = []
        stop_event = threading.Event()
        stop_event.set()
        result = sim_tools.execute_tool(
            {'tool': 'mapping_auto', 'duration_s': 5},
            self.stacks,
            lambda stack, selected_world=None: calls.append('start:' + stack['name']) or (True, 'started'),
            lambda stack, cascade=True: (True, 'stopped'),
            lambda stack, tail: '', lambda message: None,
            lambda seconds: self.fail('stop_event must interrupt duration wait'),
            stop_event=stop_event)
        self.assertTrue(result['ok'], result)
        self.assertTrue(result['stopped'])
        self.assertEqual(calls, [])
        self.assertEqual(result['stop_results'], [])

    def test_mapping_auto_only_for_corridor_worlds(self):
        calls = []

        def start(stack, selected_world=None):
            calls.append('start:' + stack['name'] + (':' + selected_world if selected_world else ''))
            return True, 'started'

        result = sim_tools.execute_tool(
            {'tool': 'mapping_auto', 'duration_s': 5, 'world': 'm1_world_v2.world'},
            self.stacks, start, lambda stack, cascade=True: (True, 'stopped'),
            lambda stack, tail: '', lambda message: None,
            lambda seconds: calls.append('sleep:%s' % seconds))
        self.assertFalse(result['ok'])
        self.assertIn('automatic drive incomplete', result['failures'][0])
        self.assertEqual(result['world'], 'm1_world_v2.world')
        self.assertEqual(result['stacks'], ['sim_m1', 'mapping_save', 'mapping_mux', 'mapping_drive'])
        self.assertIn('start:mapping_drive', calls[3])
        with self.assertRaises(ValueError):
            sim_tools.validate_tool_request(
                {'tool': 'mapping_auto', 'duration_s': 5, 'world': 'open.world'})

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
        self.assertEqual(result['stacks'], ['sim_m1', 'mapping_save', 'mapping_mux'])
        self.assertEqual(calls, [
            'start:sim_m1:m1_world.world', 'start:mapping_save', 'start:mapping_mux',
            'stop:mapping_mux', 'stop:mapping_save', 'stop:sim_m1'])
        result = sim_tools.execute_tool(
            {'tool': 'mapping_save', 'manual': True, 'world': 'open.world'},
            self.stacks, start,
            lambda stack, cascade=True: (True, 'stopped'),
            lambda stack, tail: '', lambda message: None,
            lambda seconds: self.fail('manual mode must not sleep'),
            manual_event=stop_event)
        self.assertTrue(result['ok'])
        self.assertEqual(result['stacks'], ['sim_m1', 'mapping_save', 'mapping_mux'])
        self.assertNotIn('mapping_drive', result['stacks'])
        for bad in (
            {'tool': 'mapping_save', 'world': 'm1_world.world'},
            {'tool': 'mapping_save', 'manual': False, 'world': 'm1_world.world'},
            {'tool': 'mapping_save', 'manual': True, 'duration_s': 10},
            {'tool': 'mapping_save', 'manual': 'yes'},
            {'tool': 'mapping_auto', 'manual': True},
            {'tool': 'mapping_auto', 'duration_s': 5, 'world': 'open.world'},
            {'tool': 'stairstudy', 'manual': True},
        ):
            with self.assertRaises(ValueError, msg=bad):
                sim_tools.validate_tool_request(bad)
        prepared = test_tasks.prepare_dispatch({
            'flow': 'free', 'test_type': 'mapping', 'tool': 'mapping_save',
            'idempotency_key': 'key-manual-map-01',
            'world': 'm1_world.world',
        }, root=REPO)
        self.assertTrue(prepared['tool_request']['manual'])
        self.assertIsNone(prepared['tool_request']['duration_s'])
        prepared = test_tasks.prepare_dispatch({
            'flow': 'free', 'test_type': 'mapping', 'tool': 'mapping_save',
            'idempotency_key': 'key-manual-map-02', 'manual': True,
            'world': 'm1_world.world',
        }, root=REPO)
        self.assertTrue(prepared['tool_request']['manual'])
        for bad_body in (
            {'flow': 'free', 'test_type': 'mapping', 'tool': 'mapping_save',
             'idempotency_key': 'key-manual-map-03', 'duration_s': 15},
            {'flow': 'free', 'test_type': 'mapping', 'tool': 'mapping_save',
             'idempotency_key': 'key-manual-map-04', 'manual': False},
            {'flow': 'free', 'test_type': 'mapping', 'tool': 'mapping_auto',
             'idempotency_key': 'key-manual-map-05'},
        ):
            with self.assertRaises(test_tasks.TaskError, msg=bad_body):
                test_tasks.prepare_dispatch(bad_body, root=REPO)

    def test_failure_still_stops_and_reports(self):
        import threading
        started = []

        def start(stack, selected_world=None):
            started.append(stack['name'])
            if stack['name'] == 'mapping_save':
                return False, 'boom'
            return True, 'started'

        result = sim_tools.execute_tool(
            {'tool': 'mapping_save', 'manual': True, 'world': 'm1_world.world'},
            self.stacks, start,
            lambda stack, cascade=True: (True, 'stopped'),
            lambda stack, tail: '', lambda message: None,
            lambda seconds: self.fail('must not sleep after start failure'),
            manual_event=threading.Event())
        self.assertFalse(result['ok'])
        self.assertTrue(any('start mapping_save failed' in item for item in result['failures']))
        self.assertEqual(started, ['sim_m1', 'mapping_save'])
        self.assertEqual([item['stack'] for item in result['stop_results']], ['sim_m1'])

    def test_tool_validation_rejects_real_support_and_bad_duration(self):
        for request in (
            {'tool': 'scan_real', 'duration_s': 10},
            {'tool': 'mapping_auto', 'duration_s': 4},
            {'tool': 'mapping_auto', 'duration_s': 301},
            {'tool': 'mapping_save', 'manual': True, 'duration_s': 301},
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
        self.assertTrue(catalog['free']['mapping']['defaults']['manual'])
        self.assertNotIn('duration_s', catalog['free']['mapping']['defaults'])
        self.assertNotIn('supports_voxel', tool)
        self.assertTrue(tool.get('manual_only'))
        specs = sim_tools.TOOL_SPECS
        self.assertEqual(set(specs), {'mapping_save', 'mapping_auto', 'stairstudy', 'loc_sim_hdl'})
        self.assertEqual([item['id'] for item in test_tasks.catalog()['fixed'] if item.get('tool') == 'mapping_auto'],
                         ['sim_mapping_auto'])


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
                                                    'failures': [],
                                                    'logs': {}, 'stop_results': []}):
                code, payload = agent.launch_sim_tool_task('127.0.0.1', {
                    'idempotency_key': 'key-tool-launch-01',
                    'tool': 'mapping_save', 'manual': True,
                    'record_bag': False, 'world': 'm1_world.world',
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
                self.assertTrue(state['manual'])
                self.assertEqual(state['world'], 'm1_world.world')
                self.assertTrue(state['teleop_capable'])
                code2, payload2 = agent.launch_sim_tool_task('127.0.0.1', {
                    'idempotency_key': 'key-tool-launch-01',
                    'tool': 'mapping_save', 'manual': True,
                    'record_bag': False, 'world': 'm1_world.world',
                    'task_kind': 'free_mapping', 'task_id': 'free_mapping_mapping_save',
                    'task_label': '自由建图测试 / mapping_save',
                })
                self.assertEqual(code2, 200)
                self.assertTrue(payload2['duplicate'])
                self.assertEqual(payload2['run']['run_id'], run_id)


    def test_launch_timed_tool_stop_marks_cancelled(self):
        import agent
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            def fake_execute(request, stacks, start_stack, stop_stack, stack_log, log, sleep,
                             manual_event=None, stop_event=None):
                self.assertIsNotNone(stop_event)
                self.assertIsNone(manual_event)
                stop_event.set()
                return {'ok': True, 'tool': request['tool'], 'duration_s': 5.0,
                        'record_bag': False, 'failures': [], 'logs': {},
                        'stop_results': [], 'stopped': True}

            with mock.patch.object(agent.paths, 'DATA_DIR', Path(tmp)), \
                    mock.patch.object(agent, 'SCENARIO_PROCESSES', {}), \
                    mock.patch.object(agent, 'TOOL_RUNS', {}), \
                    mock.patch.object(agent, 'TOOL_KEYS', {}), \
                    mock.patch.object(agent, 'TOOL_STOP_EVENTS', {}), \
                    mock.patch.object(agent.sim_tools, 'execute_tool', side_effect=fake_execute):
                code, payload = agent.launch_sim_tool_task('127.0.0.1', {
                    'idempotency_key': 'key-tool-cancel-01',
                    'tool': 'mapping_auto', 'duration_s': 5,
                    'record_bag': False, 'world': 'm1_world.world',
                    'task_kind': 'fixed', 'task_id': 'sim_mapping_auto',
                    'task_label': '固定自动建图（m1 走廊）',
                })
                self.assertEqual(code, 202, payload)
                run_id = payload['run']['run_id']
                deadline = time.time() + 5
                state = None
                while time.time() < deadline:
                    state = agent._read_scenario_state(run_id) or state
                    if state and state.get('status') in ('cancelled', 'done', 'failed'):
                        break
                    time.sleep(0.05)
                self.assertIsNotNone(state)
                self.assertEqual(state['status'], 'cancelled', state)
                self.assertTrue(state['cancelled'])
                self.assertTrue(state['stopped'])
                self.assertFalse(state['success'])
                self.assertEqual(state['error'], 'stopped by user')
                result = json.loads(Path(state['output_path']).read_text(encoding='utf-8'))
                self.assertTrue(result['cancelled'])
                self.assertFalse(agent.TOOL_RUNS)
                self.assertFalse(agent.TOOL_STOP_EVENTS)


class SimToolApiTest(AgentServerTestCase):
    @classmethod
    def env(cls, root):
        return dict(os.environ, ROS1_SLAM_CONSOLE_RUN=str(root), ROS1_SLAM_CONSOLE_DATA=str(Path(root) / 'data'))

    def test_invalid_tool_rejected_and_stack_endpoints_removed(self):
        code, payload = request('POST', self.base + '/api/tasks/dispatch', {
            'flow': 'free', 'test_type': 'mapping', 'idempotency_key': 'key-tool-bad-01',
            'tool': 'scan_real',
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
        runs = Path(self.root) / 'data/runs'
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
        self.assertEqual(code, 409, payload)
        self.assertIn('not active', payload['error'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
