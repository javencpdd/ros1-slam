"""T2 单源与派生正确性（v9.1 R2-03）。

三条要求：
1. 外参文件是唯一数值来源：派生出的 T2 必须等于 R0-03 实测确认的 IMU 口径；
2. 校验 fail-closed：缺键/非有限/恒等未标定/重名 frame 一律拒；
3. 仓内不得再出现第二处 T2 数值来源（旧的 `sensor_to_base_*` 参数或写死
   `body base_link` 的静态边）。
"""
import json
import math
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
FRAMEWORK = os.path.dirname(HERE)
REPO = os.path.abspath(os.path.join(FRAMEWORK, '..', '..', '..', '..'))
EXTRINSICS = os.path.join(FRAMEWORK, '..', 'configs', 'lite3', 'robot_extrinsics.json')
sys.path.insert(0, FRAMEWORK)

import extrinsics as ex  # noqa: E402
import pose_contract as pc  # noqa: E402


def document():
    with open(EXTRINSICS, encoding='utf-8') as stream:
        return json.load(stream)


class DerivationTest(unittest.TestCase):
    def test_derived_t2_matches_measured_imu_caliber(self):
        """R0-03 §八：loc 用 IMU 口径 [0.076998,-0.02329,-0.284295] / pitch -15°。"""
        ext = ex.load(EXTRINSICS)
        xyz, rpy = ex.body_to_base_rpy(ext)
        self.assertAlmostEqual(xyz[0], 0.076998, places=5)
        self.assertAlmostEqual(xyz[1], -0.02329, places=9)
        self.assertAlmostEqual(xyz[2], -0.284295, places=5)
        self.assertAlmostEqual(rpy[1], -math.radians(15), places=9)

    def test_derived_t2_is_inverse_of_composed_pair(self):
        """T2 与「base←sensor ∘ sensor←body」互为逆：代数自洽，不靠基线数字。"""
        ext = ex.load(EXTRINSICS)
        t2 = ex.body_to_base(ext)
        base_from_body = pc.compose(pc.rigid(ext.base_from_sensor_xyz,
                                             ext.base_from_sensor_rpy),
                                    pc.inverse(pc.rigid(ext.body_from_sensor_xyz,
                                                        ext.body_from_sensor_rpy)))
        round_trip = pc.compose(base_from_body, t2)
        for index in range(3):
            self.assertAlmostEqual(round_trip[index], 0.0, places=9)
        x, y, z, w = round_trip[3:]
        self.assertAlmostEqual(abs(w), 1.0, places=9)

    def test_radar_caliber_would_be_5cm_off(self):
        """反控：只用 URDF 反推的「雷达口径」T2 必须偏离 IMU 口径 5 cm 量级。

        R0-03 实测：雷达口径 T2＝[0.08799,0,-0.328415]，与 IMU 口径相距 5.1 cm，
        这正是双口径时代导航位姿与生产 TF 的差。
        """
        ext = ex.load(EXTRINSICS)
        radar_only = pc.inverse(pc.rigid(ext.base_from_sensor_xyz, ext.base_from_sensor_rpy))
        derived = ex.body_to_base(ext)
        gap = math.sqrt(sum((radar_only[i] - derived[i]) ** 2 for i in range(3)))
        self.assertGreater(gap, 0.04)
        self.assertLess(gap, 0.06)

    def test_digest_is_stable_and_sensitive(self):
        ext = ex.load(EXTRINSICS)
        again = ex.load(EXTRINSICS)
        self.assertEqual(ex.digest(ext), ex.digest(again))
        doc = document()
        doc['body_from_sensor']['xyz'][2] += 0.001
        changed = ex.parse(doc)
        self.assertNotEqual(ex.digest(ext), ex.digest(changed))

    def test_describe_carries_calibration_identity(self):
        snapshot = ex.describe(ex.load(EXTRINSICS))
        self.assertTrue(snapshot['calibration_id'])
        self.assertEqual(len(snapshot['digest']), 64)
        self.assertEqual(snapshot['frames'],
                         {'base': 'base_link', 'sensor': 'rslidar', 'body': 'body'})


