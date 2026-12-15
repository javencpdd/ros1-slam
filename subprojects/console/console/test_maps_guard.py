#!/usr/bin/env python3
"""T-20261215-06: old map edit/regrid endpoints are gone; map refresh stays task-guarded."""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
AGENT = HERE / 'agent.py'


def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


def post(url, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read())


class MapsGuardTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        repo = Path(cls.tmp.name)
        (repo / 'data/maps').mkdir(parents=True)
        cls.port = free_port()
        env = dict(os.environ, V8_CONSOLE_RUN=str(repo / 'run'),
                   V8_REPO_ROOT=str(repo))
        cls.proc = subprocess.Popen(
            [sys.executable, str(AGENT), '--bind', '127.0.0.1', '--port', str(cls.port)],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        deadline = time.time() + 10
        while time.time() < deadline:
            try:
                urllib.request.urlopen('http://127.0.0.1:%d/api/health' % cls.port,
                                       timeout=2)
                break
            except Exception:  # noqa: BLE001
                time.sleep(0.2)

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        try:
            cls.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            cls.proc.kill()
        cls.tmp.cleanup()

    def body(self):
        return {'type': 'goal3d', 'idempotency_key': 'key-h-0001', 'generation': 1,
                'map': {'id': 'v8_m1_hdl', 'version': 2},
                'goal': {'x': 3.9, 'y': 2.45, 'surface_id': 'floor'}}

    def test_a_removed_map_write_endpoints_404(self):
        for endpoint, payload in (
                ('regrid', {'source': 'data/maps/src.pcd', 'name': 'x'}),
                ('edit', {'id': 'console_x', 'changes': [[0, 0, 0]]})):
            code, body = post('http://127.0.0.1:%d/api/maps/%s' % (self.port, endpoint),
                              payload)
            self.assertEqual(code, 404, (endpoint, body))
        source = (HERE / 'agent.py').read_text(encoding='utf-8')
        self.assertNotIn('regrid_map.py', source)
        self.assertNotIn('acquire_regrid', source)
        self.assertNotIn("'maps', 'edit'", source)

    def test_b_active_task_blocks_map_refresh_write(self):
        code, payload = post('http://127.0.0.1:%d/api/tasks' % self.port, self.body())
        self.assertEqual(code, 200)
        code, payload = post('http://127.0.0.1:%d/api/maps/refresh' % self.port, {})
        self.assertEqual(code, 409)
        self.assertIn('active task', payload['error'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
