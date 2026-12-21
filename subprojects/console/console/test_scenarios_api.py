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
        return dict(os.environ, ROS1_SLAM_CONSOLE_RUN=str(root), ROS1_SLAM_CONSOLE_DATA=str(cls.data))

    def body(self, key='scenario-key-0001', **over):
        payload = {
            'scenario': 'two_floor', 'case': 'upstairs',
            'algorithm': 'support', 'bt_tree': 'navigate_with_planner.xml',
            'mode': 'plan', 'idempotency_key': key,
        }
        payload.update(over)
        return payload

    def test_scenarios_json_has_no_hardcoded_role_options(self):
        data = json.loads((HERE / 'scenarios.json').read_text(encoding='utf-8'))
        for entry in data['scenarios']:
            self.assertNotIn('roles', entry)
            self.assertIn('default_roles', entry)
            for role, value in entry['default_roles'].items():
                self.assertIn(value, scenarios.algorithm_catalog.ids(role))

    def test_catalog_lists_scenarios_algorithms_and_trees(self):
        code, payload = request('GET', self.base + '/api/scenarios')
        self.assertEqual(code, 200)
        self.assertTrue(payload['ok'])
        by_id = {item['id']: item for item in payload['scenarios']}
        self.assertIn('two_floor', by_id)
        self.assertIn('p4_hdl', by_id)
        self.assertIn('far_scan', by_id)
        self.assertIn('p4_hdl_suite', by_id)
        self.assertEqual([case['id'] for case in by_id['p4_hdl_suite']['cases']], ['suite'])
        self.assertEqual(by_id['p4_hdl_suite']['modes'], ['execute'])
        self.assertIn('hdl_arrival005', {o['id'] for o in by_id['p4_hdl_suite']['roles']['global']})
        for item in by_id.values():
            self.assertNotIn('orchestrators', item)
            for case in item['cases']:
                self.assertNotIn('orchestrators', case)
        self.assertEqual({item['id'] for item in by_id['two_floor']['algorithms']},
                         {'support', 'pct'})
        self.assertEqual({item['id'] for item in by_id['p4_hdl']['algorithms']},
                         {'support', 'far'})
        self.assertEqual({item['id'] for item in by_id['far_scan']['algorithms']},
                         {'far_scan'})
        self.assertEqual([case['id'] for case in by_id['far_scan']['cases']], ['m1_official'])
        self.assertEqual(by_id['far_scan']['modes'], ['execute'])
        self.assertEqual(by_id['far_scan']['bt_trees'], ['navigate_with_planner.xml'])
        self.assertIn('faster_lio', {o['id'] for o in by_id['far_scan']['roles']['mapping']})
        self.assertIn('mcl_3dl', {o['id'] for o in by_id['far_scan']['roles']['localization']})
        self.assertIn('far_scan', {o['id'] for o in by_id['far_scan']['roles']['global']})
        self.assertIn('scan_planner', {o['id'] for o in by_id['far_scan']['roles']['local']})
        self.assertIn('support', {o['id'] for o in by_id['p4_hdl']['roles']['global']})
        self.assertIn('scan_planner', {o['id'] for o in by_id['two_floor']['roles']['local']})
        self.assertEqual(by_id['two_floor']['bt_trees'], ['navigate_with_planner.xml'])
        self.assertIsInstance(payload['runs'], list)
        code, runs = request('GET', self.base + '/api/scenarios/runs')
        self.assertEqual(code, 200)
        self.assertTrue(runs['ok'])

    def test_plan_dispatch_pct_completes(self):
        body = self.body(key='scenario-key-0002', algorithm='pct',
                         bt_tree='navigate_with_planner.xml')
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
        self.assertEqual(result['bt_tree'], 'navigate_with_planner.xml')
        with open(state['log_path'], encoding='utf-8') as handle:
            self.assertTrue(handle.read().strip())
        code, again = request('POST', self.base + '/api/scenarios/dispatch', body)
        self.assertEqual(code, 200)
        self.assertTrue(again['duplicate'])
        self.assertEqual(again['run']['run_id'], run_id)
        conflict = self.body(key='scenario-key-0002', algorithm='support',
                             bt_tree='navigate_with_planner.xml')
        self.assertEqual(request('POST', self.base + '/api/scenarios/dispatch', conflict)[0], 409)

    def test_invalid_dispatch_rejected(self):
        url = self.base + '/api/scenarios/dispatch'
        for over in ({'scenario': 'unknown'}, {'case': 'inspection'},
                     {'bt_tree': 'missing.xml'}, {'bt_tree': 'x;rm'},
                     {'bt_tree': 'navigate_single_goal.xml'},
                     {'orchestrator': 'direct'}, {'orchestrator': 'magic'}, {'algorithm': 'far'},
                     {'scenario': 'p4_hdl', 'case': 'nav', 'algorithm': 'support',
                      'bt_tree': 'navigate_with_planner.xml', 'mode': 'plan'},
                     {'scenario': 'p4_hdl', 'case': 'nav', 'algorithm': 'pct',
                      'bt_tree': 'navigate_with_planner.xml', 'mode': 'execute'},
                     {'scenario': 'far_scan', 'case': 'm1_official', 'orchestrator': 'bt',
                      'algorithm': 'far_scan', 'bt_tree': 'navigate_with_planner.xml',
                      'mode': 'plan'},
                     {'scenario': 'far_scan', 'case': 'unknown', 'orchestrator': 'bt',
                      'algorithm': 'far_scan', 'bt_tree': 'navigate_with_planner.xml',
                      'mode': 'execute'},
                     {'scenario': 'far_scan', 'case': 'm1_official', 'orchestrator': 'bt',
                      'algorithm': 'support', 'bt_tree': 'navigate_with_planner.xml',
                      'mode': 'execute'},
                     {'scenario': 'far_scan', 'case': 'm1_official', 'orchestrator': 'bt',
                      'algorithm': 'far_scan', 'bt_tree': 'navigate_with_planner.xml',
                      'mode': 'execute', 'roles': {'mapping': 'bad'}},
                     {'scenario': 'far_scan', 'case': 'm1_official', 'orchestrator': 'bt',
                      'algorithm': 'far_scan', 'bt_tree': 'navigate_with_planner.xml',
                      'mode': 'execute', 'roles': {'global': 'support'}},
                     {'scenario': 'far_scan', 'case': 'm1_official', 'orchestrator': 'bt',
                      'algorithm': 'far_scan', 'bt_tree': 'navigate_with_planner.xml',
                      'mode': 'execute', 'roles': {'unknown': 'x'}},
                     {'scenario': 'far_scan', 'case': 'm1_official', 'orchestrator': 'bt',
                      'algorithm': 'far_scan', 'bt_tree': 'navigate_with_planner.xml',
                      'mode': 'execute', 'roles': 'bad'},
                     {'scenario': 'p4_hdl_suite', 'case': 'suite', 'orchestrator': 'bt',
                      'algorithm': 'hdl_arrival005', 'bt_tree': 'navigate_with_planner.xml',
                      'mode': 'plan'},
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

    def test_traversability_view_exact_binding_and_fail_closed(self):
        catalog = scenarios.load_catalog(REPO)
        self.assertTrue(catalog['scenarios'][0]['traversability_view']['supported'])
        req = scenarios.validate_request({
            'scenario': 'two_floor', 'case': 'upstairs', 'algorithm': 'support',
            'bt_tree': 'navigate_with_planner.xml', 'mode': 'plan',
            'idempotency_key': 'scenario-key-view-plan',
            'traversability_view': 'tm-ceab888e5f5f1869',
        }, catalog=catalog, root=REPO)
        plan = scenarios.build_dispatch(
            req, root=REPO, data_dir=REPO / 'data/console',
            run_id='run-20261221-view-plan', container_root='/opt/ros1-slam')
        self.assertIn('--traversability-view', plan['argv'])
        self.assertIn('--traversability-scenario', plan['argv'])
        self.assertIn('two_floor_nav', plan['argv'])
        self.assertEqual(plan['traversability_view']['view_id'], 'tm-ceab888e5f5f1869')
        two = dict(req, mode='execute', window_id='R232', port=11657)
        plan = scenarios.build_dispatch(
            two, root=REPO, data_dir=REPO / 'data/console',
            run_id='run-20261221-view-exec', container_root='/opt/ros1-slam')
        joined = ' '.join(plan['argv'])
        self.assertIn('/opt/ros1-slam/subprojects/simulation/ws/src/gazebo_sim/scenarios/'
                      'two_floor_nav/maps/traversability/open.x86_sim.v1.json', joined)
        self.assertIn('/opt/ros1-slam/navigation/platform/nav_platform/configs/robot/'
                      'lite3_x86_sim_policy.json', joined)
        bad_cases = [
            {'traversability_view': 'tm-missing'},
            {'traversability_view': 'x;rm'},
            {'case': 'blocked', 'traversability_view': 'tm-ceab888e5f5f1869'},
            {'scenario': 'scan_nav', 'case': 'ramp', 'algorithm': 'scan_internal',
             'mode': 'execute', 'traversability_view': 'tm-ceab888e5f5f1869'},
        ]
        for index, over in enumerate(bad_cases):
            with self.assertRaises(scenarios.ScenarioError):
                scenarios.validate_request(self.body(
                    key='scenario-key-view-bad-%d' % index, **over),
                    catalog=catalog, root=REPO)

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
                   bt_tree='navigate_with_planner.xml', mode='execute', window_id='win-1',
                   port=11657)
        plan = scenarios.build_dispatch(
            two, root=REPO, data_dir=REPO / 'data/console', run_id='run-20261217-000002',
            container_root='/opt/ros1-slam')
        joined = ' '.join(plan['argv'])
        self.assertIn('--algorithm pct', joined)
        self.assertIn('--bt-tree navigate_with_planner.xml', joined)
        self.assertIn('--window-id win-1', joined)
        self.assertIn('--execute', joined)

    def test_command_builder_scan_nav_uses_profile_and_estimator(self):
        catalog = scenarios.load_catalog(REPO)
        req = scenarios.validate_request({
            'scenario': 'scan_nav', 'case': 'ramp', 'algorithm': 'scan_internal',
            'bt_tree': 'navigate_with_planner.xml', 'mode': 'execute',
            'idempotency_key': 'scenario-key-scannav', 'roles': {'mapping': 'faster_lio'},
        }, catalog=catalog, root=REPO)
        plan = scenarios.build_dispatch(
            req, root=REPO, data_dir=REPO / 'data/console',
            run_id='run-20261221-scannav-01', container_root='/opt/ros1-slam')
        joined = ' '.join(plan['argv'])
        self.assertEqual(plan['argv'][:4], ['docker', 'exec', 'ros1-slam-sim', 'bash'])
        self.assertIn('v_scan_bt.sh', joined)
        self.assertIn('SCAN_BT_PROFILE=ramp', joined)
        self.assertIn('SCAN_BT_ESTIMATOR=faster_lio', joined)
        self.assertEqual(plan['roles']['local'], 'scan_planner')

    def test_command_builder_far_scan_uses_sim_container_and_env_gen(self):
        from unittest import mock
        catalog = scenarios.load_catalog(REPO)
        req = scenarios.validate_request({
            'scenario': 'far_scan', 'case': 'm1_official', 'orchestrator': 'bt',
            'algorithm': 'far_scan', 'bt_tree': 'navigate_with_planner.xml',
            'mode': 'execute', 'idempotency_key': 'scenario-key-farscan',
        }, catalog=catalog, root=REPO)
        with mock.patch.dict(os.environ, {'FAR_SCAN_INSTALL_PREFIX':
                                          '/opt/ros1-slam/workspaces/gen/install'}):
            plan = scenarios.build_dispatch(
                req, root=REPO, data_dir=REPO / 'data/console',
                run_id='run-20261218-far001', container_root='/opt/ros1-slam')
        joined = ' '.join(plan['argv'])
        self.assertEqual(plan['argv'][:4], ['docker', 'exec', 'ros1-slam-sim', 'bash'])
        self.assertIn('v_scan_far.sh', joined)
        self.assertIn('FAR_SCAN_ROOT=/opt/ros1-slam', joined)
        self.assertIn('FAR_SCAN_RUN=/opt/ros1-slam/data/console/scenario_runs/'
                      'run-20261218-far001/far_scan', joined)
        self.assertIn('FAR_SCAN_ROS_PORT=11323', joined)
        self.assertIn('FAR_SCAN_GAZEBO_PORT=11355', joined)
        self.assertIn('FAR_SCAN_INSTALL_PREFIX=/opt/ros1-slam/workspaces/gen/install', joined)
        self.assertIn('FAR_SCAN_ESTIMATOR=super_lio', joined)
        self.assertEqual(plan['install_prefix'], '/opt/ros1-slam/workspaces/gen/install')
        self.assertEqual(plan['roles']['mapping'], 'super_lio')
        fast_req = scenarios.validate_request({
            'scenario': 'far_scan', 'case': 'm1_official', 'orchestrator': 'bt',
            'algorithm': 'far_scan', 'bt_tree': 'navigate_with_planner.xml',
            'mode': 'execute', 'idempotency_key': 'scenario-key-farscan-fast',
            'roles': {'mapping': 'faster_lio'},
        }, catalog=catalog, root=REPO)
        fast_plan = scenarios.build_dispatch(
            fast_req, root=REPO, data_dir=REPO / 'data/console',
            run_id='run-20261218-far004', container_root='/opt/ros1-slam')
        self.assertIn('FAR_SCAN_ESTIMATOR=faster_lio', ' '.join(fast_plan['argv']))
        self.assertEqual(fast_plan['roles']['mapping'], 'faster_lio')
        self.assertEqual(plan['output_path'], str(
            REPO / 'data/console/scenario_runs/run-20261218-far001/far_scan/probe.json'))
        with mock.patch.dict(os.environ, {'FAR_SCAN_INSTALL_PREFIX': ''}):
            plain = scenarios.build_dispatch(
                req, root=REPO, data_dir=REPO / 'data/console',
                run_id='run-20261218-far002', container_root='/opt/ros1-slam')
        self.assertNotIn('FAR_SCAN_INSTALL_PREFIX=', ' '.join(plain['argv']))
        self.assertEqual(plain['install_prefix'], 'container-default')
        wrong = dict(req, case='unknown')
        with self.assertRaises(scenarios.ScenarioError):
            scenarios.build_dispatch(
                wrong, root=REPO, data_dir=REPO / 'data/console',
                run_id='run-20261218-far003', container_root='/opt/ros1-slam')

    def test_command_builder_p4_hdl_suite_prepares_chain_whitelist(self):
        from unittest import mock
        catalog = scenarios.load_catalog(REPO)
        req = scenarios.validate_request({
            'scenario': 'p4_hdl_suite', 'case': 'suite', 'orchestrator': 'bt',
            'algorithm': 'hdl_arrival005', 'bt_tree': 'navigate_with_planner.xml',
            'mode': 'execute', 'idempotency_key': 'scenario-key-p4suite',
        }, catalog=catalog, root=REPO)
        with mock.patch.dict(os.environ, {'HDL_INSTALL_PREFIX':
                                          '/opt/ros1-slam/workspaces/gen/install'}):
            plan = scenarios.build_dispatch(
                req, root=REPO, data_dir=REPO / 'data/console',
                run_id='run-20261219-p4suite', container_root='/opt/ros1-slam')
        joined = ' '.join(plan['argv'])
        self.assertEqual(plan['argv'][:4], ['docker', 'exec', 'ros1-slam-sim-viz', 'bash'])
        self.assertIn('scripts/verify/p4_hdl_suite.sh', joined)
        self.assertIn('P4_SUITE_ROOT=/opt/ros1-slam', joined)
        self.assertIn('P4_SUITE_RUN=/opt/ros1-slam/data/console/scenario_runs/'
                      'run-20261219-p4suite/p4_suite', joined)
        self.assertIn('P4_SUITE_INSTALL_PREFIX=/opt/ros1-slam/workspaces/gen/install', joined)
        self.assertEqual(plan['install_prefix'], '/opt/ros1-slam/workspaces/gen/install')
        self.assertEqual(plan['output_path'], str(
            REPO / 'data/console/scenario_runs/run-20261219-p4suite/p4_suite/suite_summary.json'))
        with mock.patch.dict(os.environ, {'HDL_INSTALL_PREFIX': ''}):
            plain = scenarios.build_dispatch(
                req, root=REPO, data_dir=REPO / 'data/console',
                run_id='run-20261219-p4suite2', container_root='/opt/ros1-slam')
        self.assertNotIn('P4_SUITE_INSTALL_PREFIX=', ' '.join(plain['argv']))
        self.assertEqual(plain['install_prefix'], 'container-default')

    def test_dispatch_idempotency_and_single_active_run_conflict(self):
        import tempfile
        from unittest import mock
        import agent
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / 'data'
            data.mkdir()

            def fake_build(normalized, root=None, data_dir=None, run_id=None, **kwargs):
                runs = Path(data_dir) / 'scenario_runs'
                return {
                    'host_dir': runs / run_id, 'log_path': runs / (run_id + '.log'),
                    'state_path': runs / (run_id + '.json'),
                    'argv': [sys.executable, '-c', 'import time; time.sleep(2)'],
                    'cwd': str(REPO), 'preview': 'fake sleep', 'output_path': '',
                    'install_prefix': '/opt/ros1-slam/workspaces/gen/install',
                }

            body = {
                'scenario': 'far_scan', 'case': 'm1_official', 'orchestrator': 'bt',
                'algorithm': 'far_scan', 'bt_tree': 'navigate_with_planner.xml',
                'mode': 'execute', 'idempotency_key': 'scenario-key-active-01',
            }
            with mock.patch.object(agent.paths, 'DATA_DIR', data), \
                    mock.patch.object(agent, 'DIR', tmp), \
                    mock.patch.object(agent.scenarios, 'build_dispatch', fake_build):
                agent.SCENARIO_PROCESSES.clear()
                agent.SCENARIO_KEYS.clear()
                try:
                    code, first = agent.dispatch_scenario('127.0.0.1', body)
                    self.assertEqual(code, 202, first)
                    self.assertEqual(first['run']['install_prefix'],
                                     '/opt/ros1-slam/workspaces/gen/install')
                    self.assertEqual(first['run']['roles']['mapping'], 'super_lio')
                    self.assertEqual(first['run']['roles']['global'], 'far_scan')
                    run_id = first['run']['run_id']
                    code, dup = agent.dispatch_scenario('127.0.0.1', body)
                    self.assertEqual(code, 200)
                    self.assertTrue(dup['duplicate'])
                    self.assertEqual(dup['run']['run_id'], run_id)
                    other = dict(body, idempotency_key='scenario-key-active-02')
                    code, conflict = agent.dispatch_scenario('127.0.0.1', other)
                    self.assertEqual(code, 409, conflict)
                    for process in list(agent.SCENARIO_PROCESSES.values()):
                        process.wait(timeout=10)
                    deadline = time.time() + 5
                    state = None
                    while time.time() < deadline:
                        state = agent._read_scenario_state(run_id)
                        if state and state.get('status') in ('done', 'failed'):
                            break
                        time.sleep(0.05)
                    self.assertEqual(state['status'], 'done')
                    self.assertTrue(state['success'])
                finally:
                    for process in list(agent.SCENARIO_PROCESSES.values()):
                        if process.poll() is None:
                            process.kill()
                    agent.SCENARIO_PROCESSES.clear()
                    agent.SCENARIO_KEYS.clear()


if __name__ == '__main__':
    unittest.main()
