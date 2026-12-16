"""定位公共状态面与健康面的纯策略测试（v9.1 R2-03）。

不 import ROS：状态分类与 payload 构造必须能脱离运行时验证，
这样"定位异常撤权"的证据链不依赖仿真是否起得来。
"""
from nav_platform import resources
import os
import sys
import time
import unittest
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
FRAMEWORK = os.path.dirname(HERE)
sys.path.insert(0, FRAMEWORK)

import localization_contract as lc  # noqa: E402


def build(state_facts, **overrides):
    state, quality, reasons = lc.classify(*state_facts)
    kwargs = dict(source_id='faster_lio', state=state, quality=quality, frame='map',
                  src_stamp=10.0, observed_wall=time.monotonic(), age_s=0.02,
                  fresh=state == 'healthy', reasons=reasons)
    kwargs.update(overrides)
    return lc.status_payload(**kwargs)


class ClassifyTest(unittest.TestCase):
    def test_no_sample_is_unknown(self):
        state, quality, reasons = lc.classify(False, False)
        self.assertEqual((state, quality), ('unknown', 'unknown'))
        self.assertEqual(reasons, (lc.REASON_NO_SAMPLE,))

    def test_stale_is_unhealthy(self):
        state, quality, reasons = lc.classify(True, False)
        self.assertEqual(state, 'unhealthy')
        self.assertEqual(quality, 'lost')
        self.assertIn(lc.REASON_STALE, reasons)

    def test_bad_stamp_beats_stale(self):
        # 戳非法比"过期"更严重：先说数据不可信，再说它旧。
        state, _, reasons = lc.classify(True, False, stamp_ok=False)
        self.assertEqual(reasons, (lc.REASON_STAMP_INVALID,))

    def test_jump_beats_relocalizing(self):
        state, quality, reasons = lc.classify(True, True, jump=True,
                                              reported_quality='relocalizing')
        self.assertEqual(state, 'unhealthy')
        self.assertEqual(reasons, (lc.REASON_JUMP,))

    def test_jump_reason_wins_over_stale(self):
        """跳变样本被拒收后位姿也会变旧；成因必须报跳变，不能只报过期。"""
        state, _, reasons = lc.classify(True, False, jump=True)
        self.assertEqual(state, 'unhealthy')
        self.assertEqual(reasons, (lc.REASON_JUMP,))

    def test_relocalizing_is_degraded(self):
        state, quality, reasons = lc.classify(True, True, reported_quality='relocalizing')
        self.assertEqual(state, 'degraded')
        self.assertEqual(quality, 'relocalizing')

    def test_unreported_quality_cannot_be_healthy(self):
        """源没声明收敛（含 unknown）就不能当健康源——默认不许替算法签"已收敛"。"""
        for value in ('unknown', '', 'weird'):
            with self.subTest(quality=value):
                state, quality, reasons = lc.classify(True, True, reported_quality=value)
                self.assertEqual(state, 'degraded')
                self.assertEqual(quality, 'unknown')
                self.assertEqual(reasons, (lc.REASON_QUALITY_UNKNOWN,))

    def test_model_drift_reason_is_part_of_the_contract(self):
        """外参漂移码必须被状态面接受，否则节点会静默停止发布状态面与健康面。"""
        payload = lc.status_payload('faster_lio', 'unhealthy', 'lost', 'map', 1.0,
                                    time.monotonic(), 0.0, True, reasons=(lc.REASON_MODEL_DRIFT,))
        self.assertIn(lc.REASON_MODEL_DRIFT, payload['reasons'])
        lc.health_payload(payload, 0.3)

    def test_reported_lost_is_unhealthy(self):
        """算法自报"丢了"时位姿可能仍然新鲜，但不能再当运动依据。"""
        state, quality, reasons = lc.classify(True, True, reported_quality='lost')
        self.assertEqual((state, quality), ('unhealthy', 'lost'))
        self.assertEqual(reasons, (lc.REASON_LOST,))

    def test_all_good_is_healthy_without_reasons(self):
        state, quality, reasons = lc.classify(True, True)
        self.assertEqual((state, quality, reasons), ('healthy', 'converged', ()))


