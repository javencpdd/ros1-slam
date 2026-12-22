#!/usr/bin/env python3
"""R4-03F guards: stale pidfile refuses start; identity mismatch refuses kill."""
import importlib.util
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load_agent(run_dir):
    os.environ['ROS1_SLAM_CONSOLE_RUN'] = run_dir
    spec = importlib.util.spec_from_file_location('console_agent_guard', HERE / 'agent.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class DeployGuardTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.agent = load_agent(cls.tmp.name)
        cls.orig_docker = cls.agent.docker
        cls.orig_stack_state = cls.agent.stack_state

    def setUp(self):
        self.agent.docker = self.__class__.orig_docker
        self.agent.stack_state = self.__class__.orig_stack_state

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def stack(self, **over):
        base = {'name': 'demo', 'container': 'c1', 'cmd': 'run_me --x',
                'pid_match': 'run_me'}
        base.update(over)
        return base

    def test_cmdline_matches(self):
        self.assertTrue(self.agent.cmdline_matches('python3 run_me --x', 'run_me'))
        self.assertFalse(self.agent.cmdline_matches('', 'run_me'))
        self.assertFalse(self.agent.cmdline_matches('something', 'run_me'))

    def test_stale_start_refused(self):
        calls = []
        self.agent.docker = lambda args, timeout=20: calls.append(args) or types.SimpleNamespace(
            returncode=0, stdout='stale 4242', stderr='')
        ok, message = self.agent.start_stack(self.stack())
        self.assertFalse(ok)
        self.assertIn('stale pidfile', message)
        self.assertFalse(any('exec' in c and 'nohup' in ' '.join(c) for c in calls))

    def test_stop_refuses_identity_mismatch(self):
        def fake_docker(args, timeout=20):
            joined = ' '.join(args)
            if 'cmdline' in joined:
                return types.SimpleNamespace(returncode=0,
                                             stdout='python3 unrelated_service ', stderr='')
            return types.SimpleNamespace(returncode=0, stdout='running 4242', stderr='')
        calls = []
        def capture(args, timeout=20):
            calls.append(' '.join(args))
            return fake_docker(args, timeout)
        self.agent.docker = capture
        self.agent.stack_state = lambda stack: ('running', '4242', None)
        ok, message = self.agent.stop_stack(self.stack(), cascade=False)
        self.assertFalse(ok)
        self.assertIn('拒绝发送信号', message)
        self.assertFalse(any('kill -' in c for c in calls))


    def test_allow_stale_refuses_live_process_group(self):
        self.agent.stack_state = lambda stack: ('stale', '4242', None)
        calls = []

        def fake_docker(args, timeout=20):
            joined = ' '.join(args)
            calls.append(joined)
            if 'kill -0 -- -4242' in joined:
                return types.SimpleNamespace(returncode=0, stdout='alive\n', stderr='')
            return types.SimpleNamespace(returncode=0, stdout='', stderr='')

        self.agent.docker = fake_docker
        ok, message = self.agent.start_stack(self.stack(), allow_stale=True)
        self.assertFalse(ok)
        self.assertIn('进程组仍存活', message)
        self.assertFalse(any('nohup' in call for call in calls))

    def test_master_url_and_unreachable_probe(self):
        self.assertEqual(self.agent.parse_master_url('http://roscore:11312'),
                         ('roscore', 11312))
        self.assertIsNone(self.agent.parse_master_url('not-a-url'))
        self.agent.docker = lambda args, timeout=20: types.SimpleNamespace(
            returncode=1, stdout='', stderr='')
        ok, message = self.agent.probe_master(self.stack(master='http://roscore:11312'))
        self.assertFalse(ok)
        self.assertIn('unreachable', message)
        calls = []
        self.agent.stack_state = lambda stack: ('stopped', None, None)
        self.agent.docker = lambda args, timeout=20: calls.append(args) or types.SimpleNamespace(
            returncode=1, stdout='', stderr='')
        ok, message = self.agent.start_stack(self.stack(master='http://roscore:11312'))
        self.assertFalse(ok)
        self.assertIn('unreachable', message)
        self.assertFalse(any('nohup' in ' '.join(c) for c in calls))

    def test_ready_topics_missing_refused(self):
        self.agent.docker = lambda args, timeout=20: types.SimpleNamespace(
            returncode=0, stdout='/clock\n', stderr='')
        ok, message = self.agent.wait_stack_ready(
            self.stack(ready_topics=['/clock', '/rslidar_points'], ready_timeout_s=0.1))
        self.assertFalse(ok)
        self.assertIn('/rslidar_points', message)
        self.agent.docker = lambda args, timeout=20: types.SimpleNamespace(
            returncode=0, stdout='/clock\n/rslidar_points\n', stderr='')
        ok, message = self.agent.wait_stack_ready(
            self.stack(ready_topics=['/clock', '/rslidar_points'], ready_timeout_s=1))
        self.assertTrue(ok)

    def test_ready_message_topic_requires_actual_message(self):
        calls = []
        state = {'message': False}

        def fake_docker(args, timeout=20):
            joined = ' '.join(args)
            calls.append(joined)
            if 'console_wait_msg' in joined:
                return types.SimpleNamespace(
                    returncode=0 if state['message'] else 1, stdout='', stderr='')
            return types.SimpleNamespace(returncode=0, stdout='', stderr='')
        self.agent.docker = fake_docker
        stack = self.stack(ready_message_topics=['/cloud_registered'], ready_timeout_s=0.5)
        ok, message = self.agent.wait_stack_ready(stack)
        self.assertFalse(ok)
        self.assertIn('/cloud_registered', message)
        self.assertTrue(any('console_wait_msg' in call for call in calls))
        state['message'] = True
        ok, message = self.agent.wait_stack_ready(stack)
        self.assertTrue(ok, message)

    def test_start_ready_failure_stops_stack(self):
        state = {'value': 'stopped'}
        calls = []

        def fake_docker(args, timeout=20):
            joined = ' '.join(args)
            calls.append(joined)
            if 'nohup' in joined:
                state['value'] = 'running'
                return types.SimpleNamespace(returncode=0, stdout='', stderr='')
            if '/dev/tcp/' in joined:
                return types.SimpleNamespace(returncode=0, stdout='', stderr='')
            if 'rostopic list' in joined:
                return types.SimpleNamespace(returncode=0, stdout='/clock\n', stderr='')
            if 'cmdline' in joined:
                return types.SimpleNamespace(returncode=0, stdout='python3 run_me --x ', stderr='')
            if 'kill -' in joined:
                state['value'] = 'stopped'
            return types.SimpleNamespace(returncode=0, stdout='', stderr='')
        self.agent.docker = fake_docker
        self.agent.stack_state = lambda stack: (
            (state['value'], '4242' if state['value'] == 'running' else None, None))
        stack = self.stack(master='http://roscore:11312', ready_topics=['/clock', '/rslidar_points'],
                           ready_timeout_s=0.1, stop_timeout=0.1)
        ok, message = self.agent.start_stack(stack)
        self.assertFalse(ok)
        self.assertIn('启动后未就绪', message)
        self.assertTrue(any('kill -' in c for c in calls))

    def test_stop_revokes_active_tasks_before_signal(self):
        old_dir, old_tasks = self.agent.DIR, self.agent.TASKS
        with tempfile.TemporaryDirectory() as tmp:
            self.agent.DIR = tmp
            self.agent.TASKS = {
                'task-active': {'task_id': 'task-active', 'state': 'accepted',
                                'cancel_requested': False, 'request': {}},
                'task-done': {'task_id': 'task-done', 'state': 'done',
                              'cancel_requested': False, 'request': {}},
            }
            calls = []
            state = {'value': 'running'}

            def fake_docker(args, timeout=20):
                joined = ' '.join(args)
                calls.append(joined)
                if 'cmdline' in joined:
                    return types.SimpleNamespace(returncode=0, stdout='python3 run_me --x ', stderr='')
                if 'kill -' in joined:
                    marker = Path(tmp) / 'tasks.dir' / 'task-active.cancel'
                    if not marker.exists():
                        return types.SimpleNamespace(returncode=1, stdout='', stderr='no marker')
                    state['value'] = 'stopped'
                return types.SimpleNamespace(returncode=0, stdout='', stderr='')
            self.agent.docker = fake_docker
            self.agent.stack_state = lambda stack: (
                (state['value'], '4242' if state['value'] == 'running' else None, None))
            ok, message = self.agent.stop_stack(self.stack(stop_timeout=0.1), cascade=False)
            self.assertTrue(ok, message)
            self.assertTrue((Path(tmp) / 'tasks.dir' / 'task-active.cancel').exists())
            self.assertTrue(self.agent.TASKS['task-active']['cancel_requested'])
            self.assertEqual(self.agent.TASKS['task-active']['state'], 'cancel_requested')
            self.assertFalse(self.agent.TASKS['task-done']['cancel_requested'])
            self.assertIn('停前撤权取消 1 个任务', message)
        self.agent.DIR, self.agent.TASKS = old_dir, old_tasks


if __name__ == '__main__':
    unittest.main(verbosity=2)
