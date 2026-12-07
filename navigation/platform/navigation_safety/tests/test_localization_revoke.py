"""定位异常独立撤权与恢复边界（v9.1 R2-03）。

要证明的不是"Safety 能停"，而是三条更细的：
1. 定位健康事实一旦不成立，授权核心**自己**撤权（不经 BT 取消、不经 StopRequest）；
2. 定位恢复**不自动**恢复运动许可：必须显式 enable + 新许可 + 新代次；
3. 撤权换代后，旧代次候选与迟到样本被拒，不会把旧任务"复活"。
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from safety_core import contracts  # noqa: E402
from safety_core.arbiter import Arbiter, SourceSpec  # noqa: E402
from safety_core.authorization import AuthorizationCore, PreflightFacts, SafetyState  # noqa: E402
from safety_core.guards import localization_motion_ok, require_healthy  # noqa: E402
from safety_core.watchdog import HealthRegistry  # noqa: E402

HEALTH_TTL = 0.3


def health(state, at, reasons=(), source='localization'):
    return contracts.Health(source_id=source, state=state, observed_wall=at,
                            ttl_s=HEALTH_TTL, reasons=tuple(reasons))


def motion_request(seq, generation, x=0.2):
    return contracts.MotionRequest(
        identity=contracts.Identity(request_id='r%d' % seq, execution_generation=generation,
                                    sender='/test'),
        robot_id='lite3-01', capability_version='cap-1', source_id='navigation',
        seq=seq, frame='base_link', kind='twist',
        twist=contracts.Twist(x, 0.0, 0.0, 0.0), source_stamp=1.0,
        ttl_s=0.5, stop_capability='service_stop')


class Rig:
    """最小授权链：预检 → enable → 许可 → 候选 → 选择。"""

    def __init__(self):
        self.core = AuthorizationCore(permit_ttl_s=0.9)
        self.core.preflight(PreflightFacts('lite3-01', 'cap-1', True, True))
        ok, code = self.core.enable()
        assert ok, code
        self.health = HealthRegistry()
        self.arbiter = Arbiter([SourceSpec('navigation', 5)])
        self.seq = 0

    def grant(self, now):
        self.core.begin_execution()
        self.core.grant(now, ['navigation'], ['planar_twist'],
                        max_linear_mps=0.5, max_angular_rps=1.0, request_seq=1)

    def step(self, now, require=('localization',)):
        """复刻 safety_core_node._tick_once 的健康门与撤权顺序。

        与节点一致：**只在 ACTIVE 时**因健康事实撤权（非执行态没有可撤的许可，
        且启动期定位未发首包不该把 READY 打成 HOLD）。
        """
        healthy, code, _ = require_healthy(self.health, require, now)
        if not healthy:
            if self.core.state is SafetyState.ACTIVE:
                self.core.revoke('E_SAFETY_HEALTH_UNKNOWN')
            return False, code
        return self.core.tick(now)

    def permit_allowed(self, now, require=('localization',)):
        """复刻 on_permit_request 的健康前置：不健康时许可申请被拒。"""
        ok, code, _ = require_healthy(self.health, require, now)
        if not ok:
            return False, code
        self.grant(now)
        return True, 'ok'


class IndependentRevokeTest(unittest.TestCase):
    def test_healthy_localization_allows_motion(self):
        rig = Rig()
        now = 100.0
        rig.health.update(health('healthy', now))
        ok, code, problems = require_healthy(rig.health, ['localization'], now)
        self.assertTrue(ok, (code, problems))
        rig.grant(now)
        candidate = rig.arbiter.submit(motion_request(1, rig.core.generation), now,
                                       expected_generation=rig.core.generation)
        self.assertEqual(candidate.source_id, 'navigation')
        selection = rig.arbiter.select(now + 0.01, ['navigation'], rig.core.generation)
        self.assertTrue(selection.allowed)
        self.assertFalse(selection.zero)

    def test_stale_localization_revokes_without_any_stop_request(self):
        """撤权入口只有健康事实一条：本用例全程不发 StopRequest / 取消。"""
        rig = Rig()
        now = 100.0
        rig.health.update(health('healthy', now))
        rig.grant(now)
        generation = rig.core.generation
        rig.health.update(health('unhealthy', now + 0.1, reasons=('E_LOC_STALE',)))
        valid, code = rig.step(now + 0.2)
        self.assertFalse(valid)
        self.assertEqual(code, 'E_SAFETY_HEALTH_UNKNOWN')
        self.assertIs(rig.core.state, SafetyState.HOLD)
        self.assertGreater(rig.core.generation, generation,
                           '撤权必须换代，否则旧候选能在同代被重新授权')

    def test_recovered_localization_does_not_restore_motion(self):
        rig = Rig()
        now = 100.0
        rig.health.update(health('unhealthy', now, reasons=('E_LOC_STALE',)))
        rig.grant(now)
        rig.step(now + 0.1)
        self.assertIs(rig.core.state, SafetyState.HOLD)
        # 定位恢复：事实重新 healthy，但许可不得随之自动恢复。
        rig.health.update(health('healthy', now + 0.5))
        ok, _, _ = require_healthy(rig.health, ['localization'], now + 0.6)
        self.assertTrue(ok)
        with self.assertRaises(contracts.ContractViolation) as caught:
            rig.core.grant(now + 0.6, ['navigation'], ['planar_twist'],
                           max_linear_mps=0.5, max_angular_rps=1.0, request_seq=2)
        self.assertIn(caught.exception.code, ('E_SAFETY_STATE', 'E_SAFETY_NOT_READY',
                                              'E_SAFETY_PERMIT_STATE', 'E_SAFETY_NO_PERMIT'))
        self.assertIs(rig.core.state, SafetyState.HOLD)

    def test_explicit_recovery_requires_enable_then_new_permit(self):
        rig = Rig()
        now = 100.0
        rig.health.update(health('unhealthy', now, reasons=('E_LOC_JUMP',)))
        rig.grant(now)
        rig.step(now + 0.1)
        rig.health.update(health('healthy', now + 0.5))
        ok, code = rig.core.enable()
        self.assertTrue(ok, code)
        self.assertIs(rig.core.state, SafetyState.READY)
        rig.grant(now + 0.6)
        self.assertIs(rig.core.state, SafetyState.ACTIVE)

    def test_degraded_localization_is_not_enough(self):
        """degraded 视为不可用：可收紧不放宽。"""
        rig = Rig()
        now = 100.0
        rig.health.update(health('degraded', now, reasons=('E_LOC_RELOCALIZING',)))
        ok, code, problems = require_healthy(rig.health, ['localization'], now)
        self.assertFalse(ok)
        self.assertEqual(code, 'E_SAFETY_HEALTH_UNKNOWN')
        self.assertIn('localization:degraded', problems)

    def test_missing_localization_health_blocks(self):
        rig = Rig()
        now = 100.0
        ok, _, problems = require_healthy(rig.health, ['localization'], now)
        self.assertFalse(ok)
        self.assertIn('localization:unknown', problems)

    def test_expired_health_blocks_even_if_never_unhealthy(self):
        """节点猝死（不再发布）也必须撤权：只靠 TTL，不靠一条"我坏了"的消息。"""
        rig = Rig()
        now = 100.0
        rig.health.update(health('healthy', now))
        self.assertTrue(require_healthy(rig.health, ['localization'], now + 0.1)[0])
        self.assertFalse(require_healthy(rig.health, ['localization'],
                                         now + HEALTH_TTL + 0.1)[0])


class StartupAndPermitGateTest(unittest.TestCase):
    def test_missing_health_at_startup_does_not_lock_the_chain(self):
        """启动期定位还没发首包：保持 READY（可再授权），而不是打成只能显式 enable 的 HOLD。"""
        rig = Rig()
        now = 100.0
        valid, code = rig.step(now)
        self.assertFalse(valid)
        self.assertEqual(code, 'E_SAFETY_HEALTH_UNKNOWN')
        self.assertIs(rig.core.state, SafetyState.READY)
        # 首包到达后同一代内即可申请许可并运动。
        rig.health.update(health('healthy', now + 0.1))
        ok, code = rig.permit_allowed(now + 0.2)
        self.assertTrue(ok, code)
        self.assertIs(rig.core.state, SafetyState.ACTIVE)

    def test_permit_is_refused_while_localization_unhealthy(self):
        rig = Rig()
        now = 100.0
        rig.health.update(health('unhealthy', now, reasons=('E_LOC_STALE',)))
        ok, code = rig.permit_allowed(now + 0.1)
        self.assertFalse(ok)
        self.assertEqual(code, 'E_SAFETY_HEALTH_UNKNOWN')
        self.assertIsNot(rig.core.state, SafetyState.ACTIVE)


class LateMessageTest(unittest.TestCase):
    def test_old_generation_candidate_is_refused(self):
        rig = Rig()
        now = 100.0
        rig.health.update(health('unhealthy', now, reasons=('E_LOC_STALE',)))
        rig.grant(now)
        rig.step(now + 0.1)
        with self.assertRaises(contracts.ContractViolation) as caught:
            rig.arbiter.submit(motion_request(2, rig.core.generation - 1), now + 0.2,
                               expected_generation=rig.core.generation)
        self.assertEqual(caught.exception.code, 'E_SAFETY_GEN_MISMATCH')

    def test_replayed_seq_is_refused(self):
        rig = Rig()
        now = 100.0
        rig.health.update(health('healthy', now))
        rig.grant(now)
        rig.arbiter.submit(motion_request(1, rig.core.generation), now,
                           expected_generation=rig.core.generation)
        with self.assertRaises(contracts.ContractViolation) as caught:
            rig.arbiter.submit(motion_request(1, rig.core.generation), now + 0.1,
                               expected_generation=rig.core.generation)
        self.assertEqual(caught.exception.code, 'E_SAFETY_SEQ_REPLAY')


class GuardHelperTest(unittest.TestCase):
    def test_localization_motion_ok_shape(self):
        now = 50.0
        self.assertEqual(localization_motion_ok(health('healthy', now), now), (True, 'ok'))
        self.assertFalse(localization_motion_ok(None, now)[0])
        stale = health('healthy', now - 1.0)
        self.assertFalse(localization_motion_ok(stale, now)[0])
        degraded = health('degraded', now, reasons=('E_LOC_RELOCALIZING',))
        self.assertFalse(localization_motion_ok(degraded, now)[0])


if __name__ == '__main__':
    unittest.main()
