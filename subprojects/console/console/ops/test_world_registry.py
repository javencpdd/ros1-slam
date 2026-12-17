#!/usr/bin/env python3
"""Consistency tests for the canonical world registry and derived console data."""
import importlib.util
import json
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
CONSOLE = HERE.parent
REPO = CONSOLE.parent
SPEC = importlib.util.spec_from_file_location(
    'world_registry', HERE / 'world_registry.py')
REG = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(REG)

WORLDS_JSON = CONSOLE / 'ui/assets/data/worlds/worlds.json'
MAPS_JSON = CONSOLE / 'ui/assets/data/maps.json'
STACKS_JSON = CONSOLE / 'stacks.json'

GENERATED = WORLDS_JSON.is_file() and MAPS_JSON.is_file()
SKIP = 'generated console data missing; run console/ops/build_world_scenes.py and build_maps_index.py'


@unittest.skipUnless(GENERATED, SKIP)
class WorldRegistryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry = REG.load_registry()
        cls.worlds = REG.by_id(cls.registry)
        cls.maps = {item['id']: item for item in
                    json.loads(MAPS_JSON.read_text(encoding='utf-8'))['maps']}
        cls.world_index = {item['id']: item for item in
                           json.loads(WORLDS_JSON.read_text(encoding='utf-8'))['worlds']}
        data = json.loads(STACKS_JSON.read_text(encoding='utf-8'))
        cls.stacks = {item['name']: item for item in data['stacks']}

    def test_registry_self_check(self):
        self.assertEqual(REG.check_registry(self.registry), [])
        self.assertEqual(len(self.worlds), 8)
        self.assertEqual(len(self.registry.get('fixture_worlds', [])), 9)
        self.assertEqual(len(self.registry.get('legacy_worlds', [])), 4)
        self.assertIn('test_yard', self.worlds)
        self.assertIn('nist_stairs_120_s020x170', self.worlds)
        self.assertNotIn('nist_stairs_120', self.worlds)
        self.assertTrue(all(item['id'].startswith('stair_lab_')
                            for item in self.registry['fixture_worlds']))
        self.assertIn('ws/src/gazebo_sim/assets/maps/worlds/nist_stairs_120.world',
                      {item['path'] for item in self.registry['legacy_worlds']})
        self.assertEqual(REG.map_bindings(self.registry)['two_floor_nav']['world_id'], 'open')

    def test_all_world_files_classified(self):
        sim = HERE.parent / 'simulation'
        if not sim.is_dir():
            sim = Path('/home/jack/ysc-code/ros1-slam/subprojects/simulation')
        base = sim / 'ws/src/gazebo_sim'
        files = sorted(str(p.relative_to(sim)) for p in base.rglob('*.world'))
        registered = {w['path'] for w in self.registry['worlds']}
        fixtures = {w['path'] for w in self.registry.get('fixture_worlds', [])}
        legacy = {w['path'] for w in self.registry.get('legacy_worlds', [])}
        self.assertEqual(len(files), 21)
        self.assertEqual(set(files), registered | fixtures | legacy)
        self.assertFalse(registered & fixtures)
        self.assertFalse(registered & legacy)
        self.assertFalse(fixtures & legacy)

    def test_world_index_matches_registry(self):
        self.assertEqual(set(self.world_index), set(self.worlds))
        for wid, entry in self.worlds.items():
            index = self.world_index[wid]
            self.assertEqual(index['source'], entry['path'])
            self.assertEqual(index['sha256'], entry['sha256'])
            self.assertEqual(index['label'], entry['label'])
            scene = json.loads((CONSOLE / 'ui' / index['file']).read_text(encoding='utf-8'))
            self.assertEqual(scene['world_id'], wid)
            self.assertEqual(scene['sha256'], entry['sha256'])

    def test_map_world_bindings(self):
        bindings = REG.map_bindings(self.registry)
        for map_id, item in self.maps.items():
            if item.get('kind') == 'support_map' and item.get('world_id') is not None:
                self.assertIn(map_id, bindings)
                self.assertEqual(item['world_id'], bindings[map_id]['world_id'])
                self.assertEqual(item['world'], bindings[map_id]['label'])
            else:
                self.assertIsNone(bindings.get(map_id))
        for map_id, binding in bindings.items():
            self.assertIn(map_id, self.maps)
            self.assertEqual(self.maps[map_id]['world_id'], binding['world_id'])
            self.assertEqual(self.maps[map_id]['kind'], 'support_map')
            self.assertTrue(self.maps[map_id].get('navigable', True))
        self.assertEqual(self.maps['two_floor_nav']['world_id'], 'open')
        self.assertEqual(self.maps['nist_stairs']['world_id'], 'nist_stairs_120_s020x170')
        self.assertNotEqual(self.maps['two_floor_nav']['world_id'], 'demo_two_floor')
        # 2026-12-11（T-20261211-15）：PCD 面已清空（T-20261211-05），PCD 派生绑定随之下线；
        # 注册表与派生 maps.json 均不得再出现这些死 id。
        for dead in ('mapped_m1', 'm1_world_synth_v1', 'mapped_nist'):
            self.assertNotIn(dead, bindings)
            self.assertNotIn(dead, self.maps)
        # T-20261215-06：每个登记 world 恰好一个地图/参考预览条目；无支撑图世界为只读参考预览。
        # T-20261215-07：展示面收敛为 8 个 world（2 support_map + 6 reference_preview）。
        world_ids = sorted(item['world_id'] for item in self.maps.values())
        self.assertEqual(world_ids, sorted(self.worlds))
        self.assertEqual(len(self.maps), 8)
        self.assertEqual(sum(1 for item in self.maps.values() if item['kind'] == 'support_map'), 2)
        self.assertEqual(sum(1 for item in self.maps.values() if item['kind'] == 'reference_preview'), 6)
        ui = CONSOLE / 'ui'
        supports = set(bindings)
        for map_id, item in self.maps.items():
            if map_id in supports:
                continue
            self.assertEqual(item['kind'], 'reference_preview', map_id)
            self.assertFalse(item['navigable'])
            self.assertTrue(item.get('read_only'))
            self.assertIn('非规划底图', item['notes'])
            self.assertTrue((ui / item['preview']).is_file(), item['preview'])
            self.assertNotIn(item['world_id'], {b['world_id'] for b in bindings.values()})
        for wid in ('open', 'nist_stairs_120_s020x170'):
            self.assertTrue(any(item['world_id'] == wid and item['kind'] == 'support_map'
                                for item in self.maps.values()), wid)

    def test_stack_world_bindings(self):
        bindings = REG.stack_bindings(self.registry)
        for stack_name, stack in self.stacks.items():
            for choice in stack.get('world_choices') or []:
                key = (stack_name, choice['file'])
                self.assertIn(key, bindings, key)
                world = self.worlds[bindings[key]]
                expected = choice.get('path') or ('assets/maps/fixtures/' + choice['file'])
                self.assertTrue(world['path'].endswith(expected))
            if stack.get('world_choices'):
                continue
            if not stack.get('world_stack'):
                continue
            if stack.get('world') not in (None, '—'):
                self.assertIn((stack_name, stack['world']), bindings, stack_name)
        self.assertNotIn('sim_nist', self.stacks)
        self.assertNotIn(('sim_nist', 'nist_stairs_120.world'), bindings)
        self.assertIn('sim_nist_s020x170', self.stacks)
        sim = self.stacks['sim_m1']
        self.assertEqual({choice['file'] for choice in sim['world_choices']},
                         {'m1_world.world', 'm1_world_v2.world',
                          'demo_two_floor.world', 'open.world'})
        study = self.stacks['stairstudy']
        self.assertEqual(len(study['world_choices']), 1)
        self.assertEqual(study['world_choices'][0]['file'], 'test_yard.world')
        self.assertEqual(bindings[('stairstudy', 'test_yard.world')], 'test_yard')
        for choice in study['world_choices']:
            self.assertEqual(choice['file'], self.worlds[
                bindings[('stairstudy', choice['file'])]]['path'].split('/')[-1])
        self.assertTrue(self.worlds['test_yard']['path'].endswith('assets/maps/fixtures/test_yard.world'))
        for item in self.registry['fixture_worlds']:
            self.assertNotIn(item['path'], {w['path'] for w in self.registry['legacy_worlds']})


if __name__ == '__main__':
    unittest.main()
