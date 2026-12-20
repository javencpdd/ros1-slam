"""独立自检：能力查询/证据适用性（无 ROS）。"""
import sys
import unittest

import robots_capability as cap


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
        'brake': dict({'max_decel_mps2': 1.0, 'latency_s': 0.1, 'source': 'test',
                       'level': level,
                       'composition_use': 'prohibited' if level == 'declared' else 'allowed'},
                      **({'report': 'reports/b.json'} if level == 'tested' else {})),
    }


class CapabilityTest(unittest.TestCase):
    def test_import_no_ros(self):
        self.assertNotIn('rospy', sys.modules)

    def test_query_tested(self):
        q = cap.query_capabilities(robot())
        self.assertEqual(q['robot_id'], 'r1')
        self.assertEqual(q['capabilities']['max_slope_deg'], 15.0)
        self.assertEqual(q['brake']['max_decel_mps2'], 1.0)
        self.assertEqual(q['unverified'], [])

    def test_declared_prohibited_is_unverified_not_value(self):
        q = cap.query_capabilities(robot(level='declared'))
        self.assertNotIn('max_slope_deg', q['capabilities'])
        self.assertIn('max_slope_deg', q['unverified'])

    def test_tested_prohibited_rejected_and_latency_not_decel(self):
        value = robot(level='tested')
        value['capability']['max_step_height_m']['composition_use'] = 'prohibited'
        q = cap.query_capabilities(value)
        self.assertNotIn('max_step_height_m', q['capabilities'])
        self.assertIn('max_step_height_m', q['unverified'])
        self.assertEqual(q['brake']['max_decel_mps2'], 1.0)
        self.assertEqual(q['brake']['latency_s'], 0.1)

    def test_lite3_declared_profile_is_never_usable_capability(self):
        import json
        from pathlib import Path
        profile = json.loads((Path(__file__).resolve().parents[3] /
                              'platform/nav_platform/configs/robot/lite3_robot_v2.json')
                             .read_text(encoding='utf-8'))
        q = cap.query_capabilities(profile)
        self.assertEqual(q['capabilities'], {})
        self.assertEqual(q['brake'], {})
        self.assertIn('max_step_height_m', q['unverified'])
        self.assertIn('brake.latency_s', q['unverified'])

    def test_safety_limits_only_tighten(self):
        q = cap.query_capabilities(robot(), {'max_slope_deg': 10.0, 'min_clearance_m': 0.3})
        self.assertEqual(q['capabilities']['max_slope_deg'], 10.0)
        self.assertEqual(q['capabilities']['min_clearance_m'], 0.3)

    def test_assess_unknown_is_not_allowed(self):
        out = cap.assess_capabilities(robot(level='declared'), {'max_slope_deg': 5.0})
        self.assertFalse(out['allowed'])
        self.assertEqual(out['reasons'][0]['code'], 'E_ROBOT_UNVERIFIED')

    def test_invalid_profile(self):
        bad = robot()
        bad['robot_id'] = '!!'
        with self.assertRaises(cap.CapabilityError) as caught:
            cap.query_capabilities(bad)
        self.assertEqual(caught.exception.code, 'E_ENF_ROBOT_INVALID')


if __name__ == '__main__':
    unittest.main()
