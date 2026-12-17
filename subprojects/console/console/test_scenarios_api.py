#!/usr/bin/env python3
"""Console scenario catalog / dispatch API tests (offline, plan mode on host)."""
import json
import os
import sys
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
AGENT = HERE / 'agent.py'
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
import scenarios  # noqa: E402
from console_http_test_support import AgentServerTestCase, request  # noqa: E402


class ScenariosApiTest(AgentServerTestCase):
    @classmethod
    def prepare(cls, root):
        cls.data = root / 'data'

    @classmethod
    def env(cls, root):
        return dict(os.environ, V8_CONSOLE_RUN=str(root), V8_CONSOLE_DATA=str(cls.data))

    def body(self, key='scenario-key-0001', **over):
        payload = {
            'scenario': 'two_floor', 'case': 'upstairs', 'orchestrator': 'bt',
            'algorithm': 'support', 'bt_tree': 'navigate_with_planner.xml',
            'mode': 'plan', 'idempotency_key': key,
        }
        payload.update(over)
        return payload

    def test_catalog_lists_scenarios_algorithms_and_trees(self):
        code, payload = request('GET', self.base + '/api/scenarios')
        self.assertEqual(code, 200)
        self.assertTrue(payload['ok'])
        by_id = {item['id']: item for item in payload['scenarios']}
        self.assertIn('two_floor', by_id)
        self.assertIn('p4_hdl', by_id)
        self.assertEqual({item['id'] for item in by_id['two_floor']['algorithms']},
                         {'support', 'pct'})
        self.assertEqual({item['id'] for item in by_id['p4_hdl']['algorithms']},
                         {'support', 'far'})
        self.assertIn('navigate_single_goal.xml', by_id['two_floor']['bt_trees'])
        self.assertIn('navigate_with_planner.xml', by_id['two_floor']['bt_trees'])
        self.assertIsInstance(payload['runs'], list)
        code, runs = request('GET', self.base + '/api/scenarios/runs')
        self.assertEqual(code, 200)
        self.assertTrue(runs['ok'])

    def test_plan_dispatch_pct_and_tree_override_completes(self):
        body = self.body(key='scenario-key-0002', algorithm='pct',
                         bt_tree='navigate_single_goal.xml')
        code, created = request('POST', self.base + '/api/scenarios/dispatch', body)
        self.assertEqual(code, 202, created)
        run_id = created['run']['run_id']
        state = None
        deadline = time.time() + 20
        while time.time() < deadline:
            code, payload = request('GET', self.base + '/api/scenarios/runs/' + run_id)
            self.assertEqual(code, 200)
            state = payload['run']
            if state['status'] in ('done', 'failed'):
                break
            time.sleep(0.2)
        self.assertEqual(state['status'], 'done', payload.get('log', ''))
        self.assertTrue(state['success'])
        result = json.loads(Path(state['output_path']).read_text(encoding='utf-8'))
        self.assertTrue(result['ok'])
        self.assertEqual(result['algorithm'], 'pct')
        self.assertEqual(result['bt_tree'], 'navigate_single_goal.xml')
        with open(state['log_path'], encoding='utf-8') as handle:
            self.assertTrue(handle.read().strip())
        code, again = request('POST', self.base + '/api/scenarios/dispatch', body)
        self.assertEqual(code, 200)
        self.assertTrue(again['duplicate'])
        self.assertEqual(again['run']['run_id'], run_id)
        conflict = self.body(key='scenario-key-0002', algorithm='support',
                             bt_tree='navigate_single_goal.xml')
        self.assertEqual(request('POST', self.base + '/api/scenarios/dispatch', conflict)[0], 409)

    def test_invalid_dispatch_rejected(self):
        url = self.base + '/api/scenarios/dispatch'
        for over in ({'scenario': 'unknown'}, {'case': 'inspection'},
                     {'case': 'downstairs', 'orchestrator': 'bt'},
                     {'bt_tree': 'missing.xml'}, {'bt_tree': 'x;rm'},
                     {'orchestrator': 'magic'}, {'algorithm': 'far'},
                     {'scenario': 'p4_hdl', 'case': 'nav', 'algorithm': 'support',
                      'bt_tree': 'navigate_with_planner.xml', 'mode': 'plan'},
                     {'scenario': 'p4_hdl', 'case': 'nav', 'algorithm': 'pct',
                      'bt_tree': 'navigate_with_planner.xml', 'mode': 'execute'},
                     {'mode': 'execute', 'window_id': 'not-registered'},
                     {'mode': 'execute', 'window_id': 'bad id;rm'}):
            code, payload = request('POST', url, self.body(key='scenario-key-bad-' + str(len(over)), **over))
            self.assertEqual(code, 400, (over, payload))
        code, _ = request('POST', url, self.body(key='scenario-key-origin'),
                          headers={'Origin': 'http://evil.example'})
        self.assertEqual(code, 403)
        code, _ = request('POST', url, self.body(key='scenario-key-ctype'),
                          headers={'Content-Type': 'text/plain'})
        self.assertEqual(code, 415)

    def test_command_builder_p4_and_execute_are_whitelisted(self):
        catalog = scenarios.load_catalog(REPO)
        p4 = scenarios.validate_request({
            'scenario': 'p4_hdl', 'case': 'nav', 'orchestrator': 'bt',
            'algorithm': 'far', 'bt_tree': 'navigate_with_planner.xml',
            'mode': 'execute', 'idempotency_key': 'scenario-key-p4',
        }, catalog=catalog, root=REPO)
        plan = scenarios.build_dispatch(
            p4, root=REPO, data_dir=REPO / 'data/console', run_id='run-20261217-000001',
            container_root='/opt/ros1-slam')
        joined = ' '.join(plan['argv'])
        self.assertIn('docker', plan['argv'][0])
        self.assertIn('p4_regression.sh', joined)
        self.assertIn('graph_3d_m1_hdl_bt_far.yaml', joined)
        self.assertIn('GRAPH=', joined)
        self.assertIn('EV_ROOT=', joined)
        two = dict(p4, scenario='two_floor', case='upstairs', algorithm='pct',
                   bt_tree='navigate_single_goal.xml', mode='execute', window_id='win-1',
                   port=11657)
        plan = scenarios.build_dispatch(
            two, root=REPO, data_dir=REPO / 'data/console', run_id='run-20261217-000002',
            container_root='/opt/ros1-slam')
        joined = ' '.join(plan['argv'])
        self.assertIn('--algorithm pct', joined)
        self.assertIn('--bt-tree navigate_single_goal.xml', joined)
        self.assertIn('--window-id win-1', joined)
        self.assertIn('--execute', joined)


if __name__ == '__main__':
    unittest.main()
