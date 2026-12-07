"""R2-02 限幅：finite 先拒、只收紧不放宽、动态 cap 过期不得伪装健康。"""
import unittest

from safety_core.contracts import ContractViolation, Twist
from safety_core.limits import BLIND_CAP_MPS, apply, check_finite, clamp, effective_cap


class LimitsTest(unittest.TestCase):
    def test_rejects_nan(self):
        with self.assertRaises(ContractViolation) as ctx:
            check_finite(Twist(float('nan'), 0.0, 0.0, 0.0))
        self.assertEqual(ctx.exception.code, 'E_SAFETY_NONFINITE')

    def test_rejects_inf(self):
        with self.assertRaises(ContractViolation) as ctx:
            check_finite(Twist(0.0, float('inf'), 0.0, 0.0))
        self.assertEqual(ctx.exception.code, 'E_SAFETY_NONFINITE')

    def test_rejects_bool(self):
        with self.assertRaises(ContractViolation) as ctx:
            check_finite(Twist(True, 0.0, 0.0, 0.0))
        self.assertEqual(ctx.exception.code, 'E_SAFETY_NONFINITE')

    def test_zero_stays_zero(self):
        self.assertTrue(clamp(Twist(), 0.5, 1.0).is_zero)

    def test_within_limit_unchanged(self):
        twist = Twist(0.2, 0.0, 0.0, 0.3)
        self.assertEqual(clamp(twist, 0.5, 1.0), twist)

    def test_magnitude_scale_preserves_direction(self):
        out = clamp(Twist(3.0, 4.0, 0.0, 0.0), 0.5, 1.0)
        self.assertAlmostEqual(out.x, 0.3)
        self.assertAlmostEqual(out.y, 0.4)
        self.assertAlmostEqual((out.x ** 2 + out.y ** 2) ** 0.5, 0.5)

    def test_angular_scaled_independently(self):
        out = clamp(Twist(0.1, 0.0, 0.0, 4.0), 0.5, 1.0)
        self.assertAlmostEqual(out.wz, 1.0)
        self.assertAlmostEqual(out.x, 0.1)

    def test_apply_rejects_widened_static_limit(self):
        with self.assertRaises(ContractViolation) as ctx:
            apply(Twist(0.1, 0.0, 0.0, 0.0), 100.0, max_linear_mps=0.9)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_LIMIT_WIDEN')

    def test_apply_rejects_negative_limit(self):
        with self.assertRaises(ContractViolation) as ctx:
            apply(Twist(0.1, 0.0, 0.0, 0.0), 100.0, max_angular_rps=-1.0)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_LIMIT_WIDEN')

    def test_dynamic_cap_only_tightens(self):
        outcome = apply(Twist(0.4, 0.0, 0.0, 0.0), 100.0, max_linear_mps=0.5,
                        cap=0.1, cap_at=99.8)
        self.assertEqual(outcome.cap_source, 'dynamic')
        self.assertAlmostEqual(outcome.twist.x, 0.1)
        self.assertAlmostEqual(outcome.max_linear_mps, 0.1)
        self.assertTrue(outcome.limited)

    def test_cap_wider_than_static_does_not_widen(self):
        outcome = apply(Twist(0.4, 0.0, 0.0, 0.0), 100.0, max_linear_mps=0.3,
                        cap=0.5, cap_at=99.9)
        self.assertAlmostEqual(outcome.twist.x, 0.3)
        self.assertAlmostEqual(outcome.max_linear_mps, 0.3)

    def test_stale_cap_required_falls_back_to_blind(self):
        value, source = effective_cap(100.0, 0.5, 90.0, cap_required=True)
        self.assertEqual(source, 'blind')
        self.assertAlmostEqual(value, BLIND_CAP_MPS)

    def test_stale_cap_not_required_is_ignored(self):
        value, source = effective_cap(100.0, 0.5, 90.0, cap_required=False)
        self.assertIsNone(value)
        self.assertEqual(source, 'none')

    def test_apply_without_cap_uses_static(self):
        outcome = apply(Twist(0.4, 0.0, 0.0, 0.0), 100.0, max_linear_mps=0.5,
                        max_angular_rps=1.0)
        self.assertEqual(outcome.cap_source, 'static')
        self.assertFalse(outcome.limited)

    def test_future_cap_stamp_is_not_fresh(self):
        value, source = effective_cap(100.0, 0.2, 101.0, cap_required=False)
        self.assertIsNone(value)
        self.assertEqual(source, 'none')

    # ---- 复核整改回归（2026-11-30）----------------------------------
    def test_clamp_rejects_nan_directly(self):
        with self.assertRaises(ContractViolation) as ctx:
            clamp(Twist(float('nan'), 0.0, 0.0, 0.0), 0.5, 1.0)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_NONFINITE')

    def test_apply_defaults_to_frozen_limits(self):
        outcome = apply(Twist(100.0, 0.0, 0.0, 50.0), 100.0)
        self.assertAlmostEqual(outcome.twist.x, 0.5)
        self.assertAlmostEqual(outcome.twist.wz, 1.0)
        self.assertEqual(outcome.cap_source, 'static')

    def test_configured_but_silent_cap_falls_back_to_blind(self):
        value, source = effective_cap(100.0, None, None, cap_required=True,
                                      cap_configured=True)
        self.assertEqual(source, 'blind')
        self.assertAlmostEqual(value, BLIND_CAP_MPS)

    def test_unconfigured_cap_keeps_static(self):
        value, source = effective_cap(100.0, None, None, cap_required=True,
                                      cap_configured=False)
        self.assertIsNone(value)
        self.assertEqual(source, 'none')

    def test_apply_with_configured_silent_cap_uses_blind(self):
        outcome = apply(Twist(0.4, 0.0, 0.0, 0.0), 100.0, cap_configured=True)
        self.assertEqual(outcome.cap_source, 'blind')
        self.assertAlmostEqual(outcome.twist.x, BLIND_CAP_MPS)

    def test_zero_limit_stops_linear_motion(self):
        # H-1（P2 复核）：门值为 0 不得因 >0 守卫而放行
        out = clamp(Twist(1.0, 0.0, 0.0, 0.0), 0.0, 1.0)
        self.assertTrue(out.is_zero)

    def test_zero_cap_stops_linear_motion(self):
        outcome = apply(Twist(1.0, 0.0, 0.0, 0.0), 100.0, cap=0.0, cap_at=100.0)
        self.assertEqual(outcome.cap_source, 'dynamic')
        self.assertTrue(outcome.twist.is_zero)
        self.assertTrue(outcome.limited)

    def test_zero_angular_limit_stops_rotation_only(self):
        out = clamp(Twist(0.2, 0.0, 0.0, 0.5), 0.5, 0.0)
        self.assertAlmostEqual(out.x, 0.2)
        self.assertEqual(out.wz, 0.0)


if __name__ == '__main__':
    unittest.main()
