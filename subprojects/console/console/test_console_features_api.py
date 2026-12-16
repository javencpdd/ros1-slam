#!/usr/bin/env python3
"""Console BT tree / capability table / route planner HTTP API tests (offline)."""
import json
import math
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
AGENT = HERE / 'agent.py'


def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


def request(method, url, body=None, headers=None):
    data = json.dumps(body).encode() if body is not None else None
    hdrs = {}
    if body is not None:
        hdrs['Content-Type'] = 'application/json'
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read().decode())


class ConsoleFeaturesApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.data = Path(cls.tmp.name) / 'data'
        cls.port = free_port()
        env = dict(os.environ, V8_CONSOLE_RUN=cls.tmp.name, V8_CONSOLE_DATA=str(cls.data))
        cls.proc = subprocess.Popen(
            [sys.executable, str(AGENT), '--bind', '127.0.0.1', '--port', str(cls.port)],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        cls.base = 'http://127.0.0.1:%d' % cls.port
        deadline = time.time() + 10
        while time.time() < deadline:
            try:
                request('GET', cls.base + '/api/health')
                break
            except Exception:  # noqa: BLE001
                time.sleep(0.2)
        else:
            raise RuntimeError('agent did not start')

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        try:
            cls.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            cls.proc.kill()
        cls.tmp.cleanup()

    def test_bt_tree_endpoints(self):
        code, listing = request('GET', self.base + '/api/bt/trees')
        self.assertEqual(code, 200)
        names = {item['name'] for item in listing['trees']}
        self.assertIn('navigate_with_planner.xml', names)
        code, tree = request(
            'GET', self.base + '/api/bt/tree?name=navigate_with_planner.xml')
        self.assertEqual(code, 200)
        self.assertEqual(tree['main_tree_to_execute'], 'NavigateWithPlanner')
        code, _ = request(
            'GET', self.base + '/api/bt/tree?name=' + urllib.parse.quote('../stacks.json'))
        self.assertEqual(code, 400)
        code, _ = request('GET', self.base + '/api/bt/tree?name=missing.xml')
        self.assertEqual(code, 404)

    def test_capability_trials_summary_and_route(self):
        code, summary = request('GET', self.base + '/api/capability/summary')
        self.assertEqual(code, 200)
        self.assertEqual(summary['rows'], [])
        trials = [
            {'robot_id': 'lite3', 'terrain': 'flat', 'speed_mps': 0.3,
             'success': True, 'time_s': 4.0},
            {'robot_id': 'lite3', 'terrain': 'flat', 'speed_mps': 0.3,
             'success': True, 'time_s': 5.0},
            {'robot_id': 'lite3', 'terrain': 'flat', 'speed_mps': 0.3,
             'success': False, 'time_s': 2.0, 'failure_reason': 'fell'},
            {'robot_id': 'lite3', 'terrain': 'slope', 'speed_mps': 0.3,
             'success': True, 'time_s': 5.0},
        ]
        code, saved = request('POST', self.base + '/api/capability/trials', {'trials': trials})
        self.assertEqual(code, 200, saved)
        self.assertEqual(saved['saved'], 4)
        code, payload = request('GET', self.base + '/api/capability/summary')
        flat = [row for row in payload['rows'] if row['terrain'] == 'flat'][0]
        self.assertEqual((flat['n'], flat['success_count'], flat['failure_count']), (3, 2, 1))
        self.assertAlmostEqual(flat['mean_pass_time_s'], 4.5)
        self.assertEqual((flat['beta_alpha'], flat['beta_beta']), (3, 2))
        self.assertAlmostEqual(flat['posterior_mean'], 3 / 5)
        self.assertAlmostEqual(flat['conservative_p'],
                               flat['posterior_mean'] - flat['posterior_std'])
        network = {
            'network_id': 'api-test',
            'nodes': ['A', 'B'],
            'edges': [{'id': 'e1', 'from': 'A', 'to': 'B', 'length_m': 4.0,
                       'terrain': 'flat'}],
        }
        code, route = request('POST', self.base + '/api/route/plan', {
            'network': network, 'robot_id': 'lite3', 'start': 'A', 'goal': 'B',
            'lambda': 2.0})
        self.assertEqual(code, 200, route)
        self.assertEqual(route['verdict'], 'ROUTE')
        step = route['steps'][0]
        self.assertEqual(step['speed_mps'], 0.3)
        expected_p = flat['conservative_p']
        self.assertAlmostEqual(step['probability'], expected_p)
        self.assertAlmostEqual(route['risk'], -math.log(expected_p))
        self.assertAlmostEqual(route['success_probability'], expected_p)
        self.assertAlmostEqual(route['total_cost'], route['time_s'] + 2.0 * route['risk'])
        code, missing = request('POST', self.base + '/api/route/plan', {
            'network': network, 'robot_id': 'other', 'start': 'A', 'goal': 'B',
            'lambda': 1.0})
        self.assertEqual(code, 200)
        self.assertEqual(missing['verdict'], 'NO_ROUTE')
        code, bad = request('POST', self.base + '/api/route/plan', {
            'network': {'nodes': ['A'], 'edges': []}, 'robot_id': 'lite3',
            'start': 'A', 'goal': 'A', 'lambda': 1.0})
        self.assertEqual(code, 400)

    def test_capability_write_validation_and_origin(self):
        code, _ = request('POST', self.base + '/api/capability/trials', {
            'robot_id': 'lite3', 'terrain': 'lava', 'speed_mps': 0.3,
            'success': True, 'time_s': 4.0})
        self.assertEqual(code, 400)
        code, _ = request('POST', self.base + '/api/capability/trials', {
            'robot_id': 'lite3', 'terrain': 'flat', 'speed_mps': 0.3,
            'success': True, 'time_s': 4.0},
            headers={'Origin': 'http://evil.example'})
        self.assertEqual(code, 403)
        code, _ = request('POST', self.base + '/api/capability/trials', {
            'robot_id': 'lite3', 'terrain': 'flat', 'speed_mps': 0.3,
            'success': True, 'time_s': 4.0},
            headers={'Content-Type': 'text/plain'})
        self.assertEqual(code, 415)
        code, _ = request('POST', self.base + '/api/capability/bench', {
            'robot_id': 'lite3', 'policy': '../../x.onnx'})
        self.assertEqual(code, 400)

    def test_read_endpoints_and_runs(self):
        for path in ('/api/capability/assets', '/api/capability/trials',
                     '/api/capability/runs'):
            code, payload = request('GET', self.base + path)
            self.assertEqual(code, 200, path)
            self.assertTrue(payload['ok'])
        code, _ = request('GET', self.base + '/api/capability/runs/not-a-run')
        self.assertEqual(code, 404)


if __name__ == '__main__':
    unittest.main()
