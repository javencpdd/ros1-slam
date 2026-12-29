"""Hermetic execution-domain controls: no subprocess/ROS/network is started."""
import sys as _sys
from pathlib import Path as _Path

_BASE = _Path(__file__).resolve().parent.parent
for _entry in ('', 'nodes', 'tools', 'smokes'):
    _sys.path.insert(0, str(_BASE / _entry) if _entry else str(_BASE))
import builtins
import copy
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import contextmanager, ExitStack, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, call, patch

import yaml

HERE = Path(__file__).resolve().parent
FRAMEWORK = HERE.parent
sys.path.insert(0, str(FRAMEWORK))
import app_runner
_PKG_SRC = Path(__file__).resolve().parents[2] / 'src'  # 源码树直跑；安装态由 dist-packages 提供
if _PKG_SRC.is_dir() and str(_PKG_SRC) not in sys.path:
    sys.path.insert(0, str(_PKG_SRC))
from nav_platform.assembly import config
from nav_platform.assembly import execution
from nav_platform.assembly import graph as graph_mod
from nav_platform.runtime import hotswap
from nav_platform.assembly import render
from nav_platform.runtime import runtime
from nav_platform.runtime import selector
from nav_platform.runtime import verification

MANIFESTS = FRAMEWORK / 'fixtures/manifests'
GRAPHS = FRAMEWORK / 'fixtures/graphs'
ROBOT_GRAPH = FRAMEWORK.parent / 'configs/robot/graph_3d_robot.yaml'


def plan_for(path):
    catalog = config.load_components(MANIFESTS)
    graph = config.load_graph(path)
    return render.render_plan(graph, catalog, graph_mod.check(graph, catalog)), catalog


def calibration_params():
    return {
        'calibration': {'robot_model': 'robot', 'sensor_set': 'mid360',
                        'estimator_mode': 'faster_lio', 'extrinsic_est_en': False},
        'extrinsics_file': 'navigation/robots/calibration/calibration/robot_extrinsics.json',
    }


@contextmanager
def no_execution_effects():
    original_import = builtins.__import__
    attempted_imports = []

    def guarded_import(name, *args, **kwargs):
        if name.split('.')[0] in ('rospy', 'rosgraph', 'geometry_msgs', 'nav_msgs',
                                  'std_msgs', 'visualization_msgs', 'gazebo_msgs'):
            attempted_imports.append(name)
            raise AssertionError('ROS import attempted: ' + name)
        return original_import(name, *args, **kwargs)

    before = dict(os.environ)
    with ExitStack() as stack:
        popen = stack.enter_context(patch('subprocess.Popen', side_effect=AssertionError('Popen attempted')))
        output = stack.enter_context(patch('subprocess.check_output', side_effect=AssertionError('discovery attempted')))
        runner = stack.enter_context(patch.object(runtime, 'ProcessRunner', side_effect=AssertionError('runner attempted')))
        mkdir = stack.enter_context(patch.object(Path, 'mkdir', side_effect=AssertionError('mkdir attempted')))
        stack.enter_context(patch('builtins.__import__', side_effect=guarded_import))
        yield
        assert not attempted_imports, attempted_imports
        for sentinel in (popen, output, runner, mkdir):
            sentinel.assert_not_called()
        assert dict(os.environ) == before, 'environment changed before validation'


class AppFixture:
    """Owned temporary map/registry/task; never writes local deployment assets."""
    def __init__(self, directory, hardware=False):
        self.root = Path(directory)
        mapping = json.loads((FRAMEWORK.parent / 'contracts/fixtures/map_ml_two_surfaces.json').read_text())
        map_path = self.root / 'map.json'
        map_path.write_text(json.dumps(mapping))
        entry = {'map_id': mapping['map_id'], 'version': mapping['map_version'],
                 'path': str(map_path), 'sha256': hashlib.sha256(map_path.read_bytes()).hexdigest()}
        registry = self.root / 'registry.json'
        registry.write_text(json.dumps({'schema': 'map_registry/v1', 'maps': [entry]}))
        surface = mapping['surfaces'][0]
        footprint = surface['footprint']
        x = (footprint['min_x'] + footprint['max_x']) / 2
        y = (footprint['min_y'] + footprint['max_y']) / 2
        task_path = self.root / 'task.json'
        task_path.write_text(json.dumps({'map': {'map_id': entry['map_id'], 'map_version': entry['version']},
                                        'start': {'xyz': [x, y, surface['z_reference']], 'yaw': 0},
                                        'goal': {'xyz': [x, y, surface['z_reference']], 'yaw': 0,
                                                 'surface_hint': surface['surface_id']}}))
        self.value = {'schema': 'navigation_app/v1', 'name': 'owned_execution_fixture',
                      'execution_mode': 'real_robot' if hardware else 'simulation',
                      'robot_id': 'robot' if hardware else 'generic_sim',
                      'graph': str(ROBOT_GRAPH if hardware else GRAPHS / 'graph_3d_gazebo_app.yaml'),
                      'map_registry': str(registry),
                      'map': {'id': entry['map_id'], 'version': entry['version']},
                      'task': str(task_path), 'localization': {'source': 'carrier'},
                      'carrier': {'backend': 'robot' if hardware else 'gazebo'}}
        if not hardware:
            declaration = self.root / 'sim_backends.yaml'
            declaration.write_text(yaml.safe_dump({
                'schema': 'simulation_backends/v1',
                'backends': {'gazebo': {
                    'world_launch_allowlist': [],
                    'legacy_default': {'package': 'gazebo_sim',
                                       'launch': 'nist_stairs_120_s020x170.launch'}}}}))
            self.value['carrier']['simulation_declaration'] = str(declaration)
        self.path = self.root / 'app.yaml'

    def save(self):
        self.path.write_text(yaml.safe_dump(self.value))
        return self.path


