"""载体模式判定：内部载体唯一、外部物理载体不得与内部载体并存。

为什么单独测：m2/LIO 那套图刻意不含 carrier（物理载体在图外由 gazebo 插件驱动），
而 app 校验过去要求「图里必须有 carrier 实例」，两者天然冲突。这条把三种组合钉住。
"""
import sys
import tempfile
from pathlib import Path

import unittest

import yaml

_PKG_SRC = Path(__file__).resolve().parents[3] / 'src'
if _PKG_SRC.is_dir() and str(_PKG_SRC) not in sys.path:
    sys.path.insert(0, str(_PKG_SRC))

_BASE = Path(__file__).resolve().parent.parent
for _entry in ('', 'nodes'):
    sys.path.insert(0, str(_BASE / _entry) if _entry else str(_BASE))

import app_runner_prepare as prep  # noqa: E402
from nav_platform.assembly import config  # noqa: E402

_ROOT = Path(__file__).resolve().parents[5]
_NIST_APP = (_ROOT / 'navigation/platform/nav_platform/framework/fixtures/apps/'
             'nist_sensor_3d.yaml')


def graph(instances=None, external=None):
    return {'instances': instances or {}, 'external': external or {}}


def carrier_params(app_path, root=_ROOT):
    prepared = prep.prepare_execution(str(app_path), root=str(root))
    return next(instance['params'] for instance in prepared['plan']['instances']
                if instance['id'] == 'carrier')


class CarrierModeTests(unittest.TestCase):
    def test_internal_gazebo_carrier_matches(self):
        g = graph({'carrier': {'component': 'v8.fw.gazebo_carrier3d'}})
        self.assertFalse(prep.resolve_carrier_mode({'carrier': {'backend': 'gazebo'}}, g))

    def test_internal_backend_mismatch_is_rejected(self):
        g = graph({'carrier': {'component': 'v8.fw.carrier3d'}})
        with self.assertRaises(config.FrameworkError) as caught:
            prep.resolve_carrier_mode({'carrier': {'backend': 'gazebo'}}, g)
        self.assertEqual(caught.exception.code, 'E_EXEC_BACKEND')

    def test_external_carrier_without_internal_instance_is_accepted(self):
        g = graph({}, {'cmd': '/cmd_vel'})
        self.assertTrue(prep.resolve_carrier_mode(
            {'carrier': {'backend': 'gazebo', 'external': True}}, g))

    def test_external_carrier_with_internal_instance_is_rejected(self):
        g = graph({'carrier': {'component': 'v8.fw.gazebo_carrier3d'}}, {'cmd': '/cmd_vel'})
        with self.assertRaises(config.FrameworkError) as caught:
            prep.resolve_carrier_mode({'carrier': {'backend': 'gazebo', 'external': True}}, g)
        self.assertEqual(caught.exception.code, 'E_EXEC_BACKEND')

    def test_external_carrier_requires_declared_external_ports(self):
        with self.assertRaises(config.FrameworkError) as caught:
            prep.resolve_carrier_mode({'carrier': {'backend': 'gazebo', 'external': True}}, graph())
        self.assertEqual(caught.exception.code, 'E_EXEC_BACKEND')

    def test_graph_without_carrier_still_rejected_for_internal_app(self):
        with self.assertRaises(config.FrameworkError) as caught:
            prep.resolve_carrier_mode({'carrier': {'backend': 'gazebo'}}, graph())
        self.assertEqual(caught.exception.code, 'E_EXEC_BACKEND')


class CarrierParameterTests(unittest.TestCase):
    def test_nist_app_carrier_window_reaches_plan(self):
        params = carrier_params(_NIST_APP)
        self.assertEqual(params['snap_m'], 0.25)
        self.assertEqual(params['body_radius_m'], 0.15)

    def test_app_carrier_values_override_graph_defaults(self):
        raw = yaml.safe_load(_NIST_APP.read_text())
        raw['carrier']['snap_m'] = 0.4
        raw['carrier']['body_radius_m'] = 0.22
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'app.yaml'
            path.write_text(yaml.safe_dump(raw))
            params = carrier_params(path)
        self.assertEqual(params['snap_m'], 0.4)
        self.assertEqual(params['body_radius_m'], 0.22)


if __name__ == '__main__':
    unittest.main()
