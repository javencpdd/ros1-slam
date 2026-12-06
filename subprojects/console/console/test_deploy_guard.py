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
    os.environ['V8_CONSOLE_RUN'] = run_dir
    spec = importlib.util.spec_from_file_location('console_agent_guard', HERE / 'agent.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class DeployGuardTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.agent = load_agent(cls.tmp.name)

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


if __name__ == '__main__':
    unittest.main(verbosity=2)
