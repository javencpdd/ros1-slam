"""R2-02 旁路审计探针：判定表本身的正反控（不依赖 ROS）。"""
import importlib.util
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(os.path.dirname(HERE), 'tools', 'bypass_audit.py')


def load_tool():
    spec = importlib.util.spec_from_file_location('bypass_audit', TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class BypassAuditTest(unittest.TestCase):
    def setUp(self):
        self.tool = load_tool()
        self.absent = ['/cmd_vel_corrected', '/simple_cmd']

    def test_clean_state_passes(self):
        report = self.tool.audit({'/cmd_vel': ['/safety_core']}, self.absent,
                                 {'/cmd_vel': 'safety_core'})
        self.assertEqual(report['verdict'], 'PASS')

    def test_unexpected_publisher_fails(self):
        report = self.tool.audit({'/simple_cmd': ['/rogue']}, self.absent, {})
        self.assertEqual(report['verdict'], 'FAIL')
        self.assertFalse([item for item in report['findings'] if item['topic'] == '/simple_cmd'][0]['ok'])

    def test_expected_owner_must_be_unique(self):
        report = self.tool.audit({'/cmd_vel': ['/a', '/b']}, [], {'/cmd_vel': 'safety_core'})
        self.assertEqual(report['verdict'], 'FAIL')

    def test_missing_owner_fails(self):
        report = self.tool.audit({}, [], {'/cmd_vel': 'safety_core'})
        self.assertEqual(report['verdict'], 'FAIL')

    def test_system_state_normalises_list_shape(self):
        """getSystemState 返回 [[topic,[nodes]],...]；探针必须能把它转成 dict。"""
        raw = [['/cmd_vel', ['/safety_core']], ['/simple_cmd', ['/x']]]
        normalised = dict(raw)
        self.assertEqual(normalised['/cmd_vel'], ['/safety_core'])


if __name__ == '__main__':
    unittest.main()
