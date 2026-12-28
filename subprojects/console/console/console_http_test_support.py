"""Shared HTTP-agent fixture helpers for Console integration tests."""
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


def request(method, url, body=None, headers=None, raw=None, timeout=10):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    hdrs = {}
    if body is not None or raw is not None:
        hdrs['Content-Type'] = 'application/json'
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read().decode())


def post(url, body=None, headers=None, raw=None, timeout=10):
    hdrs = {'Content-Type': 'application/json'}
    if headers:
        hdrs.update(headers)
    data = raw if raw is not None else json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, headers=hdrs)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read().decode())


def get(url, timeout=10):
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        return resp.status, json.loads(resp.read().decode())


def stop_agent(proc):
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=5)


def start_agent(env, ready_path='/api/health', timeout=10):
    port = free_port()
    proc = subprocess.Popen(
        [sys.executable, str(AGENT), '--bind', '127.0.0.1', '--port', str(port)],
        env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    base = 'http://127.0.0.1:%d' % port
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            request('GET', base + ready_path, timeout=3)
            return proc, port, base
        except Exception:  # noqa: BLE001
            if proc.poll() is not None:
                break
            time.sleep(0.2)
    stop_agent(proc)
    output = proc.stdout.read() if proc.stdout else ''
    raise RuntimeError('agent did not start: %s' % output)


class AgentServerTestCase(unittest.TestCase):
    ready_path = '/api/health'

    @classmethod
    def prepare(cls, root):
        pass

    @classmethod
    def env(cls, root):
        return dict(os.environ)

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.prepare(cls.root)
        env = cls.env(cls.root)
        env['ROS1_SLAM_MUJOCO_DATA'] = str(cls.root / 'mujoco/experiments')
        cls.proc, cls.port, cls.base = start_agent(env, ready_path=cls.ready_path)

    @classmethod
    def tearDownClass(cls):
        stop_agent(cls.proc)
        cls.tmp.cleanup()
