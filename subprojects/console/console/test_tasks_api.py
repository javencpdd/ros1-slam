#!/usr/bin/env python3
"""R4-03B: task API idempotency / auth boundary / JSONL audit (offline, no ROS)."""
import json
import os
import socket
import stat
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


def post(url, body, headers=None, raw=None):
    data = raw if raw is not None else json.dumps(body).encode()
    hdrs = {'Content-Type': 'application/json'}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, data=data, headers=hdrs)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read().decode())


def get(url):
    with urllib.request.urlopen(url, timeout=5) as resp:
        return resp.status, json.loads(resp.read().decode())


class TasksApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.port = free_port()
        env = dict(os.environ, V8_CONSOLE_RUN=cls.tmp.name)
        cls.proc = subprocess.Popen(
            [sys.executable, str(AGENT), '--bind', '127.0.0.1', '--port', str(cls.port)],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        deadline = time.time() + 10
        while time.time() < deadline:
            try:
                get('http://127.0.0.1:%d/api/health' % cls.port)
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

    def body(self, key='key-0001', **over):
        payload = {
            'type': 'goal3d', 'idempotency_key': key, 'generation': 1,
            'map': {'id': 'v8_m1_hdl', 'version': 2},
            'start': {'x': 5.2, 'y': 2.45, 'z': 0.0, 'yaw': 0.0},
            'goal': {'x': 3.9, 'y': 2.45, 'z': 0.0, 'yaw': 0.0, 'surface_id': 'floor'},
        }
        payload.update(over)
        return payload

    def test_idempotent_submit_and_conflict(self):
        url = 'http://127.0.0.1:%d/api/tasks' % self.port
        code, first = post(url, self.body())
        self.assertEqual(code, 200)
        self.assertFalse(first['duplicate'])
        task_id = first['task']['task_id']
        code, again = post(url, self.body())
        self.assertEqual(code, 200)
        self.assertTrue(again['duplicate'])
        self.assertEqual(again['task']['task_id'], task_id)
        changed = self.body()
        changed['goal'] = dict(changed['goal'], x=4.5)
        code, conflict = post(url, changed)
        self.assertEqual(code, 409)
        self.assertEqual(get('http://127.0.0.1:%d/api/tasks/%s' % (self.port, task_id))[0], 200)

    def test_invalid_tasks_rejected(self):
        url = 'http://127.0.0.1:%d/api/tasks' % self.port
        missing = self.body(key='key-0002')
        del missing['goal']['surface_id']
        self.assertEqual(post(url, missing)[0], 400)
        bad_type = self.body(key='key-0003', type='velocity')
        self.assertEqual(post(url, bad_type)[0], 400)
        self.assertEqual(post(url, self.body(key='short'))[0], 400)

    def test_cancel_marks_task_and_queue(self):
        url = 'http://127.0.0.1:%d/api/tasks' % self.port
        code, created = post(url, self.body(key='key-0004'))
        self.assertEqual(code, 200)
        task_id = created['task']['task_id']
        code, cancelled = post(url + '/' + task_id + '/cancel', {})
        self.assertEqual(code, 200)
        self.assertTrue(cancelled['task']['cancel_requested'])
        self.assertIn('cancel_ack', cancelled)
        queue = Path(self.tmp.name) / 'tasks.dir' / (task_id + '.cancel')
        self.assertTrue(queue.exists())
        self.assertEqual(stat.S_IMODE(queue.stat().st_mode), 0o600)

    def test_audit_jsonl_fields_and_mode(self):
        url = 'http://127.0.0.1:%d/api/tasks' % self.port
        post(url, self.body(key='key-0005'))
        path = Path(self.tmp.name) / 'audit.jsonl'
        self.assertTrue(path.exists())
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        lines = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
        self.assertTrue(any(line['action'] == 'task_submit' and line['result'] == 'ok'
                            for line in lines))
        required = {'ts', 'client', 'local', 'action', 'task_id',
                    'idempotency_key', 'result', 'detail'}
        self.assertTrue(required <= set(lines[0]))
        self.assertTrue(lines[0]['local'])

    def test_executor_dry_run_consumes_queue(self):
        url = 'http://127.0.0.1:%d/api/tasks' % self.port
        code, created = post(url, self.body(key='key-0006'))
        self.assertEqual(code, 200)
        task_id = created['task']['task_id']
        env = dict(os.environ, V8_CONSOLE_RUN=self.tmp.name)
        run = subprocess.run(
            [sys.executable, str(HERE / 'task_executor.py'), '--dry-run',
             '--once', '--run-dir', self.tmp.name],
            env=env, capture_output=True, text=True, timeout=10)
        self.assertEqual(run.returncode, 0, run.stderr)
        result = Path(self.tmp.name) / 'tasks_result.jsonl'
        records = [json.loads(line) for line in result.read_text().splitlines()]
        self.assertTrue(any(r['task_id'] == task_id and r['action'] == 'publish'
                            and r['ok'] for r in records))
        self.assertTrue((Path(self.tmp.name) / 'tasks.dir' / 'done' /
                         (task_id + '.json')).exists())

    def test_cross_origin_write_refused_and_no_wildcard(self):
        url = 'http://127.0.0.1:%d/api/tasks' % self.port
        code, payload = post(url, self.body(key='key-0101'),
                             headers={'Origin': 'http://evil.example'})
        self.assertEqual(code, 403)
        with urllib.request.urlopen('http://127.0.0.1:%d/api/health' % self.port,
                                    timeout=5) as resp:
            self.assertIsNone(resp.headers.get('Access-Control-Allow-Origin'))
        same = 'http://127.0.0.1:%d' % self.port
        code, payload = post(url, self.body(key='key-0102'), headers={'Origin': same})
        self.assertEqual(code, 200)

    def test_content_type_enforced(self):
        url = 'http://127.0.0.1:%d/api/tasks' % self.port
        code, payload = post(url, None, headers={'Content-Type': 'text/plain'},
                             raw=b'type=goal3d')
        self.assertEqual(code, 415)

    def test_xff_header_ignored(self):
        url = 'http://127.0.0.1:%d/api/tasks' % self.port
        code, payload = post(url, self.body(key='key-0103'),
                             headers={'X-Forwarded-For': '203.0.113.9',
                                      'X-Real-IP': '203.0.113.9'})
        self.assertEqual(code, 200)

    def test_teleop_direct_write_disabled(self):
        text = (HERE / 'ui/assets/console/console.js').read_text(encoding='utf-8')
        self.assertNotIn("pub(TELEOP_TOPIC", text)
        self.assertNotIn("pub(ESTOP_TOPIC", text)
        self.assertIn('teleopBlocked', text)
        code, payload = get('http://127.0.0.1:%d/api/whoami' % self.port)
        self.assertEqual(code, 200)
        self.assertFalse(payload['capabilities']['teleop'])
        self.assertTrue(payload['capabilities']['task_api'])

    def test_remote_classification_is_informational_only(self):
        # OPN-06 2026-12-18: 远程认证暂不做、默认开放黑名单模式；本机/远程判别仅作展示/审计，
        # 不再拦截 tasks/scenario/capability；显式 local_only 栈（scan_real）仍由黑名单拦截。
        sys.path.insert(0, str(HERE))
        import agent  # noqa: E402
        local, reason = agent.classify_client('203.0.113.9')
        self.assertFalse(local)
        self.assertEqual(reason, 'lan')
        self.assertTrue(agent.STACKS['scan_real'].get('local_only'))
        self.assertNotIn('task API is local-only', (AGENT).read_text(encoding='utf-8'))
        self.assertNotIn('remote write refused', (AGENT).read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main(verbosity=2)
