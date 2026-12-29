"""Installed catalog tests, including corrupt copies that must never become runnable."""
from copy import deepcopy
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest

from nav_platform.assembly import catalog as api


class InstalledCatalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prefix = Path(os.environ['A2_PREFIX']).resolve()
        cls.real = api.catalog(cls.prefix)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        # Test doubles are isolated copies. No mutation of the actual install.
        for row in self.real.values():
            dest = self.root / row['path']
            shutil.copytree((self.prefix / row['path']).parent, dest.parent)
            for name in row['assets']:
                asset = self.root / name
                asset.parent.mkdir(parents=True, exist_ok=True)
                asset.write_bytes(b'test fixture')
        api.index(self.root, 'x86_sim')
        self.global_id = 'nav.fw.global3d_topic'
        self.local_id = 'nav.fw.scan_local'
        self.good = [self.global_id, self.local_id]

    def lock(self, selection=None, session='one'):
        return api.lock_replay(self.root, self.good if selection is None else selection,
                               session=session, input_sha256='a' * 64, issued_ms=1000)

    def change(self, key, mutate, meta=False):
        row = self.real[key]
        path = self.root / row['path']
        if not meta:
            path = path.with_name(row['component']['manifest'])
        data = json.loads(path.read_text())
        mutate(data)
        path.write_text(json.dumps(data))

    def test_installed_candidates(self):
        self.assertIn(self.prefix, Path(api.__file__).resolve().parents)
        self.assertEqual(len(self.real), 7)
        self.assertNotIn('nav.fw.local_native', self.real)
        with self.assertRaises(KeyError):
            self.lock([self.global_id, 'nav.fw.local_native'])
        for role in api.INTERFACES:
            pair = [r for r in self.real.values() if r['component']['role'] == role]
            self.assertEqual(sorted(r['component']['preference'] for r in pair),
                             [1] if role == 'local_planner' else [1, 2])
        for row in self.real.values():
            self.assertFalse(row['replay_blockers'])
            self.assertFalse(row['enabled'])
            self.assertTrue(row['disabled_reason'])
            self.assertTrue(all(row['assets'].values()))
        self.assertEqual(self.lock(), self.lock())

    def test_retired_local_planner_is_not_shipped(self):
        framework = self.prefix / 'share/nav_platform/framework'
        self.assertEqual(list(framework.rglob('local_native*')), [])
        self.assertFalse((self.prefix / 'share/local_planning/components/component.json').exists())
        nodes = self.prefix / 'lib/local_planning'
        self.assertTrue((nodes / 'path_goal_node.py').is_file())
        for name in ('ros_node.py', 'local_native.py', 'run_local_ros_node.py'):
            self.assertFalse((nodes / name).exists(), name)

    def test_legacies_are_consistent(self):
        row = self.real[self.global_id]
        path = self.root / 'share/nav_platform/registry/data/manifests/manifest_global3d_topic.json'
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(dict(row['manifest'], tags=['conflicting'])))
        with self.assertRaisesRegex(ValueError, 'conflicting legacy'):
            api.index(self.root, 'x86_sim')

    def test_duplicate_id(self):
        self.change('nav.fw.global_pct', lambda m: m.update(id=self.global_id))
        with self.assertRaisesRegex(ValueError, 'duplicate component'):
            api.index(self.root, 'x86_sim')

    def test_duplicate_role(self):
        with self.assertRaisesRegex(ValueError, 'duplicate writer'):
            self.lock([self.global_id, 'nav.fw.global_pct'])

    def test_duplicate_output_across_roles(self):
        self.change(self.global_id, lambda m: m['ports']['outputs'][2].update(topic='/nav/local/status'))
        api.index(self.root, 'x86_sim')
        with self.assertRaisesRegex(ValueError, 'duplicate writer'):
            self.lock()

    def test_wrong_route_schema(self):
        self.change(self.local_id, lambda m: next(p for p in m['ports']['inputs']
                                                 if p['name'] == 'route').update(schema='v9.route/2'))
        with self.assertRaisesRegex(ValueError, 'wrong interface'):
            api.index(self.root, 'x86_sim')

    def test_route_topic_must_connect(self):
        self.change(self.global_id, lambda m: next(p for p in m['ports']['outputs']
                                                  if p['name'] == 'route').update(topic='/wrong'))
        api.index(self.root, 'x86_sim')
        with self.assertRaisesRegex(ValueError, 'disconnected route'):
            self.lock()

    def test_localization_contracts(self):
        for key in ('nav.localization.mcl_3dl', 'nav.fw.hdl_nodelet_group'):
            self.lock([key])
            row = self.real[key]
            path = (self.root / row['path']).with_name(row['component']['manifest'])
            original = path.read_bytes()
            for direction, ports in row['manifest']['ports'].items():
                for i, port in enumerate(ports):
                    for fault in ('type', 'topic'):
                        with self.subTest(provider=key, port=port['name'], fault=fault):
                            data = json.loads(original)
                            changed = data['ports'][direction][i]
                            if fault == 'type':
                                changed['type'] = 'std_msgs/String'
                            else:
                                changed.pop('topic')
                            path.write_text(json.dumps(data))
                            with self.assertRaisesRegex(ValueError, 'wrong interface'):
                                api.index(self.root, 'x86_sim')
            path.write_bytes(original)
        self.change('nav.localization.mcl_3dl', lambda m: next(p for p in m['ports']['inputs']
                                                               if p['name'] == 'odom').update(topic='/sim/odom_gt'))
        with self.assertRaisesRegex(ValueError, 'wrong interface'):
            api.index(self.root, 'x86_sim')

    def test_faster_trajectory_must_be_written(self):
        from isolated_ros import read_trajectory
        path = self.root / 'traj.txt'
        with self.assertRaisesRegex(ValueError, 'missing'):
            read_trajectory(path, 2)
        head = '#timestamp x y z q_x q_y q_z q_w\n1 0 0 0 0 0 0 1\n'
        path.write_text(head + '2 0 0 0 0 0 0 1\n')
        self.assertEqual(len(read_trajectory(path, 2)), 2)
        for bad in ('', '1 0 0 0 0 0 0 1', '2 nan 0 0 0 0 0 1', '2 0'):
            path.write_text(head + bad)
            with self.assertRaisesRegex(ValueError, 'incomplete'):
                read_trajectory(path, 2)

    def test_conflicting_tf_parent(self):
        self.change(self.local_id, lambda m: m['ownership'].update(
            tf_edges=[dict(parent='other', child='body')]))
        api.index(self.root, 'x86_sim')
        with self.assertRaisesRegex(ValueError, 'duplicate writer: tf:body'):
            self.lock(['nav.odometry.super_lio', self.local_id])

    def test_missing_dependency_after_install(self):
        (self.root / self.real[self.global_id]['component']['dependencies'][0]).unlink()
        with self.assertRaisesRegex(ValueError, 'missing dependency'):
            self.lock()

    def test_changed_binary(self):
        (self.root / self.real[self.local_id]['component']['entry']).write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'dependency changed'):
            self.lock()

    def test_changed_config(self):
        self.change(self.local_id, lambda m: m.update(budget_ms=1), meta=True)
        with self.assertRaisesRegex(ValueError, 'declaration changed'):
            self.lock()

    def test_wrong_target(self):
        api.index(self.root, 'robot')
        with self.assertRaisesRegex(ValueError, 'unsupported target'):
            self.lock()

    def test_path_escape(self):
        self.change(self.local_id, lambda m: m.update(entry='../../elsewhere'), meta=True)
        with self.assertRaisesRegex(ValueError, 'outside installation'):
            api.index(self.root, 'x86_sim')

    def test_freshness_and_identity(self):
        lock = self.lock()
        result = dict(lock_sha256=lock['lock_sha256'], id=self.global_id, status='PASS',
                      measured_ms=1010, valid_until_ms=1100)
        api.check_result(lock, result, 1099)
        for now in (1009, 1100, 1101, float('nan')):
            with self.assertRaisesRegex(ValueError, 'stale'):
                api.check_result(lock, result, now)
        for changes in (dict(status='FAIL'), dict(status='INVALID'), dict(id='other'),
                        dict(valid_until_ms=lock['expires_ms'] + 1), dict(measured_ms=999)):
            with self.assertRaises(ValueError):
                api.check_result(lock, dict(result, **changes), 1050)
        with self.assertRaisesRegex(ValueError, 'foreign'):
            api.check_result(self.lock(session='two'), result, 1050)
        altered = deepcopy(lock)
        altered['providers'][0]['version'] = '0.0.1'
        with self.assertRaisesRegex(ValueError, 'changed'):
            api.check_result(altered, result, 1050)


if __name__ == '__main__':
    unittest.main(verbosity=2)
