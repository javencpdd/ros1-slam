#!/usr/bin/env python3
"""Regression tests for the active validation scripts' vendored source root."""

import os
from pathlib import Path
import re
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = (
    'navigation/algorithms/localization/localization/verify/v_fd_h_name_contract.sh',
    'navigation/algorithms/planning/local/3d/scan_planner/plan_manage/verify/v_scan_o1.sh',
    'navigation/algorithms/planning/local/3d/scan_planner/plan_manage/verify/v_tf_edge_conflict.sh',
    'subprojects/simulation/ws/src/gazebo_sim/verify/v_w3_terrain_design_contract.sh',
    'subprojects/simulation/ws/src/gazebo_sim/verify/retake_driver.sh',
)

TP_NAV_RE = re.compile(r'^TP_NAV="\$\{ROS1_SLAM_THIRD_PARTY_ROOT:-\$ROOT/navigation\}"$', re.M)
TP_ROOT_RE = re.compile(r'^TP_ROOT="\$\{TP_NAV%/\}/vendored"$', re.M)
EXPORT_RE = re.compile(r'^export ROS1_SLAM_THIRD_PARTY_ROOT="\$TP_NAV"$', re.M)


class VendoredPathDefaultsTest(unittest.TestCase):
    def test_active_scripts_use_navigation_root_and_append_vendored(self):
        for relative in SCRIPTS:
            with self.subTest(script=relative):
                text = (ROOT / relative).read_text(encoding='utf-8')
                self.assertRegex(text, TP_NAV_RE)
                self.assertRegex(text, TP_ROOT_RE)
                self.assertRegex(text, EXPORT_RE)
                self.assertNotIn('/home/jack/ros1-slam-archive', text)

    def test_default_and_explicit_roots_resolve(self):
        relative = SCRIPTS[0]
        text = (ROOT / relative).read_text(encoding='utf-8')
        assignments = '\n'.join((TP_NAV_RE.search(text).group(0),
                                 TP_ROOT_RE.search(text).group(0),
                                 EXPORT_RE.search(text).group(0),
                                 'printf "%s\\n%s\\n" "$TP_ROOT" "$ROS1_SLAM_THIRD_PARTY_ROOT"'))
        repo_root = '/workspace/ros1-slam'
        cases = (
            ({}, '/workspace/ros1-slam/navigation/vendored',
             '/workspace/ros1-slam/navigation'),
            ({'ROS1_SLAM_THIRD_PARTY_ROOT': '/tmp/vendor navigation/'},
             '/tmp/vendor navigation/vendored', '/tmp/vendor navigation/'),
        )
        for extra_env, expected_path, expected_env in cases:
            with self.subTest(root=extra_env):
                env = {key: value for key, value in os.environ.items()
                       if key != 'ROS1_SLAM_THIRD_PARTY_ROOT'}
                env.update(extra_env)
                result = subprocess.run(
                    ['bash', '-c', 'ROOT="$1"; ' + assignments, 'path-test', repo_root],
                    check=True, capture_output=True, text=True, env=env)
                self.assertEqual(result.stdout.splitlines(), [expected_path, expected_env])


if __name__ == '__main__':
    unittest.main()
