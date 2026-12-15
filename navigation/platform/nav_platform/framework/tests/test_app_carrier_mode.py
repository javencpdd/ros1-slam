"""载体模式判定：内部载体唯一、外部物理载体不得与内部载体并存。

为什么单独测：m2/LIO 那套图刻意不含 carrier（物理载体在图外由 gazebo 插件驱动），
而 app 校验过去要求「图里必须有 carrier 实例」，两者天然冲突。这条把三种组合钉住。
"""
import sys
import tempfile
from pathlib import Path

import unittest
from unittest import mock

import yaml

_PKG_SRC = Path(__file__).resolve().parents[3] / 'src'
if _PKG_SRC.is_dir() and str(_PKG_SRC) not in sys.path:
    sys.path.insert(0, str(_PKG_SRC))

_BASE = Path(__file__).resolve().parent.parent
for _entry in ('', 'nodes'):
    sys.path.insert(0, str(_BASE / _entry) if _entry else str(_BASE))

import app_runner_execute as runner  # noqa: E402
import app_runner_prepare as prep  # noqa: E402
from nav_platform.assembly import app_config, config  # noqa: E402

_ROOT = Path(__file__).resolve().parents[5]
_NIST_APP = (_ROOT / 'navigation/platform/nav_platform/framework/fixtures/apps/'
             'nist_sensor_3d.yaml')
_SAFETY_APP = (_ROOT / 'navigation/platform/nav_platform/framework/fixtures/apps/'
               'nist_sensor_3d_safety.yaml')


def graph(instances=None, external=None):
    return {'instances': instances or {}, 'external': external or {}}


def carrier_params(app_path, root=_ROOT):
    prepared = prep.prepare_execution(str(app_path), root=str(root))
    return next(instance['params'] for instance in prepared['plan']['instances']
                if instance['id'] == 'carrier')


class CarrierModeTests(unittest.TestCase):
    def test_internal_gazebo_carrier_matches(self):
        g = graph({'carrier': {'component': 'nav.fw.gazebo_carrier3d'}})
        self.assertFalse(prep.resolve_carrier_mode({'carrier': {'backend': 'gazebo'}}, g))

    def test_internal_backend_mismatch_is_rejected(self):
        g = graph({'carrier': {'component': 'nav.fw.carrier3d'}})
        with self.assertRaises(config.FrameworkError) as caught:
            prep.resolve_carrier_mode({'carrier': {'backend': 'gazebo'}}, g)
        self.assertEqual(caught.exception.code, 'E_EXEC_BACKEND')

    def test_external_carrier_without_internal_instance_is_accepted(self):
        g = graph({}, {'cmd': '/cmd_vel'})
        self.assertTrue(prep.resolve_carrier_mode(
            {'carrier': {'backend': 'gazebo', 'external': True}}, g))

    def test_external_carrier_with_internal_instance_is_rejected(self):
        g = graph({'carrier': {'component': 'nav.fw.gazebo_carrier3d'}}, {'cmd': '/cmd_vel'})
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


class FixtureInputTests(unittest.TestCase):
    def test_opt_in_is_required(self):
        self.assertFalse(prep.layer1_fixture_inputs({}, {}, True, False))

    def test_opt_in_is_bounded_to_the_kinematic_fixture(self):
        prepared = prep.prepare_execution(str(_NIST_APP), root=str(_ROOT))
        self.assertTrue(prepared['layer1_fixture_inputs'])
        raw = prepared['resolved']['app']
        with self.assertRaises(config.FrameworkError) as physical:
            prep.layer1_fixture_inputs(raw, prepared['graph'], True, False)
        self.assertEqual(physical.exception.code, 'E_EXEC_FIXTURE_INPUTS')
        with self.assertRaises(config.FrameworkError) as robot:
            prep.layer1_fixture_inputs(raw, prepared['graph'], False, True)
        self.assertEqual(robot.exception.code, 'E_EXEC_FIXTURE_INPUTS')

    def test_install_path_does_not_fall_back_to_source(self):
        reference = _NIST_APP.relative_to(_ROOT)
        with mock.patch.dict('os.environ', {'NAV_INSTALL_PREFIX': '/selected/install'}):
            self.assertEqual(
                app_config._path(reference, _ROOT),
                Path('/selected/install/share/nav_platform/framework/fixtures/apps') / reference.name,
            )


class SafetyFixtureInputTests(unittest.TestCase):
    """第一层 Safety 夹具：/cmd_vel 写者从 mux3d 换成 safety，放行口必须仍是唯一的。

    为什么单独测：`layer1_fixture_inputs` 只放行「合成控制流终止在自己的 mux」这一种形态；
    Safety 图里 mux3d 退化成候选出口，真正写 /cmd_vel 的是 safety_core。若不显式区分，
    要么 Safety 图永远起不来，要么把放行口放宽成任意 command_owner 都能过。
    """

    def test_safety_graph_passes_with_explicit_opt_in(self):
        prepared = prep.prepare_execution(str(_SAFETY_APP), root=str(_ROOT))
        self.assertTrue(prepared['layer1_fixture_inputs'])
        self.assertEqual(prep.safety.check_plan(prepared['plan'],
                                                prepared['catalog'])['command_owner'],
                         'safety')

    def test_safety_opt_in_is_required(self):
        raw = yaml.safe_load(_SAFETY_APP.read_text())
        raw.pop('safety_fixture_inputs')
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'app.yaml'
            path.write_text(yaml.safe_dump(raw))
            with self.assertRaises(config.FrameworkError) as caught:
                prep.prepare_execution(str(path), root=str(_ROOT))
        self.assertEqual(caught.exception.code, 'E_EXEC_FIXTURE_INPUTS')

    def test_other_command_owner_is_still_rejected(self):
        # 只认字面 'safety'：换成第四个写者（例如载体自带仲裁）不得借 Safety 的口过门。
        with mock.patch.object(prep.safety, 'check_plan',
                               return_value={'command_owner': 'carrier'}):
            with self.assertRaises(config.FrameworkError) as caught:
                prep.prepare_execution(str(_SAFETY_APP), root=str(_ROOT))
        self.assertEqual(caught.exception.code, 'E_EXEC_FIXTURE_INPUTS')

    def test_safety_instance_is_required_in_graph(self):
        # app 声明了 safety 夹具、owner 也报 safety，但图里没有名为 safety 的实例时仍拒：
        # 光有标记不算，必须图上真装着 nav.fw.safety_core。
        raw = yaml.safe_load(_NIST_APP.read_text())
        raw['safety_fixture_inputs'] = True
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'app.yaml'
            path.write_text(yaml.safe_dump(raw))
            with mock.patch.object(prep.safety, 'check_plan',
                                   return_value={'command_owner': 'safety'}):
                with self.assertRaises(config.FrameworkError) as caught:
                    prep.prepare_execution(str(path), root=str(_ROOT))
        self.assertEqual(caught.exception.code, 'E_EXEC_FIXTURE_INPUTS')


class MasterOwnershipTests(unittest.TestCase):
    def test_foreign_master_is_rejected_before_ros_writes(self):
        process = mock.Mock(pid=100, **{'poll.return_value': None})
        with mock.patch.object(runner, '_master_pid', return_value=200):
            with mock.patch.object(runner, '_is_child_process', return_value=False):
                with self.assertRaises(config.FrameworkError) as caught:
                    runner._wait_for_owned_master(process, 11761)
        self.assertEqual(caught.exception.code, 'E_EXEC_MASTER_OWNER')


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
