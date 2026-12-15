"""V8-X3 hot swap: compatibility gate and stop-before-start apply."""
import sys as _sys
from pathlib import Path as _Path

_BASE = _Path(__file__).resolve().parent.parent
for _entry in ('', 'nodes', 'tools', 'smokes'):
    _sys.path.insert(0, str(_BASE / _entry) if _entry else str(_BASE))
import copy
import json
import sys
import tempfile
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
from nav_platform.runtime import hotswap  # noqa: E402
from nav_platform.assembly import render  # noqa: E402
from nav_platform.runtime import runtime  # noqa: E402

MANIFESTS = FRAMEWORK / 'fixtures' / 'manifests'
G2D = FRAMEWORK / 'fixtures' / 'graphs' / 'graph_2d_sim.yaml'
GSEMANTIC = FRAMEWORK / 'fixtures' / 'graphs' / 'graph_semantic.yaml'
PY = sys.executable
SLEEPER = "import time; print('READY', flush=True); time.sleep(3600)"


def plan_for(path=G2D):
    catalog = config.load_components(MANIFESTS)
    graph = config.load_graph(path)
    if 'robot' in graph['instances']:
        # Two explicitly simulated adapters for the same test robot family.
        adapter = copy.deepcopy(catalog['components']['nav.fw.robot_test_b'])
        adapter['id'] = 'nav.test.robot_a'
        adapter['launch']['type'] = 'robot_test_a'
        catalog['components'][adapter['id']] = adapter
        graph['instances']['robot']['component'] = adapter['id']
    report = graph_mod.check(graph, catalog)
    return render.render_plan(graph, catalog, report), catalog


def fake(_instance, _component):
    return [PY, '-c', SLEEPER], 'READY'


