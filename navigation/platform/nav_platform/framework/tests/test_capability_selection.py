"""组件按能力选择 + 装配清洁度的静态判据（R2-05 A/C/E）。

三条都是"结构性"判据，不需要起 ROS：

  A 选择：角色/能力/执行域/等价候选四种拒绝必须可归因，不许静默挑一个；
  C 清洁：Mission/BT 里不得出现后端名称、算法私有话题或码字、速度发布者；
  E 兼容：`navigation_executor` 的 MoveBaseAction 只是兼容回归，不得被默认图当生产后端。
"""
import io
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
FRAMEWORK = os.path.dirname(HERE)
REPO = os.path.abspath(os.path.join(FRAMEWORK, '..', '..', '..', '..'))
sys.path.insert(0, FRAMEWORK)

from pathlib import Path
_PKG_SRC = Path(__file__).resolve().parents[2] / 'src'  # 源码树直跑；安装态由 dist-packages 提供
if _PKG_SRC.is_dir() and str(_PKG_SRC) not in sys.path:
    sys.path.insert(0, str(_PKG_SRC))
from nav_platform.assembly import config  # noqa: E402
from nav_platform.assembly import execution  # noqa: E402
from nav_platform.assembly.config import FrameworkError  # noqa: E402

MANIFESTS = os.path.join(FRAMEWORK, 'fixtures', 'manifests')
GRAPH_DIRS = [
    os.path.join(FRAMEWORK, 'fixtures', 'graphs'),
    os.path.join(FRAMEWORK, '..', 'configs', 'lite3'),
]
BT_SOURCE = os.path.join(REPO, 'navigation', 'platform', 'nav_bt', 'src', 'bt_console.cpp')
MISSION_SOURCE = os.path.join(FRAMEWORK, '..', 'src/nav_platform/orchestration/mission.py')
EXECUTOR_SOURCE = os.path.join(REPO, 'navigation', 'platform', 'nav_bt', 'scripts',
                               'navigation_executor.py')


def _graph_files():
    """只取真正的装配图（含 instances: 的 yaml），跳过组件参数文件。"""
    for directory in GRAPH_DIRS:
        if not os.path.isdir(directory):
            continue
        for name in sorted(os.listdir(directory)):
            if not name.endswith('.yaml'):
                continue
            path = os.path.join(directory, name)
            with io.open(path, encoding='utf-8') as handle:
                text = handle.read()
            if 'instances:' in text:
                yield path, text


def _bt_blocks(text):
    """粗切 `id: bt` 实例的参数块（缩进到下一个同级 `- id:` 为止）。"""
    lines = text.splitlines()
    picked = []
    inside = False
    base_indent = 0
    for line in lines:
        stripped = line.strip()
        if re.match(r'-\s*id:\s*bt\b', stripped):
            inside = True
            base_indent = len(line) - len(line.lstrip())
            continue
        if inside:
            indent = len(line) - len(line.lstrip())
            if stripped.startswith('- id:') and indent <= base_indent:
                inside = False
                continue
            # 注释里提到后端不算"BT 持有后端名"：这里只判可执行参数。
            picked.append(line.split('#', 1)[0])
    return '\n'.join(picked)


def strip_cpp_comments(text):
    text = re.sub(r'/\*.*?\*/', '', text, flags=re.S)
    return re.sub(r'//[^\n]*', '', text)


class ComponentSelectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = config.load_components(MANIFESTS)

    def test_unknown_role_is_attributed(self):
        with self.assertRaises(FrameworkError) as ctx:
            execution.select_component(self.catalog, ['no_such_role'])
        self.assertEqual(ctx.exception.code, 'E_SELECT_ROLE')

    def test_ambiguous_requires_explicit_choice(self):
        with self.assertRaises(FrameworkError) as ctx:
            execution.select_component(self.catalog, ['global_planner'])
        self.assertEqual(ctx.exception.code, 'E_SELECT_AMBIGUOUS')
        self.assertIn('v8.fw.global3d', ctx.exception.detail)

    def test_prefer_picks_one_of_the_candidates(self):
        chosen, detail = execution.select_component(
            self.catalog, ['global_planner'], prefer=['v8.fw.global3d'])
        self.assertEqual(chosen, 'v8.fw.global3d')
        self.assertIn(chosen, detail['candidates'])

    def test_capability_mismatch_lists_what_is_missing(self):
        with self.assertRaises(FrameworkError) as ctx:
            execution.select_component(self.catalog, ['global_planner'],
                                       {'kinematics': 'quadruped_kinematic'})
        self.assertEqual(ctx.exception.code, 'E_SELECT_CAPABILITY')
        self.assertIn('missing', ctx.exception.detail)

    def test_execution_mode_filters_robot_only_components(self):
        # carrier_lite3 声明 real_robot：在 simulation 域里必须被过滤掉
        with self.assertRaises(FrameworkError) as ctx:
            execution.select_component(self.catalog, ['robot_adapter'],
                                       execution_modes=['simulation'],
                                       prefer=['v8.fw.carrier_lite3'])
        self.assertIn(ctx.exception.code, ('E_SELECT_CAPABILITY', 'E_SELECT_AMBIGUOUS'))
        self.assertIn('carrier_lite3', ctx.exception.detail)

    def test_exclude_removes_a_candidate(self):
        chosen, _ = execution.select_component(
            self.catalog, ['global_planner'], exclude=['v8.fw.global2d'],
            prefer=['v8.fw.global3d', 'v8.fw.global3d_topic', 'v8.fw.global_far',
                    'v8.nav2d.dwa_stack', 'v8.nav2d.teb_stack'])
        self.assertNotEqual(chosen, 'v8.fw.global2d')


class BackendCleanlinessTests(unittest.TestCase):
    """C 项：BT/Mission 只认公共能力，不认后端名字与私有码字。"""

    FORBIDDEN = ('E_FAR', 'far_node', 'global_far', 'hdl_localization', 'ndt_',
                 'support_surface_node', 'Twist', '/cmd_vel')

    def test_bt_source_has_no_backend_names_or_speed_publishing(self):
        code = strip_cpp_comments(io.open(BT_SOURCE, encoding='utf-8').read())
        hits = [token for token in self.FORBIDDEN if token in code]
        self.assertEqual(hits, [], 'BT 核心仍持有后端名称/速度话题：%s' % hits)

    def test_mission_helper_has_no_backend_names(self):
        code = io.open(MISSION_SOURCE, encoding='utf-8').read()
        hits = [token for token in self.FORBIDDEN if token in code]
        self.assertEqual(hits, [], 'Mission 辅助仍持有后端名称：%s' % hits)

    def test_bt_instance_does_not_carry_backend_names(self):
        """图里选谁由 assembly 决定，但 **BT 实例的参数**不得写后端名。

        换后端时 BT 的配置不该跟着改；一旦 BT 参数里出现 far/hdl/ndt，
        换选就必须动 BT，等于把算法名字焊回了核心。
        """
        offenders = []
        for path, text in _graph_files():
            block = _bt_blocks(text)
            for token in ('far', 'hdl', 'ndt', 'support'):
                if re.search(r'(?i)[a-z_/]%s[a-z_]' % token, block):
                    offenders.append('%s:%s' % (os.path.basename(path), token))
        self.assertEqual(offenders, [], 'BT 实例参数里仍有后端名：%s' % offenders)


class MoveBaseCompatTests(unittest.TestCase):
    """E 项：MoveBaseAction 只能是兼容回归路径，不能进默认生产图。"""

    def test_executor_movebase_stays_in_the_compat_wrapper(self):
        """MoveBase 只允许出现在 ROS 兼容外壳里，策略层必须是通用 client。

        策略层认得 MoveBaseAction 就等于把后端写进了逻辑；策略层只应看到
        `client.send_goal/cancel_goal/get_state` 这类动作接口。
        """
        raw = io.open(EXECUTOR_SOURCE, encoding='utf-8').read()
        text = re.sub(r'""".*?"""', '', raw, flags=re.S)      # 文档字符串不算代码
        text = re.sub(r'#[^\n]*', '', text)
        marker = text.index('class RosNavigationExecutor')
        offenders = [match.start() for match in re.finditer('MoveBase', text)
                     if match.start() < marker]
        self.assertEqual(offenders, [], '策略层（RosNavigationExecutor 之前）出现了 MoveBase')
        self.assertGreater(text.count('MoveBase'), 0, '兼容外壳应当仍保留 MoveBase 适配')

    def test_no_shipped_graph_uses_navigation_executor_as_backend(self):
        offenders = [os.path.basename(path) for path, text in _graph_files()
                     if 'navigation_executor' in text]
        self.assertEqual(offenders, [], '默认图把 compatibility adapter 当生产后端：%s' % offenders)


