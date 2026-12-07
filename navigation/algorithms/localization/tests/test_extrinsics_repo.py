"""仓内一致性：标定数据须与 LIO/URDF 同源，且不得再有第二处 T2 数值来源。"""
import math
import re
import unittest
from pathlib import Path

from navigation_localization import extrinsics as ex

REPO = Path(__file__).resolve().parents[4]
CALIBRATION = (REPO / 'navigation/robots/lite3_calibration/calibration/'
               'robot_extrinsics.json')
PRODUCTION_LIO = (REPO / 'navigation/algorithms/mapping/lite3_slam/config/'
                  'faster_lio_outdoor.yaml')
SIM_LIO = (REPO / 'subprojects/simulation/ws/src/lite3_gazebo_sim/config/'
           'faster_lio_sim.yaml')
URDF = (REPO / 'subprojects/simulation/ws/src/lite3_gazebo_sim/urdf/'
        'lite3_planar.urdf.xacro')

REAL = dict(execution_mode='real_robot', robot_model='lite3', sensor_set='mid360',
            estimator_mode='faster_lio', extrinsic_est_en=True, robot_id='lite3')
SIM_SELECT = dict(execution_mode='simulation', robot_model='lite3', sensor_set='mid360',
                  estimator_mode='faster_lio', extrinsic_est_en=False,
                  robot_id='generic_sim')


def document():
    return ex.load(CALIBRATION)


def extrinsic_t(path):
    pattern = re.compile(r'extrinsic_T:\s*\[([^\]]+)\]')
    found = pattern.search(path.read_text(encoding='utf-8'))
    if found is None:
        raise AssertionError('%s 里找不到 extrinsic_T' % path)
    return [float(value) for value in found.group(1).split(',')]


class SourceConsistencyTests(unittest.TestCase):
    def test_production_body_matches_lio_config(self):
        profile = ex.select(document(), **REAL)
        for index, value in enumerate(extrinsic_t(PRODUCTION_LIO)):
            self.assertAlmostEqual(profile.body_from_sensor_xyz[index], value, places=6,
                                   msg='生产 Profile 与 faster_lio_outdoor.yaml 的 '
                                       'extrinsic_T 不一致（第 %d 项）' % index)

    def test_sim_body_matches_lio_config(self):
        profile = ex.select(document(), **SIM_SELECT)
        values = extrinsic_t(SIM_LIO)
        self.assertEqual(values, [0.0, 0.0, 0.0],
                         '仿真 LIO 应使用零平移 extrinsic_T')
        for index, value in enumerate(values):
            self.assertAlmostEqual(profile.body_from_sensor_xyz[index], value, places=6,
                                   msg='仿真 Profile 与 faster_lio_sim.yaml 的 '
                                       'extrinsic_T 不一致（第 %d 项）' % index)

    def test_base_from_sensor_matches_urdf(self):
        text = URDF.read_text(encoding='utf-8')
        props = dict(re.findall(r'<xacro:property name="([\w_]+)" value="([^"]*)"/>', text))
        self.assertIn('lidar_z', props, 'URDF 里找不到 lidar_z 定义')
        self.assertIn('lidar_pitch_deg', props, 'URDF 里找不到 lidar_pitch_deg 定义')
        base = document().base_from_sensor_xyz
        pitch = document().base_from_sensor_rpy[1]
        self.assertAlmostEqual(base[2], float(props['lidar_z']), places=6,
                               msg='外参文件的安装高与 URDF lidar_z 不一致')
        self.assertAlmostEqual(pitch, math.radians(float(props['lidar_pitch_deg'])),
                               places=9,
                               msg='外参文件的安装俯仰与 URDF lidar_pitch_deg 不一致')

    def test_shifted_urdf_model_is_reported_as_drift(self):
        profile = ex.select(document(), **REAL)
        shifted = list(profile.base_from_sensor_xyz)
        shifted[2] += 0.038  # 雷达 0.34 vs 实测 0.378 那一型的安装差异
        ok, detail = ex.check_observed(profile, shifted, profile.base_from_sensor_rpy)
        self.assertFalse(ok)
        self.assertEqual(detail, ex.MODEL_DRIFT)


class SingleSourceTests(unittest.TestCase):
    """仓内不得再有第二处 T2 数值来源。"""

    ALLOWED_EDGE_FILES = {
        'navigation/vendored/30_3rd/plan_manage/launch/lio_relay.launch',
        'ws/src/30_perception/deeprobotics_local_height_map/launch/height_map_mini.launch',
    }
    # 节点自身保留旧参数名是为了拒绝它，不是使用它。
    ALLOWED_LEGACY_FILES = {
        'navigation/platform/nav_platform/framework/nodes/localization_node.py',
    }
    BODY_EDGE_ANY = re.compile(r'\b(?:body\s+/?(?:base_link)|base_link\s+/?(?:body))\b')
    BODY_EDGE = re.compile(r'\bbody\s+/?(?:base_link)\b')
    XML_NODE = re.compile(r'<node\b[^>]*>', re.S)
    COMMENT = re.compile(r'<!--.*?-->', re.S)

    ROOTS = ('navigation', 'ws/src', 'subprojects/simulation/ws/src', 'scripts')
    SUFFIXES = ('.launch', '.xml', '.yaml', '.py', '.json', '.sh')

    def _iter_sources(self):
        for root in self.ROOTS:
            base = REPO / root
            for path in base.rglob('*'):
                if not path.is_file() or path.suffix not in self.SUFFIXES:
                    continue
                if any(part in ('build', 'install', 'devel', '__pycache__')
                       for part in path.parts):
                    continue
                yield path

    def test_no_legacy_t2_parameter(self):
        offenders = []
        for path in self._iter_sources():
            rel = str(path.relative_to(REPO))
            if rel in self.ALLOWED_LEGACY_FILES or '/tests/' in rel:
                continue
            text = self.COMMENT.sub('', path.read_text(encoding='utf-8', errors='replace'))
            for marker in ('sensor_to_base_xyz', 'sensor_to_base_rpy'):
                if marker in text:
                    offenders.append('%s: %s' % (rel, marker))
        self.assertEqual(offenders, [], '旧的 T2 参数仍在：%s' % offenders)

    def test_no_hardcoded_body_to_base_edge(self):
        offenders = self.scan_edges(self.ALLOWED_EDGE_FILES)
        self.assertEqual(offenders, [], '仍有写死的 body→base_link 静态边：%s' % offenders)

    def test_scan_catches_the_known_exception(self):
        """阳性对照：摘掉白名单后扫描器必须报出 lio_relay.launch 的已知边。"""
        offenders = self.scan_edges(set())
        self.assertTrue(any('lio_relay.launch' in item for item in offenders),
                        '扫描器漏掉了已知的 identity body→base_link：%s' % offenders)

    def scan_edges(self, allowed):
        offenders = []
        for path in self._iter_sources():
            rel = str(path.relative_to(REPO))
            if rel in allowed or '/tests/' in rel:
                continue
            text = self.COMMENT.sub('', path.read_text(encoding='utf-8', errors='replace'))
            if path.suffix in ('.launch', '.xml'):
                for tag in self.XML_NODE.findall(text):
                    if ('static_transform_publisher' in tag
                            and self.BODY_EDGE_ANY.search(tag)):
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
