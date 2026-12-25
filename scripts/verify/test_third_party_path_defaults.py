#!/usr/bin/env python3
"""Regression tests for active validation scripts' third-party domain roots."""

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
TP_DRIVERS_RE = re.compile(r'^TP_DRIVERS="\$\{TP_NAV%/}/robots/drivers"$', re.M)
TP_LOCALIZATION_RE = re.compile(r'^TP_LOCALIZATION="\$\{TP_NAV%/}/algorithms/localization"$', re.M)
TP_PERCEPTION_RE = re.compile(r'^TP_PERCEPTION="\$\{TP_NAV%/}/algorithms/perception"$', re.M)
EXPORT_RE = re.compile(r'^export ROS1_SLAM_THIRD_PARTY_ROOT="\$TP_NAV"$', re.M)


PACKAGE_PATHS = (
    'navigation/robots/drivers/livox_ros_driver2',
    'navigation/robots/drivers/lslidar_driver',
    'navigation/robots/drivers/lslidar_msgs',
    'navigation/robots/drivers/message_transformer',
    'navigation/algorithms/localization/fast_gicp',
    'navigation/algorithms/localization/hdl_global_localization',
    'navigation/algorithms/localization/hdl_localization',
    'navigation/algorithms/localization/ndt_omp',
    'navigation/algorithms/perception/elevation_mapping',
    'navigation/algorithms/perception/message_logger',
    'navigation/algorithms/perception/libraries/kindr',
    'navigation/algorithms/perception/libraries/kindr_ros/kindr_msgs',
    'navigation/algorithms/perception/libraries/kindr_ros/kindr_ros',
    'navigation/algorithms/perception/libraries/kindr_ros/kindr_rviz_plugins',
    'navigation/algorithms/perception/libraries/kindr_ros/multi_dof_joint_trajectory_rviz_plugins',
)


class ThirdPartyLayoutTest(unittest.TestCase):
    def test_active_packages_live_in_responsibility_domains(self):
        self.assertFalse((ROOT / 'navigation/vendored').exists())
        for relative in PACKAGE_PATHS:
            with self.subTest(package=relative):
                directory = ROOT / relative
                self.assertTrue(
                    (directory / 'package.xml').is_file()
                    or (directory / 'package_ROS1.xml').is_file(),
                    directory,
                )


class ThirdPartyPathDefaultsTest(unittest.TestCase):
    def test_active_scripts_use_explicit_domain_roots(self):
        for relative in SCRIPTS:
            with self.subTest(script=relative):
                text = (ROOT / relative).read_text(encoding='utf-8')
                self.assertRegex(text, TP_NAV_RE)
                self.assertRegex(text, TP_DRIVERS_RE)
                self.assertRegex(text, TP_LOCALIZATION_RE)
                self.assertRegex(text, TP_PERCEPTION_RE)
                self.assertRegex(text, EXPORT_RE)
                self.assertNotIn('/home/jack/ros1-slam-archive', text)
                self.assertNotIn('navigation/vendored', text)

    def test_default_and_explicit_roots_resolve(self):
        relative = SCRIPTS[0]
        text = (ROOT / relative).read_text(encoding='utf-8')
        assignments = '\n'.join((
            TP_NAV_RE.search(text).group(0),
            TP_DRIVERS_RE.search(text).group(0),
            TP_LOCALIZATION_RE.search(text).group(0),
            TP_PERCEPTION_RE.search(text).group(0),
            EXPORT_RE.search(text).group(0),
            'printf "%s\\n%s\\n%s\\n%s\\n" "$TP_DRIVERS" "$TP_LOCALIZATION" '
            '"$TP_PERCEPTION" "$ROS1_SLAM_THIRD_PARTY_ROOT"',
        ))
        repo_root = '/workspace/ros1-slam'
        cases = (
            ({}, [
                '/workspace/ros1-slam/navigation/robots/drivers',
                '/workspace/ros1-slam/navigation/algorithms/localization',
                '/workspace/ros1-slam/navigation/algorithms/perception',
                '/workspace/ros1-slam/navigation',
            ]),
            ({'ROS1_SLAM_THIRD_PARTY_ROOT': '/tmp/vendor navigation/'}, [
                '/tmp/vendor navigation/robots/drivers',
                '/tmp/vendor navigation/algorithms/localization',
                '/tmp/vendor navigation/algorithms/perception',
                '/tmp/vendor navigation/',
            ]),
        )
        for extra_env, expected in cases:
            with self.subTest(root=extra_env):
                env = {key: value for key, value in os.environ.items()
                       if key != 'ROS1_SLAM_THIRD_PARTY_ROOT'}
                env.update(extra_env)
                result = subprocess.run(
                    ['bash', '-c', 'ROOT="$1"; ' + assignments, 'path-test', repo_root],
                    check=True, capture_output=True, text=True, env=env)
                self.assertEqual(result.stdout.splitlines(), expected)


if __name__ == '__main__':
    unittest.main()
