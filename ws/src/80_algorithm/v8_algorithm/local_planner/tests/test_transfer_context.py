"""受控转移上下文：plan / track_segment 认同一条**已提交**转移段。

背景（R3-02 D 项，L2 2026-12-04 裁决）：plan() 把台阶转移输出成一条直线斜坡，
夹具按这条线积分出中间高度；轨迹到期后 plan() 从中间高度重规划时，严格 1e-6 关联
必然失败 ⇒ 卡死在斜坡中段。裁决要求：不放宽容差，改为建立受控转移上下文，
绑定地图身份/源面/目标面/方向/线段/有效期/执行代次，三处共用同一判据。

本文件只覆盖上下文本身的成立与拒绝条件；冻结容差（support_tol_m /
support_assoc_tol_m / contact_projection_*）在每条用例里都保持默认。
"""
import copy
import json
import math
import sys
import unittest
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import local_native as native  # noqa: E402
from test_local_native import layers  # noqa: E402

_FIXTURES = (Path(__file__).resolve().parent / '../../../..' / '../../navigation'
             / 'platform/nav_platform/contracts/fixtures')


def enabled(**changes):
    """实验运动学载体域的配置：只翻开关，不碰任何冻结容差。"""
    base = replace(native.Config(), tick_s=1.2, validity_s=2.0,
                   transfer_context_enabled=True)
    return replace(base, **changes)


def midpoint(result, index, fraction=.4):
    a, b = result['trajectory'][index][:3], result['trajectory'][index + 1][:3]
    return tuple(a[i] + (b[i] - a[i]) * fraction for i in range(3))


def up(value, cfg):
    return native.plan(value, (-.4, 0., 0.), (.6, 0., .15), now=0., config=cfg)


def down(value, cfg):
    return native.plan(value, (.6, 0., .15), (-.4, 0., 0.), now=0., config=cfg)


