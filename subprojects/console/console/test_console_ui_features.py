"""Static guards for the console UI surfaces (no browser needed)."""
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
        self.assertEqual(parser.tabs, ['task', 'free', 'gazebo', 'mujoco', 'monitor', 'route'])
        self.assertEqual(set(parser.panels), set(parser.tabs))
        for element_id in (
            'fixed-task-card', 'fixed-task-select', 'fixed-task-params', 'fixed-task-dispatch',
            'fixed-task-stop',
            'fixed-task-refresh', 'fixed-task-state', 'fixed-task-meta', 'fixed-task-run-meta',
            'fixed-task-log',
            'free-task-card', 'free-scene-select', 'free-bt-tree', 'free-visualize',
            'free-nav-mode', 'patrol-editor', 'patrol-points', 'patrol-laps', 'patrol-dwell',
            'patrol-pick-start', 'patrol-add', 'patrol-clear', 'patrol-example',
            'free-patrol-progress', 'bt-patrol-progress',
            'free-alg-global', 'free-alg-local',
            'free-prior-hint', 'free-initial-pose', 'free-goal-pose', 'free-random-initial', 'free-random-goal',
            'free-dispatch', 'free-stop', 'free-refresh', 'free-state', 'free-meta', 'free-run-meta', 'free-log',
            'free-pcd-map-card', 'free-mapping-card', 'free-mapping-type', 'free-mapping-world',
            'free-mapping-bag',
            'free-mapping-dispatch', 'free-mapping-stop', 'teleop-status',
            'free-mapping-refresh',
            'free-mapping-state', 'free-mapping-meta', 'free-mapping-run-meta', 'free-mapping-log',
            'free-map-pcd', 'free-map-pcd-refresh', 'free-map-convert',
            'free-map-convert-state', 'free-map-convert-meta',
            'free-pcd-catalog-refresh', 'free-pcd-catalog-state', 'free-pcd-catalog',
            'scene3d-wrap', 'scene3d-summary', 'scene3d-canvas', 'scene3d-reset', 'scene3d-hint',
            'free-localization-card', 'free-localization-alg', 'free-localization-duration',
            'free-localization-dispatch', 'free-localization-state', 'free-localization-meta',
            'bt-tree-card', 'bt-tree-select', 'bt-tree-refresh', 'bt-tree-state',
            'bt-tree-meta', 'bt-tree-view', 'bt-phase', 'bt-global', 'bt-local',
            'bt-progress-goal', 'bt-leaf', 'bt-replies', 'task-card', 'map-select', 'map-canvas',
            'capability-card', 'capability-terrains',
            'cap-policy', 'cap-run', 'cap-run-bar', 'cap-run-log', 'cap-manual-save',
            'cap-table', 'cap-filter-robot', 'route-card', 'route-robot', 'route-start',
            'route-goal', 'route-lambda', 'route-network', 'route-plan', 'route-steps',
            'route-verdict', 'route-detail',
        ):
            self.assertIn(element_id, parser.ids, element_id)
        for removed in ('scenario-card', 'p4-suite-card', 'r5-card', 'panel-r5',
                        'stacks-card', 'panel-stacks', 'stack-list', 'agent-url',
                        'free-alg-mapping', 'free-alg-localization',
                        'free-mapping-manual', 'free-mapping-duration'):
            self.assertNotIn(removed, parser.ids)

    def test_js_wires_new_agent_endpoints_and_tab(self):
        text = JS.read_text(encoding='utf-8')
        for endpoint in ('/api/bt/trees', '/api/bt/tree?name=', '/api/capability/summary',
                         '/api/capability/assets', '/api/capability/trials',
                         '/api/capability/bench', '/api/capability/runs',
                         '/api/route/plan', '/api/tasks/catalog', '/api/tasks/dispatch',
                         '/api/tasks/runs/', '/api/teleop/cmd', '/api/teleop/estop'):
            self.assertIn(endpoint, text)
        self.assertIn("const TAB_NAMES = ['task', 'free', 'gazebo', 'mujoco', 'monitor', 'route'];", text)
        self.assertIn('route_sample.json', text)
        self.assertNotIn('bindScenarios', text)
        self.assertNotIn('scenario-orchestrator', text)
        self.assertNotIn('p4-suite-run', text)
        self.assertNotIn('bindStacks', text)
        self.assertNotIn('/api/stacks', text)
        self.assertIn('bt-tree-row', text)
        self.assertIn('warn-row', text)
        for snippet in (
            "flow: 'fixed'", "flow: 'free'", "test_type: 'navigation'", "test_type: 'mapping'",
            'task_id: task.id',
            'params: readFixedParams()', 'free-initial-pose', 'free-goal-pose',
            'data-param-id', 'renderFixedTaskParams', 'fillFreeCatalog',
            'applyLiveTelemetry', 'draw3DPath(overlay.global', 'renderFreeMeta', '/api/tasks/runs/', '/live',
            "setFreePose('initial')", "setFreePose('goal')",
            'fillFreeGoalFromMap', 'MapPick', 'pickGoal',
            'dispatchFreeMapping', 'applyFreeMappingControls', 'freeLocalizationDispatch',
            '/api/maps/pcds', '/api/maps/convert', '/api/maps/pcd-catalog',
            'refreshPcdList', 'convertPcdToMap', 'refreshPcdCatalog', 'renderPcdCatalog',
            'copyText', 'data-copy-path',
            "'/stop'", 'stopFreeMapping', 'syncFreeMappingRun', 'manualActive',
            'postTeleop', 'publishApp', 'teleopRunId', 'resetTeleopForInactiveRun',
            'teleopLastError', 'updateTeleopSession', 'Date.now() * 1000',
            'payload.ignored', '遥控序号过期',
            'stopFixedTask', 'stopFreeScenario', 'stopTaskRun', 'runStatusLabel',
            'syncRunStop', '已停止', '停止中', '已到达，未独立验收', '运行已结束，未独立验收',
            "el.fixedTaskStop.addEventListener('click', stopFixedTask);",
            "el.freeStop.addEventListener('click', stopFreeScenario);",
            "el.freeMappingStop.addEventListener('click', stopFreeMapping);",
            "el.fixedTaskDispatch.addEventListener('click', dispatchFixedTask);",
            "el.freeDispatch.addEventListener('click', dispatchFreeScenario);",
            "el.freeMappingDispatch.addEventListener('click', dispatchFreeMapping);",
            'renderFreePriorHint', 'pcd_map_count', '暂无对应 PCD 地图',
        ):
            self.assertIn(snippet, text)

    def test_fixed_and_free_entries_are_separated_and_bt_tree_in_gazebo(self):
        html = HTML.read_text(encoding='utf-8')
        for snippet in ('固定测试任务', '自由场景测试', '自由导航测试', '自由建图测试',
                        '自由定位测试', '只显示该任务声明的参数',
                        '仅手动遥控', 'sim_mapping_auto', 'teleop-status', '/api/teleop/cmd',
                        '>停止任务<', '>停止导航任务<',
                        '初始定位位姿',
                        '历史导航基线已清除', '随机初始点', '随机目标点', '算法按名称或 ID 传递',
                        '点击匹配支撑图可回填②自由场景目标点', '地图外/非支撑面/障碍物包络/参考预览拒绝',
                        '自由导航测试边界', '自由建图测试边界', '自由定位测试边界', 'PCD 地图',
            'PCD 目录', 'Open file',
                        '无自由定位测试适配器'):
            self.assertIn(snippet, html)
        self.assertIn('assets/console/map_pick.js', html)
        self.assertLess(html.index('assets/console/patrol.js'), html.index('assets/console/console.js'))
        self.assertLess(html.index('assets/console/map_pick.js'),
                        html.index('assets/console/console.js'))
        self.assertNotIn('⑤ 作业栈', html)
        self.assertNotIn('scan_real', html)
        for removed in ('free-mapping-voxel', 'cloud-canvas', 'cloud-live',
                        'cloud-topic', 'cloud-source', 'cloud-layer', '服务端体素'):
            self.assertNotIn(removed, html)
        js_text = JS.read_text(encoding='utf-8')
        for removed in ('/api/voxels', 'voxel_stream', 'startServerVoxels',
                        'startLiveCloud', 'loadCloud', 'drawCloud',
                        'freeMappingManual', 'freeMappingDuration', 'teleopBlocked'):
            self.assertNotIn(removed, js_text)
        self.assertNotIn('场景测试任务下发', html)
        self.assertNotIn('P4 HDL 四工况一键', html)
        self.assertLess(html.index('id="panel-task"'), html.index('id="fixed-task-card"'))
        self.assertLess(html.index('id="panel-free"'), html.index('id="free-task-card"'))
        self.assertLess(html.index('id="panel-gazebo"'), html.index('id="bt-tree-card"'))
        self.assertLess(html.index('id="bt-tree-card"'), html.index('id="scene3d-canvas"'))

    def test_css_has_new_feature_styles(self):
        text = CSS.read_text(encoding='utf-8')
        self.assertIn('[hidden]{display:none !important}', text)
        for selector in ('.bt-tree-view', '.bt-tree-row', '.capability-grid',
                         '.terrain-chip', '.progress', '.warn-row', '.route-json',
                         '.task-params', '.task-param'):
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
