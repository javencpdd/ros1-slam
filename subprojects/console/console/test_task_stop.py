#!/usr/bin/env python3
"""Stop/cancel endpoint and scenario/tool/R5 cleanup tests (offline)."""
import json
import re
import signal
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import agent  # noqa: E402
from console_http_test_support import request  # noqa: E402


class FakeProcess:
    def __init__(self, rc=None, pid=4242):
        self._rc = rc
        self.pid = pid
        self.terminated = False

    def poll(self):
        return self._rc

    def wait(self, timeout=None):
        return 0 if self._rc is None else self._rc

    def terminate(self):
        self.terminated = True
        self._rc = -15


class TaskStopHttpTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.tmp.name) / 'data'
        self.run_dir = Path(self.tmp.name) / 'runs'
        (self.data_dir / 'runs').mkdir(parents=True, exist_ok=True)
        (self.data_dir / 'r5_runs').mkdir(parents=True, exist_ok=True)
        self.patchers = [
            mock.patch.object(agent.paths, 'DATA_DIR', self.data_dir),
            mock.patch.object(agent, 'DIR', str(self.run_dir)),
            mock.patch.object(agent, 'SCENARIO_PROCESSES', {}),
            mock.patch.object(agent, 'TOOL_RUNS', {}),
            mock.patch.object(agent, 'TOOL_STOP_EVENTS', {}),
            mock.patch.object(agent, 'R5_PROCESSES', {}),
        ]
        for patcher in self.patchers:
            patcher.start()
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), agent.Handler)
        self.port = self.server.server_address[1]
        self.base = 'http://127.0.0.1:%d' % self.port
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        for patcher in reversed(self.patchers):
            patcher.stop()
        self.tmp.cleanup()

    def _write_scenario_state(self, run_id, **updates):
        state = {
            'ok': True, 'run_id': run_id, 'status': 'running',
            'scenario': 'two_floor', 'case': 'upstairs', 'algorithm': 'support',
            'task_kind': 'fixed', 'task_id': 'two_floor_upstairs',
            'command': 'docker exec ros1-slam-sim-viz bash -lc '
                       '"exec python3 /opt/ros1-slam/scripts/sim/two_floor_nav.py --out %s"' % run_id,
            'created_at': '2026-12-23T00:00:00', 'updated_at': '2026-12-23T00:00:00',
        }
        state.update(updates)
        path = self.data_dir / 'runs' / (run_id + '.json')
        path.write_text(json.dumps(state), encoding='utf-8')
        return path

    def _write_r5_state(self, run_id, **updates):
        state = {
            'ok': True, 'run_id': run_id, 'task': 'gate', 'status': 'running',
            'created_at': '2026-12-23T00:00:00', 'updated_at': '2026-12-23T00:00:00',
        }
        state.update(updates)
        path = self.data_dir / 'r5_runs' / (run_id + '.json')
        path.write_text(json.dumps(state), encoding='utf-8')
        return path

    def test_legacy_mapped_run_does_not_report_acceptance(self):
        run_id = 'run-20261226-legacy-0001'
        path = self._write_scenario_state(
            run_id, scenario='selfbuilt', status='done', returncode=0, success=True)
        code, payload = request('GET', self.base + '/api/tasks/runs/' + run_id)
        self.assertEqual(code, 200, payload)
        run = payload['run']
        self.assertEqual(run['status'], 'done')
        self.assertEqual(run['acceptance_status'], 'not_evaluated')
        self.assertIsNone(run['execution_ok'])
        self.assertIsNone(run['success'])
        self.assertTrue(json.loads(path.read_text(encoding='utf-8'))['success'])

    def test_observed_stop_requires_matching_confirmation_and_validation(self):
        key = 'run-20261229-proof'
        directory = self.data_dir / 'runs' / key
        directory.mkdir()
        proj = directory / 'projection.json'
        result = directory / 'result.json'
        frame = dict(task_session=key, domain='gazebo', terminal=True, confirmed=True,
                     stage='arrived', stop_reason='arrived')
        state = self._write_scenario_state(key, observed=True)
        with mock.patch.object(agent, 'docker') as docker:
            self.assertTrue(agent._signal_scenario_run(key, {'observed': True}, FakeProcess())[0])
            docker.assert_not_called()
        self.assertTrue((directory / 'cancel.request').exists())
        for cancel, changes, error, status in (
                (True, dict(task_session='foreign'), '未收到停车确认', 'failed'),
                (True, dict(confirmed=False), '未收到停车确认', 'failed'),
                (True, {}, '已停车，未收到取消确认', 'failed'),
                (True, dict(stage='cancelled', stop_reason='cancelled'), 'stopped by user', 'cancelled'),
                (False, {}, 'support mismatch', 'failed')):
            state = self._write_scenario_state(key, observed=True, stop_requested=cancel)
            proj.write_text(json.dumps(dict(frame, **changes)))
            result.write_text(json.dumps(dict(ok=False, validation_error='support mismatch')))
            with mock.patch.object(agent, '_stop_live_relay'):
                agent._scenario_watch(key, FakeProcess(6), state, result, expected_scenario='two_floor')
            end = json.loads(state.read_text())
            self.assertEqual((end['status'], end['error']), (status, error))
            self.assertFalse(end['success'])

    def test_projection_expires_and_replay_rejects_foreign_or_broken_log(self):
        key = 'run-20261229-timeline'
        directory = self.data_dir / 'runs' / key
        directory.mkdir()
        self._write_scenario_state(key, observed=True, status='done')
        first = dict(task_session=key, domain='gazebo', seq=1, tree_sha256='1'*64,
                     time_ms=1, expires_ms=2, nodes=[dict(id=1, name='</script><bad>')])
        (directory/'projection.json').write_text(json.dumps(first))
        self.assertEqual(agent._read_live(key)['projection'], {'observation': 'expired'})
        for changes in ({'seq': 3}, {'task_session': 'other'}, {'tree_sha256': '2'*64},
                        {'terminal': False}, {}):
            last = dict(first, seq=2, terminal=True)
            last.update(changes)
            (directory/'events.jsonl').write_text(json.dumps(first) + '\n' + json.dumps(last))
            page = agent._replay_page(key)
            if changes:
                self.assertIsNone(page)
            else:
                self.assertIn(key.encode(), page)
                self.assertNotIn(b'</script><bad>', page)

    def test_sim_tool_stop_sets_event_and_is_idempotent(self):
        run_id = 'run-20261223-stop-0001'
        path = self._write_scenario_state(
            run_id, scenario='sim_tool', tool='mapping_auto', manual=False,
            task_kind='fixed', task_id='sim_mapping_auto')
        event = threading.Event()
        agent.TOOL_STOP_EVENTS[run_id] = event
        code, payload = request(
            'POST', self.base + '/api/tasks/runs/' + run_id + '/stop', {})
        self.assertEqual(code, 202, payload)
        self.assertTrue(payload['stopping'])
        self.assertTrue(event.is_set())
        self.assertTrue(json.loads(path.read_text(encoding='utf-8'))['stop_requested'])
        code, payload = request(
            'POST', self.base + '/api/tasks/runs/' + run_id + '/stop', {})
        self.assertEqual(code, 202, payload)
        self.assertTrue(payload['already_requested'])
        path.write_text(json.dumps({
            'ok': True, 'run_id': run_id, 'status': 'cancelled',
            'scenario': 'sim_tool', 'tool': 'mapping_auto', 'manual': False,
        }), encoding='utf-8')
        code, payload = request(
            'POST', self.base + '/api/tasks/runs/' + run_id + '/stop', {})
        self.assertEqual(code, 409, payload)
        self.assertIn('already finished', payload['error'])

    def test_manual_mapping_stop_resets_teleop(self):
        run_id = 'run-20261223-stop-0002'
        self._write_scenario_state(
            run_id, scenario='sim_tool', tool='mapping_save', manual=True,
            task_kind='free_mapping', task_id='free_mapping_mapping_save')
        event = threading.Event()
        agent.TOOL_STOP_EVENTS[run_id] = event
        with mock.patch.object(agent, 'reset_teleop_for_run') as reset:
            code, payload = request(
                'POST', self.base + '/api/tasks/runs/' + run_id + '/stop', {})
        self.assertEqual(code, 202, payload)
        self.assertTrue(event.is_set())
        reset.assert_called_once_with(run_id)

    def test_scenario_stop_signal_and_rollback(self):
        run_id = 'run-20261223-stop-0003'
        path = self._write_scenario_state(run_id)
        process = FakeProcess()
        agent.SCENARIO_PROCESSES[run_id] = process
        with mock.patch.object(agent, '_signal_scenario_run',
                               return_value=(True, 'SIGINT container pid(s) 101')) as sig:
            code, payload = request(
                'POST', self.base + '/api/tasks/runs/' + run_id + '/stop', {})
            self.assertEqual(code, 202, payload)
            sig.assert_called_once()
            self.assertTrue(payload['stopping'])
            self.assertTrue(json.loads(path.read_text(encoding='utf-8'))['stop_requested'])
            code, payload = request(
                'POST', self.base + '/api/tasks/runs/' + run_id + '/stop', {})
            self.assertEqual(code, 202, payload)
            self.assertTrue(payload['already_requested'])
            self.assertEqual(sig.call_count, 1)

        fail_id = 'run-20261223-stop-0004'
        fail_path = self._write_scenario_state(fail_id, scenario='selfbuilt',
                                               task_kind='free_nav')
        agent.SCENARIO_PROCESSES[fail_id] = FakeProcess()
        with mock.patch.object(agent, '_signal_scenario_run',
                               return_value=(False, 'no pid')):
            code, payload = request(
                'POST', self.base + '/api/tasks/runs/' + fail_id + '/stop', {})
        self.assertEqual(code, 503, payload)
        self.assertIn('no pid', payload['error'])
        self.assertNotIn('stop_requested', json.loads(fail_path.read_text(encoding='utf-8')))

        idle_id = 'run-20261223-stop-0005'
        self._write_scenario_state(idle_id)
        code, payload = request(
            'POST', self.base + '/api/tasks/runs/' + idle_id + '/stop', {})
        self.assertEqual(code, 409, payload)
        self.assertIn('not active', payload['error'])

    def test_r5_stop_signals_process_group(self):
        run_id = 'r5-20261223-stop-0001'
        path = self._write_r5_state(run_id)
        process = FakeProcess(pid=5555)
        agent.R5_PROCESSES[run_id] = process
        with mock.patch.object(agent.os, 'killpg') as killpg:
            code, payload = request(
                'POST', self.base + '/api/tasks/runs/' + run_id + '/stop', {})
        self.assertEqual(code, 202, payload)
        killpg.assert_called_once_with(5555, signal.SIGTERM)
        self.assertTrue(json.loads(path.read_text(encoding='utf-8'))['stop_requested'])

    def test_stop_outcomes_written_to_audit(self):
        run_id = 'run-20261223-stop-audit1'
        self._write_scenario_state(run_id, scenario='sim_tool', tool='mapping_auto',
                                   manual=False)
        event = threading.Event()
        agent.TOOL_STOP_EVENTS[run_id] = event
        code, payload = request(
            'POST', self.base + '/api/tasks/runs/' + run_id + '/stop', {})
        self.assertEqual(code, 202, payload)
        code, payload = request(
            'POST', self.base + '/api/tasks/runs/' + run_id + '/stop', {})
        self.assertEqual(code, 202, payload)
        self.assertTrue(payload['already_requested'])
        request('POST', self.base + '/api/tasks/runs/run-missing-00000000/stop', {})
        done_id = 'run-20261223-stop-audit2'
        self._write_scenario_state(done_id, status='done')
        request('POST', self.base + '/api/tasks/runs/' + done_id + '/stop', {})
        idle_id = 'run-20261223-stop-audit3'
        self._write_scenario_state(idle_id)
        request('POST', self.base + '/api/tasks/runs/' + idle_id + '/stop', {})
        lines = [json.loads(line) for line in
                 (self.run_dir / 'audit.jsonl').read_text(encoding='utf-8').splitlines()
                 if line.strip()]
        stops = [line for line in lines if line['action'] == 'task_stop']
        self.assertGreaterEqual(len(stops), 5)
        # audit_json stores the run id in idempotency_key
        keys = {}
        for item in stops:
            keys.setdefault(item['idempotency_key'], []).append((item['result'], item['detail']))
        self.assertIn(('ok', 'sim_tool/mapping_auto'), keys[run_id])
        self.assertIn(('ok', 'already_requested'), keys[run_id])
        self.assertEqual(keys['run-missing-00000000'][0][0], 'reject')
        self.assertIn('already finished', keys[done_id][0][1])
        self.assertEqual(keys[idle_id][0][0], 'reject')
        self.assertIn('not active', keys[idle_id][0][1])

    def test_stop_unknown_and_bad_requests(self):
        code, payload = request(
            'POST', self.base + '/api/tasks/runs/run-missing-00000000/stop', {})
        self.assertEqual(code, 404, payload)
        code, payload = request(
            'POST', self.base + '/api/tasks/runs/run-missing-00000000/stop',
            raw=b'{}', headers={'Content-Type': 'text/plain'})
        self.assertEqual(code, 415, payload)
        code, payload = request(
            'POST', self.base + '/api/tasks/runs/run-missing-00000000/stop', {},
            headers={'Origin': 'http://evil.example'})
        self.assertEqual(code, 403, payload)


