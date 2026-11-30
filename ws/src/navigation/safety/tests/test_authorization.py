"""R2-02 授权核心：默认不授权、显式使能、许可时效、代次隔离、急停锁存。"""
import unittest

from safety_core import AuthorizationCore, PreflightFacts, SafetyState
from safety_core.contracts import ContractViolation


GOOD = PreflightFacts(robot_id='lite3-01', capability_version='cap-1',
                      profile_ok=True, calibration_ok=True)


class AuthorizationTest(unittest.TestCase):
    def setUp(self):
        self.core = AuthorizationCore(permit_ttl_s=1.0)

    def _ready(self, now=100.0):
        self.assertTrue(self.core.preflight(GOOD)[0])
        self.assertTrue(self.core.enable()[0])

    def _active(self, now=100.0):
        self._ready(now)
        return self.core.grant(now, ['navigation'], ['planar_twist'], request_seq=1)

    # ---- 启动与前置 -------------------------------------------------
    def test_startup_is_disarmed(self):
        self.assertIs(self.core.state, SafetyState.DISARMED)
        self.assertEqual(self.core.reason, 'startup')
        self.assertIsNone(self.core.permit)

    def test_enable_without_preflight_is_refused(self):
        ok, code = self.core.enable()
        self.assertFalse(ok)
        self.assertEqual(code, 'E_SAFETY_NO_PERMIT')
        self.assertIs(self.core.state, SafetyState.DISARMED)

    def test_incomplete_preflight_is_refused(self):
        facts = PreflightFacts(robot_id='', capability_version='cap-1',
                               profile_ok=True, calibration_ok=True)
        ok, code = self.core.preflight(facts)
        self.assertFalse(ok)
        self.assertEqual(code, 'E_SAFETY_NO_PERMIT')

    def test_preflight_then_enable_reaches_ready(self):
        self._ready()
        self.assertIs(self.core.state, SafetyState.READY)
        self.assertIsNone(self.core.permit)

    # ---- 许可 -------------------------------------------------------
    def test_grant_in_ready_activates(self):
        permit = self._active()
        self.assertIs(self.core.state, SafetyState.ACTIVE)
        self.assertEqual(permit.execution_generation, self.core.generation)
        self.assertEqual(permit.max_linear_mps, 0.5)
        self.assertEqual(permit.max_angular_rps, 1.0)
        self.assertTrue(permit.fresh(100.5))
        self.assertFalse(permit.fresh(101.5))

    def test_grant_before_enable_is_refused(self):
        self.core.preflight(GOOD)
        with self.assertRaises(ContractViolation) as ctx:
            self.core.grant(100.0, ['navigation'], ['planar_twist'], request_seq=1)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_NO_PERMIT')

    def test_grant_rejects_widened_linear(self):
        self._ready()
        with self.assertRaises(ContractViolation) as ctx:
            self.core.grant(100.0, ['navigation'], ['planar_twist'], max_linear_mps=0.6,
                            request_seq=1)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_LIMIT_WIDEN')

    def test_grant_rejects_widened_angular(self):
        self._ready()
        with self.assertRaises(ContractViolation) as ctx:
            self.core.grant(100.0, ['navigation'], ['planar_twist'], max_angular_rps=1.2,
                            request_seq=1)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_LIMIT_WIDEN')

    def test_grant_rejects_empty_scope(self):
        self._ready()
        with self.assertRaises(ContractViolation) as ctx:
            self.core.grant(100.0, [], ['planar_twist'], request_seq=1)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_NO_PERMIT')

    def test_grant_rejects_nonpositive_ttl(self):
        self._ready()
        with self.assertRaises(ContractViolation) as ctx:
            self.core.grant(100.0, ['navigation'], ['planar_twist'], ttl_s=0.0, request_seq=1)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_PERMIT_WINDOW')

    def test_permit_ids_are_unique(self):
        first = self._active()
        second = self.core.grant(100.2, ['navigation'], ['planar_twist'], request_seq=2)
        self.assertNotEqual(first.permit_id, second.permit_id)

    # ---- 齐备性 -----------------------------------------------------
    def test_check_allows_registered_source(self):
        self._active()
        allowed, code = self.core.check(100.5, 'navigation', 'planar_twist', self.core.generation)
        self.assertTrue(allowed)
        self.assertEqual(code, 'ok')

    def test_check_rejects_wrong_generation(self):
        self._active()
        allowed, code = self.core.check(100.5, 'navigation', 'planar_twist', 999)
        self.assertFalse(allowed)
        self.assertEqual(code, 'E_SAFETY_GEN_MISMATCH')

    def test_check_rejects_unlisted_source(self):
        self._active()
        allowed, code = self.core.check(100.5, 'teleop_app', 'planar_twist', self.core.generation)
        self.assertFalse(allowed)
        self.assertEqual(code, 'E_SAFETY_SOURCE_UNKNOWN')

    def test_check_rejects_unlisted_capability(self):
        self._active()
        allowed, code = self.core.check(100.5, 'navigation', 'flight', self.core.generation)
        self.assertFalse(allowed)
        self.assertEqual(code, 'E_SAFETY_SOURCE_UNKNOWN')

    def test_expired_permit_revokes_on_tick(self):
        self._active()
        ok, code = self.core.tick(101.5)
        self.assertFalse(ok)
        self.assertEqual(code, 'E_SAFETY_PERMIT_EXPIRED')
        self.assertIs(self.core.state, SafetyState.HOLD)
        self.assertIsNone(self.core.permit)

    def test_check_after_expiry_is_refused(self):
        self._active()
        allowed, code = self.core.check(101.5, 'navigation', 'planar_twist', self.core.generation)
        self.assertFalse(allowed)
        self.assertEqual(code, 'E_SAFETY_PERMIT_EXPIRED')

    def test_tick_without_permit_is_refused(self):
        ok, code = self.core.tick(100.0)
        self.assertFalse(ok)
        self.assertEqual(code, 'E_SAFETY_NO_PERMIT')

    # ---- 撤销、代次、急停 -------------------------------------------
    def test_revoke_moves_to_hold(self):
        self._active()
        self.core.revoke('E_SAFETY_WATCHDOG')
        self.assertIs(self.core.state, SafetyState.HOLD)
        self.assertIsNone(self.core.permit)
        self.assertEqual(self.core.reason, 'E_SAFETY_WATCHDOG')

    def test_new_execution_bumps_generation_and_drops_permit(self):
        old = self._active()
        generation = self.core.begin_execution()
        self.assertEqual(generation, old.execution_generation + 1)
        self.assertIsNone(self.core.permit)
        allowed, code = self.core.check(100.5, 'navigation', 'planar_twist',
                                        old.execution_generation)
        self.assertFalse(allowed)
        self.assertEqual(code, 'E_SAFETY_NO_PERMIT')

    def test_estop_latches_and_blocks_grant(self):
        self._active()
        self.core.estop('operator')
        self.assertIs(self.core.state, SafetyState.ESTOP)
        with self.assertRaises(ContractViolation) as ctx:
            self.core.grant(100.5, ['navigation'], ['planar_twist'], request_seq=1)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_ESTOP_LATCHED')

    def test_reset_estop_returns_to_disarmed_with_new_generation(self):
        self._active()
        before = self.core.generation
        self.core.estop('operator')
        generation = self.core.reset_estop()
        self.assertIs(self.core.state, SafetyState.DISARMED)
        self.assertEqual(generation, before + 1)
        ok, code = self.core.enable()
        self.assertTrue(ok, code)

    def test_reset_estop_requires_latch(self):
        with self.assertRaises(ContractViolation) as ctx:
            self.core.reset_estop()
        self.assertEqual(ctx.exception.code, 'E_SAFETY_RESET')

    def test_fault_blocks_grant(self):
        self._active()
        self.core.fault('E_SAFETY_WATCHDOG')
        with self.assertRaises(ContractViolation):
            self.core.grant(100.5, ['navigation'], ['planar_twist'], request_seq=1)

    # ---- 健康恢复 ---------------------------------------------------
    def test_health_restored_does_not_revive_hold(self):
        self._active()
        self.core.revoke('E_SAFETY_HEALTH_UNKNOWN')
        ok, code = self.core.health_restored(100.6)
        self.assertFalse(ok)
        self.assertEqual(code, 'E_SAFETY_NO_PERMIT')
        self.assertIs(self.core.state, SafetyState.HOLD)

    def test_health_restored_reports_existing_permit_only(self):
        self._active()
        ok, code = self.core.health_restored(100.6)
        self.assertTrue(ok, code)
        self.assertIs(self.core.permit, self.core.permit)

    def test_health_restored_after_expiry_is_refused(self):
        self._active()
        ok, code = self.core.health_restored(101.5)
        self.assertFalse(ok)
        self.assertEqual(code, 'E_SAFETY_PERMIT_EXPIRED')
        self.assertIs(self.core.state, SafetyState.HOLD)

    # ---- 其它 -------------------------------------------------------
    def test_disable_clears_permit(self):
        self._active()
        self.core.disable()
        self.assertIs(self.core.state, SafetyState.DISARMED)
        self.assertIsNone(self.core.permit)

    def test_snapshot_shape(self):
        self._active()
        snap = self.core.snapshot()
        self.assertEqual(snap['state'], 'ACTIVE')
        self.assertEqual(snap['generation'], self.core.generation)
        self.assertIn('permit_id', snap['permit'])

    # ---- 复核整改回归（2026-11-30 B-1/B-2）--------------------------
    def test_preflight_failure_cannot_clear_estop(self):
        self._active()
        self.core.estop('operator')
        bad = PreflightFacts('', '', False, False)
        ok, code = self.core.preflight(bad)
        self.assertFalse(ok)
        self.assertEqual(code, 'E_SAFETY_ESTOP_LATCHED')
        self.assertIs(self.core.state, SafetyState.ESTOP)

    def test_preflight_success_cannot_clear_estop(self):
        self._active()
        self.core.estop('operator')
        ok, code = self.core.preflight(GOOD)
        self.assertFalse(ok)
        self.assertEqual(code, 'E_SAFETY_ESTOP_LATCHED')
        self.assertIs(self.core.state, SafetyState.ESTOP)
        with self.assertRaises(ContractViolation) as ctx:
            self.core.grant(100.5, ['navigation'], ['planar_twist'], request_seq=1)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_ESTOP_LATCHED')

    def test_disable_cannot_clear_estop(self):
        self._active()
        self.core.estop('operator')
        ok, code = self.core.disable('op')
        self.assertFalse(ok)
        self.assertEqual(code, 'E_SAFETY_ESTOP_LATCHED')
        self.assertIs(self.core.state, SafetyState.ESTOP)

    def test_estop_then_recover_requires_new_generation(self):
        old = self._active()
        self.core.estop('operator')
        self.core.reset_estop()
        self.core.preflight(GOOD)
        self.core.enable()
        permit = self.core.grant(100.5, ['navigation'], ['planar_twist'], request_seq=1)
        self.assertGreater(permit.execution_generation, old.execution_generation)

    def test_enable_during_active_is_refused(self):
        self._active()
        before = self.core.permit
        ok, code = self.core.enable()
        self.assertFalse(ok)
        self.assertEqual(code, 'E_SAFETY_NO_PERMIT')
        self.assertIs(self.core.permit, before)
        self.assertIs(self.core.state, SafetyState.ACTIVE)

    def test_revoke_bumps_generation_once(self):
        self._active()
        generation = self.core.generation
        self.core.revoke('E_SAFETY_WATCHDOG')
        self.assertEqual(self.core.generation, generation + 1)
        # 再次 revoke（无许可可撤）不再推高代次
        self.core.revoke('E_SAFETY_WATCHDOG')
        self.assertEqual(self.core.generation, generation + 1)

    def test_preflight_failure_clears_permit(self):
        self._active()
        self.core.preflight(PreflightFacts('', '', False, False))
        self.assertIsNone(self.core.permit)
        self.assertIs(self.core.state, SafetyState.DISARMED)

    def test_preflight_failure_bumps_generation(self):
        # M-1（P2 复核）：前置失效后旧候选不得在前置恢复后复活
        self._active()
        generation = self.core.generation
        self.core.preflight(PreflightFacts('', '', False, False))
        self.assertEqual(self.core.generation, generation + 1)

    def test_disable_bumps_generation(self):
        self._active()
        generation = self.core.generation
        self.core.disable('maintenance')
        self.assertEqual(self.core.generation, generation + 1)
        self.assertIs(self.core.state, SafetyState.DISARMED)

    def test_begin_execution_refused_in_fault(self):
        self._active()
        self.core.fault('E_SAFETY_WATCHDOG')
        with self.assertRaises(ContractViolation):
            self.core.begin_execution()

    def test_reset_fault_returns_to_disarmed(self):
        self._active()
        generation = self.core.generation
        self.core.fault('E_SAFETY_WATCHDOG')
        new_generation = self.core.reset_fault()
        self.assertIs(self.core.state, SafetyState.DISARMED)
        # fault 本身已换代，复位再换一次；只要严格递增即可
        self.assertGreater(new_generation, generation + 1)
        self.assertTrue(self.core.enable()[0])

    # ---- 正式 L1 B1 回归 -------------------------------------------
    def test_revoke_cannot_clear_fault(self):
        self._active()
        self.core.fault('E_SAFETY_WATCHDOG')
        self.core.revoke('E_SAFETY_STOP')
        self.assertIs(self.core.state, SafetyState.FAULT)

    def test_fault_bumps_generation(self):
        self._active()
        before = self.core.generation
        self.core.fault('E_SAFETY_WATCHDOG')
        self.assertGreater(self.core.generation, before)

    def test_fault_then_reset_rejects_old_generation_candidates(self):
        old = self._active()
        self.core.fault('E_SAFETY_WATCHDOG')
        generation = self.core.reset_fault()
        self.assertIs(self.core.state, SafetyState.DISARMED)
        self.assertGreater(generation, old.execution_generation)
        self.core.preflight(GOOD)
        self.core.enable()
        permit = self.core.grant(100.5, ['navigation'], ['planar_twist'], request_seq=1)
        self.assertGreater(permit.execution_generation, old.execution_generation)

    def test_reset_estop_always_bumps(self):
        self._active()
        before = self.core.generation
        self.core.estop('operator')
        self.assertGreater(self.core.reset_estop(), before)

    # ---- 正式 L1 B2/B4 回归 -----------------------------------------
    def test_permit_request_seq_must_increase(self):
        self._ready()
        self.core.grant(100.0, ['navigation'], ['planar_twist'], request_seq=5)
        with self.assertRaises(ContractViolation) as ctx:
            self.core.grant(100.2, ['navigation'], ['planar_twist'], request_seq=5)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_SEQ_REPLAY')
        self.assertTrue(self.core.grant(100.4, ['navigation'], ['planar_twist'], request_seq=6))

    def test_replayed_request_does_not_extend_expiry(self):
        self._ready()
        first = self.core.grant(100.0, ['navigation'], ['planar_twist'], request_seq=1)
        with self.assertRaises(ContractViolation):
            self.core.grant(100.9, ['navigation'], ['planar_twist'], request_seq=1)
        self.assertEqual(self.core.permit.expires_wall, first.expires_wall)

    def test_infinite_ttl_rejected(self):
        with self.assertRaises(ValueError):
            AuthorizationCore(permit_ttl_s=float('inf'))

    def test_nan_ttl_rejected(self):
        with self.assertRaises(ValueError):
            AuthorizationCore(permit_ttl_s=float('nan'))

    def test_ttl_above_frozen_max_rejected(self):
        with self.assertRaises(ValueError):
            AuthorizationCore(permit_ttl_s=1.5)

    def test_grant_ttl_above_max_rejected(self):
        self._ready()
        with self.assertRaises(ContractViolation) as ctx:
            self.core.grant(100.0, ['navigation'], ['planar_twist'], ttl_s=2.0, request_seq=1)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_PERMIT_WINDOW')

    def test_reset_fault_requires_fault(self):
        with self.assertRaises(ContractViolation) as ctx:
            self.core.reset_fault()
        self.assertEqual(ctx.exception.code, 'E_SAFETY_RESET')

    # ---- 定向 L1 复审残余回归 ---------------------------------------
    def test_fault_cannot_clear_estop(self):
        self._active()
        self.core.estop('operator')
        generation = self.core.generation
        self.core.fault('E_SAFETY_TICK_FAULT')
        self.assertIs(self.core.state, SafetyState.ESTOP)
        self.assertEqual(self.core.generation, generation)
        with self.assertRaises(ContractViolation) as ctx:
            self.core.reset_fault()
        self.assertEqual(ctx.exception.code, 'E_SAFETY_RESET')
        self.assertIs(self.core.state, SafetyState.ESTOP)

    def test_grant_requires_explicit_request_seq(self):
        self._ready()
        with self.assertRaises(TypeError):
            self.core.grant(100.0, ['navigation'], ['planar_twist'])
        self.assertIsNone(self.core.permit)
        self.assertIs(self.core.state, SafetyState.READY)

    def test_request_seq_restarts_with_new_generation(self):
        first = self._active()
        self.core.revoke('E_SAFETY_STOP')
        self.core.preflight(GOOD)
        self.core.enable()
        second = self.core.grant(100.4, ['navigation'], ['planar_twist'], request_seq=1)
        self.assertGreater(second.execution_generation, first.execution_generation)


if __name__ == '__main__':
    unittest.main()