class AssemblyRoleBindingTests(unittest.TestCase):
    """A 项的**生产入口**：Assembly 构造期就把角色解成组件。"""

    @classmethod
    def setUpClass(cls):
        cls.catalog = config.load_components(MANIFESTS)

    def _plan(self, instance):
        return {'schema': 'assembly_plan/v2', 'name': 'role_test',
                'catalog': {'sha256': self.catalog.get('sha256')},
                'context': {'robot_id': 'lite3', 'modes': ['simulation']},
                'instances': [dict({'id': 'g'}, **instance)]}

    def test_role_only_instance_is_resolved(self):
        from nav_platform.runtime import runtime
        plan = runtime.resolve_roles(
            self._plan({'role': 'global_planner', 'prefer': ['v8.fw.global3d']}), self.catalog)
        self.assertEqual(plan['instances'][0]['component'], 'v8.fw.global3d')
        self.assertIn('launch', plan['instances'][0])

    def test_instance_with_neither_component_nor_role_is_rejected(self):
        from nav_platform.runtime import runtime
        with self.assertRaises(FrameworkError) as ctx:
            runtime.resolve_roles(self._plan({'params': {}}), self.catalog)
        self.assertEqual(ctx.exception.code, 'E_EXEC_INSTANCE')

    def test_robot_id_mismatch_is_refused(self):
        from nav_platform.runtime import runtime
        # test_b 目标不得选中声明 real_robot/lite3 的组件
        with self.assertRaises(FrameworkError) as ctx:
            runtime.resolve_roles(
                self._plan({'role': 'robot_adapter', 'robot_id': 'test_b',
                            'prefer': ['v8.fw.robot_lite3']}), self.catalog)
        self.assertIn(ctx.exception.code, ('E_SELECT_ROBOT', 'E_SELECT_AMBIGUOUS'))
        self.assertIn('robot_lite3', ctx.exception.detail)


class CommandOwnerGuardTests(unittest.TestCase):
    """C 项：带命令输出的组件不许走无撤权的旧换选路径。"""

    @classmethod
    def setUpClass(cls):
        cls.catalog = config.load_components(MANIFESTS)

    def test_apply_refuses_command_owner(self):
        from nav_platform.runtime import hotswap
        owner = next(cid for cid, component in self.catalog['components'].items()
                     if any(port.get('command_topic') for port in component.get('outputs', [])))
        record = {'schema_version': 1, 'task_id': 't', 'instance_id': 'a',
                  'old_component': owner, 'new_component': owner, 'state': {}, 'epoch': 0,
                  'preconditions': {}, 'postconditions': {}}
        with self.assertRaises(FrameworkError) as ctx:
            hotswap.apply(None, self.catalog, record, {'instances': []})
        self.assertEqual(ctx.exception.code, 'E_SWAP_NEEDS_GATE')


