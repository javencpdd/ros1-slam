"""R2-02 仲裁：注册、单写者选择、代次/序号隔离、双源与过期拒绝。"""
import unittest

from safety_core.arbiter import Arbiter, SourceSpec
from safety_core.contracts import ContractViolation, Identity, MotionRequest, Twist


def request(source_id='navigation', seq=1, generation=3, frame='base_link',
            twist=None, kind='twist', source='req-1'):
    return MotionRequest(identity=Identity(source, generation, '/' + source_id),
                         robot_id='lite3-01', capability_version='cap-1',
                         source_id=source_id, seq=seq, frame=frame, kind=kind,
                         source_stamp=100.0, ttl_s=0.5, stop_capability='service_stop',
                         twist=Twist(0.2, 0.0, 0.0, 0.1) if twist is None else twist)


def make_arbiter():
    return Arbiter([SourceSpec('estop', 1, 0.5), SourceSpec('teleop', 2, 0.5),
                    SourceSpec('navigation', 5, 0.5)])


def submit(arbiter, candidate, now, generation=3):
    return arbiter.submit(candidate, now, expected_generation=generation)


class ArbiterTest(unittest.TestCase):
    def setUp(self):
        self.arb = make_arbiter()

    # ---- 注册与提交 -------------------------------------------------
    def test_duplicate_source_rejected(self):
        with self.assertRaises(ContractViolation) as ctx:
            self.arb.register(SourceSpec('navigation', 6))
        self.assertEqual(ctx.exception.code, 'E_SAFETY_FIELD')

    def test_unregistered_source_rejected(self):
        with self.assertRaises(ContractViolation) as ctx:
            submit(self.arb, request('scan_planner'), 100.0)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_SOURCE_UNKNOWN')

    def test_bad_frame_rejected(self):
        with self.assertRaises(ContractViolation) as ctx:
            submit(self.arb, request(frame='map'), 100.0)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_FRAME')

    def test_replayed_seq_rejected(self):
        submit(self.arb, request(seq=5), 100.0)
        with self.assertRaises(ContractViolation) as ctx:
            submit(self.arb, request(seq=5), 100.1)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_SEQ_REPLAY')

    def test_backwards_seq_rejected(self):
        submit(self.arb, request(seq=5), 100.0)
        with self.assertRaises(ContractViolation) as ctx:
            submit(self.arb, request(seq=4), 100.1)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_SEQ_REPLAY')

    def test_seq_gap_allowed(self):
        submit(self.arb, request(seq=5), 100.0)
        candidate = submit(self.arb, request(seq=9), 100.1)
        self.assertEqual(candidate.seq, 9)

    def test_new_generation_seq_may_restart(self):
        submit(self.arb, request(seq=7, generation=3), 100.0)
        candidate = submit(self.arb, request(seq=1, generation=4), 100.1, generation=4)
        self.assertEqual(candidate.execution_generation, 4)

    def test_trajectory_candidate_rejected(self):
        value = request()
        value = MotionRequest(identity=value.identity, robot_id=value.robot_id,
                              capability_version=value.capability_version,
                              source_id='navigation', seq=1, frame='base_link',
                              kind='trajectory_ref', source_stamp=100.0, ttl_s=0.5,
                              stop_capability='service_stop',
                              trajectory_ref={'trajectory_id': 't1', 'revision': 1})
        with self.assertRaises(ContractViolation) as ctx:
            submit(self.arb, value, 100.0)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_PAYLOAD')

    def test_nonfinite_candidate_rejected(self):
        with self.assertRaises(ContractViolation) as ctx:
            submit(self.arb, request(twist=Twist(float('inf'), 0.0, 0.0, 0.0)), 100.0)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_NONFINITE')

    # ---- 选择 -------------------------------------------------------
    def test_select_by_priority(self):
        submit(self.arb, request('navigation', seq=1), 100.0)
        submit(self.arb, request('teleop', seq=1), 100.1)
        selection = self.arb.select(100.2, ['teleop', 'navigation'], 3)
        self.assertTrue(selection.allowed)
        self.assertEqual(selection.source_id, 'teleop')

    def test_stale_source_skipped(self):
        submit(self.arb, request('teleop', seq=1), 99.0)
        submit(self.arb, request('navigation', seq=1), 100.0)
        selection = self.arb.select(100.2, ['teleop', 'navigation'], 3)
        self.assertTrue(selection.allowed)
        self.assertEqual(selection.source_id, 'navigation')

    def test_all_stale_is_refused(self):
        submit(self.arb, request('navigation', seq=1), 90.0)
        selection = self.arb.select(100.0, ['navigation'], 3)
        self.assertFalse(selection.allowed)
        self.assertEqual(selection.code, 'E_SAFETY_SOURCE_STALE')
        self.assertTrue(selection.zero)

    def test_no_candidate_matches_stale_code(self):
        selection = self.arb.select(100.0, ['navigation'], 3)
        self.assertFalse(selection.allowed)
        self.assertEqual(selection.code, 'E_SAFETY_SOURCE_STALE')

    def test_dual_exclusive_sources_refused(self):
        arb = Arbiter([SourceSpec('backend_a', 1, 0.5, exclusive=True),
                       SourceSpec('backend_b', 2, 0.5, exclusive=True)])
        submit(arb, request('backend_a', seq=1), 100.0)
        submit(arb, request('backend_b', seq=1), 100.1)
        selection = arb.select(100.2, ['backend_a', 'backend_b'], 3)
        self.assertFalse(selection.allowed)
        self.assertEqual(selection.code, 'E_SAFETY_DUAL_SOURCE')
        self.assertTrue(selection.zero)

    def test_same_priority_sources_refused(self):
        arb = Arbiter([SourceSpec('alpha', 1, 0.5), SourceSpec('beta', 1, 0.5)])
        submit(arb, request('alpha', seq=1), 100.0)
        submit(arb, request('beta', seq=1), 100.0)
        selection = arb.select(100.1, ['alpha', 'beta'], 3)
        self.assertFalse(selection.allowed)
        self.assertEqual(selection.code, 'E_SAFETY_DUAL_SOURCE')

    def test_non_exclusive_sources_pick_priority(self):
        arb = Arbiter([SourceSpec('guard_a', 1, 0.5, exclusive=False),
                       SourceSpec('guard_b', 2, 0.5, exclusive=False)])
        submit(arb, request('guard_a', seq=1), 100.0)
        submit(arb, request('guard_b', seq=1), 100.0)
        selection = arb.select(100.1, ['guard_a', 'guard_b'], 3)
        self.assertTrue(selection.allowed)
        self.assertEqual(selection.source_id, 'guard_a')

    def test_generation_mismatch_refused(self):
        submit(self.arb, request('navigation', seq=1, generation=3), 100.0)
        selection = self.arb.select(100.2, ['navigation'], 4)
        self.assertFalse(selection.allowed)
        self.assertEqual(selection.code, 'E_SAFETY_GEN_MISMATCH')

    def test_future_generation_candidate_rejected_at_submit(self):
        with self.assertRaises(ContractViolation) as ctx:
            submit(self.arb, request('navigation', seq=1, generation=4), 100.0,
                   generation=3)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_GEN_MISMATCH')
        selection = self.arb.select(100.1, ['navigation'], 3)
        self.assertEqual(selection.code, 'E_SAFETY_SOURCE_STALE')

    def test_current_generation_candidate_accepted_at_submit(self):
        candidate = submit(self.arb, request('navigation', seq=1, generation=3), 100.0,
                           generation=3)
        self.assertEqual(candidate.execution_generation, 3)

    def test_submit_requires_expected_generation(self):
        value = request('navigation', seq=1, generation=3)
        with self.assertRaises(TypeError):
            self.arb.submit(value, 100.0)
        self.assertEqual(self.arb.select(100.1, ['navigation'], 3).code,
                         'E_SAFETY_SOURCE_STALE')

    def test_source_outside_permit_refused_without_fallback(self):
        submit(self.arb, request('teleop', seq=1), 100.0)
        selection = self.arb.select(100.1, ['navigation'], 3)
        self.assertFalse(selection.allowed)
        self.assertEqual(selection.code, 'E_SAFETY_SOURCE_UNKNOWN')
        self.assertTrue(selection.zero)

    def test_newer_candidate_replaces_older(self):
        submit(self.arb, request('navigation', seq=1, twist=Twist(0.1, 0, 0, 0)), 100.0)
        submit(self.arb, request('navigation', seq=2, twist=Twist(0.3, 0, 0, 0)), 100.1)
        selection = self.arb.select(100.2, ['navigation'], 3)
        self.assertAlmostEqual(selection.twist.x, 0.3)

    def test_active_sources_reports_freshness(self):
        submit(self.arb, request('teleop', seq=1), 99.0)
        submit(self.arb, request('navigation', seq=1), 100.0)
        self.assertEqual(self.arb.active_sources(100.1), ['navigation'])

    def test_drop_removes_source_and_candidate(self):
        submit(self.arb, request('navigation', seq=1), 100.0)
        self.arb.drop('navigation')
        selection = self.arb.select(100.1, ['navigation'], 3)
        self.assertEqual(selection.code, 'E_SAFETY_SOURCE_STALE')

    def test_arbiter_requires_a_source(self):
        with self.assertRaises(ContractViolation):
            Arbiter([])

    def test_nonpositive_ttl_rejected(self):
        with self.assertRaises(ContractViolation):
            self.arb.register(SourceSpec('demo', 6, 0.0))

    def test_per_source_ttl_is_independent(self):
        arb = Arbiter([SourceSpec('fast', 1, 0.1), SourceSpec('slow', 2, 2.0)])
        submit(arb, request('fast', seq=1), 100.0)
        submit(arb, request('slow', seq=1), 100.0)
        selection = arb.select(100.3, ['fast', 'slow'], 3)
        self.assertTrue(selection.allowed)
        self.assertEqual(selection.source_id, 'slow')

    def test_capability_mismatch_is_not_selectable(self):
        arb = Arbiter([SourceSpec('arm', 1, 0.5, capability='manipulator')])
        submit(arb, request('arm', seq=1), 100.0)
        selection = arb.select(100.1, ['arm'], 3, capability='planar_twist')
        self.assertFalse(selection.allowed)
        self.assertEqual(selection.code, 'E_SAFETY_CAPABILITY')

    def test_identity_mismatch_rejected(self):
        arb = Arbiter([SourceSpec('navigation', 1, 0.5)], robot_id='lite3-02',
                      capability_version='cap-1')
        with self.assertRaises(ContractViolation) as ctx:
            submit(arb, request('navigation', seq=1), 100.0)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_IDENTITY')

    def test_identity_match_accepted(self):
        arb = Arbiter([SourceSpec('navigation', 1, 0.5)], robot_id='lite3-01',
                      capability_version='cap-1')
        candidate = submit(arb, request('navigation', seq=1), 100.0)
        self.assertEqual(candidate.source_id, 'navigation')

    def test_candidate_ttl_uses_min_of_request_and_source(self):
        arb = Arbiter([SourceSpec('navigation', 5, 0.5)])
        short = MotionRequest(identity=Identity('req', 3, '/nav'), robot_id='lite3-01',
                              capability_version='cap-1', source_id='navigation', seq=1,
                              frame='base_link', kind='twist', source_stamp=100.0,
                              ttl_s=0.1, stop_capability='service_stop',
                              twist=Twist(0.2, 0.0, 0.0, 0.0))
        submit(arb, short, 100.0)
        candidate = submit(arb, request('navigation', seq=2), 100.0)
        self.assertAlmostEqual(candidate.ttl_s, 0.5)
        selection = arb.select(100.2, ['navigation'], 3)
        self.assertTrue(selection.allowed)

    def test_generation_mismatch_returns_zero(self):
        submit(self.arb, request('navigation', seq=1, generation=3), 100.0)
        selection = self.arb.select(100.1, ['navigation'], 9)
        self.assertTrue(selection.zero)
        self.assertEqual(selection.code, 'E_SAFETY_GEN_MISMATCH')


if __name__ == '__main__':
    unittest.main()