class FasterLioConfigTest(unittest.TestCase):
    """`body_from_sensor` 与 LIO 自己的 extrinsic_T 必须一致。

    这两个文件都在"声明雷达原点在 IMU 系中的位置"。只改一边（例如现场重新标定后只动
    yaml）会让 T2 静默偏 4.4 cm，而两侧都没有任何运行期告警——正是 R0-03 D1 那一型的复发。
    """

    YAML = os.path.join(REPO, 'navigation', 'algorithms', 'mapping', 'lite3_slam', 'config',
                        'faster_lio_outdoor.yaml')

    def _yaml_xyz(self):
        pattern = re.compile(r'extrinsic_T:\s*\[([^\]]+)\]')
        with open(self.YAML, encoding='utf-8') as stream:
            found = pattern.search(stream.read())
        self.assertIsNotNone(found, 'faster_lio_outdoor.yaml 里找不到 extrinsic_T')
        return [float(v) for v in found.group(1).split(',')]

    def test_body_from_sensor_matches_lio_config(self):
        ext = ex.load(EXTRINSICS)
        yaml_xyz = self._yaml_xyz()
        for index, value in enumerate(yaml_xyz):
            self.assertAlmostEqual(ext.body_from_sensor_xyz[index], value, places=6,
                                   msg='外参文件与 LIO yaml 的 extrinsic_T 不一致（第 %d 项）' % index)

    def test_base_from_sensor_matches_urdf(self):
        urdf = os.path.join(REPO, 'subprojects', 'simulation', 'ws', 'src', 'lite3_gazebo_sim',
                            'urdf', 'lite3_planar.urdf.xacro')
        if not os.path.exists(urdf):
            self.skipTest('urdf not found')
        with open(urdf, encoding='utf-8') as stream:
            text = stream.read()
        ext = ex.load(EXTRINSICS)
        # URDF 用 xacro 变量写安装值（xyz="0 0 ${lidar_z}"），所以先取变量定义再比。
        props = dict(re.findall(r'<xacro:property name="([\w_]+)" value="([^"]*)"/>', text))
        self.assertIn('lidar_z', props, 'URDF 里找不到 lidar_z 定义')
        self.assertIn('lidar_pitch_deg', props, 'URDF 里找不到 lidar_pitch_deg 定义')
        self.assertAlmostEqual(ext.base_from_sensor_xyz[2], float(props['lidar_z']), places=6,
                               msg='外参文件的安装高与 URDF lidar_z 不一致')
        self.assertAlmostEqual(ext.base_from_sensor_rpy[1],
                               math.radians(float(props['lidar_pitch_deg'])), places=9,
                               msg='外参文件的安装俯仰与 URDF lidar_pitch_deg 不一致')


class ValidationTest(unittest.TestCase):
    def test_identity_mounting_is_refused(self):
        doc = document()
        doc['base_from_sensor'] = {'xyz': [0, 0, 0], 'rpy': [0, 0, 0]}
        with self.assertRaises(ex.ExtrinsicError) as caught:
            ex.parse(doc)
        self.assertEqual(caught.exception.code, 'E_EXTRINSIC_IDENTITY')

    def test_identity_body_needs_explicit_opt_in(self):
        """IMU 与雷达重合是合法物理情形，但不许"沉默地退化回雷达口径"。"""
        doc = document()
        doc['body_from_sensor'] = {'xyz': [0, 0, 0], 'rpy': [0, 0, 0]}
        with self.assertRaises(ex.ExtrinsicError) as caught:
            ex.parse(doc)
        self.assertEqual(caught.exception.code, 'E_EXTRINSIC_IDENTITY')
        doc['allow_identity_body'] = True
        ext = ex.parse(doc)
        xyz, rpy = ex.body_to_base_rpy(ext)
        # 显式放行后 T2 就等于逆 URDF（旧雷达口径），差别只在"有没有说出来"。
        self.assertAlmostEqual(xyz[2], -0.328415, places=5)

    def test_missing_block_is_refused(self):
        doc = document()
        doc.pop('base_from_sensor')
        with self.assertRaises(ex.ExtrinsicError) as caught:
            ex.parse(doc)
        self.assertEqual(caught.exception.code, 'E_EXTRINSIC_FIELD')

    def test_non_finite_is_refused(self):
        doc = document()
        doc['body_from_sensor']['xyz'][1] = float('nan')
        with self.assertRaises(ex.ExtrinsicError) as caught:
            ex.parse(doc)
        self.assertEqual(caught.exception.code, 'E_EXTRINSIC_FIELD')

    def test_duplicate_frames_are_refused(self):
        doc = document()
        doc['frames']['body'] = 'rslidar'
        with self.assertRaises(ex.ExtrinsicError) as caught:
            ex.parse(doc)
        self.assertEqual(caught.exception.code, 'E_EXTRINSIC_FIELD')

    def test_wrong_schema_version_is_refused(self):
        doc = document()
        doc['schema_version'] = 2
        with self.assertRaises(ex.ExtrinsicError) as caught:
            ex.parse(doc)
        self.assertEqual(caught.exception.code, 'E_EXTRINSIC_SCHEMA')

    def test_missing_file_is_refused(self):
        with self.assertRaises(ex.ExtrinsicError) as caught:
            ex.load(os.path.join(EXTRINSICS, 'does-not-exist.json'))
        self.assertEqual(caught.exception.code, 'E_EXTRINSIC_IO')


class ModelDriftTest(unittest.TestCase):
    def test_matching_model_passes(self):
        ext = ex.load(EXTRINSICS)
        ok, detail = ex.check_observed(ext, ext.base_from_sensor_xyz, ext.base_from_sensor_rpy)
        self.assertTrue(ok, detail)
        self.assertEqual(detail, 'ok')

    def test_shifted_model_fails(self):
        ext = ex.load(EXTRINSICS)
        shifted = list(ext.base_from_sensor_xyz)
        shifted[2] += 0.038  # 雷达 0.34 vs 实测 0.378 那一型的安装差异
        ok, detail = ex.check_observed(ext, shifted, ext.base_from_sensor_rpy)
        self.assertFalse(ok)
        self.assertEqual(detail, ex.MODEL_DRIFT)


