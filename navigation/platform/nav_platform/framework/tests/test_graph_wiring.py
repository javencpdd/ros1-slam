"""图装配的运行接线回归测试（基于**实际渲染出来的 launch**）。

判据不是"图里有边"，也不是"也许会生成 remap"，而是：
1. 用框架自己的 `graph.check` + `render.render_launch` 渲染出真实 launch；
2. 从渲染结果读出每个节点/包含的 **param/arg** 与 **remap**；
3. 有效话题 = `param.get(<port>_topic)`（无则 manifest 默认），再套一层 remap（from 命中则替换）；
4. 生产者有效话题必须等于消费者有效话题，否则视为断线。

这样能抓住两类真实事故（2026-11-23 都发生过）：
- include 实例不生成 remap，两侧参数不同名 ⇒ 目标无人消费；
- 节点改了参数，而 remap 的 from 取的是 manifest 默认名 ⇒ remap 空转、连线静默断。
"""
from nav_platform import resources
import json
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path


REPO = resources.repo_root()
PLATFORM = REPO / 'navigation/platform/nav_platform'
FRAMEWORK = PLATFORM / 'framework'
MANIFESTS = FRAMEWORK / 'fixtures/manifests'
SUPPORTED = [
    PLATFORM / 'configs/robot/graph_3d_robot_bt.yaml',
    PLATFORM / 'configs/robot/graph_3d_robot_far.yaml',
    FRAMEWORK / 'fixtures/graphs/graph_3d_gazebo_bt.yaml',
    FRAMEWORK / 'fixtures/graphs/graph_3d_gazebo_far.yaml',
    FRAMEWORK / 'fixtures/graphs/graph_3d_m2_lio_bt.yaml',
    FRAMEWORK / 'fixtures/graphs/graph_3d_m2_lio_bt_far.yaml',
    FRAMEWORK / 'fixtures/graphs/graph_3d_m2_lio_accept_bt.yaml',
]

sys.path.insert(0, str(FRAMEWORK))
_PKG_SRC = Path(__file__).resolve().parents[2] / 'src'  # 源码树直跑；安装态由 dist-packages 提供
if _PKG_SRC.is_dir() and str(_PKG_SRC) not in sys.path:
    sys.path.insert(0, str(_PKG_SRC))
from nav_platform.assembly.config import load_components, load_graph            # noqa: E402
from nav_platform.assembly import graph as graph_mod                                  # noqa: E402
from nav_platform.assembly import render as render_mod                                # noqa: E402

_MANIFESTS = {}


def manifest_index():
    if not _MANIFESTS:
        for p in MANIFESTS.glob('*.json'):
            d = json.loads(p.read_text())
            _MANIFESTS[d['id']] = d
    return _MANIFESTS


def port_default(manifest, direction, name):
    for p in manifest.get('ports', {}).get(direction, []):
        if p.get('name') == name:
            return p.get('topic')
    return None


def render_graph(graph):
    """渲染 graph 字典并解析成 (nodes, includes)。"""
    catalog = load_components(str(MANIFESTS))
    report = graph_mod.check(graph, catalog)
    xml = render_mod.render_launch(graph, catalog, report)
    root = ET.fromstring(xml)
    nodes, includes = {}, {}
    for el in root:
        if el.tag == 'node':
            nodes[el.get('name')] = {
                'params': {p.get('name'): p.get('value') for p in el.findall('param')},
                'remaps': [(r.get('from'), r.get('to')) for r in el.findall('remap')],
            }
        elif el.tag == 'include':
            includes[el.get('file')] = {
                a.get('name'): a.get('value') for a in el.findall('arg')}
    return nodes, includes


def load(path):
    """用框架自己的载入器（instances 会被规范成 id→spec 的字典）。"""
    return load_graph(str(path))


def inst_of(graph, iid):
    return graph['instances'][iid]


def element_for(graph, nodes, includes, iid):
    comp = inst_of(graph, iid)['component']
    key = render_mod._name(iid)          # 渲染时实例 ID 的点号会转成下划线
    if key in nodes:
        return nodes[key]['params'], nodes[key]['remaps']
    launch = manifest_index()[comp].get('launch', {})
    for path, args in includes.items():
        if launch.get('launch_file') and launch['launch_file'] in path:
            return args, []
    raise AssertionError('渲染结果里找不到实例 %s（%s）' % (iid, comp))


def effective(graph, nodes, includes, iid, port, direction):
    params, remaps = element_for(graph, nodes, includes, iid)
    default = port_default(manifest_index()[inst_of(graph, iid)['component']],
                           direction, port)
    topic = params.get(port + '_topic', default)
    for frm, to in remaps:
        if frm == topic:
            return to
    return topic


