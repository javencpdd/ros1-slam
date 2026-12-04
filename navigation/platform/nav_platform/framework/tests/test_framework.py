"""Framework v0 tests: YAML graph, multi-instance ports, startup/feedback, render."""
import os
import sys as _sys
from pathlib import Path as _Path

_BASE = _Path(__file__).resolve().parent.parent
for _entry in ('', 'nodes', 'tools', 'smokes'):
    _sys.path.insert(0, str(_BASE / _entry) if _entry else str(_BASE))
import copy
import io
import json
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
FRAMEWORK = HERE.parent
sys.path.insert(0, str(FRAMEWORK))
_PKG_SRC = Path(__file__).resolve().parents[2] / 'src'  # 源码树直跑；安装态由 dist-packages 提供
if _PKG_SRC.is_dir() and str(_PKG_SRC) not in sys.path:
    sys.path.insert(0, str(_PKG_SRC))
from nav_platform.assembly import cli  # noqa: E402
from nav_platform.assembly import config  # noqa: E402
from nav_platform.assembly import graph as graph_mod  # noqa: E402
from nav_platform.assembly import launch as launch_mod  # noqa: E402
from nav_platform.assembly import render  # noqa: E402
from nav_platform.assembly import safety  # noqa: E402

MANIFESTS = FRAMEWORK / 'fixtures' / 'manifests'
V1_MANIFESTS = FRAMEWORK.parent / 'registry' / 'data' / 'manifests'
G2D = FRAMEWORK / 'fixtures' / 'graphs' / 'graph_2d.yaml'
G3D = FRAMEWORK / 'fixtures' / 'graphs' / 'graph_3d_cache.yaml'
GPLUGIN = FRAMEWORK / 'fixtures' / 'graphs' / 'graph_plugin_nodelet.yaml'
GSEMANTIC = FRAMEWORK / 'fixtures' / 'graphs' / 'graph_semantic.yaml'
GGROUP = FRAMEWORK / 'fixtures' / 'graphs' / 'graph_nodelet_group.yaml'
GMAPCACHE = FRAMEWORK / 'fixtures' / 'graphs' / 'graph_map_cache_ros.yaml'
G2D_STACKS = [
    ('graph_2d_stack_gp_dwa.yaml', 'global_planner/GlobalPlanner',
     'dwa_local_planner/DWAPlannerROS'),
    ('graph_2d_stack_gp_teb.yaml', 'global_planner/GlobalPlanner',
     'teb_local_planner/TebLocalPlannerROS'),
    ('graph_2d_stack_navfn_dwa.yaml', 'navfn/NavfnROS',
     'dwa_local_planner/DWAPlannerROS'),
    ('graph_2d_stack_navfn_teb.yaml', 'navfn/NavfnROS',
     'teb_local_planner/TebLocalPlannerROS'),
]
MISSING = FRAMEWORK / 'fixtures' / 'graphs' / 'invalid_missing_input.yaml'
DUP_KEY = FRAMEWORK / 'fixtures' / 'graphs' / 'invalid_dup_key.yaml'
INDEX = FRAMEWORK / 'fixtures' / 'package_index.json'


def load_pair(path):
    return config.load_components(MANIFESTS), config.load_graph(path)


def find_edge(value, source, target):
    for index, edge in enumerate(value['edges']):
        if edge['from'] == source and edge['to'] == target:
            return index
    raise AssertionError('edge not found: %s -> %s' % (source, target))


