"""独立自检：运动学检查（无 ROS、无地图表示依赖）。"""
import sys
import unittest

import trajectory_validation as tv


def robot(level='tested'):
    def item(value, unit='m'):
        out = {'value': value, 'unit': unit, 'source': 'test', 'level': level,
               'composition_use': 'prohibited' if level == 'declared' else 'allowed'}
        if level == 'tested':
            out['report'] = 'reports/test.json'
        return out
    return {
        'schema_version': 1,
        'robot_id': 'r1',
        'reference_point': {'frame': 'base_link', 'xyz': [0, 0, 0]},
        'footprint': {'type': 'circle', 'radius_m': 0.2, 'height_m': 0.4},
        'kinematics': 'quadruped_kinematic',
        'capability': {
            'max_slope_deg': item(15.0, 'deg'),
            'max_step_height_m': item(0.08),
            'min_clearance_m': item(0.2),
        },
        'brake': {'max_decel_mps2': 1.0, 'latency_s': 0.1, 'source': 'test',
                  'level': 'tested', 'composition_use': 'allowed', 'report': 'reports/b.json'},
    }


class KinematicsTest(unittest.TestCase):
    def test_import_no_ros(self):
        self.assertNotIn('rospy', sys.modules)

    def test_within_limits(self):
        traj = [(-2.0, 0.0, 0.0, 0.0), (-1.5, 0.0, 0.0, 2.0), (-1.0, 0.0, 0.0, 4.0)]
        self.assertEqual(tv.check_kinematics(traj, robot()), [])

    def test_step_violation(self):
        codes = {v[0] for v in tv.check_kinematics(
            [(1.5, 0.0, 0.0, 0.0), (2.0, 0.0, 0.6, 4.0)], robot())}
        self.assertIn('E_TRAJ_STEP', codes)

    def test_iron_rule_declared_prohibited(self):
        with self.assertRaises(tv.KinematicsError) as caught:
            tv.check_kinematics([(0, 0, 0, 0), (1, 0, 0, 1)], robot(level='declared'))
        self.assertEqual(caught.exception.code, 'E_TRAJ_CAPABILITY_UNVERIFIED')


if __name__ == '__main__':
    unittest.main()
