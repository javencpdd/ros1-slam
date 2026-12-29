#!/usr/bin/env python3
"""Whitelist contract for the console agent's internal x86 simulation tools; no Docker/ROS."""
import importlib.util
import ipaddress
import json
from pathlib import Path
import unittest
from unittest import mock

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

    def test_internal_x86_simulation_tools(self):
        expected = {'sim_m1', 'mapping_save', 'mapping_mux', 'mapping_drive',
                    'stairstudy', 'loc_sim_hdl', 'bag_record'}
        self.assertEqual(set(self.stacks), expected)
        for removed in ('scan_real', 'scan_flat', 'scan_ramp', 'mapping_m1',
                        'safety_mux', 'bt_console'):
            self.assertNotIn(removed, self.stacks)
        self.assertNotIn('local_only', STACKS.read_text(encoding='utf-8'))
        for stack in self.stacks.values():
            self.assertEqual(stack.get('category'), 'demo')
            self.assertTrue(stack.get('cmd'))
            self.assertEqual(stack.get('container'), 'ros1-slam-sim-viz')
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
        self.assertEqual(self.stacks['mapping_save'].get('requires_world'), ['lidar'])
        self.assertTrue(self.stacks['bag_record'].get('requires_world'))
        for name in ('sim_m1', 'stairstudy'):
            self.assertIn('lidar', self.stacks[name].get('world_capabilities', []))
        for stack in self.stacks.values():
            self.assertTrue(str(stack.get('master', '')).startswith('http://'))

    def test_consolidated_world_surface(self):
        # T-20261220-01: internal x86 tool profiles; mapping_drive added, NIST removed.
        # T-20261223-07: mapping_mux added for manual free-mapping teleop.
        self.assertEqual(len(self.data['stacks']), 7)
        files = [choice['file'] for choice in self.stacks['stairstudy']['world_choices']]
        self.assertEqual(files, ['test_yard.world'])
        self.assertFalse(any(name.startswith('stair_lab_') for name in files))
        self.assertNotIn('sim_nist_s020x170', self.stacks)
        self.assertNotIn('sim_nist', self.stacks)
        self.assertNotIn('nist_stairs_120.world', {stack.get('world') for stack in self.stacks.values()})

    def test_no_real_robot_or_formal_names(self):
        joined = ' '.join(item['cmd'] for item in self.stacks.values()).lower()
        for word in ('real:=true', 'enable_motion:=true', 'evt', 'formal',
                     '192.168.1.120'):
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
                         {'mapping_save', 'mapping_mux', 'mapping_drive', 'bag_record'})

    def test_estimator_and_internal_tool_surface(self):
        for name in ('mapping_m1_super', 'scan_flat_super', 'scan_ramp_super'):
            self.assertNotIn(name, self.stacks)
        self.assertIn('super-lio', self.stacks['mapping_save']['label'])
        self.assertIn('pcd_save:=true', self.stacks['mapping_save']['cmd'])
        self.assertIn('pcd_save_path:=/opt/ros1-slam/data/gazebo/saved_maps/mapping_save.pcd',
                      self.stacks['mapping_save']['cmd'])
        self.assertEqual(self.stacks['mapping_save']['save_map'],
                         'data/gazebo/saved_maps/mapping_save.pcd')
        drive = self.stacks['mapping_drive']
        self.assertEqual(drive.get('requires'), ['mapping_mux'])
        self.assertIn('--topic /robot/teleop/app_cmd_vel ', drive['cmd'])
        self.assertIn('mapping_drive.py', drive['cmd'])
        self.assertEqual(drive.get('pid_match'), 'mapping_drive.py')
        mux = self.stacks['mapping_mux']
        self.assertEqual(mux.get('requires'), ['mapping_save'])
        self.assertIn('console_demo_mux.launch', mux['cmd'])
        self.assertEqual(mux.get('pid_match'), 'console_demo_mux.launch')
        self.assertIn('loc_sim_hdl', self.stacks)
        self.assertTrue(self.stacks['loc_sim_hdl'].get('world_stack'))
        self.assertIn('mode_sim_hdl.launch', self.stacks['loc_sim_hdl']['cmd'])
        loc = self.stacks['loc_sim_hdl']
        self.assertNotIn('map_name:=', loc['cmd'])
        with mock.patch.object(AGENT.selfbuilt_maps, 'localization_prior',
                               return_value='collections/m1_world/map2026122201/map') as select:
            self.assertIn('map_name:=collections/m1_world/map2026122201/map',
                          AGENT.build_stack_command(loc)[0])
            select.assert_called_once_with(AGENT.ROOT, 'm1_world.world')
            select.side_effect = ValueError('missing prior')
            self.assertIsNone(AGENT.build_stack_command(loc)[0])
        for topic in ('/hdl_odom', '/hdl_odom_gated', '/nav/local/pose',
                      '/rslidar_points', '/livox/imu', '/Odometry',
                      '/planning/bspline', '/global_path', '/cmd_vel',
                      '/nav/bt/status'):
            self.assertIn(' ' + topic, self.stacks['bag_record']['cmd'], topic)
        self.assertNotIn('/cloud_registered', self.stacks['bag_record']['cmd'])

    def test_dependency_cycle_rejected(self):
        stacks = {'a': {'name': 'a', 'requires': ['b']},
                  'b': {'name': 'b', 'requires': ['a']}}
        with self.assertRaisesRegex(ValueError, 'dependency cycle'):
            AGENT.dependent_order('a', stacks)

    def test_no_local_only_or_public_stack_routes(self):
        for stack in self.stacks.values():
            self.assertNotIn('local_only', stack, stack['name'])
        source = (HERE / 'agent.py').read_text(encoding='utf-8')
        self.assertNotIn("['api', 'stacks']", source)
        self.assertNotIn('local-only stack', source)
        self.assertNotIn("'ros1-slam-ros1'", source)


class AgentStackValidationTest(unittest.TestCase):
    def test_current_stacks_pass_whitelist(self):
        self.assertTrue(AGENT.validate_stacks())

    def test_unexpected_container_rejected(self):
        with self.assertRaisesRegex(ValueError, 'container'):
            AGENT.validate_stacks({'x': {'container': 'evil', 'cmd': 'roslaunch a b'}})
        with self.assertRaisesRegex(ValueError, 'container'):
            AGENT.validate_stacks({'x': {'container': 'ros1-slam-ros1',
                                         'cmd': 'roslaunch a b'}})

    def test_shell_metacharacters_rejected(self):
        with self.assertRaisesRegex(ValueError, 'metacharacters'):
            AGENT.validate_stacks({'x': {'container': 'ros1-slam-sim-viz',
                                         'cmd': 'roslaunch a b; rm -rf /'}})


if __name__ == '__main__':
    unittest.main()
