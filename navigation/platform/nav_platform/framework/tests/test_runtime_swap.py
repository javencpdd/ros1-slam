"""生产换选入口（Assembly.swap）的契约测试。

钉住两条：
  1. 未启动的装配不许换选（E_RUNTIME_NOT_STARTED）；
  2. 启动后的换选必须委托 `swapsequence.guarded_swap`，不得在 Runtime 里
     另写一条跳过撤许可/停稳的路径。
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from pathlib import Path
_PKG_SRC = Path(__file__).resolve().parents[2] / 'src'  # 源码树直跑；安装态由 dist-packages 提供
if _PKG_SRC.is_dir() and str(_PKG_SRC) not in sys.path:
    sys.path.insert(0, str(_PKG_SRC))
from nav_platform.runtime import runtime  # noqa: E402
from nav_platform.orchestration import swapsequence  # noqa: E402


def valid_record():
    return {'schema_version': 1, 'task_id': 'swap', 'instance_id': 'a',
            'old_component': 'old', 'new_component': 'new', 'state': {},
            'epoch': 0, 'preconditions': {}, 'postconditions': {}}


def bare(started):
    assembly = runtime.Assembly.__new__(runtime.Assembly)
    assembly.plan = {'name': 'swap-test'}
    assembly.started = started
    return assembly


class AssemblySwapTests(unittest.TestCase):
    def test_unstarted_assembly_refuses_swap(self):
        with self.assertRaises(runtime.FrameworkError) as ctx:
            bare(False).swap({}, {}, {}, object())
        self.assertEqual(ctx.exception.code, 'E_RUNTIME_NOT_STARTED')

    def test_embedded_safety_refuses_swap(self):
        assembly = bare(True)
        assembly.plan = {'name': 'swap-test', 'instances': [
            {'id': 'safety', 'component': 'nav.fw.safety_core'}]}
        with self.assertRaises(runtime.FrameworkError) as ctx:
            assembly.swap({}, {}, {}, object())
        self.assertEqual(ctx.exception.code, 'E_SWAP_SAFETY_IN_ASSEMBLY')

    def test_started_assembly_delegates_to_guarded_swap(self):
        original = swapsequence.guarded_swap
        seen = {}

        def fake(assembly, catalog, record, new_plan, gate, **kwargs):
            seen.update(assembly=assembly, catalog=catalog, record=record,
                        new_plan=new_plan, gate=gate, kwargs=kwargs)
            return 'swapped'

        swapsequence.guarded_swap = fake
        try:
            assembly = bare(True)
            out = assembly.swap('CAT', 'REC', 'PLAN', 'GATE', ready_timeout=3.0)
        finally:
            swapsequence.guarded_swap = original
        self.assertEqual(out, 'swapped')
        self.assertIs(seen['assembly'], assembly)
        self.assertEqual((seen['catalog'], seen['record'], seen['new_plan'], seen['gate']),
                         ('CAT', 'REC', 'PLAN', 'GATE'))
        self.assertEqual(seen['kwargs'], {'ready_timeout': 3.0})


class HotswapGateTests(unittest.TestCase):
    def test_command_owner_with_gate_goes_through_assembly_swap(self):
        from nav_platform.runtime import hotswap

        class Stub(object):
            def __init__(self):
                self.called = None

            def swap(self, catalog, record, new_plan, gate, **kwargs):
                self.called = (catalog, record, new_plan, gate, kwargs)
                return 'guarded'

        catalog = {'components': {
            'old': {'outputs': [{'command_topic': '/cmd_vel'}]},
            'new': {'outputs': [{'command_topic': '/cmd_vel'}]},
        }}
        record = valid_record()
        assembly = Stub()
        gate = object()
        original = hotswap._check_apply
        hotswap._check_apply = lambda *args: None
        try:
            out = hotswap.apply(assembly, catalog, record, 'PLAN',
                                ready_timeout=7.0, gate=gate)
        finally:
            hotswap._check_apply = original
        self.assertEqual(out, 'guarded')
        self.assertEqual(assembly.called[3], gate)
        self.assertEqual(assembly.called[4], {'ready_timeout': 7.0})

    def test_malformed_record_is_refused_before_keys(self):
        from nav_platform.runtime import hotswap
        catalog = {'components': {
            'old': {'outputs': [{'command_topic': '/cmd_vel'}]},
            'new': {'outputs': [{'command_topic': '/cmd_vel'}]},
        }}
        with self.assertRaises(runtime.FrameworkError) as ctx:
            hotswap.apply(object(), catalog, {}, 'PLAN')
        self.assertEqual(ctx.exception.code, 'E_SWAP_RECORD')

    def test_command_owner_without_gate_is_refused(self):
        from nav_platform.runtime import hotswap
        catalog = {'components': {
            'old': {'outputs': [{'command_topic': '/cmd_vel'}]},
            'new': {'outputs': [{'command_topic': '/cmd_vel'}]},
        }}
        with self.assertRaises(runtime.FrameworkError) as ctx:
            hotswap.apply(object(), catalog, valid_record(), 'PLAN')
        self.assertEqual(ctx.exception.code, 'E_SWAP_NEEDS_GATE')


if __name__ == '__main__':
    unittest.main()
