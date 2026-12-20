#!/usr/bin/env python3
"""T-20261215-06: old map edit/regrid endpoints are gone; map refresh stays task-guarded."""
import os
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
AGENT = HERE / 'agent.py'
sys.path.insert(0, str(HERE))
from console_http_test_support import AgentServerTestCase, post  # noqa: E402


class MapsGuardTest(AgentServerTestCase):
    @classmethod
    def prepare(cls, root):
        (root / 'data/maps').mkdir(parents=True)

    @classmethod
    def env(cls, root):
        return dict(os.environ, ROS1_SLAM_CONSOLE_RUN=str(root / 'run'),
                    ROS1_SLAM_ROOT=str(root))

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