class HotSwapTests(unittest.TestCase):
    def test_prepare_compatible_robot_swap(self):
        plan, catalog = plan_for()
        record, new_plan = hotswap.prepare(plan, catalog, 'robot', 'nav.fw.robot_test_b',
                                           {'task': 'nav', 'progress': 3}, epoch=2)
        self.assertEqual(record['old_component'], 'nav.test.robot_a')
        self.assertEqual(record['new_component'], 'nav.fw.robot_test_b')
        self.assertEqual(record['state'], {'task': 'nav', 'progress': 3})
        self.assertTrue(record['preconditions']['no_command_overlap'])
        self.assertNotEqual(new_plan['digest'], plan['digest'])
        robot = next(item for item in new_plan['instances'] if item['id'] == 'robot')
        self.assertEqual(robot['component'], 'nav.fw.robot_test_b')
        self.assertEqual(robot['launch']['type'], 'robot_test_b')

    def test_incompatible_ports_are_rejected(self):
        plan, catalog = plan_for()
        with self.assertRaises(config.FrameworkError) as caught:
            hotswap.prepare(plan, catalog, 'local', 'nav.fw.local3d')
        self.assertEqual(caught.exception.code, 'E_SWAP_PORTS')

    def test_unknown_instance_and_component(self):
        plan, catalog = plan_for()
        with self.assertRaises(config.FrameworkError) as caught:
            hotswap.prepare(plan, catalog, 'missing', 'nav.fw.robot_test_b')
        self.assertEqual(caught.exception.code, 'E_SWAP_INSTANCE')
        with self.assertRaises(config.FrameworkError) as caught:
            hotswap.prepare(plan, catalog, 'robot', 'nav.fw.missing')
        self.assertEqual(caught.exception.code, 'E_SWAP_COMPONENT')

    def test_instance_swap_callbacks_wrap_handoff(self):
        plan, catalog = plan_for()
        record, new_plan = hotswap.prepare(plan, catalog, 'robot',
                                           'nav.fw.robot_test_b',
                                           {'task': 'nav'})
        events = []
        assembly = runtime.Assembly(plan, catalog, command_factory=fake,
                                    ready_timeout=10)
        assembly.start()
        self.addCleanup(assembly.stop)
        record, runner = hotswap.apply_instance(
            assembly, catalog, record, new_plan, ready_timeout=10,
            pre_stop=lambda: events.append('pre'),
            post_start=lambda: events.append('post'))
        self.assertEqual(events, ['pre', 'post'])
        self.assertTrue(record['postconditions']['new_ready'])
        self.assertTrue(runner.is_alive())

    def test_prepare_params_override_is_applied(self):
        plan, catalog = plan_for(GSEMANTIC)
        _record, new_plan = hotswap.prepare(
            plan, catalog, 'sem', 'nav.fw.semantic_provider',
            params={'semantic_files': '/tmp/sem_b.json', 'keep_alive_s': 9})
        sem = new_plan['instances'][0]
        self.assertEqual(sem['params']['semantic_files'], '/tmp/sem_b.json')
        self.assertEqual(sem['params']['keep_alive_s'], 9)

    def test_overlap_starts_replacement_before_stopping_old(self):
        plan, catalog = plan_for(GSEMANTIC)
        record, new_plan = hotswap.prepare(
            plan, catalog, 'sem', 'nav.fw.semantic_provider',
            params={'semantic_files': '/tmp/sem_b.json', 'keep_alive_s': 30})
        assembly = runtime.Assembly(plan, catalog, command_factory=fake,
                                    ready_timeout=10)
        assembly.start()
        self.addCleanup(assembly.stop)
        old_runner = assembly.runners['sem']
        record, new_runner = hotswap.apply_overlap(
            assembly, catalog, record, new_plan, ready_timeout=10)
        self.assertTrue(record['preconditions']['new_ready_before_stop'])
        self.assertTrue(record['postconditions']['overlap'])
        self.assertTrue(old_runner.is_stopped())
        self.assertIsNot(new_runner, old_runner)
        self.assertTrue(new_runner.is_alive())
        self.assertEqual(
            next(item for item in assembly.plan['instances']
                 if item['id'] == 'sem')['params']['semantic_files'],
            '/tmp/sem_b.json')
        self.assertTrue(new_plan['instances'][0]['runtime_name'].startswith('sem_swap'))

    def test_overlap_rejects_command_owner_and_keeps_old_on_ready_failure(self):
        plan, catalog = plan_for()
        record, _new_plan = hotswap.prepare(plan, catalog, 'mux', 'nav.fw.mux')
        assembly = runtime.Assembly(plan, catalog, command_factory=fake,
                                    ready_timeout=10)
        assembly.start()
        self.addCleanup(assembly.stop)
        with self.assertRaises(config.FrameworkError) as caught:
            hotswap.apply_overlap(assembly, catalog, record, plan)
        self.assertEqual(caught.exception.code, 'E_SWAP_OVERLAP')

        sem_plan, sem_catalog = plan_for(GSEMANTIC)
        record, new_plan = hotswap.prepare(
            sem_plan, sem_catalog, 'sem', 'nav.fw.semantic_provider',
            params={'semantic_files': '/tmp/sem_b.json', 'keep_alive_s': 30})
        calls = {'count': 0}

        def flaky(instance, component):
            calls['count'] += 1
            if calls['count'] == 1:
                return [PY, '-c', SLEEPER], 'READY'
            return [PY, '-c', 'import sys; sys.exit(3)'], 'READY'

        assembly = runtime.Assembly(sem_plan, sem_catalog, command_factory=flaky,
                                    ready_timeout=2)
        assembly.start()
        self.addCleanup(assembly.stop)
        old_runner = assembly.runners['sem']
        with self.assertRaises(config.FrameworkError) as caught:
            hotswap.apply_overlap(assembly, sem_catalog, record, new_plan,
                                  ready_timeout=2)
        self.assertEqual(caught.exception.code, 'E_SWAP_START')
        self.assertTrue(old_runner.is_alive())
        self.assertIs(assembly.runners['sem'], old_runner)

    def test_record_validation(self):
        plan, catalog = plan_for()
        record, _ = hotswap.prepare(plan, catalog, 'robot', 'nav.fw.robot_test_b')
        broken = dict(record)
        broken['epoch'] = -1
        with self.assertRaises(config.FrameworkError):
            hotswap.validate_record(broken)
        broken = dict(record)
        broken['state'] = {'bad': object()}
        with self.assertRaises(config.FrameworkError):
            hotswap.validate_record(broken)

    def test_instance_swap_keeps_other_instances_alive(self):
        plan, catalog = plan_for()
        record, new_plan = hotswap.prepare(plan, catalog, 'robot', 'nav.fw.robot_test_b',
                                           {'task': 'nav'})
        assembly = runtime.Assembly(plan, catalog, command_factory=fake, ready_timeout=10)
        assembly.start()
        self.addCleanup(assembly.stop)
        old_robot = assembly.runners['robot'].proc.pid
        others = {key: runner.proc.pid for key, runner in assembly.runners.items()
                  if key != 'robot'}
        record, runner = hotswap.apply_instance(assembly, catalog, record, new_plan,
                                                ready_timeout=10)
        self.assertEqual(record['epoch'], 1)
        self.assertTrue(record['preconditions']['target_stopped'])
        self.assertTrue(record['postconditions']['new_ready'])
        self.assertFalse(record['postconditions']['rolled_back'])
        self.assertNotEqual(runner.proc.pid, old_robot)
        self.assertTrue(runner.is_alive())
        self.assertTrue(all(assembly.runners[key].proc.pid == pid
                            for key, pid in others.items()))
        self.assertTrue(all(assembly.runners[key].is_alive() for key in others))
        self.assertEqual(assembly.task.state.value, 'running')

    def test_instance_swap_hands_state_file_to_new_component(self):
        plan, catalog = plan_for()
        state = {'task': 'nav', 'progress': 7}
        record, new_plan = hotswap.prepare(plan, catalog, 'robot', 'nav.fw.robot_test_b',
                                           state)
        assembly = runtime.Assembly(plan, catalog, command_factory=fake, ready_timeout=10)
        assembly.start()
        self.addCleanup(assembly.stop)
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / 'state.json'

            def handoff(instance, component):
                if component['id'] == 'nav.fw.robot_test_b':
                    code = ("import os,time;open(%r,'w').write("
                            "os.environ.get('V8_HOT_SWAP_STATE',''));"
                            "print('READY',flush=True);time.sleep(3600)" % str(target))
                    return [PY, '-c', code], 'READY'
                return [PY, '-c', SLEEPER], 'READY'

            assembly.command_factory = handoff
            record, runner = hotswap.apply_instance(assembly, catalog, record, new_plan,
                                                    ready_timeout=10)
            handed = target.read_text(encoding='utf-8')
            self.assertEqual(json.loads(Path(handed).read_text(encoding='utf-8')), state)
            self.assertEqual(runner.env['V8_HOT_SWAP_INSTANCE'], 'robot')
            self.assertEqual(runner.env['V8_HOT_SWAP_EPOCH'], '1')

    def test_instance_swap_rolls_back_on_start_failure(self):
        plan, catalog = plan_for()
        record, new_plan = hotswap.prepare(plan, catalog, 'robot', 'nav.fw.robot_test_b')
        assembly = runtime.Assembly(plan, catalog, command_factory=fake, ready_timeout=10)
        assembly.start()
        self.addCleanup(assembly.stop)
        old_pid = assembly.runners['robot'].proc.pid

        def bad_new(instance, component):
            if component['id'] == 'nav.fw.robot_test_b':
                return ['/nonexistent/v8-hotswap-new'], 'READY'
            return [PY, '-c', SLEEPER], 'READY'

        assembly.command_factory = bad_new
        with self.assertRaises(config.FrameworkError) as caught:
            hotswap.apply_instance(assembly, catalog, record, new_plan, ready_timeout=2)
        self.assertEqual(caught.exception.code, 'E_SWAP_START')
        self.assertTrue(record['postconditions']['rolled_back'])
        self.assertTrue(assembly.runners['robot'].is_alive())
        self.assertNotEqual(assembly.runners['robot'].proc.pid, old_pid)
        self.assertEqual(assembly.task.state.value, 'running')

    def test_apply_stops_old_before_new_starts(self):
        plan, catalog = plan_for()
        record, new_plan = hotswap.prepare(plan, catalog, 'robot', 'nav.fw.robot_test_b',
                                           {'task': 'nav'})
        old = runtime.Assembly(plan, catalog, command_factory=fake, ready_timeout=10)
        old.start()
        old_runners = list(old.runners.values())
        self.assertTrue(old.ready())
        record, new = hotswap.apply(old, catalog, record, new_plan, ready_timeout=10)
        self.addCleanup(new.stop)
        self.assertTrue(record['preconditions']['assembly_stopped'])
        self.assertTrue(record['postconditions']['new_ready'])
        self.assertEqual(record['epoch'], 1)
        self.assertTrue(all(not runner.is_alive() for runner in old_runners))
        self.assertTrue(new.ready())
        self.assertEqual(new.runners['robot'].spec.roles, ['robot_adapter'])
        self.assertFalse(old.started)


if __name__ == '__main__':
    unittest.main()
