"""F5: robot profile gating and command/telemetry port contract."""
import sys as _sys
from pathlib import Path as _Path

_BASE = _Path(__file__).resolve().parent.parent
for _entry in ('', 'nodes', 'tools', 'smokes'):
    _sys.path.insert(0, str(_BASE / _entry) if _entry else str(_BASE))
import copy
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
FRAMEWORK = HERE.parent
sys.path.insert(0, str(FRAMEWORK))
_PKG_SRC = Path(__file__).resolve().parents[2] / 'src'  # 源码树直跑；安装态由 dist-packages 提供
if _PKG_SRC.is_dir() and str(_PKG_SRC) not in sys.path:
    sys.path.insert(0, str(_PKG_SRC))
from nav_platform.assembly import config  # noqa: E402
from nav_platform.assembly import graph as graph_mod  # noqa: E402
from nav_platform.assembly import render  # noqa: E402
import robot  # noqa: E402

MANIFESTS = FRAMEWORK / 'fixtures' / 'manifests'
G2D = FRAMEWORK / 'fixtures' / 'graphs' / 'graph_2d.yaml'
ROBOT_PROFILE = FRAMEWORK.parent / 'contracts' / 'fixtures' / 'robot_design.json'
ROBOT_B = FRAMEWORK / 'fixtures' / 'robot_test_b.json'
ROBOT_V2_PROFILE = FRAMEWORK.parent / 'contracts' / 'fixtures' / 'robot_v2_declared.json'
ROBOT_V2_TESTED = FRAMEWORK.parent / 'contracts' / 'fixtures' / 'robot_v2_tested_fixture.json'


class RobotTests(unittest.TestCase):
    def test_declared_profile_cannot_drive_planning(self):
        profile = robot.load_profile(ROBOT_PROFILE)
        with self.assertRaises(config.FrameworkError) as caught:
            robot.limits(profile)
        self.assertEqual(caught.exception.code, 'E_ROBOT_UNVERIFIED')

    def test_tested_profile_limits(self):
        profile = robot.load_profile(ROBOT_B)
        limits = robot.limits(profile)
        self.assertEqual(limits['max_step_height_m'], 0.1)
        self.assertEqual(limits['max_slope_deg'], 20.0)
        self.assertEqual(limits['max_decel_mps2'], 1.2)

    def test_v2_declared_loads_but_cannot_drive_planning(self):
        profile = robot.load_profile(ROBOT_V2_PROFILE)
        self.assertEqual(profile['model'], 'Lite3')
        with self.assertRaises(config.FrameworkError) as caught:
            robot.limits(profile)
        self.assertEqual(caught.exception.code, 'E_ROBOT_UNVERIFIED')

    def test_v2_tested_limits_keep_the_v1_consumer_surface(self):
        profile = robot.load_profile(ROBOT_V2_TESTED)
        limits = robot.limits(profile)
        self.assertEqual(sorted(limits), sorted(robot.CAPABILITY + ('max_decel_mps2', 'latency_s')))
        self.assertEqual(limits['max_step_height_m'], 0.1)
        self.assertEqual(limits['max_slope_deg'], 20.0)

    def test_adapter_ports(self):
        catalog = config.load_components(MANIFESTS)
        for component_id in ('nav.fw.robot', 'nav.fw.robot_test_b'):
            ports = robot.adapter_ports(catalog['components'][component_id])
            self.assertEqual(ports['command']['type'], 'geometry_msgs/TwistStamped')
            self.assertEqual(sorted(ports['telemetry']), ['imu', 'odom'])
        broken = copy.deepcopy(catalog['components']['nav.fw.robot_test_b'])
        broken['outputs'] = []
        with self.assertRaises(config.FrameworkError) as caught:
            robot.adapter_ports(broken)
        self.assertEqual(caught.exception.code, 'E_ROBOT_PORTS')

    def test_robot_switch_changes_launch_not_ports(self):
        catalog = config.load_components(MANIFESTS)
        value = config.load_graph(G2D)
        switched = copy.deepcopy(value)
        switched['instances']['robot']['component'] = 'nav.fw.robot_test_b'
        before = graph_mod.check(value, catalog)
        after = graph_mod.check(switched, catalog)
        self.assertEqual(before['command_writers'], after['command_writers'])
        plan = render.render_plan(switched, catalog, after)
        instance = next(item for item in plan['instances'] if item['id'] == 'robot')
        self.assertEqual(instance['component'], 'nav.fw.robot_test_b')
        self.assertEqual(instance['launch']['type'], 'robot_test_b')
        self.assertTrue(instance['launch']['test_double'])


if __name__ == '__main__':
    unittest.main()