class FrameworkTests(unittest.TestCase):
    def test_boundary_mux_chain_uses_real_adapter_as_middleware(self):
        catalog = config.load_components(MANIFESTS)
        graph = config.load_graph(FRAMEWORK / 'fixtures' / 'graphs' / 'graph_boundary_mux.yaml')
        report = graph_mod.check(graph, catalog)
        self.assertEqual(report['startup_order'], ['mux', 'boundary'])
        self.assertEqual(report['command_writers'], {'/cmd_vel': 'mux'})
        self.assertEqual(report['instances']['boundary']['component'], 'v8.boundary.adapter')
        self.assertEqual(report['bindings']['boundary']['cmd']['from'], 'mux.cmd')
        self.assertEqual(report['bindings']['mux']['cmd']['source'], 'external:operator')

    def test_localization_swap_keeps_nav_chain_and_changes_digest(self):
        catalog = config.load_components(MANIFESTS)
        reports, digests = {}, []
        for filename, component in (
                ('graph_2d_loc_faster_lio.yaml', 'v8.fw.faster_lio_sim'),
                ('graph_2d_loc_hdl.yaml', 'v8.fw.hdl_localization')):
            graph = config.load_graph(FRAMEWORK / 'fixtures' / 'graphs' / filename)
            report = graph_mod.check(graph, catalog)
            reports[filename] = report
            digests.append(report['digest'])
            self.assertEqual(report['instances']['loc']['component'], component)
            self.assertEqual(report['bindings']['global']['odom']['from'], 'loc.odom')
            self.assertEqual(report['bindings']['local']['odom']['from'], 'loc.odom')
            self.assertEqual(report['command_writers'],
                             {'/cmd_vel': 'mux', '/cmd_vel_advice/local': 'local'})
            if filename.endswith('_hdl.yaml'):
                # The historic graph mixes simulation and a hardware adapter.
                # Its port/remap resolution remains inspectable, but it cannot emit a runnable launch.
                edge = next(e for e in report['edges'] if e['to'] == 'global.odom')
                self.assertEqual(edge['from_port']['topic'], '/hdl_odom')
                self.assertEqual(edge['to_port']['topic'], '/Odometry')
                with self.assertRaises(config.FrameworkError) as caught:
                    render.render_launch(graph, catalog, report)
                self.assertEqual(caught.exception.code, 'E_EXEC_MISSING')
        self.assertNotEqual(digests[0], digests[1])
        self.assertEqual(reports['graph_2d_loc_hdl.yaml']['instances']['loc']['component'],
                         'v8.fw.hdl_localization')

    def test_nav2d_stack_graphs_bind_real_planners_and_mux(self):
        catalog = config.load_components(MANIFESTS)
        for filename, global_name, local_name in G2D_STACKS:
            graph = config.load_graph(FRAMEWORK / 'fixtures' / 'graphs' / filename)
            report = graph_mod.check(graph, catalog)
            self.assertEqual(report['startup_order'], ['nav', 'mux'])
            self.assertEqual(report['command_writers'],
                             {'/cmd_vel': 'mux', '/cmd_vel_raw': 'nav'})
            params = report['instances']['nav']['params']
            self.assertEqual(params['global_planner'], global_name)
            self.assertEqual(params['local_planner'], local_name)
            self.assertEqual(params['cmd_topic'], '/cmd_vel_raw')

    def test_2d_startup_and_command_owner(self):
        catalog, value = load_pair(G2D)
        report = graph_mod.check(value, catalog)
        self.assertTrue(report['ok'])
        order = report['startup_order']
        self.assertLess(order.index('sensors'), order.index('lio'))
        self.assertLess(order.index('lio'), order.index('global'))
        self.assertLess(order.index('map'), order.index('global'))
        self.assertLess(order.index('global'), order.index('local'))
        self.assertLess(order.index('local'), order.index('mux'))
        self.assertLess(order.index('mux'), order.index('robot'))
        self.assertEqual(report['command_writers'],
                         {'/cmd_vel': 'mux', '/cmd_vel_advice/local': 'local'})

    def test_same_component_two_instances_and_feedback(self):
        catalog, value = load_pair(G3D)
        report = graph_mod.check(value, catalog)
        self.assertIn('cache_a', report['instances'])
        self.assertIn('cache_b', report['instances'])
        self.assertEqual(len(report['feedback']), 1)
        self.assertEqual(report['feedback'][0]['policy']['period_s'], 5.0)
        order = report['startup_order']
        self.assertLess(order.index('map'), order.index('cache_a'))
        self.assertLess(order.index('cache_a'), order.index('merge'))
        self.assertEqual(report['command_writers'],
                         {'/cmd_vel': 'mux', '/cmd_vel_advice/3d': 'local'})

    def test_digest_is_stable_and_param_sensitive(self):
        catalog, first = load_pair(G2D)
        _, second = load_pair(G2D)
        one = graph_mod.check(first, catalog)['digest']
        two = graph_mod.check(second, catalog)['digest']
        self.assertEqual(one, two)
        changed = copy.deepcopy(first)
        changed['instances']['mux']['params']['default_priority'] = 'task'
        self.assertNotEqual(one, graph_mod.check(changed, catalog)['digest'])

    def test_include_namespace_rejected_at_check(self):
        catalog, value = load_pair(G3D)
        value = copy.deepcopy(value)
        for rec in value['instances'].values():
            launch = catalog['components'][rec['component']]['launch']
            if launch['kind'] == 'include':
                rec['namespace'] = '/v8/3d/global'
                break
        else:
            self.skipTest('no include component in graph')
        with self.assertRaises(config.FrameworkError) as caught:
            graph_mod.check(value, catalog)
        self.assertEqual(caught.exception.code, 'E_GRAPH_INCLUDE_NAMESPACE')

    def test_missing_required_input_rejected(self):
        catalog, value = load_pair(G2D)
        value['external'] = [item for item in value['external']
                             if item['to'] != 'global.goal']
        with self.assertRaises(config.FrameworkError) as caught:
            graph_mod.check(value, catalog)
        self.assertEqual(caught.exception.code, 'E_GRAPH_INPUT')

    def test_port_type_mismatch_rejected(self):
        catalog, value = load_pair(G3D)
        del value['edges'][find_edge(value, 'global.path', 'local.path')]
        value['edges'].append({'from': 'map.map', 'to': 'local.path',
                               'feedback': False, 'policy': {}, 'index': 99})
        with self.assertRaises(config.FrameworkError) as caught:
            graph_mod.check(value, catalog)
        self.assertEqual(caught.exception.code, 'E_GRAPH_TYPE')

    def test_map_schema_mismatch_rejected(self):
        catalog, value = load_pair(G3D)
        output = catalog['components']['v8.fw.map3d']['outputs'][0]
        output['schema'] = 'support_map/v2'
        with self.assertRaises(config.FrameworkError) as caught:
            graph_mod.check(value, catalog)
        self.assertEqual(caught.exception.code, 'E_GRAPH_SCHEMA')

    def test_non_feedback_cycle_rejected(self):
        catalog, value = load_pair(G3D)
        value['edges'][find_edge(value, 'merge.delta', 'map.delta')]['feedback'] = False
        with self.assertRaises(config.FrameworkError) as caught:
            graph_mod.check(value, catalog)
        self.assertEqual(caught.exception.code, 'E_GRAPH_STARTUP_CYCLE')

    def test_feedback_needs_policy(self):
        catalog, value = load_pair(G3D)
        value['edges'][find_edge(value, 'merge.delta', 'map.delta')]['policy'] = {}
        with self.assertRaises(config.FrameworkError) as caught:
            graph_mod.check(value, catalog)
        self.assertEqual(caught.exception.code, 'E_GRAPH_FEEDBACK_POLICY')

    def test_duplicate_command_writer_rejected(self):
        catalog, value = load_pair(G3D)
        value['instances']['mux_b'] = {'id': 'mux_b', 'component': 'v8.fw.mux',
                                       'params': {}, 'namespace': None}
        value['edges'].append({'from': 'local.cmd', 'to': 'mux_b.cmd',
                               'feedback': False, 'policy': {}, 'index': 99})
        with self.assertRaises(config.FrameworkError) as caught:
            graph_mod.check(value, catalog)
        self.assertEqual(caught.exception.code, 'E_GRAPH_COMMAND')

    def test_duplicate_input_binding_rejected(self):
        catalog, value = load_pair(G2D)
        value['edges'].append({'from': 'global.path', 'to': 'local.path',
                               'feedback': False, 'policy': {}, 'index': 99})
        with self.assertRaises(config.FrameworkError) as caught:
            graph_mod.check(value, catalog)
        self.assertEqual(caught.exception.code, 'E_GRAPH_INPUT_DUP')

    def test_unknown_component_and_port_rejected(self):
        catalog, value = load_pair(G2D)
        value['instances']['local']['component'] = 'missing'
        with self.assertRaises(config.FrameworkError) as caught:
            graph_mod.check(value, catalog)
        self.assertEqual(caught.exception.code, 'E_GRAPH_COMPONENT')
        catalog, value = load_pair(G2D)
        value['edges'].append({'from': 'local.nope', 'to': 'mux.cmd',
                               'feedback': False, 'policy': {}, 'index': 99})
        with self.assertRaises(config.FrameworkError) as caught:
            graph_mod.check(value, catalog)
        self.assertEqual(caught.exception.code, 'E_GRAPH_PORT')

    def test_sanitized_node_name_collision_rejected(self):
        catalog, value = load_pair(G2D)
        value['instances']['map.a'] = {'id': 'map.a', 'component': 'v8.fw.map2d',
                                       'params': {}, 'namespace': None}
        value['instances']['map_a'] = {'id': 'map_a', 'component': 'v8.fw.map2d',
                                       'params': {}, 'namespace': None}
        with self.assertRaises(config.FrameworkError) as caught:
            graph_mod.check(value, catalog)
        self.assertEqual(caught.exception.code, 'E_GRAPH_NAME_COLLISION')

    def test_external_type_mismatch_rejected(self):
        catalog, value = load_pair(G2D)
        for item in value['external']:
            if item['to'] == 'global.goal':
                item['type'] = 'std_msgs/Bool'
        with self.assertRaises(config.FrameworkError) as caught:
            graph_mod.check(value, catalog)
        self.assertEqual(caught.exception.code, 'E_GRAPH_TYPE')

    # 2026-11-18：原 test_v1_manifest_rejected_for_graph 已删。它断言
    # registry/data/manifests 目录（当时全 v1）被 config 拒成 E_CFG_MANIFEST_V1；
    # manifest 统一到 v3 后该目录全是 v3，语义消失，且 config 里对应的
    # E_CFG_MANIFEST_V1 分支在 validate 之后已不可达（成为死代码，同批清理）。

    def test_duplicate_yaml_key_rejected(self):
        with self.assertRaises(config.FrameworkError) as caught:
            config.load_yaml(DUP_KEY)
        self.assertEqual(caught.exception.code, 'E_CFG_DUP_KEY')

    def test_render_plan_and_launch(self):
        catalog, value = load_pair(G3D)
        report = graph_mod.check(value, catalog)
        plan = render.render_plan(value, catalog, report)
        ids = [instance['id'] for instance in plan['instances']]
        self.assertIn('cache_a', ids)
        self.assertIn('cache_b', ids)
        self.assertEqual(plan['feedback'][0]['policy']['period_s'], 5.0)
        self.assertEqual(plan['command_writers'],
                         {'/cmd_vel': 'mux', '/cmd_vel_advice/3d': 'local'})
        runnable = config.load_graph(FRAMEWORK / 'fixtures/graphs/graph_3d_cache_sim.yaml')
        launch = render.render_launch(runnable, catalog, graph_mod.check(runnable, catalog))
        root = ET.fromstring(launch)
        names = [node.get('name') for node in root.findall('node')]
        self.assertIn('cache_a', names)
        self.assertIn('cache_b', names)
        self.assertEqual(root.find('arg').get('name'), 'graph_digest')
        remaps = [remap.get('from') for node in root.findall('node')
                  for remap in node.findall('remap')]
        self.assertIn('/cloud_registered', remaps)

    def test_launch_specs_and_index_counts(self):
        catalog, _ = load_pair(G3D)
        lio = catalog['components']['v8.fw.faster_lio']['launch']
        self.assertEqual((lio['kind'], lio['launch_file']),
                         ('include', 'launch/10_slam_mapping.launch'))
        mux = catalog['components']['v8.fw.mux']['launch']
        self.assertEqual(mux['param_files'], ['config/cmd_vel_mux.yaml'])
        summary = launch_mod.check_components(
            catalog, launch_mod.load_index(INDEX))
        # 52→55 / 43→46：R2-06 新增三个**真实的**组件（运动请求适配器、许可申请者、
        # Safety 公共核心）。这是清单增长，不是判据放宽。
        self.assertEqual((summary['components'], summary['real'], summary['test_double']),
                         (55, 46, 9))

    def test_faster_lio_sim_and_real_configs_do_not_cross_load(self):
        catalog = config.load_components(MANIFESTS)
        self.assertEqual(catalog['components']['v8.fw.faster_lio']['launch']['launch_file'],
                         'launch/10_slam_mapping.launch')
        self.assertEqual(catalog['components']['v8.fw.faster_lio_sim']['launch']['launch_file'],
                         'launch/10_slam_mapping_sim.launch')
        launch_dir = FRAMEWORK.parents[3] / 'navigation/algorithms/mapping/lite3_slam/launch'
        real = (launch_dir / '10_slam_mapping.launch').read_text()
        sim = (launch_dir / '10_slam_mapping_sim.launch').read_text()
        self.assertIn('faster_lio_outdoor.yaml', real)
        self.assertNotIn('faster_lio_sim.yaml', real)
        self.assertIn('faster_lio_sim.yaml', sim)
        self.assertNotIn('faster_lio_outdoor.yaml', sim)
        self.assertNotIn('/home/ros1-slam', sim)
        sim_root = Path(os.environ.get('V8_SIM_ROOT') or (FRAMEWORK.parents[3] / 'subprojects' / 'simulation'))
        self.assertTrue((sim_root / 'ws/src/lite3_gazebo_sim/config/faster_lio_sim.yaml').is_file())
        for name in ('graph_2d.yaml', 'graph_3d_cache.yaml', 'graph_2d_loc_faster_lio.yaml',
                     'graph_faster_lio.yaml', 'graph_localization_compare.yaml',
                     'graph_2d_config.yaml'):
            value = config.load_graph(FRAMEWORK / 'fixtures/graphs' / name)
            instances = value['instances']
            rows = instances.values() if isinstance(instances, dict) else instances
            components = [inst['component'] for inst in rows]
            self.assertIn('v8.fw.faster_lio_sim', components)
            self.assertNotIn('v8.fw.faster_lio', components)

    def test_map_cache_ros_graph_binds_support_map_inputs(self):
        catalog, value = load_pair(GMAPCACHE)
        report = graph_mod.check(value, catalog)
        self.assertEqual(set(report['startup_order']), {'cache_a', 'cache_b', 'merge'})
        self.assertEqual(report['command_writers'], {})
        self.assertIsNone(safety.check_plan(
            render.render_plan(value, catalog, report), catalog)['command_owner'])
        root = ET.fromstring(render.render_launch(value, catalog, report))
        types = sorted(node.get('type') for node in root.findall('node'))
        self.assertEqual(types, ['representation/map_cache_node.py',
                                 'representation/map_cache_node.py',
                                 'representation/map_merge_node.py'])

    def test_nodelet_group_launch_spec_and_render(self):
        catalog, value = load_pair(GGROUP)
        spec = catalog['components']['v8.fw.nodelet_group_plus']['launch']
        self.assertEqual((spec['kind'], spec['manager']), ('nodelet_group', 'v8_group_mgr'))
        self.assertEqual(spec['plugins'][0]['type'], 'nodelet_tutorial_math/Plus')
        report = graph_mod.check(value, catalog)
        root = ET.fromstring(render.render_launch(value, catalog, report))
        nodes = {node.get('name'): node for node in root.findall('node')}
        self.assertEqual(nodes['v8_group_mgr'].get('args'), 'manager')
        plus = nodes['plus']
        self.assertEqual(plus.get('args'), 'load nodelet_tutorial_math/Plus v8_group_mgr --no-bond')
        self.assertEqual(plus.get('ns'), '/v8_group')
        params = {item.get('name'): item.get('value') for item in plus.findall('param')}
        self.assertEqual(params['value'], '2.5')
        index = launch_mod.load_index(INDEX)
        launch_mod.check_components(catalog, index)
        broken = copy.deepcopy(index)
        broken['nodelet_tutorial_math']['plugin_classes'] = []
        with self.assertRaises(config.FrameworkError) as caught:
            launch_mod.check_components(catalog, broken)
        self.assertEqual(caught.exception.code, 'E_LAUNCH_TYPE')

    def test_semantic_provider_graph_has_no_command_owner(self):
        catalog, value = load_pair(GSEMANTIC)
        report = graph_mod.check(value, catalog)
        self.assertEqual(report['startup_order'], ['sem'])
        self.assertEqual(report['command_writers'], {})
        self.assertIsNone(safety.check_plan(
            render.render_plan(value, catalog, report), catalog)['command_owner'])
        root = ET.fromstring(render.render_launch(value, catalog, report))
        node = root.find('node')
        self.assertEqual((node.get('pkg'), node.get('type')),
                         ('v8_algorithm', 'representation/semantic_map_node.py'))

    def test_plugin_launch_spec_and_render(self):
        catalog, value = load_pair(GPLUGIN)
        spec = catalog['components']['v8.fw.nodelet_plus']['launch']
        self.assertEqual((spec['kind'], spec['package'], spec['plugin']),
                         ('plugin', 'nodelet', 'nodelet_tutorial_math/Plus'))
        report = graph_mod.check(value, catalog)
        self.assertEqual(report['startup_order'], ['plus'])
        root = ET.fromstring(render.render_launch(value, catalog, report))
        node = root.find('node')
        self.assertEqual((node.get('pkg'), node.get('type'), node.get('name')),
                         ('nodelet', 'nodelet', 'plus'))
        self.assertEqual(node.get('args'), 'standalone nodelet_tutorial_math/Plus')
        self.assertEqual(node.get('ns'), '/v8_plugin_smoke')
        params = {item.get('name'): item.get('value') for item in node.findall('param')}
        self.assertEqual(params['value'], '2.5')
        index = launch_mod.load_index(INDEX)
        launch_mod.check_components(catalog, index)
        broken = copy.deepcopy(index)
        del broken['nodelet_tutorial_math']
        with self.assertRaises(config.FrameworkError) as caught:
            launch_mod.check_components(catalog, broken)
        self.assertEqual(caught.exception.code, 'E_LAUNCH_PACKAGE')
        broken = copy.deepcopy(index)
        broken['nodelet_tutorial_math']['plugin_classes'] = []
        with self.assertRaises(config.FrameworkError) as caught:
            launch_mod.check_components(catalog, broken)
        self.assertEqual(caught.exception.code, 'E_LAUNCH_TYPE')

    def test_launch_spec_rejects_bad_entries(self):
        cases = [
            ({'package': 'p'}, 'E_CFG_LAUNCH'),
            ({'package': 'p', 'kind': 'nope'}, 'E_CFG_LAUNCH_KIND'),
            ({'package': 'p', 'kind': 'plugin', 'type': 'pkg/Class'}, 'E_CFG_LAUNCH'),
            ({'package': 'nodelet', 'kind': 'plugin', 'type': 'no_slash'},
             'E_CFG_LAUNCH'),
            ({'package': 'nodelet', 'kind': 'plugin', 'type': 'pkg/Class',
              'launch_file': 'x.launch'}, 'E_CFG_LAUNCH'),
            ({'package': 'p', 'kind': 'include', 'launch_file': 'x'}, 'E_CFG_LAUNCH'),
            ({'package': 'p', 'type': 't', 'launch_file': 'x.launch'}, 'E_CFG_LAUNCH'),
            ({'package': 'p', 'type': 't', 'param_files': ['../x']}, 'E_CFG_LAUNCH_PATH'),
        ]
        for raw, code in cases:
            with self.assertRaises(config.FrameworkError) as caught:
                config._launch_spec(raw, 'probe')
            self.assertEqual(caught.exception.code, code, raw)

    def test_gazebo_runtime_is_owned_by_simulation_package(self):
        catalog, value = load_pair(FRAMEWORK / 'fixtures/graphs/graph_3d_gazebo_app.yaml')
        packages = launch_mod.load_index(INDEX)
        launch_mod.check_components(catalog, packages)
        checked = graph_mod.check(value, catalog)
        root = ET.fromstring(render.render_launch(value, catalog, checked))
        carrier = next(node for node in root.findall('node')
                       if node.get('name') == 'carrier')
        self.assertEqual((carrier.get('pkg'), carrier.get('type')),
                         ('v8_simulation', 'gazebo_carrier3d_node.py'))
        del packages['v8_simulation']
        with self.assertRaises(config.FrameworkError) as caught:
            launch_mod.check_components(catalog, packages)
        self.assertEqual(caught.exception.code, 'E_LAUNCH_PACKAGE')

    def test_package_index_covers_all_manifests(self):
        """索引必须覆盖**全部** manifest 的引用，而不只是某一张图用到的组件。

        2026-11-24 的既有红灯就出在这个缝里：下面那条 `..._rejects_unknowns` 只拿
        `graph_3d_cache.yaml` 的 catalog 去对表，于是 `manifest_path_goal3d.json` 与
        `manifest_localization_source.json` 引用了两个新脚本时无人发现；而
        `fixtures/package_index.json` 是**手工快照、没有任何生产者**（仓库内 8 处消费、
        0 处生成），漂移只能靠一条"全量对表"的测来拦。
        """
        catalog = config.load_components(MANIFESTS)
        index = launch_mod.load_index(INDEX)
        try:
            report = launch_mod.check_components(catalog, index)
        except config.FrameworkError as exc:
            self.fail('%s —— fixtures/package_index.json 是手工快照（无生产者），'
                      '新增或改名入口时必须同步该文件' % exc)
        self.assertEqual(report['components'], len(catalog['components']),
                         '有组件没被校验到（对表面不完整）')

    def test_package_index_rejects_unknowns(self):
        catalog, _ = load_pair(G3D)
        index = launch_mod.load_index(INDEX)
        launch_mod.check_components(catalog, index)
        broken = copy.deepcopy(index)
        del broken['map_server']
        with self.assertRaises(config.FrameworkError) as caught:
            launch_mod.check_components(catalog, broken)
        self.assertEqual(caught.exception.code, 'E_LAUNCH_PACKAGE')
        broken = copy.deepcopy(index)
        broken['lite3_slam']['launches'] = []
        with self.assertRaises(config.FrameworkError) as caught:
            launch_mod.check_components(catalog, broken)
        self.assertEqual(caught.exception.code, 'E_LAUNCH_FILE')
        broken = copy.deepcopy(index)
        broken['lite3_drivers']['executables'] = []
        with self.assertRaises(config.FrameworkError) as caught:
            launch_mod.check_components(catalog, broken)
        self.assertEqual(caught.exception.code, 'E_LAUNCH_TYPE')
        broken = copy.deepcopy(index)
        broken['lite3_safety']['files'] = []
        with self.assertRaises(config.FrameworkError) as caught:
            launch_mod.check_components(catalog, broken)
        self.assertEqual(caught.exception.code, 'E_LAUNCH_FILE')

    def test_render_include_and_param_files(self):
        catalog, value = load_pair(FRAMEWORK / 'fixtures/graphs/graph_3d_cache_sim.yaml')
        report = graph_mod.check(value, catalog)
        root = ET.fromstring(render.render_launch(value, catalog, report))
        includes = [item.get('file') for item in root.findall('include')]
        self.assertIn('$(find lite3_slam)/launch/10_slam_mapping_sim.launch', includes)
        mux = next(node for node in root.findall('node') if node.get('name') == 'mux')
        loads = [item.get('file') for item in mux.findall('rosparam')]
        self.assertIn('$(find lite3_safety)/config/cmd_vel_mux.yaml', loads)
        sensors = next(node for node in root.findall('node') if node.get('name') == 'sensors')
        self.assertEqual(sensors.get('pkg'), 'lite3_drivers')

    def test_cli_check_and_plan(self):
        json_out = io.StringIO()
        with redirect_stdout(json_out):
            self.assertEqual(cli.main(['check', str(MANIFESTS), str(G3D),
                                      '--package-index', str(INDEX)]), 0)
        payload = json.loads(json_out.getvalue())
        self.assertTrue(payload['ok'])
        self.assertEqual(payload['launch']['real'], 46)   # 含 R2-06 新增三个真实组件
        with tempfile.TemporaryDirectory() as directory:
            plan_path = Path(directory) / 'plan.json'
            launch_path = Path(directory) / 'graph.launch'
            with redirect_stdout(io.StringIO()):
                rc = cli.main(['plan', str(MANIFESTS), str(FRAMEWORK / 'fixtures/graphs/graph_3d_cache_sim.yaml'),
                               '--package-index', str(INDEX),
                               '--out-plan', str(plan_path),
                               '--out-launch', str(launch_path)])
            self.assertEqual(rc, 0)
            self.assertTrue(plan_path.is_file())
            ET.fromstring(launch_path.read_text())

    def test_cli_error_rc(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(['check', str(MANIFESTS), str(MISSING)]), 5)


if __name__ == '__main__':
    unittest.main()