class StatusPayloadTest(unittest.TestCase):
    def test_healthy_payload(self):
        payload = build((True, True))
        self.assertEqual(payload['type_id'], lc.TYPE_STATUS)
        self.assertTrue(payload['ok'])
        self.assertEqual(payload['reasons'], [])
        self.assertFalse(payload['gt_fallback'])

    def test_gt_fallback_is_always_false(self):
        for facts in ((True, True), (True, False), (False, False)):
            with self.subTest(facts=facts):
                self.assertFalse(build(facts)['gt_fallback'])

    def test_healthy_with_reasons_is_refused(self):
        with self.assertRaises(lc.StatusError):
            lc.status_payload('faster_lio', 'healthy', 'converged', 'map', 1.0,
                              time.monotonic(), 0.0, True, reasons=(lc.REASON_STALE,))

    def test_unhealthy_without_reasons_is_refused(self):
        with self.assertRaises(lc.StatusError):
            lc.status_payload('faster_lio', 'unhealthy', 'lost', 'map', 1.0,
                              time.monotonic(), 2.0, False, reasons=())
        # 没有原因码的"不健康"无法归因，也是不可核对的声明。

    def test_unknown_state_name_is_refused(self):
        with self.assertRaises(lc.StatusError):
            lc.status_payload('faster_lio', 'fine', 'converged', 'map', 1.0,
                              time.monotonic(), 0.0, True)

    def test_unknown_reason_code_is_refused(self):
        with self.assertRaises(lc.StatusError):
            lc.status_payload('faster_lio', 'unhealthy', 'lost', 'map', 1.0,
                              time.monotonic(), 1.0, False, reasons=('E_LOC_TYPO',))

    def test_healthy_must_be_fresh(self):
        with self.assertRaises(lc.StatusError):
            lc.status_payload('faster_lio', 'healthy', 'converged', 'map', 1.0,
                              time.monotonic(), 9.0, False)

    def test_unknown_cannot_be_fresh(self):
        with self.assertRaises(lc.StatusError):
            lc.status_payload('faster_lio', 'unknown', 'unknown', 'map', 1.0,
                              time.monotonic(), 0.0, True, reasons=(lc.REASON_NO_SAMPLE,))

    def test_non_finite_stamp_is_refused(self):
        with self.assertRaises(lc.StatusError):
            lc.status_payload('faster_lio', 'healthy', 'converged', 'map', float('nan'),
                              time.monotonic(), 0.0, True)

    def test_duplicate_reasons_are_refused(self):
        with self.assertRaises(lc.StatusError):
            lc.status_payload('faster_lio', 'unhealthy', 'lost', 'map', 1.0,
                              time.monotonic(), 1.0, False,
                              reasons=(lc.REASON_STALE, lc.REASON_STALE))


class HealthPayloadTest(unittest.TestCase):
    def test_health_follows_status(self):
        payload = build((True, False))
        health = lc.health_payload(payload, 0.3)
        self.assertEqual(health['type_id'], lc.TYPE_HEALTH)
        self.assertEqual(health['source_id'], lc.HEALTH_SOURCE_ID)
        self.assertEqual(health['state'], 'unhealthy')
        self.assertEqual(health['reasons'], [lc.REASON_STALE])
        self.assertEqual(health['observed_wall'], payload['observed_wall'])

    def test_health_ttl_range(self):
        payload = build((True, True))
        for ttl in (0.0, 0.0005, 61.0):
            with self.subTest(ttl=ttl), self.assertRaises(lc.StatusError):
                lc.health_payload(payload, ttl)

    def test_health_needs_a_status_payload(self):
        with self.assertRaises(lc.StatusError):
            lc.health_payload({'type_id': 'v9.health/1'}, 0.3)


