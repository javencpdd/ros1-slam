#!/usr/bin/env python3
"""R4-03G: Console read-only RunRecord view (digest/denominator/negative controls)."""
import hashlib
import json
import os
import sys
import unittest
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
AGENT = HERE / 'agent.py'
sys.path.insert(0, str(HERE))
from console_http_test_support import AgentServerTestCase, request  # noqa: E402
SUITES = ['mapping.map_service', 'local.contract']
CRITERIA = ['E0-a', 'E0-b']


def bundle(suite_ids=None, records=None, spec_digest=None):
    suite_ids = suite_ids or SUITES
    digest = spec_digest or hashlib.sha1(','.join(suite_ids).encode()).hexdigest()[:12]
    records = records if records is not None else [
        {'suite_id': s, 'status': 'PASS', 'rc': 0} for s in suite_ids]
    return {'run_spec': {'spec_id': 'integration:host_quick:' + digest,
                         'plan_id': 'integration', 'scenario_id': 'host_quick',
                         'suite_ids': suite_ids, 'criteria_ids': CRITERIA,
                         'timeout_s': 600},
            'records': records}


class RunsApiTest(AgentServerTestCase):
    ready_path = '/api/runs'

    @classmethod
    def prepare(cls, root):
        cls.runs = root / 'runs'
        cls.runs.mkdir()
        (cls.runs / 'ok.json').write_text(json.dumps(bundle()))
        (cls.runs / 'multi.json').write_text(json.dumps(bundle(records=[
            {'suite_id': s, 'status': 'PASS', 'rc': 0} for s in SUITES] +
            [{'suite_id': SUITES[0], 'status': 'PASS', 'rc': 0}])))
        (cls.runs / 'missing.json').write_text(json.dumps(bundle(records=[
            {'suite_id': SUITES[0], 'status': 'PASS', 'rc': 0}])))
        (cls.runs / 'baddigest.json').write_text(json.dumps(bundle(
            spec_digest='deadbeefdead')))

    @classmethod
    def env(cls, root):
        return dict(os.environ, ROS1_SLAM_CONSOLE_RUN=str(root),
                    ROS1_SLAM_CONSOLE_RUNS_DIR=str(cls.runs))

    def get_runs(self):
        code, payload = request('GET', self.base + '/api/runs')
        self.assertEqual(code, 200)
        return {r['file']: r for r in payload['runs']}

    def test_valid_bundle_counts_and_digest(self):
        runs = self.get_runs()
        ok = runs['ok.json']
        self.assertEqual(ok['verdict'], 'PASS')
        self.assertEqual(ok['denominator'], 2)
        self.assertEqual(ok['counts'].get('PASS'), 2)
        self.assertEqual(ok['digest'],
                         hashlib.sha1(','.join(SUITES).encode()).hexdigest()[:12])

    def test_negative_bundles_invalid(self):
        runs = self.get_runs()
        self.assertEqual(runs['multi.json']['verdict'], 'INVALID')
        self.assertIn('duplicate', runs['multi.json']['problems'][0])
        self.assertEqual(runs['missing.json']['verdict'], 'INVALID')
        self.assertIn('missing', runs['missing.json']['problems'][0])
        self.assertEqual(runs['baddigest.json']['verdict'], 'INVALID')
        self.assertIn('digest', runs['baddigest.json']['problems'][0])

    def test_digest_matches_verification_package(self):
        sys.path.insert(0, str(HERE.parents[2] / 'navigation' / 'verification'))
        from verification.spec import build_run_spec  # noqa: E402
        spec = build_run_spec('integration', quick=True)
        expected = spec.spec_id.rsplit(':', 1)[-1]
        import importlib.util
        module_spec = importlib.util.spec_from_file_location('console_agent_digest', AGENT)
        module = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(module)
        self.assertEqual(module.run_spec_digest(list(spec.suite_ids)), expected)

    def test_real_runner_bundle_end_to_end(self):
        import subprocess
        repo = HERE.parents[2]
        env = dict(os.environ,
                   PYTHONPATH=str(repo / 'navigation' / 'verification'),
                   PYTHONDONTWRITEBYTECODE='1')
        run = subprocess.run(
            [sys.executable, '-B', '-m', 'verification', 'run', 'traversability', '--quick'],
            cwd=str(repo), env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(run.returncode, 0, run.stderr)
        bundle = json.loads(run.stdout)
        self.assertEqual(bundle['run_spec']['plan_id'], 'traversability')
        self.assertEqual(bundle['records'][0]['suite_id'], 'traversability.public')
        path = self.runs / 'real_runner.json'
        path.write_text(json.dumps(bundle), encoding='utf-8')
        try:
            runs = self.get_runs()
            row = runs['real_runner.json']
            self.assertEqual(row['verdict'], 'PASS')
            self.assertEqual(row['plan_id'], 'traversability')
            self.assertEqual(row['denominator'], 1)
            self.assertEqual(row['counts'].get('PASS'), 1)
            self.assertEqual(row['digest'],
                             bundle['run_spec']['spec_id'].rsplit(':', 1)[-1])
        finally:
            path.unlink()

    def test_write_refused(self):
        req = urllib.request.Request('http://127.0.0.1:%d/api/runs/ok.json' % self.port,
                                     data=b'{}', headers={'Content-Type': 'application/json'})
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(req, timeout=5)
        self.assertEqual(ctx.exception.code, 405)


if __name__ == '__main__':
    unittest.main(verbosity=2)
