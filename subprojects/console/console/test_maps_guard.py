#!/usr/bin/env python3
"""R4-03H: active task blocks map changes; source hash verified before regrid."""
import importlib.util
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
        (repo / 'data/maps/src.pcd').write_bytes(b'pcd-fixture')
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

    def test_b_active_task_blocks_map_write(self):
        code, payload = post('http://127.0.0.1:%d/api/tasks' % self.port, self.body())
        self.assertEqual(code, 200)
        code, payload = post('http://127.0.0.1:%d/api/maps/regrid' % self.port,
                             {'source': 'data/maps/src.pcd', 'name': 'x'})
        self.assertEqual(code, 409)
        self.assertIn('active task', payload['error'])

    def test_regrid_mutex_nonblocking(self):
        """R4-03H 并发派生互斥：同进程第二次 acquire 必须失败，释放后可再取。"""
        import agent
        self.assertTrue(agent.acquire_regrid())
        try:
            self.assertFalse(agent.acquire_regrid())
        finally:
            agent.release_regrid()
        self.assertTrue(agent.acquire_regrid())
        agent.release_regrid()

    def test_a_source_hash_mismatch_rejected(self):
        code, payload = post('http://127.0.0.1:%d/api/tasks/%s/cancel'
                             % (self.port, 'task-none'), {})
        self.assertEqual(code, 404)
        # clear active task by cancelling the real one is unnecessary: use a fresh
        # agent state-agnostic path — regrid with wrong hash on a synthetic repo
        # must fail before running regrid_map.py.
        code, payload = post('http://127.0.0.1:%d/api/maps/regrid' % self.port,
                             {'source': 'data/maps/src.pcd', 'name': 'y',
                              'source_sha256': '0' * 64})
        self.assertIn(code, (409,))
        self.assertEqual(payload['error'], 'source_sha256 mismatch')
        self.assertEqual(len(payload['source_sha256']), 64)


if __name__ == '__main__':
    unittest.main(verbosity=2)