class RoleGraphLoadingTests(unittest.TestCase):
    """A 项的可达性：只声明角色的**图**要能加载并通过端口/连线解析。"""

    @classmethod
    def setUpClass(cls):
        cls.catalog = config.load_components(MANIFESTS)

    def _graph(self, body):
        import tempfile
        handle = tempfile.NamedTemporaryFile('w', suffix='.yaml', delete=False, encoding='utf-8')
        handle.write(body)
        handle.close()
        self.addCleanup(lambda: os.unlink(handle.name))
        return handle.name

    def test_role_only_instance_resolves_through_graph_loader(self):
        path = self._graph('\n'.join([
            'schema: pipeline_graph/v1', 'execution_mode: simulation',
            'robot_id: generic_sim', 'name: role_only',
            'instances:', '  - id: global', '    role: global_planner',
            '    prefer: [v8.fw.global3d_topic]',
            'external:',
            '  - {to: global.map, type: std_msgs/String, source: map_provider}',
            '  - {to: global.start, type: geometry_msgs/PoseStamped, source: localization}',
            '  - {to: global.goal, type: geometry_msgs/PoseStamped, source: operator}',
            '']))
        graph = config.load_graph(path, self.catalog)
        self.assertEqual(graph['instances']['global']['component'], 'v8.fw.global3d_topic')

    def test_role_only_without_catalog_is_refused(self):
        path = self._graph('\n'.join([
            'schema: pipeline_graph/v1', 'execution_mode: simulation',
            'robot_id: generic_sim', 'name: role_only_nocat',
            'instances:', '  - id: global', '    role: global_planner',
            '    prefer: [v8.fw.global3d_topic]',
            'external: []', '']))
        with self.assertRaises(FrameworkError) as ctx:
            config.load_graph(path)
        self.assertEqual(ctx.exception.code, 'E_CFG_ROLE_UNRESOLVED')

    def test_capability_declarations_are_kept(self):
        component = self.catalog['components']['v8.fw.global3d_topic']
        self.assertIn('capability', component)
        self.assertIn('cancellation', component['capability'])


class LocalOnlyAssemblyTests(unittest.TestCase):
    """D 项：局部目标/非导航不要求全局规划器。"""

    @classmethod
    def setUpClass(cls):
        cls.catalog = config.load_components(MANIFESTS)

    def test_local_only_graph_loads_without_global_planner(self):
        path = os.path.join(FRAMEWORK, 'fixtures', 'graphs', 'graph_local_native.yaml')
        graph = config.load_graph(path, self.catalog)
        roles = [self.catalog['components'][inst['component']]['roles']
                 for inst in graph['instances'].values()]
        flat = [role for item in roles for role in item]
        self.assertIn('local_planner', flat, '本图应含局部规划器')
        self.assertNotIn('global_planner', flat, '局部目标装配不应被迫带全局规划器')


class RoleResolutionParityTests(unittest.TestCase):
    """生产入口一致性：两条解析路径（load_graph / resolve_roles）必须给出同一组件。"""

    @classmethod
    def setUpClass(cls):
        cls.catalog = config.load_components(MANIFESTS)

    def test_plan_context_supplies_robot_and_mode(self):
        from nav_platform.runtime import runtime
        plan = {'schema': 'assembly_plan/v2', 'name': 'ctx', 'execution_mode': 'simulation',
                'robot_id': 'test_b', 'instances': [
                    {'id': 'adapter', 'role': 'robot_adapter',
                     'prefer': ['v8.fw.robot_test_b']}]}
        resolved = runtime.resolve_roles(plan, self.catalog)
        self.assertEqual(resolved['instances'][0]['component'], 'v8.fw.robot_test_b')

    def test_robot_bound_component_needs_declared_robot(self):
        from nav_platform.runtime import runtime
        plan = {'schema': 'assembly_plan/v2', 'name': 'noctx',
                'instances': [{'id': 'adapter', 'role': 'robot_adapter',
                               'prefer': ['v8.fw.robot_lite3']}]}
        with self.assertRaises(FrameworkError) as ctx:
            runtime.resolve_roles(plan, self.catalog)
        self.assertEqual(ctx.exception.code, 'E_SELECT_ROBOT')

    def test_loader_and_resolver_agree(self):
        from nav_platform.runtime import runtime
        path = os.path.join(FRAMEWORK, 'fixtures', 'graphs', 'graph_global3d_topic.yaml')
        graph = config.load_graph(path, self.catalog)
        plan = {'schema': 'assembly_plan/v2', 'name': 'g',
                'execution_mode': graph.get('execution_mode'),
                'robot_id': graph.get('robot_id'),
                'instances': [{'id': 'global', 'role': 'global_planner',
                               'prefer': [graph['instances']['global']['component']]}]}
        resolved = runtime.resolve_roles(plan, self.catalog)
        self.assertEqual(resolved['instances'][0]['component'],
                         graph['instances']['global']['component'])


if __name__ == '__main__':
    unittest.main()
