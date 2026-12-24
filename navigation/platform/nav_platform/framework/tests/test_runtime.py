"""F3: assembly plan through ProcessRunner/Orchestrator with fake commands."""
import os
import sys as _sys
from pathlib import Path as _Path

_BASE = _Path(__file__).resolve().parent.parent
for _entry in ('', 'nodes', 'tools', 'smokes'):
    _sys.path.insert(0, str(_BASE / _entry) if _entry else str(_BASE))
import copy
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
FRAMEWORK = HERE.parent
sys.path.insert(0, str(FRAMEWORK))
_PKG_SRC = Path(__file__).resolve().parents[2] / 'src'  # 源码树直跑；安装态由 dist-packages 提供
if _PKG_SRC.is_dir() and str(_PKG_SRC) not in sys.path:
    sys.path.insert(0, str(_PKG_SRC))
from nav_platform.assembly import config  # noqa: E402
from nav_platform.assembly import graph as graph_mod  # noqa: E402
from nav_platform.assembly import render  # noqa: E402
from nav_platform.runtime import runtime  # noqa: E402
from nav_platform.runtime import session as orch  # noqa: E402

MANIFESTS = FRAMEWORK / 'fixtures' / 'manifests'
G2D = FRAMEWORK / 'fixtures' / 'graphs' / 'graph_2d_sim.yaml'
BOUNDARY = FRAMEWORK / 'fixtures' / 'graphs' / 'graph_boundary_mux.yaml'
GPLUGIN = FRAMEWORK / 'fixtures' / 'graphs' / 'graph_plugin_nodelet.yaml'
GSEMANTIC = FRAMEWORK / 'fixtures' / 'graphs' / 'graph_semantic.yaml'
GGROUP = FRAMEWORK / 'fixtures' / 'graphs' / 'graph_nodelet_group.yaml'
GMAPCACHE = FRAMEWORK / 'fixtures' / 'graphs' / 'graph_map_cache_ros.yaml'
G_LOCAL_NATIVE = FRAMEWORK / 'fixtures' / 'graphs' / 'graph_local_native.yaml'
PY = sys.executable
SLEEPER = "import time; print('READY', flush=True); time.sleep(3600)"


def plan_for(path):
    catalog = config.load_components(MANIFESTS)
    graph = config.load_graph(path)
    report = graph_mod.check(graph, catalog)
    return render.render_plan(graph, catalog, report), catalog


def fake(_instance, _component):
    return [PY, '-c', SLEEPER], 'READY'