class ScenarioCleanupTest(unittest.TestCase):
    def test_signal_scenario_run_patterns_and_fallback(self):
        class Result:
            returncode = 0
            stdout = '101\n'
            stderr = ''

        process = FakeProcess(pid=777)
        with mock.patch.object(agent, '_container_run_pids',
                               return_value=(['101'], '')) as pids, \
                mock.patch.object(agent, 'docker', return_value=Result()) as docker_mock:
            ok, detail = agent._signal_scenario_run(
                'run-20261223-signal-01',
                {'scenario': 'two_floor', 'command': 'python3 two_floor_nav.py --out run'},
                process)
        self.assertTrue(ok, detail)
        pattern = pids.call_args[0][0]
        self.assertIn('two_floor_nav', pattern)
        self.assertTrue(re.search(
            pattern, 'python3 /opt/ros1-slam/scripts/sim/two_floor_nav.py --out /tmp/run-20261223-signal-01/result.json'))
        docker_mock.assert_called_once_with(
            ['exec', 'ros1-slam-sim-viz', 'kill', '-INT', '101'], timeout=10)
        self.assertIn('101', detail)

        with mock.patch.object(agent, '_container_run_pids',
                               return_value=(['202'], '')) as pids, \
                mock.patch.object(agent, 'docker', return_value=Result()) as docker_mock:
            ok, _ = agent._signal_scenario_run(
                'run-20261223-signal-02',
                {'scenario': 'selfbuilt', 'command': 'python3 -B .../app_runner.py'},
                process)
        self.assertTrue(ok)
        self.assertIn('app_runner', pids.call_args[0][0])
        self.assertTrue(re.search(
            pids.call_args[0][0],
            'python3 -B /opt/ros1-slam/.../app_runner.py --out /tmp/run-20261223-signal-02/result.app.json'))

        with mock.patch.object(agent, '_container_run_pids', return_value=([], '')), \
                mock.patch.object(agent.os, 'killpg') as killpg:
            ok, detail = agent._signal_scenario_run(
                'run-20261223-signal-03',
                {'scenario': 'two_floor', 'command': 'python3 two_floor_nav.py'},
                process)
        self.assertTrue(ok)
        killpg.assert_called_once_with(777, signal.SIGINT)
        self.assertIn('host process group', detail)

        with mock.patch.object(agent, '_container_run_pids',
                               return_value=([], 'pgrep failed')):
            ok, detail = agent._signal_scenario_run(
                'run-20261223-signal-04',
                {'scenario': 'two_floor', 'command': 'python3 two_floor_nav.py'},
                process)
        self.assertFalse(ok)
        self.assertIn('pgrep failed', detail)

    def test_local_refusal_detects_log_and_live_status(self):
        import live_telemetry
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / 'data'
            run_id = 'run-20261224-local-refusal-01'
            run_dir = data / 'runs' / run_id
            log_dir = run_dir / 'result.trace.json.runtime' / 'ros_logs' / 'uuid'
            log_dir.mkdir(parents=True)
            (log_dir / 'scan_local_bridge-1.log').write_text(
                'scan_local_bridge view gate: E_TRAV_VIEW_BLOCKED: route point 18 body sweep hits blocked/unknown area\n',
                encoding='utf-8')
            with mock.patch.object(agent.paths, 'DATA_DIR', data):
                reason = agent._scenario_local_failure_reason(run_id)
            self.assertIn('E_TRAV_VIEW_BLOCKED', reason)
            self.assertEqual(reason.count('E_TRAV_VIEW_BLOCKED'), 1)
            self.assertIn('route point 18', reason)

            (run_dir / 'live.json').write_text(json.dumps({
                'schema': 'console_live/v1',
                'local_status': {'reason': 'E_LOCAL_COLLISION', 'stop': True, 'latched': True},
            }), encoding='utf-8')
            (log_dir / 'scan_local_bridge-1.log').unlink()
            with mock.patch.object(agent.paths, 'DATA_DIR', data):
                self.assertEqual(agent._scenario_local_failure_reason(run_id), 'E_LOCAL_COLLISION')
            parsed = live_telemetry.local_status_payload(json.dumps({
                'reason': 'E_LOCAL_COLLISION', 'stop': True, 'latched': True}))
            self.assertTrue(parsed['stop'])
            self.assertTrue(parsed['latched'])
            self.assertEqual(parsed['reason'], 'E_LOCAL_COLLISION')
            # A transient startup status is not a terminal refusal.
            (run_dir / 'live.json').write_text(json.dumps({
                'schema': 'console_live/v1',
                'local_status': {'reason': 'E_LOCAL_NOT_READY', 'stop': True, 'latched': False},
            }), encoding='utf-8')
            with mock.patch.object(agent.paths, 'DATA_DIR', data):
                self.assertIsNone(agent._scenario_local_failure_reason(run_id))
            (run_dir / 'live.json').write_text(json.dumps({
                'schema': 'console_live/v1',
                'local_status': {'reason': 'E_LOCAL_ROUTE_COMPLETE', 'stop': True, 'latched': True},
            }), encoding='utf-8')
            with mock.patch.object(agent.paths, 'DATA_DIR', data):
                self.assertIsNone(agent._scenario_local_failure_reason(run_id))

    def test_local_watch_fails_fast_and_watcher_preserves_reason(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / 'data'
            runs = data / 'runs'
            run_id = 'run-20261224-local-refusal-02'
            run_dir = runs / run_id
            log_dir = run_dir / 'result.trace.json.runtime' / 'ros_logs' / 'uuid'
            log_dir.mkdir(parents=True)
            (log_dir / 'scan_local_bridge-1.log').write_text(
                'scan_local_bridge view gate: E_TRAV_VIEW_BLOCKED: blocked body sweep\n',
                encoding='utf-8')
            state_path = runs / (run_id + '.json')
            state_path.write_text(json.dumps({
                'ok': True, 'run_id': run_id, 'status': 'running',
                'scenario': 'two_floor',
            }), encoding='utf-8')
            process = FakeProcess()
            processes = {run_id: process}

            def fake_signal(_run_id, _state, proc):
                proc._rc = 2
                return True, 'SIGINT container pid(s) 101'

            with mock.patch.object(agent.paths, 'DATA_DIR', data), \
                    mock.patch.object(agent, 'SCENARIO_PROCESSES', processes), \
                    mock.patch.object(agent, 'SCENARIO_ERRORS', {}), \
                    mock.patch.object(agent, '_signal_scenario_run', side_effect=fake_signal):
                agent._scenario_local_watch(run_id, process, state_path, poll_s=0.01)
                state = json.loads(state_path.read_text(encoding='utf-8'))
                self.assertEqual(state['status'], 'failed')
                self.assertFalse(state['success'])
                self.assertIn('E_TRAV_VIEW_BLOCKED', state['error'])
                agent._scenario_watch(run_id, process, state_path, run_dir / 'result.json',
                                      expected_scenario='two_floor')
                state = json.loads(state_path.read_text(encoding='utf-8'))
                self.assertEqual(state['status'], 'failed')
                self.assertIn('E_TRAV_VIEW_BLOCKED', state['error'])
                self.assertNotIn(run_id, processes)

    def test_mapped_watch_distinguishes_arrival_from_acceptance(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / 'data'
            runs = data / 'runs'
            runs.mkdir(parents=True)
            run_id = 'run-20261226-mapped-watch-0001'
            state_path = runs / (run_id + '.json')
            result_path = runs / 'result.app.json'
            for code, result, stopped, status, execution_ok, success in (
                (0, '{"ok": true}', False, 'done', True, None),
                (0, '{"ok": false}', False, 'failed', False, False),
                (0, '{', False, 'failed', False, False),
                (0, None, False, 'failed', False, False),
                (6, '{"ok": false}', False, 'failed', False, False),
                (0, '{"ok": true}', True, 'cancelled', False, False),
            ):
                with self.subTest(code=code, result=result, stopped=stopped):
                    state_path.write_text(json.dumps({
                        'ok': True, 'run_id': run_id, 'status': 'running',
                        'scenario': 'selfbuilt', 'stop_requested': stopped,
                        'acceptance_status': 'not_evaluated',
                    }), encoding='utf-8')
                    if result is None:
                        result_path.unlink(missing_ok=True)
                    else:
                        result_path.write_text(result, encoding='utf-8')
                    with mock.patch.object(agent.paths, 'DATA_DIR', data):
                        agent._scenario_watch(run_id, FakeProcess(code), state_path, result_path,
                                              expected_scenario='selfbuilt')
                    state = json.loads(state_path.read_text(encoding='utf-8'))
                    self.assertEqual(state['status'], status)
                    self.assertIs(state['execution_ok'], execution_ok)
                    self.assertIs(state['success'], success)
                    self.assertEqual(state['acceptance_status'], 'not_evaluated')

    def test_scenario_watch_fails_when_run_state_cannot_be_recovered(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / 'data'
            runs = data / 'runs'
            runs.mkdir(parents=True)
            run_id = 'run-20261226-missing-state-0001'
            state_path = runs / (run_id + '.json')
            result_path = runs / 'result.app.json'
            result_path.write_text('{"ok": true}', encoding='utf-8')
            base_state = {'run_id': run_id, 'status': 'running'}
            damaged_states = (None, '{', json.dumps(base_state)) + tuple(
                json.dumps(dict(base_state, scenario=value))
                for value in (['selfbuilt'], 'selfbuil', 'two_floor'))
            for initial_state in damaged_states:
                with self.subTest(initial_state=initial_state):
                    if initial_state is not None:
                        state_path.write_text(initial_state, encoding='utf-8')
                    with mock.patch.object(agent.paths, 'DATA_DIR', data):
                        agent._scenario_watch(run_id, FakeProcess(0), state_path, result_path,
                                              expected_scenario='selfbuilt')
                    state = json.loads(state_path.read_text(encoding='utf-8'))
                    self.assertEqual(state['run_id'], run_id)
                    self.assertEqual(state['status'], 'failed')
                    self.assertFalse(state['success'])
                    self.assertFalse(state['execution_ok'])
                    self.assertEqual(state['acceptance_status'], 'not_evaluated')
                    self.assertEqual(state['returncode'], 0)
                    self.assertIn('run state unavailable', state['error'])

    def test_scenario_and_r5_watch_mark_cancelled(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / 'data'
            runs = data / 'runs'
            runs.mkdir(parents=True)
            run_id = 'run-20261223-watch-0001'
            state_path = runs / (run_id + '.json')
            state_path.write_text(json.dumps({
                'ok': True, 'run_id': run_id, 'status': 'running',
                'stop_requested': True, 'scenario': 'two_floor'}), encoding='utf-8')
            scenario_processes = {run_id: FakeProcess()}
            with mock.patch.object(agent.paths, 'DATA_DIR', data), \
                    mock.patch.object(agent, 'SCENARIO_PROCESSES', scenario_processes):
                agent._scenario_watch(run_id, scenario_processes[run_id],
                                      state_path, runs / (run_id + 'result.json'),
                                      expected_scenario='two_floor')
            state = json.loads(state_path.read_text(encoding='utf-8'))
            self.assertEqual(state['status'], 'cancelled')
            self.assertFalse(state['success'])
            self.assertTrue(state['stopped'])
            self.assertEqual(state['error'], 'stopped by user')
            self.assertNotIn(run_id, scenario_processes)

            r5_runs = data / 'r5_runs'
            r5_runs.mkdir(parents=True)
            r5_id = 'r5-20261223-watch-0001'
            r5_path = r5_runs / (r5_id + '.json')
            r5_path.write_text(json.dumps({
                'ok': True, 'run_id': r5_id, 'status': 'running',
                'task': 'matrix', 'stop_requested': True}), encoding='utf-8')
            r5_processes = {r5_id: FakeProcess()}
            with mock.patch.object(agent.paths, 'DATA_DIR', data), \
                    mock.patch.object(agent, 'R5_PROCESSES', r5_processes):
                agent._r5_watch(r5_id, r5_processes[r5_id], r5_path)
            r5_state = json.loads(r5_path.read_text(encoding='utf-8'))
            self.assertEqual(r5_state['status'], 'cancelled')
            self.assertFalse(r5_state['success'])
            self.assertTrue(r5_state['stopped'])
            self.assertEqual(r5_state['error'], 'stopped by user')
            self.assertNotIn(r5_id, r5_processes)


if __name__ == '__main__':
    unittest.main(verbosity=2)
