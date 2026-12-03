"""换选交接顺序的单元测试（R2-05）。

钉住五件事，任何一条退化成"直接 stop 再 start"都会红：
  1. 顺序：撤许可 → 停稳 → 退净 → 新代次 → 重新申请；
  2. 不双源：交接窗口内同时活着的装配数恒为 1（测试自己数，不看实现自述）；
  3. 旧任务不复活：`resumed_tasks` 恒空，且许可只对新代次申请；
  4. 失败可安全回退：起新件/申请许可失败时旧装配被重新拉起；
  5. 代次只增：回滚不让代次回退。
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
from nav_platform.orchestration import swapsequence  # noqa: E402
from pathlib import Path
from nav_platform.assembly.config import FrameworkError  # noqa: E402


class FakeRunner(object):
    def __init__(self):
        self.alive = False

    def is_alive(self):
        return self.alive

    def start(self):
        self.alive = True

    def stop(self):
        self.alive = False


class FakeAssembly(object):
    """最小装配：只实现 swapsequence 用到的接口，并记录"同时活着几个"。"""

    registry = []

    def __init__(self, plan=None, catalog=None, command_factory=None, ready_timeout=10.0,
                 fail_start=False):
        self.plan = plan or {'instances': []}
        self.catalog = catalog
        self.command_factory = command_factory
        self.ready_timeout = ready_timeout
        self.runners = {}
        self.started = False
        self.fail_start = fail_start
        FakeAssembly.registry.append(self)

    def start(self):
        if self.fail_start:
            raise RuntimeError('boom')
        for name in ('a', 'b'):
            runner = self.runners.setdefault(name, FakeRunner())
            runner.start()
        self.started = True
        _note_peak()

    def stop(self):
        for runner in self.runners.values():
            runner.stop()
        self.started = False
        _note_peak()

    def ready(self):
        return self.started and all(r.is_alive() for r in self.runners.values())


_peak = {'alive': 0}


def _note_peak():
    alive = sum(1 for item in FakeAssembly.registry if item.ready())
    _peak['alive'] = max(_peak['alive'], alive)


class FakeGate(swapsequence.SwapGate):
    def __init__(self, stopped=True, fail=None, bump_to=None):
        self._state = ('ACTIVE', 0, 'ACTIVE|gen=0|track:navigation')
        self.calls = []
        self.stopped = stopped
        self.fail = fail or set()
        self.bump_to = bump_to
        self.generation = 0
        self.permits = []

    def state(self):
        return self._state

    def revoke(self, generation):
        self.calls.append(('revoke', generation))
        if 'revoke' in self.fail:
            raise RuntimeError('revoke failed')
        return 'ack-%d' % generation

    def wait_stopped(self, ack, timeout_s):
        self.calls.append(('wait_stopped', ack))
        return self.stopped

    def bump_generation(self):
        self.calls.append(('bump', self.generation))
        if 'bump' in self.fail:
            raise RuntimeError('bump failed')
        self.generation = self.bump_to if self.bump_to is not None else self.generation + 1
        return self.generation

    def request_permit(self, generation):
        self.calls.append(('permit', generation))
        if 'permit' in self.fail:
            raise RuntimeError('permit failed')
        self.permits.append(generation)
        # permit 契约：必须是 dict 且 granted 为 bool；字符串会被 E_SWAP_PERMIT 拒。
        return {'granted': True, 'permit_id': 'permit-%d' % generation,
                'generation': generation}


def record(epoch=0):
    return {'schema_version': 1, 'task_id': 't', 'instance_id': 'a',
            'old_component': 'x', 'new_component': 'y', 'state': {}, 'epoch': epoch,
            'preconditions': {}, 'postconditions': {}}


class GuardedSwapTests(unittest.TestCase):
    def setUp(self):
        FakeAssembly.registry = []
        _peak['alive'] = 0
        self.old = FakeAssembly()
        self.old.start()
        self.gate = FakeGate()

    def test_malformed_permit_is_refused_not_counted_as_granted(self):
        class BadPermit(FakeGate):
            def request_permit(self, generation):
                self.permits.append(generation)
                return 'permit-%d' % generation

        with self.assertRaises(FrameworkError) as ctx:
            swapsequence.guarded_swap(self.old, {}, record(), {'instances': []},
                                      BadPermit(), new_assembly_factory=FakeAssembly)
        self.assertEqual(ctx.exception.code, 'E_SWAP_PERMIT')

    def test_happy_path_order_and_single_writer(self):
        rec, new = swapsequence.guarded_swap(
            self.old, {}, record(), {'instances': []}, self.gate,
            new_assembly_factory=FakeAssembly)
        steps = [step['step'] for step in rec['postconditions']['steps']]
        # precheck 是"起点必须已授权"的前置，不算交接步骤
        self.assertEqual(steps[0], 'precheck')
        self.assertEqual(steps[1:], ['revoke', 'wait_stopped', 'drain', 'bump', 'start', 'permit'])
        self.assertEqual(self.gate.calls[0], ('revoke', 0))
        self.assertEqual(rec['postconditions']['generation'], 1)
        self.assertEqual(rec['epoch'], 1)
        self.assertEqual(rec['postconditions']['resumed_tasks'], [])
        self.assertEqual(self.gate.permits, [1], '许可只能对新代次申请')
        self.assertTrue(new.ready())
        self.assertEqual(_peak['alive'], 1, '交接期间同时活着的装配必须恒为 1')

    def test_non_active_start_is_refused_before_drain(self):
        self.gate._state = ('DISARMED', 0, 'DISARMED|gen=0|hold:E_SAFETY_NO_PERMIT')
        with self.assertRaises(FrameworkError) as ctx:
            swapsequence.guarded_swap(self.old, {}, record(), {'instances': []}, self.gate,
                                      new_assembly_factory=FakeAssembly)
        self.assertEqual(ctx.exception.code, 'E_SWAP_NOT_ACTIVE')
        self.assertTrue(self.old.started, '未授权起点不许把旧装配停掉')

    def test_revoke_failure_leaves_old_running(self):
        self.gate.fail = {'revoke'}
        with self.assertRaises(FrameworkError) as ctx:
            swapsequence.guarded_swap(self.old, {}, record(), {'instances': []}, self.gate,
                                      new_assembly_factory=FakeAssembly)
        self.assertEqual(ctx.exception.code, 'E_SWAP_REVOKE')
        self.assertTrue(self.old.started, '撤许可失败时旧装配必须原样保留')
        self.assertEqual(self.gate.permits, [])

    def test_not_stopped_blocks_drain(self):
        self.gate.stopped = False
        with self.assertRaises(FrameworkError) as ctx:
            swapsequence.guarded_swap(self.old, {}, record(), {'instances': []}, self.gate,
                                      new_assembly_factory=FakeAssembly)
        self.assertEqual(ctx.exception.code, 'E_SWAP_NOT_STOPPED')
        self.assertTrue(self.old.started, 'Safety 没确认停稳就不许往下走')

    def test_start_failure_rolls_back_without_generation_rollback(self):
        with self.assertRaises(FrameworkError) as ctx:
            swapsequence.guarded_swap(
                self.old, {}, record(), {'instances': []}, self.gate,
                new_assembly_factory=lambda: FakeAssembly(fail_start=True))
        self.assertEqual(ctx.exception.code, 'E_SWAP_START')
        post = ctx.exception.detail
        self.assertIn('boom', post)
        self.assertTrue(self.old.started, '起新件失败后旧装配必须被重新拉起')
        self.assertEqual(self.gate.permits, [], '失败路径不许申请许可')

    def test_permit_failure_stops_new_and_restores_old(self):
        self.gate.fail = {'permit'}
        with self.assertRaises(FrameworkError) as ctx:
            swapsequence.guarded_swap(self.old, {}, record(), {'instances': []}, self.gate,
                                      new_assembly_factory=FakeAssembly)
        self.assertEqual(ctx.exception.code, 'E_SWAP_PERMIT')
        self.assertTrue(self.old.started)
        self.assertEqual(_peak['alive'], 1, '许可失败回滚时也不许双开')
        # 代次只增：失败不回退（回退会让旧代次许可重新有效）
        self.assertEqual(self.gate.generation, 1)

    def test_generation_must_move_forward(self):
        self.gate.bump_to = 0
        with self.assertRaises(FrameworkError) as ctx:
            swapsequence.guarded_swap(self.old, {}, record(epoch=0), {'instances': []},
                                      self.gate, new_assembly_factory=FakeAssembly)
        self.assertEqual(ctx.exception.code, 'E_SWAP_GENERATION')


if __name__ == '__main__':
    unittest.main()
