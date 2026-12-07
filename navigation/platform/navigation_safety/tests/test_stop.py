"""R2-02 停止分证：accepted/revoked/suppressed/stopped 不得互相冒充。"""
import unittest

from safety_core.authorization import AuthorizationCore, PreflightFacts, SafetyState
from safety_core.contracts import ContractViolation, StopRequest
from safety_core.stop import StopController


def make_core():
    core = AuthorizationCore()
    core.preflight(PreflightFacts('lite3-01', 'cap-1', True, True))
    core.enable()
    return core


class StopControllerTest(unittest.TestCase):
    def setUp(self):
        self.core = make_core()
        self.core.grant(100.0, ['navigation'], ['planar_twist'], request_seq=1)
        self.stops = StopController(self.core)

    def _request(self, seq=1, generation=None, now=50.0):
        return self.stops.request(StopRequest(seq, 'task', 'cancel', 'bt',
                                              self.core.generation if generation is None else generation),
                                  now=now)

    def test_request_is_only_accepted(self):
        status = self._request()
        self.assertEqual(status.stage, 'accepted')
        self.assertFalse(self.stops.is_stopped(1))
        # 受理不等于撤权：许可仍在
        self.assertIsNotNone(self.core.permit)

    def test_duplicate_stop_seq_rejected(self):
        self._request(1)
        with self.assertRaises(ContractViolation) as ctx:
            self._request(1)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_SEQ_REPLAY')

    def test_foreign_generation_stop_rejected_and_recorded(self):
        with self.assertRaises(ContractViolation) as ctx:
            self._request(5, generation=self.core.generation + 1)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_GEN_MISMATCH')
        self.assertEqual(self.stops.foreign_requests(), ((5, 'cancel'),))
        self.assertIsNotNone(self.core.permit)
        # 被拒的 stop_seq 不占用序号：同号合法请求仍可受理
        self.assertEqual(self._request(5).stage, 'accepted')

    def test_revoke_requires_accepted_stage(self):
        with self.assertRaises(ContractViolation) as ctx:
            self.stops.revoke(9)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_STOP_PENDING')

    def test_revoke_actually_revokes_permit(self):
        self._request()
        status = self.stops.revoke(1)
        self.assertEqual(status.stage, 'revoked')
        self.assertIs(self.core.state, SafetyState.HOLD)
        self.assertIsNone(self.core.permit)
        self.assertFalse(self.stops.is_stopped(1))

    def test_suppress_requires_revoked(self):
        self._request()
        with self.assertRaises(ContractViolation) as ctx:
            self.stops.suppress(1)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_STOP_PENDING')

    def test_confirm_stopped_requires_suppressed(self):
        self._request()
        self.stops.revoke(1)
        with self.assertRaises(ContractViolation) as ctx:
            self.stops.confirm_stopped(1, 'device_reported', 101.0, now=101.0)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_STOP_PENDING')

    def test_confirm_stopped_rejects_na_evidence(self):
        self._request()
        self.stops.revoke(1)
        self.stops.suppress(1)
        with self.assertRaises(ContractViolation) as ctx:
            self.stops.confirm_stopped(1, 'not_applicable', 101.0, now=101.0)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_STOP_EVIDENCE')

    def test_confirm_stopped_with_device_evidence(self):
        self._request()
        self.stops.revoke(1)
        self.stops.suppress(1)
        status = self.stops.confirm_stopped(1, 'device_reported', 101.5, now=101.5)
        self.assertEqual(status.stage, 'stopped')
        self.assertEqual(status.to_dict()['evidence']['kind'], 'device_reported')
        self.assertTrue(self.stops.is_stopped(1))

    def test_stage_sequence_is_recorded(self):
        self._request()
        self.stops.revoke(1)
        self.stops.suppress(1)
        self.stops.confirm_stopped(1, 'measured_velocity_window', 102.0, now=102.0)
        record = self.stops._records[1]
        self.assertEqual(record.history, ['accepted', 'revoked', 'suppressed', 'stopped'])

    def test_suppress_reason_override(self):
        self._request()
        self.stops.revoke(1)
        status = self.stops.suppress(1, reason='E_SAFETY_WATCHDOG')
        self.assertEqual(status.reason, 'E_SAFETY_WATCHDOG')

    def test_status_of_unknown_seq_is_none(self):
        self.assertIsNone(self.stops.status(42))

    def test_ack_is_not_stopped(self):
        self._request()
        status = self.stops.revoke(1)
        self.assertNotEqual(status.stage, 'stopped')
        self.assertFalse(self.stops.is_stopped(1))

    def test_zero_all_scope_accepted(self):
        status = self.stops.request(StopRequest(3, 'all', 'estop', 'operator',
                                                self.core.generation), now=100.0)
        self.assertEqual(status.stage, 'accepted')

    # ---- P2 复核整改回归 -------------------------------------------
    def test_stale_stop_cannot_kill_new_execution(self):
        self._request(1)
        self.core.begin_execution()
        self.core.grant(101.0, ['navigation'], ['planar_twist'], request_seq=1)
        permit = self.core.permit
        with self.assertRaises(ContractViolation) as ctx:
            self.stops.revoke(1)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_GEN_MISMATCH')
        self.assertIs(self.core.permit, permit)

    def test_confirm_stopped_rejects_nonfinite_at(self):
        self._request()
        self.stops.revoke(1)
        self.stops.suppress(1)
        with self.assertRaises(ContractViolation) as ctx:
            self.stops.confirm_stopped(1, 'device_reported', float('nan'), now=101.0)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_NONFINITE')

    # ---- 正式 L1 B6 回归 -------------------------------------------
    def test_evidence_before_request_rejected(self):
        self._request(1)
        self.stops.revoke(1)
        self.stops.suppress(1)
        # request 记录的时刻晚于证据时刻 → 因果不成立
        with self.assertRaises(ContractViolation) as ctx:
            self.stops.confirm_stopped(1, 'device_reported', 1.0, now=1.0)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_STOP_EVIDENCE')

    def test_evidence_from_future_rejected(self):
        self._request(1)
        self.stops.revoke(1)
        self.stops.suppress(1)
        with self.assertRaises(ContractViolation) as ctx:
            self.stops.confirm_stopped(1, 'device_reported', 500.0, now=200.0)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_STOP_EVIDENCE')

    def test_evidence_after_request_accepted(self):
        self.stops.request(StopRequest(2, 'task', 'cancel', 'bt', self.core.generation), now=100.0)
        self.stops.revoke(2)
        self.stops.suppress(2)
        status = self.stops.confirm_stopped(2, 'device_reported', 100.5, now=101.0)
        self.assertEqual(status.stage, 'stopped')

    def test_suppress_after_new_execution_rejected(self):
        self._request(1)
        self.stops.revoke(1)
        self.core.begin_execution()
        with self.assertRaises(ContractViolation) as ctx:
            self.stops.suppress(1)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_GEN_MISMATCH')

    # ---- 定向 L1 复审残余回归 ---------------------------------------
    def test_confirm_stopped_requires_now(self):
        self._request()
        self.stops.revoke(1)
        self.stops.suppress(1)
        with self.assertRaises(TypeError):
            self.stops.confirm_stopped(1, 'device_reported', 101.0)
        self.assertFalse(self.stops.is_stopped(1))

    def test_small_future_evidence_is_rejected(self):
        self.stops.request(StopRequest(2, 'task', 'cancel', 'bt', self.core.generation), now=100.0)
        self.stops.revoke(2)
        self.stops.suppress(2)
        with self.assertRaises(ContractViolation) as ctx:
            self.stops.confirm_stopped(2, 'device_reported', 100.5, now=100.0)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_STOP_EVIDENCE')
        self.assertFalse(self.stops.is_stopped(2))

    def test_now_before_request_is_rejected(self):
        self.stops.request(StopRequest(2, 'task', 'cancel', 'bt', self.core.generation), now=100.0)
        self.stops.revoke(2)
        self.stops.suppress(2)
        with self.assertRaises(ContractViolation) as ctx:
            self.stops.confirm_stopped(2, 'device_reported', 100.1, now=99.9)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_STOP_EVIDENCE')

    def test_nonfinite_now_is_rejected(self):
        self._request()
        self.stops.revoke(1)
        self.stops.suppress(1)
        with self.assertRaises(ContractViolation) as ctx:
            self.stops.confirm_stopped(1, 'device_reported', 101.0, now=float('nan'))
        self.assertEqual(ctx.exception.code, 'E_SAFETY_NONFINITE')

    # ---- 二次定向 L1 复审残余回归 -----------------------------------
    def test_request_requires_now(self):
        with self.assertRaises(TypeError):
            self.stops.request(StopRequest(1, 'task', 'cancel', 'bt', self.core.generation))
        self.assertEqual(self.stops.status(1), None)

    def test_request_rejects_nonfinite_now(self):
        with self.assertRaises(ContractViolation) as ctx:
            self.stops.request(StopRequest(2, 'task', 'cancel', 'bt', self.core.generation),
                               now=float('nan'))
        self.assertEqual(ctx.exception.code, 'E_SAFETY_NONFINITE')

    def test_early_evidence_cannot_stop_after_real_request(self):
        self.stops.request(StopRequest(2, 'task', 'cancel', 'bt', self.core.generation), now=100.0)
        self.stops.revoke(2)
        self.stops.suppress(2)
        with self.assertRaises(ContractViolation) as ctx:
            self.stops.confirm_stopped(2, 'device_reported', 1.0, now=100.0)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_STOP_EVIDENCE')
        self.assertFalse(self.stops.is_stopped(2))


if __name__ == '__main__':
    unittest.main()