class ExecutionTests(unittest.TestCase):
    def test_path_summary_allows_missing_or_empty_global_path(self):
        self.assertIsNone(app_runner.path_summary(None))
        path = Mock(poses=[])
        self.assertIsNone(app_runner.path_summary(path))
        point = Mock()
        point.pose.position.x, point.pose.position.y, point.pose.position.z = 1., 2., 3.
        path = Mock(poses=[point])
        self.assertEqual(app_runner.path_summary(path), {'poses': 1, 'last': [1., 2., 3.]})

    def test_exit_hold_uses_existing_gate_before_assembly_stop(self):
        hold = Mock()
        sleep = Mock()
        app_runner.quiesce_before_stop(hold, Mock, False, sleep=sleep)
        self.assertEqual(hold.publish.call_args.args[0].data, True)
        sleep.assert_called_once_with(.15)
        app_runner.quiesce_before_stop(hold, Mock, True, sleep=sleep)
        self.assertEqual(hold.publish.call_count, 1)
        app_runner.quiesce_before_stop(None, Mock, False, sleep=sleep)
        self.assertEqual(sleep.call_count, 1)

    def test_owned_gazebo_clock_is_selected_before_node_initialization(self):
        ros = Mock()
        app_runner.initialize_ros_node(ros, gazebo_clock=True)
        self.assertEqual(ros.method_calls[0], call.set_param('/use_sim_time', True))
        self.assertEqual(ros.method_calls[1][0], 'init_node')
        ros.reset_mock()
        app_runner.initialize_ros_node(ros)
        ros.set_param.assert_not_called()
        ros.init_node.assert_called_once_with('navigation_app_runner', anonymous=True, disable_signals=True)

    def test_gazebo_trace_keeps_original_samples_and_failure_evidence(self):
        from nav_platform.runtime.app_trace import Trace
        trace = Trace({'backend': 'gazebo'}, limit=1)
        payload = {'xyz': [1., 2., 3.]}
        trace.record('pose', payload, 4., 5.)
        payload['xyz'][0] = 9.
        self.assertEqual(trace.snapshot()['events'], [
            dict(kind='pose', payload={'xyz': [1., 2., 3.]}, ros_time=4., wall_monotonic=5.)])
        trace.record('pose', payload, 4.5, 5.5)
        trace.record('pose', {'xyz': [float('nan')]}, 6., 7.)
        snapshot = trace.snapshot()
        self.assertFalse(snapshot['capture_ok'])
        self.assertTrue(snapshot['overflow'])
        self.assertEqual(len(snapshot['events']), 1)
        self.assertEqual(snapshot['errors'][0]['kind'], 'pose')

    def test_gazebo_trace_decodes_only_sampled_messages_with_original_wire_type(self):
        from app_runner_execute import deferred_message_type
        from nav_platform.runtime.app_trace import Trace

        class Raw:
            def __init__(self, payload):
                self._buff = payload

        class States:
            _type, _md5sum, _full_text = 'gazebo_msgs/ModelStates', 'fixture', 'schema'
            deserialize = Mock(side_effect=lambda x: {'sample': x})

        message = deferred_message_type(Raw, States)
        self.assertEqual((message._type, message._md5sum, message._full_text),
                         (States._type, States._md5sum, States._full_text))
        trace = Trace({})
        observer = app_runner.trace_observer(trace, 'gazebo_model', lambda m: m.decode(),
                                             lambda: 2., iter([1., 1.005, 1.03]).__next__,
                                             period_s=.02)
        for value in ('first', 'discard', 'last'):
            observer(message(value))
        self.assertEqual(States.deserialize.call_args_list, [call('first'), call('last')])
        self.assertEqual([e['payload']['sample'] for e in trace.snapshot()['events']], ['first', 'last'])

    def test_model_trace_sampling_keeps_current_sample_time_and_reports_errors(self):
        from nav_platform.runtime.app_trace import Trace
        clocks = {'wall': 1., 'ros': 20.}
        trace = Trace({})
        convert = Mock(side_effect=lambda value: {'sample': value})
        observe = app_runner.trace_observer(trace, 'gazebo_model', convert,
                    lambda: clocks['ros'], lambda: clocks['wall'], period_s=.02)
        observe('first')
        clocks.update(wall=1.01, ros=21.); observe('skipped')
        clocks.update(wall=1.03, ros=22.); observe('current')
        events = trace.snapshot()['events']
        self.assertEqual([e['payload']['sample'] for e in events], ['first', 'current'])
        self.assertEqual([e['wall_monotonic'] for e in events], [1., 1.03])
        self.assertEqual([e['ros_time'] for e in events], [20., 22.])
        self.assertEqual(convert.call_count, 2)
        clocks['wall'] = 1.06; convert.side_effect = ValueError('bad observation')
        observe('broken')
        self.assertFalse(trace.snapshot()['capture_ok'])

    def rejected(self, code, callback):
        with no_execution_effects():
            with self.assertRaises(config.FrameworkError) as caught:
                callback()
            self.assertEqual(caught.exception.code, code)

    def test_repository_root_resolution_does_not_spawn_git_before_preflight(self):
        from nav_platform.assembly import paths
        with patch.dict(os.environ):
            os.environ.pop('ROS1_SLAM_ROOT', None)
            with no_execution_effects():
                root = paths.repo_root(FRAMEWORK / 'nodes/app_runner.py')
                self.assertTrue((root / 'note').is_dir())
                self.assertTrue(((root / 'ws' / 'src').is_dir() or (root / 'navigation').is_dir()))

    def test_declared_sim_and_real_plans_are_positive_without_processes(self):
        with no_execution_effects():
            for path, mode, robot in ((GRAPHS / 'graph_2d_sim.yaml', 'simulation', 'test_b'),
                                      (ROBOT_GRAPH, 'real_robot', 'robot')):
                plan, catalog = plan_for(path)
                self.assertEqual(plan['schema'], 'assembly_plan/v2')
                self.assertEqual(execution.check_plan(plan, catalog, config.load_yaml),
                                 {'execution_mode': mode, 'robot_id': robot})

    def test_owned_real_and_sim_app_preparation_has_no_execution_effects(self):
        with tempfile.TemporaryDirectory() as directory:
            for hardware in (False, True):
                fixture = AppFixture(directory, hardware)
                path = fixture.save()
                with no_execution_effects():
                    prepared = app_runner.prepare_execution(path, real=hardware, root=directory)
                self.assertEqual(prepared['plan']['robot_id'], 'robot' if hardware else 'generic_sim')
                map_instance = next(i for i in prepared['plan']['instances'] if i['id'] == 'map')
                self.assertEqual(map_instance['params']['map_json'], str(Path(directory) / 'map.json'))

    def test_app_execute_rejects_before_effects(self):
        cases = [
            ('E_EXEC_MODE', {'execution_mode': 'simulation', 'robot_id': 'generic_sim'}, True, False),
            ('E_EXEC_BACKEND', {'carrier': {'backend': 'gazebo'}}, True, False),
            ('E_EXEC_BACKEND', {'localization': {'source': 'sim_gt'}}, True, False),
            ('E_EXEC_BACKEND', {}, True, True),
            ('E_EXEC_BACKEND', {'carrier': {'backend': 'm20'}}, True, False),
            ('E_EXEC_BACKEND', {'carrier': {'backend': 'robot', 'pose_source': 'unknown'}}, True, False),
            ('E_EXEC_ROBOT', {'robot_id': 'm20'}, True, False),
            ('E_EXEC_MODE', {}, False, False),
        ]
        with tempfile.TemporaryDirectory() as directory:
            for code, changes, real, gazebo in cases:
                with self.subTest(code=code, changes=changes, real=real):
                    fixture = AppFixture(directory, True)
                    fixture.value.update(changes)
                    path = fixture.save()
                    self.rejected(code, lambda: app_runner.execute(path, '/unused/out', 12345, gazebo, False, 1, real=real))

    def test_real_app_missing_or_partial_context_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            for fields in (('execution_mode', 'robot_id'), ('execution_mode',), ('robot_id',)):
                fixture = AppFixture(directory, True)
                for key in fields:
                    fixture.value.pop(key)
                path = fixture.save()
                self.rejected('E_EXEC_MISSING', lambda: app_runner.prepare_execution(path, real=True))

    def test_app_graph_context_and_carrier_cannot_be_overridden(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = AppFixture(directory, True)
            fixture.value['graph'] = str(GRAPHS / 'graph_3d_gazebo_app.yaml')
            path = fixture.save()
            self.rejected('E_EXEC_CONTEXT', lambda: app_runner.prepare_execution(path, real=True))
            fixture = AppFixture(directory)
            fixture.value['carrier'] = {'backend': 'kinematic'}
            path = fixture.save()
            self.rejected('E_EXEC_BACKEND', lambda: app_runner.prepare_execution(path))

    def test_legacy_sim_app_requires_only_positive_sim_components(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = AppFixture(directory)
            fixture.value.pop('execution_mode'); fixture.value.pop('robot_id')
            raw = yaml.safe_load((GRAPHS / 'graph_3d_gazebo_app.yaml').read_text())
            raw.pop('execution_mode'); raw.pop('robot_id')
            for instance in raw['instances']:
                if instance.get('config'):
                    instance['config'] = str((GRAPHS / instance['config']).resolve())
            path = Path(directory) / 'legacy_graph.yaml'
            path.write_text(yaml.safe_dump(raw))
            fixture.value['graph'] = str(path)
            with no_execution_effects():
                prepared = app_runner.prepare_execution(fixture.save(), root=directory)
            self.assertEqual(prepared['plan']['execution_origin'], 'legacy_sim')
            self.assertEqual(prepared['plan']['execution_mode'], 'simulation')

    def test_offline_mixed_graph_remains_analyzable_but_never_executable(self):
        plan, catalog = plan_for(GRAPHS / 'graph_2d.yaml')
        self.assertNotIn('execution_mode', plan)
        factory = Mock(side_effect=AssertionError('factory attempted'))
        self.rejected('E_EXEC_MISSING', lambda: runtime.Assembly(plan, catalog, command_factory=factory).start())
        factory.assert_not_called()
        graph = config.load_graph(GRAPHS / 'graph_2d.yaml')
        self.rejected('E_EXEC_MISSING', lambda: render.render_launch(graph, catalog, graph_mod.check(graph, catalog)))

    def test_simulation_cannot_resolve_bridge_or_hardware_middleware(self):
        for cid in ('nav.fw.robot', 'nav.fw.carrier'):
            with self.subTest(component=cid):
                plan, catalog = plan_for(GRAPHS / 'graph_2d_sim.yaml')
                item = plan['instances'][0]
                item.update(component=cid, launch=copy.deepcopy(catalog['components'][cid]['launch']),
                            component_sha256=execution.component_digest(catalog['components'][cid]))
                plan['execution_sha256'] = execution.plan_binding(plan)
                factory = Mock()
                self.rejected('E_EXEC_MODE', lambda: runtime.Assembly(plan, catalog, command_factory=factory).start())
                factory.assert_not_called()

    def test_real_plan_rejects_simulation_and_wrong_identity(self):
        plan, catalog = plan_for(ROBOT_GRAPH)
        for cid in ('nav.fw.gazebo_carrier3d', 'nav.fw.localization_source'):
            bad = copy.deepcopy(plan)
            item = bad['instances'][0]
            item.update(component=cid, launch=copy.deepcopy(catalog['components'][cid]['launch']),
                        component_sha256=execution.component_digest(catalog['components'][cid]))
            bad['execution_sha256'] = execution.plan_binding(bad)
            self.rejected('E_EXEC_MODE', lambda: runtime.Assembly(bad, catalog).start())
        plan['robot_id'] = 'm20'
        self.rejected('E_EXEC_ROBOT', lambda: runtime.Assembly(plan, catalog).start())

    def test_retired_v2_manifest_is_refused_at_load(self):
        """manifest v2 已于 2026-11-17 按真人裁定退役，加载层必须显式拒绝。

        原用例 test_v2_manifest_loads_and_analyzes_offline_without_execution_grant
        断言「v2 可离线分析但不授予执行」。v2 退役后该语义不再存在（既不能加载，
        也就谈不上分析），改为证明拒绝发生在**加载层**、且理由码可归因：
        必须给 E_VERSION + "manifest v2 is retired"，而不是掉进 v1 schema 报成
        E_SCHEMA_UNKNOWN_FIELD（那会把「版本已退役」误读成「字段写错」）。
        """
        value = json.loads((MANIFESTS / 'manifest_map_file.json').read_text())
        value['schema_version'] = 2
        value.pop('execution')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'manifest_old.json').write_text(json.dumps(value))
            with no_execution_effects():
                with self.assertRaises(config.FrameworkError) as caught:
                    config.load_components(root)
        self.assertIn('E_VERSION', str(caught.exception))
        self.assertIn('v1/v2 are retired', str(caught.exception))

    def test_cli_offline_plan_is_available_but_runnable_mixed_output_is_refused(self):
        from nav_platform.assembly import cli
        with tempfile.TemporaryDirectory() as directory:
            plan_path, launch_path = Path(directory) / 'plan.json', Path(directory) / 'graph.launch'
            argv = ['plan', str(MANIFESTS), str(GRAPHS / 'graph_2d.yaml'), '--out-plan', str(plan_path)]
            with no_execution_effects(), redirect_stdout(io.StringIO()):
                self.assertEqual(cli.main(argv), 0)
            self.assertNotIn('execution_mode', json.loads(plan_path.read_text()))
            plan_path.unlink()
            with no_execution_effects(), redirect_stdout(io.StringIO()):
                self.assertEqual(cli.main(argv + ['--out-launch', str(launch_path)]), 5)
            self.assertFalse(plan_path.exists()); self.assertFalse(launch_path.exists())

    def test_legacy_sim_graph_emits_explicit_bound_plan(self):
        catalog = config.load_components(MANIFESTS)
        graph = config.load_graph(GRAPHS / 'graph_global3d_topic.yaml')
        graph.pop('execution_mode'); graph.pop('robot_id')
        with no_execution_effects():
            report = graph_mod.check(graph, catalog)
            plan = render.render_plan(graph, catalog, report)
            execution.check_plan(plan, catalog, config.load_yaml)
        self.assertEqual(plan['execution_origin'], 'legacy_sim')
        self.assertEqual(plan['execution_mode'], 'simulation')
        self.assertEqual(plan['robot_id'], 'generic_sim')

    def test_unclassified_component_and_old_plan_are_runtime_rejected(self):
        plan, catalog = plan_for(GRAPHS / 'graph_2d_sim.yaml')
        component = catalog['components'][plan['instances'][0]['component']]
        component.pop('execution')
        item = plan['instances'][0]
        item['component_sha256'] = execution.component_digest(component)
        plan['execution_sha256'] = execution.plan_binding(plan)
        self.rejected('E_EXEC_COMPONENT', lambda: runtime.Assembly(plan, catalog).start())
        plan['schema'] = 'assembly_plan/v1'
        self.rejected('E_EXEC_PLAN', lambda: runtime.Assembly(plan, catalog).start())

    def test_catalog_mutation_with_old_sha_cannot_change_launch_or_declaration(self):
        for field in ('launch', 'execution'):
            plan, catalog = plan_for(GRAPHS / 'graph_2d_sim.yaml')
            item = plan['instances'][0]
            component = catalog['components'][item['component']]
            self.assertIsNot(item['launch'], component['launch'])
            if field == 'launch':
                component['launch'].update(package='message_transformer', type='ros2qnx')
            else:
                component['execution']['modes'] = ['real_robot']
            self.rejected('E_EXEC_CATALOG', lambda: runtime.Assembly(plan, catalog, command_factory=Mock()).start())

    def test_render_refuses_catalog_mutation_after_graph_check_before_any_new_seal(self):
        for renderer in (render.render_plan, render.render_launch):
            with self.subTest(renderer=renderer.__name__):
                catalog = config.load_components(MANIFESTS)
                graph = config.load_graph(GRAPHS / 'graph_global3d_topic.yaml')
                report = graph_mod.check(graph, catalog)
                with no_execution_effects():
                    renderer(graph, catalog, report)  # unchanged snapshot is valid
                original_sha, original_digest = catalog['sha256'], report['digest']
                cid = report['instances']['global']['component']
                catalog['components'][cid]['launch'].update(package='message_transformer', type='ros2qnx')
                self.assertEqual(catalog['sha256'], original_sha)
                self.assertEqual(report['digest'], original_digest)
                self.rejected('E_EXEC_CATALOG', lambda: renderer(graph, catalog, report))

    def test_graph_digest_contains_original_selected_component_hashes(self):
        catalog = config.load_components(MANIFESTS)
        graph = config.load_graph(GRAPHS / 'graph_global3d_topic.yaml')
        before = graph_mod.check(graph, catalog)
        catalog['components']['nav.fw.global3d_topic']['launch']['ready_marker'] = 'NEW_READY'
        after = graph_mod.check(graph, catalog)
        self.assertNotEqual(before['digest'], after['digest'])
        self.assertNotEqual(before['checked_components'], after['checked_components'])
        with no_execution_effects():
            plan = render.render_plan(graph, catalog, after)
        self.assertEqual(plan['instances'][0]['component_sha256'],
                         after['checked_components']['global']['sha256'])
        self.rejected('E_EXEC_CATALOG', lambda: render.render_plan(graph, catalog, before))

    def test_render_refuses_changed_graph_context_or_report_context(self):
        for renderer in (render.render_plan, render.render_launch):
            for changed in ('graph', 'report', 'both', 'params', 'name'):
                with self.subTest(renderer=renderer.__name__, changed=changed):
                    catalog = config.load_components(MANIFESTS)
                    graph = config.load_graph(GRAPHS / 'graph_global3d_topic.yaml')
                    report = graph_mod.check(graph, catalog)
                    if changed in ('graph', 'both'):
                        graph['robot_id'] = 'robot'
                    if changed in ('report', 'both'):
                        report['robot_id'] = 'robot'
                    if changed == 'params':
                        graph['instances']['global']['params']['budget'] = 12345
                    if changed == 'name':
                        graph['name'] = 'different_after_check'
                    code = 'E_EXEC_CONTEXT' if changed in ('graph', 'report') else 'E_EXEC_REPORT'
                    self.rejected(code, lambda: renderer(graph, catalog, report))

    def test_render_requires_bound_report_even_for_old_unclassified_inputs(self):
        for renderer in (render.render_plan, render.render_launch):
            for key in ('source_graph_sha256', 'checked_components', 'catalog_sha256', 'report_sha256'):
                catalog = config.load_components(MANIFESTS)
                graph = config.load_graph(GRAPHS / 'graph_2d.yaml')
                report = graph_mod.check(graph, catalog)
                report.pop(key)
                self.rejected('E_EXEC_REPORT', lambda: renderer(graph, catalog, report))

    def test_checked_report_snapshot_does_not_alias_graph_catalog_or_new_plan(self):
        catalog = config.load_components(MANIFESTS)
        graph = config.load_graph(GRAPHS / 'graph_3d_gazebo_app.yaml')
        graph['instances']['global']['params']['nested'] = {'source': 'original'}
        report = graph_mod.check(graph, catalog)
        original_report = copy.deepcopy(report)
        with no_execution_effects():
            plan = render.render_plan(graph, catalog, report)
            first = render.render_launch(graph, catalog, report)
            self.assertEqual(first, render.render_launch(graph, catalog, report))
        plan['startup_order'].reverse()
        plan['instances'][0]['inputs']['new'] = {'source': 'modified_plan'}
        graph['instances']['global']['params']['nested']['source'] = 'changed_graph'
        catalog['components']['nav.fw.global3d_topic']['inputs'][0]['topic'] = '/changed_catalog'
        self.assertEqual(report, original_report)
        self.rejected('E_EXEC_REPORT', lambda: render.render_plan(graph, catalog, report))

    def test_mode_and_identity_change_digest(self):
        catalog = config.load_components(MANIFESTS)
        graph = config.load_graph(GRAPHS / 'graph_global3d_topic.yaml')
        original = graph_mod.check(graph, catalog)['digest']
        graph['robot_id'] = 'robot'
        changed_identity = graph_mod.check(graph, catalog)['digest']
        graph['execution_mode'] = 'real_robot'
        changed_mode = graph_mod.check(graph, catalog)['digest']
        self.assertEqual(len({original, changed_identity, changed_mode}), 3)

    def test_stale_deployment_binding_is_refused_and_checks_are_idempotent(self):
        plan, catalog = plan_for(GRAPHS / 'graph_global3d_topic.yaml')
        original = copy.deepcopy(plan)
        with no_execution_effects():
            execution.check_plan(plan, catalog, config.load_yaml)
            execution.check_plan(plan, catalog, config.load_yaml)
        self.assertEqual(plan, original)
        plan['robot_id'] = 'robot'  # This component is robot-independent; binding still must catch it.
        factory = Mock()
        self.rejected('E_EXEC_BINDING', lambda: runtime.Assembly(plan, catalog, command_factory=factory).start())
        factory.assert_not_called()
        plan = copy.deepcopy(original); plan.update(execution_mode='real_robot', robot_id='robot')
        self.rejected('E_EXEC_BINDING', lambda: runtime.Assembly(plan, catalog, command_factory=factory).start())

    def test_independent_command_refuses_real_missing_mode_before_rospack_or_files(self):
        catalog = config.load_components(MANIFESTS)
        self.rejected('E_EXEC_MISSING', lambda: runtime.default_command(
            {'id': 'real', 'params': {}}, catalog['components']['nav.fw.faster_lio']))
        unknown = copy.deepcopy(catalog['components']['nav.fw.map2d'])
        unknown.pop('execution')
        self.rejected('E_EXEC_COMPONENT', lambda: runtime.default_command({'id': 'old', 'params': {}}, unknown))

    def test_selector_defaults_are_materialized_and_unknown_values_rejected(self):
        catalog = config.load_components(MANIFESTS)
        component = catalog['components']['nav.fw.localization_source']
        with no_execution_effects():
            command, _ = runtime.default_command({'id': 'loc', 'params': calibration_params()}, component)
        # 2026-12-01（R2-03）：默认源由 sim_gt 改为 faster_lio —— GT 不能当缺省位姿源，
        # 默认值本身就是"禁止 GT fallback"的一部分；这里随实现一起改，不是放宽断言。
        self.assertIn('_source:=faster_lio', command)
        self.assertNotIn('_source:=sim_gt', command)
        self.rejected('E_EXEC_BACKEND', lambda: runtime.default_command(
            {'id': 'loc', 'params': {'source': 'vendor_hardware'}}, component))

    def test_calibration_profile_is_selected_from_context_and_fails_closed(self):
        catalog = config.load_components(MANIFESTS)
        component = catalog['components']['nav.fw.localization_source']
        graph = config.load_graph(GRAPHS / 'graph_3d_m2_lio_est.yaml')
        instance = next(item for item in graph['instances'].values()
                        if item['component'] == 'nav.fw.localization_source')
        with no_execution_effects():
            sim = execution.check_component(
                instance, component,
                {'execution_mode': 'simulation', 'robot_id': 'generic_sim'},
                config.load_yaml)
        self.assertEqual(sim['calibration_id'], 'lite3-m2-mid360-sim-zero-20261205')
        self.assertEqual(sim['calibration_t2_status'], 'exact')
        self.assertFalse(sim['extrinsic_est_en'])
        self.assertNotIn('calibration', sim)
        # 仿真图只声明 simulation：真实运行域套进来必须拒，生产 Profile 不能
        # 被装进未接真实位姿链的仿真图。
        self.rejected('E_EXEC_MODE', lambda: execution.check_component(
            instance, component,
            {'execution_mode': 'real_robot', 'robot_id': 'robot'},
            config.load_yaml))
        mismatched = copy.deepcopy(instance)
        mismatched['params']['calibration']['extrinsic_est_en'] = True
        self.rejected('E_CALIBRATION_PROFILE', lambda: execution.check_component(
            mismatched, component,
            {'execution_mode': 'simulation', 'robot_id': 'generic_sim'},
            config.load_yaml))
        undeclared = copy.deepcopy(instance)
        undeclared['params'].pop('calibration')
        self.rejected('E_CALIBRATION_DECL', lambda: execution.check_component(
            undeclared, component,
            {'execution_mode': 'simulation', 'robot_id': 'generic_sim'},
            config.load_yaml))
        # graph.check 注入后 render 的 check_plan 会再复核同一实例：必须幂等，
        # 且注入值被改过要拒——复核按文件重算并逐项比对，不是原样放行。
        again = execution.check_component(
            {'id': 'loc', 'params': copy.deepcopy(sim)}, component,
            {'execution_mode': 'simulation', 'robot_id': 'generic_sim'},
            config.load_yaml)
        self.assertEqual(again, sim)
        tampered = copy.deepcopy(sim)
        tampered['calibration_digest'] = '0' * 64
        self.rejected('E_CALIBRATION_PROFILE', lambda: execution.check_component(
            {'id': 'loc', 'params': tampered}, component,
            {'execution_mode': 'simulation', 'robot_id': 'generic_sim'},
            config.load_yaml))

    def test_selector_checks_effective_config_precedence_and_hash(self):
        catalog = config.load_components(MANIFESTS)
        component = catalog['components']['nav.fw.localization_source']
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'params.yaml'
            path.write_text('source: unknown_backend\n')
            item = {'id': 'loc', 'params': calibration_params(), 'config': str(path)}
            self.rejected('E_EXEC_BACKEND', lambda: execution.check_component(item, component, load_yaml=config.load_yaml))
            item['params']['source'] = 'faster_lio'
            with no_execution_effects():
                params = execution.check_component(item, component, load_yaml=config.load_yaml)
            self.assertEqual(params['source'], 'faster_lio')
            item['config_sha256'] = 'stale'
            self.rejected('E_EXEC_CONFIG', lambda: execution.check_component(item, component, load_yaml=config.load_yaml))
            item.pop('config_sha256')
            component['launch']['param_files'] = ['unresolved.yaml']
            self.rejected('E_EXEC_CONFIG', lambda: execution.check_component(item, component, load_yaml=config.load_yaml))

    def test_boundary_local_endpoint_controls_and_render_use_the_checked_params(self):
        catalog = config.load_components(MANIFESTS)
        component = catalog['components']['nav.boundary.adapter']
        for target in (None, '10.0.0.1:1234', 'localhost.evil:1234', 'http://127.0.0.1:1234',
                       '127.0.0.1:0', '127.0.0.1:65536', '127.0.0.1:-1', '[::1]:1234'):
            self.rejected('E_EXEC_ENDPOINT', lambda: execution.check_component(
                {'params': {'target': target}}, component))
        self.rejected('E_EXEC_ENDPOINT', lambda: execution.check_component(
            {'params': {'target': '127.0.0.1:1234', 'bind': '0.0.0.0:0'}}, component))
        graph = config.load_graph(GRAPHS / 'graph_boundary_mux.yaml')
        graph.pop('execution_mode'); graph.pop('robot_id')
        graph['instances']['boundary']['params']['target'] = 'localhost:5026'
        graph['instances']['boundary']['params'].pop('bind')
        with no_execution_effects():
            report = graph_mod.check(graph, catalog)
            xml = render.render_launch(graph, catalog, report)
        self.assertIn('name="target" value="127.0.0.1:5026"', xml)
        self.assertIn('name="bind" value="127.0.0.1:0"', xml)

    def test_all_hot_swap_paths_refuse_forged_record_before_stop_or_callbacks(self):
        plan, catalog = plan_for(GRAPHS / 'graph_2d_sim.yaml')
        variant = copy.deepcopy(catalog['components']['nav.fw.map2d'])
        variant['id'] = 'test.map_variant'
        catalog['components'][variant['id']] = variant
        record, new_plan = hotswap.prepare(plan, catalog, 'map', variant['id'])
        assembly = runtime.Assembly(plan, catalog, command_factory=Mock())
        assembly.stop = Mock(side_effect=AssertionError('old stop attempted'))
        callback = Mock(side_effect=AssertionError('callback attempted'))
        with no_execution_effects():
            hotswap._check_apply(assembly, catalog, record, new_plan)
        record['new_component'] = 'nav.fw.robot'
        for apply in (hotswap.apply, hotswap.apply_overlap, hotswap.apply_instance):
            self.rejected('E_SWAP_RECORD', lambda: apply(assembly, catalog, record, new_plan))
        self.rejected('E_SWAP_RECORD', lambda: hotswap.apply_instance(
            assembly, catalog, record, new_plan, pre_stop=callback))
        assembly.stop.assert_not_called(); assembly.command_factory.assert_not_called(); callback.assert_not_called()

    def test_hot_swap_cannot_change_mode_or_robot_binding(self):
        plan, catalog = plan_for(GRAPHS / 'graph_2d_sim.yaml')
        assembly = runtime.Assembly(plan, catalog, command_factory=Mock())
        assembly.stop = Mock()
        record = {'schema_version': 1, 'task_id': 'x', 'instance_id': 'map',
                  'old_component': 'nav.fw.map2d', 'new_component': 'nav.fw.map2d',
                  'state': {}, 'epoch': 0, 'preconditions': {}, 'postconditions': {}}
        changed = copy.deepcopy(plan); changed['robot_id'] = 'other_robot'
        changed['execution_sha256'] = execution.plan_binding(changed)
        for apply in (hotswap.apply, hotswap.apply_overlap, hotswap.apply_instance):
            self.rejected('E_EXEC_ROBOT', lambda: apply(assembly, catalog, record, changed))
        assembly.stop.assert_not_called(); assembly.command_factory.assert_not_called()

    def test_selector_export_keeps_identity_and_rejects_real_variant(self):
        catalog = config.load_components(MANIFESTS)
        graph = config.load_graph(GRAPHS / 'graph_2d_sim.yaml')
        with no_execution_effects():
            data = selector.variant_matrix(graph, catalog)
        self.assertEqual(data['execution_mode'], 'simulation')
        robot = next(i for i in data['instances'] if i['id'] == 'robot')
        self.assertFalse(next(v for v in robot['variants'] if v['component'] == 'nav.fw.robot')['ok'])
        self.assertIn('out.robot_id = DATA.robot_id', selector._html(data, str(MANIFESTS), 'x'))

    def test_hardware_plan_cannot_attach_simulation_verification_backend(self):
        plan, catalog = plan_for(ROBOT_GRAPH)
        backends = verification.load_backends(FRAMEWORK / 'fixtures/verification_manifests')
        spec = verification.load_config(FRAMEWORK / 'fixtures/verification_gazebo.yaml')
        packages = __import__('nav_platform.assembly.launch', fromlist=['load_index']).load_index(FRAMEWORK / 'fixtures/package_index.json')
        self.rejected('E_EXEC_MODE', lambda: verification.check(spec, plan, catalog, backends, packages))


if __name__ == '__main__':
    unittest.main()
