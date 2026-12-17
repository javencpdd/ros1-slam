#!/usr/bin/env python3
"""Whitelist contract for the console agent; no Docker or ROS required."""
import importlib.util
import ipaddress
import json
from pathlib import Path
import unittest

import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from paths import SIM_ROOT  # noqa: E402

STACKS = HERE / 'stacks.json'
SPEC = importlib.util.spec_from_file_location('console_agent', HERE / 'agent.py')
AGENT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AGENT)


class StackWhitelistTest(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(STACKS.read_text(encoding='utf-8'))
        self.stacks = {item['name']: item for item in self.data['stacks']}

    def test_required_demo_stacks(self):
        self.assertIn('sim_m1', self.stacks)
        self.assertIn('mapping_m1', self.stacks)
        self.assertIn('stairstudy', self.stacks)
        self.assertIn('sim_nist_s020x170', self.stacks)
        self.assertNotIn('sim_nist', self.stacks)
        self.assertIn('safety_mux', self.stacks)
        self.assertIn('bt_console', self.stacks)
        self.assertIn('voxel_stream', self.stacks)
        for stack in self.stacks.values():
            self.assertEqual(stack.get('category'), 'demo')
            self.assertTrue(stack.get('cmd'))
            self.assertTrue(stack.get('container'))
            self.assertNotIn(';', stack['cmd'])
            self.assertNotIn('&&', stack['cmd'])

    def test_world_choices_exist(self):
        package = SIM_ROOT / 'ws/src/gazebo_sim'
        sim = self.stacks['sim_m1']
        self.assertEqual(len(sim['world_choices']), 4)
        self.assertIn('{world}', sim['cmd_template'])
        for choice in sim['world_choices']:
            path = package / (choice.get('path') or choice['file'])
            self.assertTrue(path.exists(), choice['file'])
        study = self.stacks['stairstudy']
        self.assertEqual(len(study['world_choices']), 1)
        self.assertEqual(study['world_choices'][0]['file'], 'test_yard.world')
        self.assertEqual(study['world'], 'test_yard.world')
        self.assertIn('{world}', study['cmd_template'])
        for choice in study['world_choices']:
            self.assertTrue((package / 'assets/maps/fixtures' / choice['file']).exists(), choice['file'])
        self.assertTrue((package / 'assets/maps/fixtures/test_yard.world').exists())

    def test_build_stack_command_whitelist(self):
        stack = self.stacks['sim_m1']
        cmd, world, error = AGENT.build_stack_command(stack, 'demo_two_floor.world')
        self.assertIsNone(error)
        self.assertEqual(world, 'demo_two_floor.world')
        self.assertIn('worlds/demo_two_floor.world', cmd)
        cmd, world, error = AGENT.build_stack_command(stack, 'open.world')
        self.assertIsNone(error)
        self.assertEqual(world, 'open.world')
        self.assertIn('scenarios/two_floor_nav/worlds/open.world', cmd)
        cmd, world, error = AGENT.build_stack_command(stack, 'not_listed.world')
        self.assertIsNotNone(error)
        self.assertIsNone(cmd)
        cmd, world, error = AGENT.build_stack_command(stack, None)
        self.assertIsNone(error)
        self.assertEqual(cmd, stack['cmd'])

    def test_dependency_and_master(self):
        self.assertEqual(self.stacks['mapping_m1'].get('requires_world'), ['lidar'])
        self.assertEqual(self.stacks['mapping_save'].get('requires_world'), ['lidar'])
        self.assertEqual(self.stacks['voxel_stream'].get('requires_world'), ['lidar'])
        self.assertTrue(self.stacks['safety_mux'].get('requires_world'))
        self.assertTrue(self.stacks['bt_console'].get('requires_world'))
        for name in ('sim_m1', 'stairstudy'):
            self.assertIn('lidar', self.stacks[name].get('world_capabilities', []))
        self.assertNotIn('lidar', self.stacks['sim_nist_s020x170'].get('world_capabilities', []))
        for stack in self.stacks.values():
            self.assertTrue(str(stack.get('master', '')).startswith('http://'))

    def test_consolidated_world_surface(self):
        # T-20261215-07/09：13 栈白名单；统一测试场 test_yard；NIST 只留缩放件；去除 *_super 重复栈。
        self.assertEqual(len(self.data['stacks']), 13)
        files = [choice['file'] for choice in self.stacks['stairstudy']['world_choices']]
        self.assertEqual(files, ['test_yard.world'])
        self.assertFalse(any(name.startswith('stair_lab_') for name in files))
        self.assertIn('sim_nist_s020x170', self.stacks)
        self.assertNotIn('sim_nist', self.stacks)
        self.assertNotIn('nist_stairs_120.world', {stack.get('world') for stack in self.stacks.values()})

    def test_no_real_robot_or_formal_names(self):
        joined = ' '.join(item['cmd'] for item in self.stacks.values()).lower()
        for word in ('real:=true', 'enable_motion:=true', 'evt', 'formal', '192.168.1.120'):
            self.assertNotIn(word, joined)


class ClientIdentityTest(unittest.TestCase):
    def setUp(self):
        data = json.loads(STACKS.read_text(encoding='utf-8'))
        self.stacks = {item['name']: item for item in data['stacks']}

    def test_local_sources(self):
        networks = [ipaddress.ip_network('172.16.0.0/12')]
        self.assertTrue(AGENT.classify_client('127.0.0.1', {'10.63.23.135'}, networks)[0])
        self.assertTrue(AGENT.classify_client('::1', {'10.63.23.135'}, networks)[0])
        self.assertTrue(AGENT.classify_client('::ffff:127.0.0.1', {'10.63.23.135'}, networks)[0])
        self.assertTrue(AGENT.classify_client('10.63.23.135', {'10.63.23.135'}, networks)[0])
        self.assertTrue(AGENT.classify_client('172.18.0.2', {'10.63.23.135'}, networks)[0])

    def test_lan_is_remote(self):
        networks = [ipaddress.ip_network('172.16.0.0/12')]
        local, reason = AGENT.classify_client('10.63.23.50', {'10.63.23.135'}, networks)
        self.assertFalse(local)
        self.assertEqual(reason, 'lan')

    def test_pid_match_declared(self):
        for stack in self.stacks.values():
            self.assertTrue(stack.get('pid_match'), stack['name'])

    def test_dependent_stop_order(self):
        order = AGENT.dependent_order('sim_m1')
        self.assertEqual(order[-1], 'sim_m1')
        self.assertEqual(set(order[:-1]),
                         {'mapping_m1', 'mapping_save',
                          'safety_mux', 'bt_console', 'voxel_stream'})

    def test_3d_goal_authority_owners(self):
        # 自带 bt_console 的栈都可持有 3D 写入权；同时只允许一个在跑（agent 守卫）。
        self.assertEqual(self.stacks['bt_console'].get('goal_authority'), '3d')
        owners = sorted(stack['name'] for stack in self.stacks.values()
                        if stack.get('goal_authority') == '3d')
        self.assertEqual(owners, ['bt_console', 'scan_flat', 'scan_ramp', 'scan_real'])

    def test_scan_stacks_on_console_master(self):
        # 网页 rosbridge 默认 9090→roscore:11312；SCAN 栈必须同域才可见/可发目标。
        for name in ('scan_flat', 'scan_ramp'):
            self.assertEqual(self.stacks[name]['master'], 'http://roscore:11312')

    def test_single_3d_goal_authority_guard(self):
        flat = self.stacks['scan_flat']
        running = {'bt_console': ('running', 1, None)}
        other = AGENT.goal_authority_conflict(
            flat, lambda stack: running.get(stack['name'], ('stopped', None, None)))
        self.assertEqual(other['name'], 'bt_console')
        other = AGENT.goal_authority_conflict(
            flat, lambda stack: ('stopped', None, None))
        self.assertIsNone(other)
        other = AGENT.goal_authority_conflict(
            self.stacks['sim_m1'], lambda stack: ('running', 1, None))
        self.assertIsNone(other)

    def test_estimator_and_console_stack_surface(self):
        # T-20261215-05/09：建图/导航主栈默认 super_lio；去掉 *_super 重复栈。
        for name in ('mapping_m1_super', 'scan_flat_super', 'scan_ramp_super'):
            self.assertNotIn(name, self.stacks)
        for name in ('mapping_m1', 'scan_flat', 'scan_ramp'):
            self.assertNotIn('estimator:=', self.stacks[name]['cmd'], name)
            self.assertNotIn('faster_lio', self.stacks[name]['cmd'], name)
        self.assertIn('super-lio', self.stacks['mapping_m1']['label'])
        self.assertIn('super-lio', self.stacks['mapping_save']['label'])
        self.assertIn('super-lio', self.stacks['scan_flat']['label'])
        self.assertIn('super-lio', self.stacks['scan_ramp']['label'])
        self.assertIn('pcd_save:=true', self.stacks['mapping_save']['cmd'])
        self.assertIn('pcd_save_path:=/opt/ros1-slam/data/console/saved_maps/mapping_save.pcd',
                      self.stacks['mapping_save']['cmd'])
        self.assertEqual(self.stacks['mapping_save']['save_map'],
                         'data/console/saved_maps/mapping_save.pcd')
        for name in ('sim_nist_s020x170', 'loc_sim_hdl'):
            self.assertIn(name, self.stacks)
            self.assertTrue(self.stacks[name].get('world_stack'))
        self.assertEqual(self.stacks['sim_nist_s020x170']['world'],
                         'nist_stairs_120_s020x170.world')
        self.assertIn('mode_sim_hdl.launch', self.stacks['loc_sim_hdl']['cmd'])
        self.assertIn('map_name:=collections/', self.stacks['loc_sim_hdl']['cmd'])
        for topic in ('/hdl_odom', '/hdl_odom_gated', '/nav/local/pose',
                      '/rslidar_points', '/livox/imu', '/Odometry',
                      '/planning/bspline', '/global_path', '/cmd_vel',
                      '/nav/bt/status'):
            self.assertIn(' ' + topic, self.stacks['bag_record']['cmd'], topic)
        self.assertNotIn('/cloud_registered', self.stacks['bag_record']['cmd'])
        self.assertNotIn('scripts/console', self.stacks['voxel_stream']['cmd'])
        self.assertIn('subprojects/console/console/voxel_stream.py',
                      self.stacks['voxel_stream']['cmd'])

    def test_dependency_cycle_rejected(self):
        stacks = {'a': {'name': 'a', 'requires': ['b']},
                  'b': {'name': 'b', 'requires': ['a']}}
        with self.assertRaisesRegex(ValueError, 'dependency cycle'):
            AGENT.dependent_order('a', stacks)

    def test_local_only_stack_flag_default_false(self):
        # 默认假；真机栈（scan_real）必须本机锁定（远程 403），显式允许。
        for stack in self.stacks.values():
            expected = stack['name'] == 'scan_real'
            self.assertEqual(bool(stack.get('local_only')), expected, stack['name'])


class AgentStackValidationTest(unittest.TestCase):
    def test_current_stacks_pass_whitelist(self):
        self.assertTrue(AGENT.validate_stacks())

    def test_unexpected_container_rejected(self):
        with self.assertRaisesRegex(ValueError, 'container'):
            AGENT.validate_stacks({'x': {'container': 'evil', 'cmd': 'roslaunch a b'}})

    def test_shell_metacharacters_rejected(self):
        with self.assertRaisesRegex(ValueError, 'metacharacters'):
            AGENT.validate_stacks({'x': {'container': 'ros1-slam-sim-viz',
                                         'cmd': 'roslaunch a b; rm -rf /'}})


if __name__ == '__main__':
    unittest.main()