class RuntimeTests(unittest.TestCase):
    def assert_resolved_node_command(self, command, package, node_type,
                                     rosrun_args, absolute_args):
        if command[:1] == ['rosrun']:
            self.assertEqual(command[:3], ['rosrun', package, node_type])
            self.assertEqual(command[3:], rosrun_args)
            return
        executable = Path(command[0])
        self.assertTrue(executable.is_absolute(), command)
        self.assertEqual(executable.parts[-2:], (package, node_type), command)
        self.assertTrue(executable.is_file(), command)
        self.assertTrue(os.access(executable, os.X_OK), command)
        self.assertEqual(command[1:], absolute_args)

    def test_start_ready_stop_order_and_cleanup(self):
        plan, catalog = plan_for(G2D)
        assembly = runtime.Assembly(plan, catalog, command_factory=fake,
                                    ready_timeout=5)
        assembly.start()
        self.assertTrue(assembly.ready())
        assembly.stop()
        self.assertFalse(assembly.started)
        self.assertTrue(all(r.is_stopped() for r in assembly.runners.values()))
        order = [row['id'] for row in assembly.stop_record]
        self.assertEqual(order[-1], 'mux')
        self.assertEqual(order[0], 'local')

    def test_start_failure_cleans_previous(self):
        plan, catalog = plan_for(G2D)

        def bad(instance, _component):
            if instance['id'] == 'local':
                return ['/nonexistent/f3-runner'], None
            return [PY, '-c', SLEEPER], 'READY'

        assembly = runtime.Assembly(plan, catalog, command_factory=bad,
                                    ready_timeout=2)
        with self.assertRaises(orch.OrchestratorError):
            assembly.start()
        self.assertFalse(assembly.started)
        self.assertTrue(assembly.runners)
        self.assertTrue(all(r.is_stopped() for r in assembly.runners.values()))

    def test_health_detects_death_and_stops(self):
        plan, catalog = plan_for(G2D)
        assembly = runtime.Assembly(plan, catalog, command_factory=fake,
                                    ready_timeout=5)
        assembly.start()
        assembly.runners['global'].proc.terminate()
        assembly.runners['global'].reap()
        dead = assembly.health()
        self.assertEqual(dead, ['global'])
        assembly.stop()
        self.assertTrue(all(r.is_stopped() for r in assembly.runners.values()))

    def test_default_commands_for_node_and_include(self):
        plan, catalog = plan_for(G2D)
        by_id = {item['id']: item for item in plan['instances']}
        lio = by_id['lio']
        command, marker = runtime.default_command(
            lio, catalog['components'][lio['component']])
        self.assertEqual(command[0], 'roslaunch')
        self.assertTrue(any(item.endswith('launch/lio_sim.launch')
                            for item in command), command)
        self.assertIsNone(marker)
        map2d = by_id['map']
        command, marker = runtime.default_command(
            map2d, catalog['components'][map2d['component']])
        self.assertEqual(command, ['rosrun', 'nav_platform', 'map2d_test_double'])
        mux = copy.deepcopy(by_id['mux'])
        mux['namespace'] = '/nav'
        command, _ = runtime.default_command(
            mux, catalog['components'][mux['component']])
        self.assertEqual(command[:3],
                         ['python3', '-m', 'nav_platform.adapters.param_exec'])
        payload = json.loads(Path(command[3]).read_text())
        self.assertEqual(payload['namespace'], '/nav')
        self.assertEqual(payload['param_files'],
                         ['navigation_safety:config/cmd_vel_mux.yaml'])
        self.assertEqual(payload['params'], {'default_priority': 'navigation'})
        # 包路径唯一时是 rosrun；多条同名可执行时 runtime 会先解析绝对路径。
        self.assertTrue(payload['argv'][0].endswith('safe_cmd_vel_mux.py')
                        or payload['argv'][:3] == ['rosrun', 'navigation_safety',
                                                  'safe_cmd_vel_mux.py'],
                        payload['argv'])
        self.assertIn('__name:=mux', payload['argv'])
        self.assertIn('__ns:=/nav', payload['argv'])
        Path(command[3]).unlink()

    def test_node_config_is_loaded_through_param_exec(self):
        plan, catalog = plan_for(G_LOCAL_NATIVE)
        local = plan['instances'][0]
        command, marker = runtime.default_command(
            local, catalog['components'][local['component']])
        self.assertEqual(command[:3],
                         ['python3', '-m', 'nav_platform.adapters.param_exec'])
        self.assertIsNone(marker)
        payload = json.loads(Path(command[3]).read_text())
        self.assertEqual(payload['config_path'], local['config'])
        self.assertEqual((payload['name'], payload['namespace']), ('local', None))
        self.assertTrue(payload['argv'][0].endswith('run_local_ros_node.py')
                        or payload['argv'][:3] == ['rosrun', 'local_planning',
                                                  'run_local_ros_node.py'],
                        payload['argv'])
        self.assertIn('__name:=local', payload['argv'])
        Path(command[3]).unlink()
        plugin_plan, plugin_catalog = plan_for(GPLUGIN)
        plus = copy.deepcopy(plugin_plan['instances'][0])
        plus['config'] = local['config']
        command, _ = runtime.default_command(
            plus, plugin_catalog['components'][plus['component']])
        payload = json.loads(Path(command[3]).read_text())
        self.assertEqual(payload['argv'][:3], ['rosrun', 'nodelet', 'nodelet'])
        self.assertIn('standalone', payload['argv'])
        self.assertTrue(payload['config_path'].endswith('configs/local_native.yaml'))
        Path(command[3]).unlink()

    def test_boundary_graph_passes_twist_and_udp_params_to_real_node(self):
        plan, catalog = plan_for(BOUNDARY)
        boundary = next(item for item in plan['instances'] if item['id'] == 'boundary')
        command, marker = runtime.default_command(
            boundary, catalog['components'][boundary['component']])
        self.assertEqual(command[:3], ['rosrun', 'nav_platform', 'boundary/ros_bridge.py'])
        self.assertIn('_command_type:=twist', command)
        self.assertIn('_target:=127.0.0.1:5026', command)
        self.assertIn('_bind:=127.0.0.1:5025', command)
        self.assertIsNone(marker)

    def test_plugin_default_command_and_assembly_without_command_owner(self):
        plan, catalog = plan_for(GPLUGIN)
        plus = plan['instances'][0]
        command, marker = runtime.default_command(
            plus, catalog['components'][plus['component']])
        self.assertEqual(command, ['rosrun', 'nodelet', 'nodelet', 'standalone',
                                   'nodelet_tutorial_math/Plus', '__name:=plus',
                                   '__ns:=/nav_plugin_smoke', '_value:=2.5'])
        self.assertIsNone(marker)
        assembly = runtime.Assembly(plan, catalog, command_factory=fake,
                                    ready_timeout=5)
        assembly.start()
        self.assertTrue(assembly.ready())
        self.assertIsNone(runtime.safety.check_plan(plan, catalog)['command_owner'])
        assembly.stop()
        self.assertTrue(all(r.is_stopped() for r in assembly.runners.values()))

    def test_launch_remap_is_applied_to_node_and_plugin_commands(self):
        node = {'id': 'test.node', 'execution': {'modes': ['simulation'], 'robot_id': None},
                'launch': {'kind': 'node', 'package': 'p', 'type': 't',
                           'remap': [{'from': 'in', 'to': '/abs/in'}]}}
        command, _ = runtime.default_command(
            {'id': 'n', 'params': {'k': 1}, 'namespace': None}, node)
        self.assertEqual(command, ['rosrun', 'p', 't', '_k:=1', 'in:=/abs/in'])
        plugin = {'id': 'test.plugin', 'execution': {'modes': ['simulation'], 'robot_id': None},
                  'launch': {'kind': 'plugin', 'package': 'nodelet',
                             'plugin': 'pkg/Class',
                             'remap': [{'from': 'out', 'to': '/abs/out'}]}}
        command, _ = runtime.default_command(
            {'id': 'n', 'params': {}, 'namespace': None}, plugin)
        self.assertEqual(command, ['rosrun', 'nodelet', 'nodelet', 'standalone',
                                   'pkg/Class', '__name:=n', 'out:=/abs/out'])

    def test_semantic_provider_assembles_without_command_owner(self):
        plan, catalog = plan_for(GSEMANTIC)
        sem = plan['instances'][0]
        command, marker = runtime.default_command(
            sem, catalog['components'][sem['component']])
        self.assert_resolved_node_command(
            command, 'navigation_semantic', 'semantic_map_node.py',
            ['_keep_alive_s:=30',
             '_semantic_files:=framework/fixtures/maps/sem_a.json'],
            ['__name:=sem', '_keep_alive_s:=30',
             '_semantic_files:=framework/fixtures/maps/sem_a.json'])
        self.assertIsNone(marker)
        assembly = runtime.Assembly(plan, catalog, command_factory=fake,
                                    ready_timeout=5)
        assembly.start()
        self.assertTrue(assembly.ready())
        assembly.stop()
        self.assertTrue(all(r.is_stopped() for r in assembly.runners.values()))

    def test_nodelet_group_command_renders_manager_and_loaders(self):
        plan, catalog = plan_for(GGROUP)
        group = plan['instances'][0]
        command, marker = runtime.default_command(
            group, catalog['components'][group['component']])
        self.assertEqual(command[0], 'roslaunch')
        text = Path(command[1]).read_text()
        self.assertIn('name="nav_group_mgr" args="manager"', text)
        self.assertIn('load nodelet_tutorial_math/Plus nav_group_mgr --no-bond', text)
        self.assertIn('<param name="value" value="2.5"/>', text)
        self.assertIsNone(marker)
        Path(command[1]).unlink()

    def test_map_cache_ros_command_carries_absolute_topics(self):
        plan, catalog = plan_for(GMAPCACHE)
        cache = next(item for item in plan['instances'] if item['id'] == 'cache_a')
        command, _ = runtime.default_command(
            cache, catalog['components'][cache['component']])
        self.assert_resolved_node_command(
            command, 'navigation_maps_service', 'map_cache_node.py',
            ['__ns:=/nav/cache_a', '_base_map_topic:=/nav/cache_a/base_map',
             '_base_version:=1', '_delta_topic:=/nav/cache_a/delta',
             '_map_id:=svc_map', '_ops_topic:=/nav/cache_a/ops',
             '_status_topic:=/nav/cache_a/status'],
            ['__name:=cache_a', '__ns:=/nav/cache_a',
             '_base_map_topic:=/nav/cache_a/base_map',
             '_base_version:=1', '_delta_topic:=/nav/cache_a/delta',
             '_map_id:=svc_map', '_ops_topic:=/nav/cache_a/ops',
             '_status_topic:=/nav/cache_a/status'])

    def test_include_namespace_is_rejected(self):
        plan, catalog = plan_for(G2D)
        lio = copy.deepcopy(next(item for item in plan['instances'] if item['id'] == 'lio'))
        lio['namespace'] = '/nav'
        with self.assertRaises(config.FrameworkError) as caught:
            runtime.default_command(lio, catalog['components'][lio['component']])
        self.assertEqual(caught.exception.code, 'E_RUNTIME_NAMESPACE')


if __name__ == '__main__':
    unittest.main()