class SingleSourceTest(unittest.TestCase):
    """仓内不得再有第二处 T2 数值来源。"""

    # 例外必须写清理由，且只能是一条：
    # 30_3rd/lio_relay.launch 的 identity body→base_link 属 v7 SCAN 线的可视化连通，
    # 不进 v9.1 EST 链；lite3_scan 已用 lio_relay_sim.launch 规避重复边，
    # 并有 v_tf_edge_conflict.sh 作负控。R2-03 不改 30_3rd（不在授权面）。
    ALLOWED_EDGE_FILES = {
        'ws/src/30_3rd/plan_manage/launch/lio_relay.launch',
        # deeprobotics 第三方 launch 的 `base_link→body`（反向、0.243/0.1767/-90°），
        # 属 mini 机型自带 URDF 连通，不在 v9.1 EST 链；与本链同跑会成环，
        # 由 tf_chain_audit 运行期判（不在 R2-03 授权面，不擅改第三方）。
        'ws/src/30_perception/deeprobotics_local_height_map/launch/height_map_mini.launch',
    }
    # 节点自身保留旧参数名是为了**拒绝**它，不是使用它。
    ALLOWED_LEGACY_FILES = {'navigation/platform/nav_platform/framework/nodes/localization_node.py'}

    # 反向边（base_link→body）同样会与本链成环，运行时由 tf_chain_audit 判，
    # 静态面也要认出来，否则"零命中"只是因为没匹配到这个方向。
    BODY_EDGE_ANY = re.compile(r'\b(?:body\s+/?(?:base_link)|base_link\s+/?(?:body))\b')

    ROOTS = ('ws/src', 'subprojects/simulation/ws/src', 'scripts')
    SUFFIXES = ('.launch', '.xml', '.yaml', '.py', '.json', '.sh')
    COMMENT = re.compile(r'<!--.*?-->', re.S)

    def _iter_sources(self):
        for root in self.ROOTS:
            base = os.path.join(REPO, root)
            for dirpath, dirnames, filenames in os.walk(base):
                dirnames[:] = [d for d in dirnames
                               if d not in ('build', 'install', 'devel', '__pycache__')]
                for name in filenames:
                    if name.endswith(self.SUFFIXES):
                        yield os.path.join(dirpath, name)

    def test_no_legacy_t2_parameter(self):
        offenders = []
        for path in self._iter_sources():
            rel = os.path.relpath(path, REPO)
            if rel in self.ALLOWED_LEGACY_FILES or '/tests/' in rel:
                continue
            with open(path, encoding='utf-8', errors='replace') as stream:
                text = self.COMMENT.sub('', stream.read())
            for marker in ('sensor_to_base_xyz', 'sensor_to_base_rpy'):
                if marker in text:
                    offenders.append('%s: %s' % (rel, marker))
        self.assertEqual(offenders, [], '旧的 T2 参数仍在：%s' % offenders)

    XML_NODE = re.compile(r'<node\b[^>]*>', re.S)
    BODY_EDGE = re.compile(r'\bbody\s+/?(?:base_link)\b')

    def test_no_hardcoded_body_to_base_edge(self):
        """静态边写死在启动文件里，等于又造一个 T2 来源（旧 m2_mapping 的雷达口径）。"""
        offenders = self.scan_edges(self.ALLOWED_EDGE_FILES)
        self.assertEqual(offenders, [], '仍有写死的 body→base_link 静态边：%s' % offenders)

    def test_scan_catches_the_known_exception(self):
        """阳性对照：把白名单摘掉，扫描器必须把 lio_relay.launch 那条 identity 边报出来。

        没有这条，`test_no_hardcoded_body_to_base_edge` 的"零命中"可能只是扫描器没工作。
        """
        offenders = self.scan_edges(set())
        self.assertTrue(any('lio_relay.launch' in item for item in offenders),
                        '扫描器漏掉了已知的 identity body→base_link：%s' % offenders)

    def scan_edges(self, allowed):
        """返回写死 body↔base_link 静态边的位置；`allowed` 是已知例外文件集。"""
        offenders = []
        for path in self._iter_sources():
            rel = os.path.relpath(path, REPO)
            if rel in allowed or '/tests/' in rel:
                continue
            with open(path, encoding='utf-8', errors='replace') as stream:
                text = self.COMMENT.sub('', stream.read())
            if path.endswith(('.launch', '.xml')):
                # node 标签常跨行（args 在第二行），按整个元素匹配，不能只看单行。
                for tag in self.XML_NODE.findall(text):
                    if 'static_transform_publisher' in tag and self.BODY_EDGE_ANY.search(tag):
                        offenders.append('%s: %s' % (rel, ' '.join(tag.split())[:90]))
                continue
            for line in text.splitlines():
                stripped = line.strip()
                if stripped.startswith('#'):
                    continue
                if ('static_transform_publisher' in stripped
                        and self.BODY_EDGE_ANY.search(stripped)):
                    offenders.append('%s: %s' % (rel, stripped[:90]))
        return offenders


if __name__ == '__main__':
    unittest.main()