def problems(graph, nodes=None, includes=None):
    """返回该图的接线问题；传入被篡改的 nodes 可做反例。"""
    if nodes is None:
        nodes, includes = render_graph(graph)
    ids = list(graph['instances'])
    bad = []

    def need(name, sid, sp, sd, did, dp, dd):
        a = effective(graph, nodes, includes, sid, sp, sd)
        b = effective(graph, nodes, includes, did, dp, dd)
        if a != b:
            bad.append('%s: %s.%s 有效发到 %s，而 %s.%s 有效读 %s'
                       % (name, sid, sp, a, did, dp, b))

    if 'bt' in ids and 'global' in ids:
        need('目标请求', 'bt', 'planner_goal', 'outputs', 'global', 'goal', 'inputs')
        need('路径返回', 'global', 'path', 'outputs', 'bt', 'path', 'inputs')
        need('状态返回', 'global', 'status', 'outputs', 'bt', 'path_status', 'inputs')
    if 'global' in ids and 'path_goal' in ids:
        need('路径进 path_goal', 'global', 'path', 'outputs', 'path_goal', 'path', 'inputs')
    if 'path_goal' in ids and 'local' in ids:
        need('局部目标', 'path_goal', 'goal', 'outputs', 'local', 'goal', 'inputs')

    if 'local' in ids:
        target = effective(graph, nodes, includes, 'local', 'goal', 'inputs')
        writers = []
        for iid in ids:
            outs = {p.get('name') for p in
                    manifest_index()[inst_of(graph, iid)['component']]
                    .get('ports', {}).get('outputs', [])}
            for port in ('out_goal', 'goal'):
                if port in outs and effective(graph, nodes, includes, iid, port,
                                              'outputs') == target:
                    writers.append(iid)
                    break
        if len(writers) > 1:
            bad.append('局部目标双写者：%s 都发 %s' % (writers, target))
        if not writers:
            bad.append('局部目标无写者：%s' % target)
    return bad



def _edge(graph, src, dst):
    """按图里现有边的形状造一条新边。

    `graph.resolve()` 直接下标取 `edge['feedback']` / `edge['policy']`，
    手写的 {from,to} 两键字典会让 check() 抛 KeyError，反控反而变成假红。
    """
    tpl = dict(graph['edges'][0])
    tpl['from'] = src
    tpl['to'] = dst
    return tpl