class TransferContextTests(unittest.TestCase):
    def test_up_transfer_binds_the_committed_segment(self):
        value, cfg = layers(), enabled()
        result = up(value, cfg)
        context = native.transfer_context(value, result, midpoint(result, 0), 1., cfg)
        self.assertIsNotNone(context)
        self.assertEqual((context['source'], context['target']), ('ground', 'deck'))
        self.assertEqual(context['direction'], 'up')
        self.assertEqual(context['basis'], 'committed_segment')
        self.assertEqual(context['map_version'], value['map_version'])
        self.assertFalse(context['expired'])

    def test_down_transfer_uses_the_bidirectional_edge(self):
        value, cfg = layers(), enabled()
        result = down(value, cfg)
        # 下行时转移段是第二段：第一段还在 deck 上。
        self.assertEqual(result['surfaces'][1], 'deck')
        self.assertEqual(result['surfaces'][2], 'ground')
        context = native.transfer_context(value, result, midpoint(result, 1), 1., cfg)
        self.assertIsNotNone(context)
        self.assertEqual((context['source'], context['target']), ('deck', 'ground'))
        self.assertEqual(context['direction'], 'down')

    def test_replan_from_transfer_keeps_the_actual_height(self):
        value, cfg = layers(), enabled()
        result = up(value, cfg)
        pose = midpoint(result, 0)
        replanned = native.plan(value, pose, (.6, 0., .15), now=1., config=cfg, transfer=result)
        self.assertTrue(replanned['ok'])
        # 中间高度**不冒充支撑面**：首点仍是实际高度，接触来源写 controlled_transfer。
        self.assertAlmostEqual(replanned['trajectory'][0][2], pose[2], places=12)
        self.assertEqual(replanned['contact_pose']['source'], 'controlled_transfer')
        self.assertAlmostEqual(replanned['contact_pose']['xyz'][2], pose[2], places=12)
        self.assertIsNotNone(replanned['transfer_context'])

    def test_down_replan_from_transfer_is_accepted(self):
        value, cfg = layers(), enabled()
        result = down(value, cfg)
        pose = midpoint(result, 1)
        replanned = native.plan(value, pose, (-.4, 0., 0.), now=1., config=cfg, transfer=result)
        self.assertTrue(replanned['ok'])
        self.assertEqual(replanned['transfer_context']['direction'], 'down')

    def test_off_segment_pose_is_refused(self):
        value, cfg = layers(), enabled()
        result = up(value, cfg)
        pose = midpoint(result, 0)
        off = (pose[0], pose[1] + .05, pose[2])
        self.assertIsNone(native.transfer_context(value, result, off, 1., cfg))
        with self.assertRaises(native.LocalError) as caught:
            native.plan(value, off, (.6, 0., .15), now=1., config=cfg, transfer=result)
        self.assertEqual(caught.exception.code, 'E_LOCAL_SUPPORT')

    def test_outside_height_band_is_refused(self):
        value, cfg = layers(), enabled()
        result = up(value, cfg)
        pose = midpoint(result, 0)
        for z in (pose[2] + .15, -0.05):
            above = (pose[0], pose[1], z)
            self.assertIsNone(native.transfer_context(value, result, above, 1., cfg))
            with self.assertRaises(native.LocalError):
                native.plan(value, above, (.6, 0., .15), now=1., config=cfg, transfer=result)

    def test_wrong_support_surface_is_refused(self):
        # 站在目标面高度、但 XY 在源面一侧：既不是转移态，也不能按目标面关联。
        value, cfg = layers(), enabled()
        result = up(value, cfg)
        wrong = (result['trajectory'][0][0] + .05, 0., .15)
        self.assertIsNone(native.transfer_context(value, result, wrong, 1., cfg))
        with self.assertRaises(native.LocalError) as caught:
            native.plan(value, wrong, (.6, 0., .15), now=1., config=cfg, transfer=result)
        self.assertEqual(caught.exception.code, 'E_LOCAL_SUPPORT')

    def test_map_version_mismatch_is_refused(self):
        value, cfg = layers(), enabled()
        result = up(value, cfg)
        stale = copy.deepcopy(result)
        stale['map_version'] = value['map_version'] + 1
        self.assertIsNone(native.transfer_context(value, stale, midpoint(result, 0), 1., cfg))
        with self.assertRaises(native.LocalError) as caught:
            native.plan(value, midpoint(result, 0), (.6, 0., .15), now=1.,
                        config=cfg, transfer=stale)
        self.assertEqual(caught.exception.code, 'E_LOCAL_SUPPORT')

    def test_generation_mismatch_is_refused(self):
        result = {'ok': True, 'generation': 4}
        self.assertIs(native.transfer_candidate(result, 4), result)
        self.assertIsNone(native.transfer_candidate(result, 5))
        self.assertIsNone(native.transfer_candidate(None, 5))
        # 未绑定代次的结果（旧调用方）不得因为缺字段被当成"代次不符"。
        self.assertEqual(native.transfer_candidate({'ok': True}, 5), {'ok': True})

    def test_missing_declared_edge_is_refused(self):
        value, cfg = layers(), enabled()
        result = up(value, cfg)
        stripped = copy.deepcopy(value)
        for surface in stripped['surfaces']:
            surface['edges'] = []
        self.assertIsNone(native.transfer_context(stripped, result, midpoint(result, 0), 1., cfg))
        with self.assertRaises(native.LocalError):
            native.plan(stripped, midpoint(result, 0), (.6, 0., .15), now=1.,
                        config=cfg, transfer=result)

    def test_default_config_keeps_the_strict_support_rule(self):
        value = layers()
        strict = replace(native.Config(), tick_s=1.2, validity_s=2.0)
        result = native.plan(value, (-.4, 0., 0.), (.6, 0., .15), config=strict)
        with self.assertRaises(native.LocalError) as caught:
            native.plan(value, midpoint(result, 0), (.6, 0., .15), now=1.,
                        config=strict, transfer=result)
        self.assertEqual(caught.exception.code, 'E_LOCAL_SUPPORT')
        self.assertIsNone(native.transfer_context(value, result, midpoint(result, 0), 1., strict))

    def test_validated_robot_profile_does_not_use_transfer(self):
        value, cfg = layers(), enabled()
        result = up(value, cfg)
        profile = json.loads((_FIXTURES / 'robot_v2_tested_fixture.json').read_text())
        with self.assertRaises(native.LocalError):
            native.plan(value, midpoint(result, 0), (.6, 0., .15), now=1.,
                        config=cfg, transfer=result, robot_profile=profile)

    def test_expiry_stops_the_old_trajectory_without_extending_it(self):
        value, cfg = layers(), enabled()
        result = up(value, cfg)
        pose = midpoint(result, 0)
        later = result['valid_until'] + 1.
        # 旧轨迹到期即作废：跟踪返回零速并报 E_LOCAL_EXPIRED，不因为"有上下文"复活。
        out = native.track_segment(value, result, pose, later, [], cfg)
        self.assertTrue(out['stop'])
        self.assertEqual(out['velocity'], [0., 0., 0.])
        self.assertEqual(out['reason'], 'E_LOCAL_EXPIRED')
        context = native.transfer_context(value, result, pose, later, cfg)
        self.assertTrue(context['expired'])
        replanned = native.plan(value, pose, (.6, 0., .15), now=later, config=cfg, transfer=result)
        self.assertAlmostEqual(replanned['created_at'], later, places=9)
        self.assertGreater(replanned['valid_until'], result['valid_until'])
        self.assertNotAlmostEqual(replanned['valid_until'], result['valid_until'], places=6)

    def test_obstacle_on_the_remaining_transfer_is_refused(self):
        value, cfg = layers(), enabled()
        result = up(value, cfg)
        pose = midpoint(result, 0)
        target = result['trajectory'][1][:3]
        box = {'min': [pose[0], -.3, -.05], 'max': [target[0], .3, .5]}
        with self.assertRaises(native.LocalError) as caught:
            native.plan(value, pose, (.6, 0., .15), now=1., config=cfg,
                        transfer=result, obstacles=[box])
        self.assertIn(caught.exception.code,
                      ('E_LOCAL_NO_ROUTE', 'E_LOCAL_COLLISION', 'E_LOCAL_OBSTACLE'))

    def test_cancel_wins_over_the_transfer_context(self):
        value, cfg = layers(), enabled()
        result = up(value, cfg)
        with self.assertRaises(native.LocalError) as caught:
            native.plan(value, midpoint(result, 0), (.6, 0., .15), now=1., config=cfg,
                        transfer=result, cancel=lambda: True)
        self.assertEqual(caught.exception.code, 'E_LOCAL_CANCELLED')

    def test_track_segment_reports_the_transfer_line(self):
        value, cfg = layers(), enabled()
        result = up(value, cfg)
        pose = midpoint(result, 0)
        out = native.track_segment(value, result, pose, 1., [], cfg, feedback_pose=pose)
        self.assertFalse(out['stop'], out)
        self.assertEqual(out['transfer']['basis'], 'committed_segment')
        self.assertEqual((out['transfer']['source'], out['transfer']['target']),
                         ('ground', 'deck'))


if __name__ == '__main__':
    unittest.main()
