"""Static guards for the T-20261216 console UI surfaces (no browser needed)."""
import json
from html.parser import HTMLParser
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import route_planner

UI = HERE / 'ui'
HTML = UI / 'console.html'
JS = UI / 'assets' / 'console' / 'console.js'
CSS = UI / 'assets' / 'console' / 'console.css'
SAMPLE = UI / 'assets' / 'console' / 'route_sample.json'


class _Collector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.tabs = []
        self.panels = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if 'id' in values:
            self.ids.add(values['id'])
        if tag == 'button' and 'data-tab' in values:
            self.tabs.append(values['data-tab'])
        if tag == 'section' and 'data-panel' in values:
            self.panels.append(values['data-panel'])


class ConsoleUiFeatureTests(unittest.TestCase):
    def test_tabs_cover_all_panels_and_new_features(self):
        parser = _Collector()
        parser.feed(HTML.read_text(encoding='utf-8'))
        self.assertEqual(parser.tabs, ['task', 'gazebo', 'mujoco', 'stacks', 'monitor', 'route', 'r5'])
        self.assertEqual(set(parser.panels), set(parser.tabs))
        for element_id in (
            'bt-tree-card', 'bt-tree-select', 'bt-tree-refresh', 'bt-tree-state',
            'scenario-card', 'scenario-select', 'scenario-case', 'scenario-orchestrator',
            'scenario-algorithm', 'scenario-role-mapping', 'scenario-role-localization',
            'scenario-role-local',
            'scenario-tree', 'scenario-mode', 'scenario-window',
            'scenario-port', 'scenario-timeout', 'scenario-dispatch', 'scenario-refresh',
            'scenario-meta', 'scenario-log',
            'p4-suite-card', 'p4-suite-run', 'p4-suite-refresh', 'p4-suite-state',
            'p4-suite-meta', 'p4-suite-log',
            'r5-card', 'r5-summary', 'r5-verdict', 'r5-exit-latest', 'r5-matrix-latest',
            'r5-generation', 'r5-gate-run', 'r5-matrix-run', 'r5-refresh', 'r5-state',
            'r5-run-meta', 'r5-runs', 'r5-log',
            'bt-tree-meta', 'bt-tree-view', 'capability-card', 'capability-terrains',
            'cap-policy', 'cap-run', 'cap-run-bar', 'cap-run-log', 'cap-manual-save',
            'cap-table', 'cap-filter-robot', 'route-card', 'route-robot', 'route-start',
            'route-goal', 'route-lambda', 'route-network', 'route-plan', 'route-steps',
            'route-verdict', 'route-detail',
        ):
            self.assertIn(element_id, parser.ids, element_id)

    def test_js_wires_new_agent_endpoints_and_tab(self):
        text = JS.read_text(encoding='utf-8')
        for endpoint in ('/api/bt/trees', '/api/bt/tree?name=', '/api/capability/summary',
                         '/api/capability/assets', '/api/capability/trials',
                         '/api/capability/bench', '/api/capability/runs',
                         '/api/route/plan', '/api/scenarios', '/api/scenarios/dispatch',
                         '/api/scenarios/runs/', '/api/r5/summary', '/api/r5/gate',
                         '/api/r5/matrix', '/api/r5/runs/'):
            self.assertIn(endpoint, text)
        self.assertIn("const TAB_NAMES = ['task', 'gazebo', 'mujoco', 'stacks', 'monitor', 'route', 'r5'];", text)
        self.assertIn('route_sample.json', text)
        self.assertIn('bt-tree-row', text)
        self.assertIn('warn-row', text)

    def test_scenario_card_mentions_far_scan_and_window_fields_only_for_two_floor(self):
        html = HTML.read_text(encoding='utf-8')
        self.assertIn('FAR+SCAN', html)
        self.assertIn('ROS 11323 / Gazebo 11355', html)
        js = JS.read_text(encoding='utf-8')
        for snippet in ("const usesWindow = scenario.id === 'two_floor';",
                        'el.scenarioWindow.disabled = !usesWindow;',
                        'el.scenarioPort.disabled = !usesWindow;',
                        'el.scenarioTimeout.disabled = !usesWindow;',
                        "run.install_prefix ? ' install=' + run.install_prefix : ''",
                        "fillScenarioSelect('scenario-role-mapping', roles.mapping || []",
                        "fillScenarioSelect('scenario-role-localization', roles.localization || []",
                        "fillScenarioSelect('scenario-role-local', roles.local || []",
                        'mapping: scenarioValue(\'scenario-role-mapping\'),',
                        'localization: scenarioValue(\'scenario-role-localization\'),',
                        'local: scenarioValue(\'scenario-role-local\'),'):
            self.assertIn(snippet, js)
        self.assertIn('建图', html)
        self.assertIn('定位', html)
        self.assertIn('局部规划', html)
        self.assertIn('P4 HDL 四工况一键', html)
        self.assertIn('p4_hdl_suite', js)
        self.assertIn("el.p4SuiteRun.addEventListener('click', dispatchP4Suite);", js)
        self.assertIn('V8_P4_HDL_INSTALL_PREFIX', html)
        self.assertIn('R5-01 门禁 / 安装矩阵', html)
        self.assertIn('V8_R5_WORKSPACES_ROOT', html)
        self.assertIn("el.r5GateRun.addEventListener('click', () => dispatchR5Task('gate'));", js)
        self.assertIn("el.r5MatrixRun.addEventListener('click', () => dispatchR5Task('matrix'));", js)
        self.assertIn("'r5-gate-run'", js)

    def test_css_has_new_feature_styles(self):
        text = CSS.read_text(encoding='utf-8')
        for selector in ('.bt-tree-view', '.bt-tree-row', '.capability-grid',
                         '.terrain-chip', '.progress', '.warn-row', '.route-json'):
            self.assertIn(selector, text)

    def test_route_sample_is_planned_topology_without_fake_capability(self):
        sample = json.loads(SAMPLE.read_text(encoding='utf-8'))
        graph = route_planner.validate_network(sample)
        self.assertGreaterEqual(len(graph['nodes']), 4)
        self.assertGreaterEqual(len(graph['edges']), 6)
        terrains = {edge['terrain'] for edge in graph['edges']}
        self.assertEqual(terrains, {'flat', 'slope', 'irregular', 'steps'})
        for edge in sample['edges']:
            self.assertNotIn('probability', edge)
            self.assertNotIn('time_s', edge)
            self.assertEqual(set(edge), {'id', 'from', 'to', 'length_m', 'terrain'})


if __name__ == '__main__':
    unittest.main()