class GraphWiringTest(unittest.TestCase):

    def test_supported_graphs_render_connected(self):
        """四张受支持图逐一加载→校验→渲染；任何一步失败即 FAIL，不跳过。"""
        for path in SUPPORTED:
            with self.subTest(graph=path.name):
                self.assertTrue(path.exists(), '受支持图缺失：%s' % path)
                graph = load(path)                      # 失败＝测试失败（无 try/except）
                ids = list(graph.get('instances', {}))
                self.assertIn('bt', ids, '%s 缺少 bt 实例' % path.name)
                self.assertIn('global', ids, '%s 缺少 global 实例' % path.name)
                nodes, includes = render_graph(graph)   # 校验或渲染失败同样 FAIL
                self.assertTrue(nodes, '%s 渲染后没有任何节点' % path.name)
                self.assertEqual([], problems(graph, nodes, includes), path.name)

    def _far(self, mutate):
        graph = load(PLATFORM / 'configs/robot/graph_3d_robot_far.yaml')
        mutate(graph)
        return graph

    def test_detects_broken_goal(self):
        def m(g):
            inst_of(g, 'global')['params']['goal_topic'] = '/nav/global/goal'
        self.assertTrue(problems(self._far(m)), '改错 goal 未被发现')

    def _mutate_then_drop(self, key, want_from):
        """先改一侧参数（此时应靠 remap 接上），再删掉那条 remap（此时必须报断）。"""
        graph = load(PLATFORM / 'configs/robot/graph_3d_robot_far.yaml')
        inst_of(graph, 'bt')['params'][key] = want_from
        nodes, includes = render_graph(graph)
        self.assertEqual([], problems(graph, nodes, includes),
                         '%s 改动后 remap 未能接上（渲染器补偿失效）' % key)
        bt = nodes['bt']
        before = len(bt['remaps'])
        bt['remaps'] = [(f, t) for f, t in bt['remaps'] if f != want_from]
        self.assertLess(len(bt['remaps']), before, '反例前提不成立：没删到 %s 的 remap' % want_from)
        self.assertTrue(problems(graph, nodes, includes),
                        '删掉 %s 的 remap 后仍未报错' % want_from)

    def test_detects_broken_path(self):
        self._mutate_then_drop('path_topic', '/nav/3d/global/path')

    def test_detects_broken_status(self):
        self._mutate_then_drop('path_status_topic', '/nav/3d/global/status')

    def test_detects_double_writer(self):
        def m(g):
            inst_of(g, 'bt')['params']['out_goal_topic'] = '/nav/local/goal'
        self.assertTrue(problems(self._far(m)), '双写者未被发现')

    def test_detects_missing_required_remap(self):
        """删掉 path_goal 那条必要 remap，判据必须翻转（防止退化成"可能生成"）。"""
        graph = load(PLATFORM / 'configs/robot/graph_3d_robot_far.yaml')
        nodes, includes = render_graph(graph)
        self.assertEqual([], problems(graph, nodes, includes))
        pg = nodes['path_goal']
        before = len(pg['remaps'])
        pg['remaps'] = [(f, t) for f, t in pg['remaps']
                        if not (f.endswith('/path') and t == '/global_path')]
        self.assertLess(len(pg['remaps']), before, '反例前提不成立：没删到那条 remap')
        self.assertTrue(problems(graph, nodes, includes),
                        '删掉必要 remap 后仍未报错 ⇒ 判据只看"可能有 remap"')

    def test_dotted_instance_id_keeps_port_name(self):
        """INSTANCE_ID 允许点号（config.py:21）；切端口必须按最后一个点号。

        用 bt→bt.a 改一张真图：若渲染器用 split('.', 1)，端口会被切成 a.out_goal，
        取不到参数就回落到 manifest 默认名 ⇒ local 被 remap 到 /nav/bt/goal_request。
        """
        graph = load(PLATFORM / 'configs/robot/graph_3d_robot_bt.yaml')
        inst = graph['instances'].pop('bt')
        graph['instances']['bt.a'] = inst
        for edge in graph.get('edges', []) + graph.get('external', []):
            for key in ('from', 'to'):
                if key in edge and edge[key].startswith('bt.'):
                    edge[key] = 'bt.a.' + edge[key][len('bt.'):]
        nodes, includes = render_graph(graph)          # check/render 必须接受带点实例 ID
        self.assertIn(render_mod._name('bt.a'), nodes, '带点实例 ID 未出现在渲染结果里')
        goal_remaps = [r for r in nodes['local']['remaps'] if r[0] == '/nav/local/goal']
        self.assertEqual([('/nav/local/goal', '/nav/local/goal')], goal_remaps,
                         '带点实例 ID 下局部目标被 remap 到别处 ⇒ 端口名切错了')
        self.assertEqual([], problems(graph, nodes, includes))

    def test_known_param_name_exceptions_do_not_drift(self):
        """渲染器只认 `<port>_topic`；已知例外若被改值，remap 会按默认名空转。"""
        local_man = json.loads((MANIFESTS / 'manifest_local_native_raw.json').read_text())
        defaults = {p['name']: p.get('topic')
                    for d in ('inputs', 'outputs') for p in local_man['ports'][d]}
        for path in SUPPORTED:
            graph = load(path)
            params = graph['instances']['local'].get('params') or {}
            with self.subTest(graph=path.name):
                if 'twist_topic' in params:
                    self.assertEqual(defaults['cmd_twist'], params['twist_topic'],
                                     '%s: local 的 cmd_twist 走了 twist_topic（非 <port>_topic），'
                                     '改值前须在 render.py 增加端口→参数名映射' % path.name)
                if 'command_topic' in params:
                    self.assertEqual(defaults['cmd'], params['command_topic'],
                                     '%s: local 的 cmd 走了 command_topic，同上' % path.name)

    # ── 步进式局部执行器必须经 path_goal 下发局部目标（2026-11-24 加）───────────

    def _stepwise_route_problems(self, graph, nodes=None, includes=None):
        """步进式局部执行器的局部目标必须由 path_goal 独占。

        为什么要单独判：`problems()` 只查连通与双写者。而「没有 path_goal、BT 直写
        /nav/local/goal」在它眼里是**合法的单写者**，于是这个缺陷能一路绿着上真机。

        实测后果（真机图原状）：FollowPath 是 `BT::SyncActionNode`（bt_console.cpp:472），
        tick 里 `goal_pub.publish` 只发一次（:522）就返回 SUCCESS；而 local_native_raw
        走满 `max_step_m`（真机 0.15 m）即 segment_complete ⇒ 每段只走一步就停。

        判据只看两件事，不看实例名以外的任何约定：
          ① 该执行器的输入口有 goal、没有 path（即它是步进式的）；
          ② 局部目标话题的写者集合必须正好是 `{path_goal}`。
        """
        if nodes is None:
            nodes, includes = render_graph(graph)
        ids = list(graph['instances'])
        if 'local' not in ids:
            return []
        ports = manifest_index()[inst_of(graph, 'local')['component']].get('ports', {})
        inputs = {p.get('name') for p in ports.get('inputs', [])}
        if 'goal' not in inputs or 'path' in inputs:
            return []           # 收 path 的执行器自己会连续跟随，不受此约束
        target = effective(graph, nodes, includes, 'local', 'goal', 'inputs')
        writers = []
        for iid in ids:
            outs = {p.get('name') for p in
                    manifest_index()[inst_of(graph, iid)['component']]
                    .get('ports', {}).get('outputs', [])}
            for port in ('out_goal', 'goal'):
                if port in outs and effective(graph, nodes, includes, iid, port,
                                              'outputs') == target:
                    writers.append(iid)
                    break
        if 'path_goal' not in ids:
            return ['步进式局部执行器在，但图里没有 path_goal（局部目标 %s）' % target]
        if writers != ['path_goal']:
            return ['局部目标 %s 的写者应为 [path_goal]，实际 %s' % (target, writers)]
        return []

    def test_stepwise_local_goal_requires_path_goal(self):
        """载体两张 BT 图（support 与 FAR）都必须让 path_goal 独占局部目标。"""
        for path in (PLATFORM / 'configs/robot/graph_3d_robot_bt.yaml',
                     PLATFORM / 'configs/robot/graph_3d_robot_far.yaml'):
            with self.subTest(graph=path.name):
                graph = load(path)
                self.assertEqual([], self._stepwise_route_problems(graph), path.name)

    def test_stepwise_route_check_is_not_vacuous(self):
        """反控：摘掉 path_goal、把 BT 指回 /nav/local/goal，判据必须翻转。

        只做正向会得到恒真测试 —— 判据若退化成"总是返回空"，正向用例照样绿。
        """
        path = PLATFORM / 'configs/robot/graph_3d_robot_bt.yaml'
        graph = load(path)
        self.assertEqual([], self._stepwise_route_problems(graph), '反控前提：原图应无问题')

        del graph['instances']['path_goal']

        def touch(edge):
            return (str(edge.get('from', '')).startswith('path_goal.')
                    or str(edge.get('to', '')).startswith('path_goal.'))
        graph['edges'] = [e for e in graph['edges'] if not touch(e)]
        inst_of(graph, 'bt')['params']['out_goal_topic'] = '/nav/local/goal'
        graph['edges'].append(_edge(graph, 'bt.out_goal', 'local.goal'))

        bad = self._stepwise_route_problems(graph)
        self.assertTrue(bad, '摘掉 path_goal 后仍判绿 ⇒ 这条测是恒真的')

    def test_stepwise_route_check_flags_param_collision(self):
        """反控二：path_goal 还在，但 BT 的 out_goal 参数又撞回 /nav/local/goal。

        这里故意**不加边**：`graph.check` 会把"一个输入绑两条边"直接判
        `E_GRAPH_INPUT_DUP`，所以真实的双写者只能靠参数撞话题产生（remap 层面），
        这也正是 test_detects_double_writer 用的手法。
        """
        graph = load(PLATFORM / 'configs/robot/graph_3d_robot_bt.yaml')
        inst_of(graph, 'bt')['params']['out_goal_topic'] = '/nav/local/goal'
        self.assertTrue(self._stepwise_route_problems(graph),
                        'BT 的 out_goal 与 path_goal 撞同一话题却没报')

    def test_mux_output_not_confused_with_its_input(self):
        """cmd3d_mux 的端口 `cmd` 在输入侧读 cmd_topic、输出侧读 output_topic。

        2026-11-23 实测：混用会给载体生成 `/cmd_vel → /nav/local/cmd_vel_3d` 的错误 remap，
        载体订阅了 TwistStamped 却声明 Twist ⇒ 消息被静默丢弃、车不动。
        """
        graph = load(PLATFORM / 'framework/fixtures/graphs/graph_3d_gazebo_bt.yaml')
        nodes, includes = render_graph(graph)
        carrier = nodes['carrier']
        self.assertIn(('/cmd_vel', '/cmd_vel'), carrier['remaps'],
                      '载体的 cmd 应 remap 到 mux 输出 /cmd_vel')
        self.assertNotIn('/nav/local/cmd_vel_3d',
                         [t for _, t in carrier['remaps']],
                         '载体被错误 remap 到 mux 的输入话题')
        self.assertEqual([], problems(graph, nodes, includes))


if __name__ == '__main__':
    unittest.main()