class SourcePolicyTest(unittest.TestCase):
    def test_gt_source_is_refused_by_default(self):
        with self.assertRaises(lc.StatusError) as caught:
            lc.resolve_source('sim_gt')
        self.assertEqual(caught.exception.code, 'E_LOC_GT_SOURCE')

    def test_gt_source_allowed_only_explicitly(self):
        self.assertEqual(lc.resolve_source('sim_gt', allow_gt_source=True), 'sim_gt')

    def test_known_sources_pass(self):
        for name in ('faster_lio', 'hdl', 'mcl_3dl', 'ndt'):
            self.assertEqual(lc.resolve_source(name), name)

    def test_unknown_source_is_refused(self):
        with self.assertRaises(lc.StatusError) as caught:
            lc.resolve_source('odom')
        self.assertEqual(caught.exception.code, 'E_LOC_SOURCE_UNKNOWN')


class SchemaCrossCheckTest(unittest.TestCase):
    """状态面必须过得了公共 schema（navigation/interfaces 独立包）。"""

    def setUp(self):
        interfaces = os.path.abspath(os.path.join(FRAMEWORK, '..', '..', '..', '..', 'navigation',
                                                  'interfaces'))
        # 必须**置顶**而不是"没有才插"：前面的用例可能已把 devel 的旧副本排到前面。
        while interfaces in sys.path:
            sys.path.remove(interfaces)
        sys.path.insert(0, interfaces)
        # ★必须强制走源码树★：devel 里装的是旧副本（没有 localization_status schema），
        # 只要同进程里有别的用例先 import 过它，这里就会拿到旧包，校验变成"找不到类型"。
        # 先清掉缓存再按源码优先导入，顺序无关。
        # 子模块也要清：包可以换来源，`navigation_interfaces.validator` 这些子模块
        # 仍在缓存里指向 devel 的旧副本，表现为 SCHEMAS 里没有新类型（KeyError）。
        for name in [n for n in sys.modules
                     if n == 'navigation_interfaces' or n.startswith('navigation_interfaces.')]:
            sys.modules.pop(name, None)
        try:
            import navigation_interfaces as nav
        except ImportError:  # 缺包就跳过，不把缺包当通过
            self.skipTest('navigation_interfaces not importable')
        resolved = os.path.dirname(os.path.abspath(nav.__file__))
        install = os.environ.get('NAV_INSTALL_PREFIX')
        expected = (os.path.join(install, 'lib/python3/dist-packages',
                                 'navigation_interfaces')
                    if install else os.path.join(interfaces,
                                                 'navigation_interfaces'))
        self.assertEqual(os.path.realpath(resolved), os.path.realpath(expected),
            'navigation_interfaces 解析到了 %s（应为源码树）；devel 副本可能已过期' % resolved)
        self.nav = nav

    def test_status_and_health_validate(self):
        for facts in ((True, True), (True, False), (False, False)):
            with self.subTest(facts=facts):
                payload = build(facts)
                self.nav.validate('localization_status', payload)
                self.nav.validate('health', lc.health_payload(payload, 0.3))

    def test_reason_enum_matches_schema(self):
        """契约常量与 schema enum 不得漂移：新增原因码必须两边一起改。"""
        import json
        path = resources.repo_root() / 'navigation/interfaces/navigation_interfaces/schema/localization_status.v1.json'
        if not os.path.exists(path):
            self.skipTest('schema not found')
        with open(path, encoding='utf-8') as stream:
            schema = json.load(stream)
        enum = set(schema['properties']['reasons']['items'].get('enum') or [])
        self.assertEqual(enum, set(lc.REASONS))

    def test_missing_required_field_is_rejected(self):
        payload = build((True, True))
        payload.pop('gt_fallback')
        with self.assertRaises(Exception):
            self.nav.validate('localization_status', payload)


if __name__ == '__main__':
    unittest.main()
