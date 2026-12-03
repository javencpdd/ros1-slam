"""运动适配与许可申请的策略测试（R2-06）。

钉住四条"不许骗人"的判据：
  1. 源时戳不重打：源停了 `source_stamp` 就是旧的，不能靠刷新时戳续命；
  2. 超时先降级再失效：有限次零候选之后**停发**，不许用零候选维持虚假健康；
  3. 身份不编造：裸 Twist 拿不到的 mission/session/goal_seq 必须是 None；
  4. 失效不重启：源恢复后自动继续，但期间不发旧值。
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from nav_platform.adapters import motion_adapter  # noqa: E402


class MotionAdapterTests(unittest.TestCase):
    def setUp(self):
        self.policy = motion_adapter.MotionAdapterPolicy(ttl_s=0.3, stale_s=0.3,
                                                         generation=7)

    def test_fresh_source_maps_twist_and_identity(self):
        self.policy.ingest((0.4, 0.0, 0.0, 0.2), 100.0)
        payload = self.policy.request(100.0)
        self.assertEqual(payload['twist'], {'x': 0.4, 'y': 0.0, 'z': 0.0, 'wz': 0.2})
        self.assertEqual(payload['identity']['execution_generation'], 7)
        self.assertEqual(payload['identity']['sender'], 'safety_candidate_adapter')
        self.assertIsNone(payload['identity']['mission_id'],
                          '裸 Twist 拿不到任务身份，必须留空而不是编造')
        self.assertIsNone(payload['identity']['goal_seq'])
        self.assertEqual(payload['source_stamp'], 100.0)

    def test_stale_source_gets_zero_then_stops(self):
        self.policy.ingest((0.5, 0.0, 0.0, 0.0), 100.0)
        # 超时后先进降级：有限帧零候选，且 source_stamp 仍是源的真实时刻
        zeros = []
        for offset in (1.0, 1.1, 1.2, 1.3):
            payload = self.policy.request(100.0 + offset)
            if payload is None:
                break
            zeros.append(payload)
        self.assertTrue(zeros, '至少应当给出降级帧')
        for payload in zeros:
            self.assertEqual(payload['twist']['x'], 0.0, '降级帧必须是零，不许带旧值')
            self.assertEqual(payload['source_stamp'], 100.0, '不许重打源时戳')
        self.assertIsNone(self.policy.request(105.0), '降级预算用尽后必须停发')
        self.assertEqual(self.policy.last_reason, 'invalidated')

    def test_recovery_resumes_after_invalidation(self):
        self.policy.ingest((0.5, 0.0, 0.0, 0.0), 100.0)
        for offset in (1.0, 1.1, 1.2, 1.3, 1.4):
            self.policy.request(100.0 + offset)
        self.assertIsNone(self.policy.request(200.0))
        self.policy.ingest((0.2, 0.0, 0.0, 0.1), 201.0)
        payload = self.policy.request(201.0)
        self.assertIsNotNone(payload)
        self.assertEqual(payload['twist']['x'], 0.2)
        self.assertEqual(payload['source_stamp'], 201.0)

    def test_invalid_twist_is_zero_not_passthrough(self):
        self.policy.ingest((float('nan'), 0.0, 0.0, 0.0), 100.0)
        payload = self.policy.request(100.0)
        self.assertEqual(payload['twist'], {'x': 0.0, 'y': 0.0, 'z': 0.0, 'wz': 0.0})
        self.assertEqual(self.policy.last_reason, 'invalid_twist')

    def test_seq_is_monotonic_and_ttl_bounded(self):
        self.policy.ingest((0.1, 0.0, 0.0, 0.0), 1.0)
        first = self.policy.request(1.0)
        second = self.policy.request(1.0)
        self.assertGreater(second['seq'], first['seq'])
        self.assertNotEqual(first['identity']['request_id'],
                            second['identity']['request_id'])
        self.assertLessEqual(second['validity']['ttl_s'], 5.0)

    def test_generation_sync_drops_old_source(self):
        """撤权换代后，旧速度不得贴着新代次复活（R2-06 实跑根因）。"""
        self.policy.ingest((0.5, 0.0, 0.0, 0.0), 100.0)
        self.assertTrue(self.policy.set_generation(8))
        self.assertIsNone(self.policy.request(100.0),
                          '换代后必须先停发，等真实新源，不能拿撤权前的速度续命')
        self.policy.ingest((0.3, 0.0, 0.0, 0.0), 101.0)
        payload = self.policy.request(101.0)
        self.assertIsNotNone(payload)
        self.assertEqual(payload['identity']['execution_generation'], 8)
        self.assertEqual(payload['source_stamp'], 101.0)
        self.assertEqual(payload['twist']['x'], 0.3)

    def test_generation_never_rewinds_or_accepts_garbage(self):
        for bad in ('bad', None, -1, {}, 7):
            self.assertFalse(self.policy.set_generation(bad),
                             '非法/回退代次一律不动：%r' % (bad,))
        self.assertEqual(self.policy.generation, 7)


if __name__ == '__main__':
    unittest.main()
