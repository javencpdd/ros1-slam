#!/usr/bin/env python3
"""Console R5 gate/matrix summary and whitelist task API tests."""
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
import r5_tasks  # noqa: E402
from console_http_test_support import AgentServerTestCase, request  # noqa: E402


GEN_A = 'a' * 64
GEN_B = 'b' * 64


def make_generation(base, gen_id, identity, stamp):
    gen = base / gen_id
    (gen / 'install').mkdir(parents=True)
    (gen / 'install' / 'setup.bash').write_text('# fixture\n', encoding='utf-8')
    (gen / 'identity.json').write_text(json.dumps({'paths': {'profile': '/opt'}}), encoding='utf-8')
    ready = gen / 'install.ready.json'
    ready.write_text(json.dumps({'identity_sha256': identity}), encoding='utf-8')
    os.utime(ready, (stamp, stamp))
    return gen


class R5ApiTest(AgentServerTestCase):
    @classmethod
    def prepare(cls, root):
        cls.data = root / 'data'
        cls.ws = root / 'workspaces'
        cls.ws.mkdir(parents=True)
        make_generation(cls.ws, GEN_A, '1' * 64, 1000)
        make_generation(cls.ws, GEN_B, '2' * 64, 2000)
        (cls.ws / 'not-a-generation').mkdir()
        missing = cls.ws / ('c' * 64)
        missing.mkdir()
        (missing / 'identity.json').write_text('{}', encoding='utf-8')

    @classmethod
    def env(cls, root):
        return dict(os.environ, ROS1_SLAM_CONSOLE_RUN=str(root), ROS1_SLAM_CONSOLE_DATA=str(cls.data),
                    WORKSPACES_ROOT=str(cls.ws))

    def test_summary_reads_docs_and_generation_list(self):
        code, payload = request('GET', self.base + '/api/r5/summary')
        self.assertEqual(code, 200, payload)
        self.assertTrue(payload['ok'])
        self.assertTrue(payload['exit_doc_present'])
        self.assertIn('未达', payload['exit_verdict'])
        self.assertTrue(payload['exit_latest_section'])
        self.assertTrue(payload['matrix_doc_present'])
        self.assertTrue(payload['matrix_latest_section'])
        self.assertEqual(len(payload['matrix_plans']), 12)
        self.assertTrue(payload['workspace_present'])
        self.assertEqual([item['id'] for item in payload['generations']], [GEN_B, GEN_A])
        self.assertEqual(payload['default_generation'], GEN_B)
        self.assertEqual(payload['generations'][0]['identity_short'], '2' * 12)

    def test_runs_listing_and_detail_serves_state_and_log(self):
        runs = self.data / 'r5_runs'
        runs.mkdir(parents=True, exist_ok=True)
        run_id = 'r5-20261219-010101-abcdef'
        state = {'ok': True, 'run_id': run_id, 'task': 'gate', 'status': 'done',
                 'returncode': 0, 'success': True}
        (runs / (run_id + '.json')).write_text(json.dumps(state), encoding='utf-8')
        (runs / (run_id + '.log')).write_text('gate output line\n', encoding='utf-8')
        code, payload = request('GET', self.base + '/api/r5/runs')
        self.assertEqual(code, 200)
        self.assertIn(run_id, [item['run_id'] for item in payload['runs']])
        code, detail = request('GET', self.base + '/api/r5/runs/' + run_id)
        self.assertEqual(code, 200)
        self.assertEqual(detail['run']['task'], 'gate')
        self.assertIn('gate output line', detail['log'])
        code, _ = request('GET', self.base + '/api/r5/runs/r5-unknown-000001')
        self.assertEqual(code, 404)

    def test_matrix_validation_and_write_guards(self):
        url = self.base + '/api/r5/matrix'
        bad = ({}, {'generation': 'abc'}, {'generation': 'A' * 64},
               {'generation': 'c' * 64}, {'generation': 'f' * 64},
               {'generation': '../' + GEN_A}, {'generation': 123})
        for body in bad:
            code, payload = request('POST', url, body)
            self.assertEqual(code, 400, (body, payload))
        code, _ = request('POST', self.base + '/api/r5/gate', {},
                          headers={'Origin': 'http://evil.example'})
        self.assertEqual(code, 403)
        code, _ = request('POST', self.base + '/api/r5/gate', {},
                          headers={'Content-Type': 'text/plain'})
        self.assertEqual(code, 415)

    def test_command_builders_are_whitelisted(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / 'data'
            gate = r5_tasks.build_gate_plan(REPO, data, 'r5-gate-000001')
            self.assertEqual(gate['argv'], ['python3', '-B',
                                            str(REPO / 'scripts/dev/dev.py'), 'gate'])
            self.assertIn('dev.py gate', gate['preview'])
            self.assertEqual(Path(gate['state_path']).parent, data.resolve() / 'r5_runs')
            matrix = r5_tasks.build_matrix_plan(
                REPO, data, 'r5-matrix-000001', GEN_A, workspace_root=self.ws)
            self.assertEqual(matrix['argv'][:2],
                             ['bash', str(REPO / 'scripts/verify/r5_install_matrix.sh')])
            self.assertEqual(matrix['argv'][2:4], ['--generation', str((self.ws / GEN_A).resolve())])
            self.assertEqual(matrix['argv'][4], '--evidence')
            self.assertTrue(matrix['argv'][5].endswith('/r5_runs/r5-matrix-000001/matrix'))
            self.assertEqual(matrix['output_path'], matrix['evidence_dir'])
            self.assertEqual(matrix['generation'], GEN_A)
            with self.assertRaises(r5_tasks.R5Error):
                r5_tasks.build_matrix_plan(REPO, data, 'r5-matrix-000002', 'bad',
                                           workspace_root=self.ws)

    def test_launch_single_active_and_watch(self):
        import agent
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / 'data'
            data.mkdir()

            def fake_gate(root, data_dir, run_id):
                runs = Path(data_dir) / 'r5_runs'
                return {
                    'task': 'gate',
                    'argv': [sys.executable, '-c', 'import time; time.sleep(1)'],
                    'cwd': str(REPO), 'preview': 'fake gate', 'output_path': '',
                    'evidence_dir': '', 'generation': '', 'generation_path': '',
                    'host_dir': str(runs / run_id),
                    'state_path': str(runs / (run_id + '.json')),
                    'log_path': str(runs / (run_id + '.log')),
                }

            with mock.patch.object(agent.paths, 'DATA_DIR', data), \
                    mock.patch.object(agent, 'DIR', tmp), \
                    mock.patch.object(agent.r5_tasks, 'build_gate_plan', fake_gate):
                agent.R5_PROCESSES.clear()
                try:
                    code, first = agent.launch_r5_task('127.0.0.1', 'gate', {})
                    self.assertEqual(code, 202, first)
                    run_id = first['run']['run_id']
                    self.assertEqual(first['run']['task'], 'gate')
                    code, conflict = agent.launch_r5_task('127.0.0.1', 'matrix',
                                                          {'generation': GEN_A})
                    self.assertEqual(code, 409, conflict)
                    for process in list(agent.R5_PROCESSES.values()):
                        process.wait(timeout=10)
                    deadline = time.time() + 5
                    state = None
                    while time.time() < deadline:
                        state = agent._read_r5_state(run_id)
                        if state and state.get('status') in ('done', 'failed'):
                            break
                        time.sleep(0.05)
                    self.assertEqual(state['status'], 'done', state)
                    self.assertTrue(state['success'])
                    self.assertEqual(state['returncode'], 0)
                finally:
                    for process in list(agent.R5_PROCESSES.values()):
                        if process.poll() is None:
                            process.kill()
                    agent.R5_PROCESSES.clear()


if __name__ == '__main__':
    unittest.main()
