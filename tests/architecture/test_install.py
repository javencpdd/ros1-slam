"""Tamper with synthetic x86 installation metadata, never with a live prefix."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from deploy.x86.install import PROFILE, sha, verify


class InstallationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.ws = Path(temp.name).resolve()
        self.install = self.ws / 'install'
        state = self.ws / '.profiles/x86_sim'
        state.mkdir(parents=True)
        self.install.mkdir()
        self.identity = state / 'identity.json'
        self.marker = state / 'install.ready.json'
        profile = json.loads((ROOT / PROFILE).read_bytes())
        key = sha(ROOT / 'tooling/build/profiles.json') + sha(ROOT / PROFILE)
        self.info = dict(target='x86_sim', workspace=str(self.ws),
                         profiles_sha256=hashlib.sha256(key.encode()).hexdigest(),
                         packages=[dict(name=n) for n in profile['roots']])
        (self.install / 'setup.bash').write_text('# fixture')
        (self.install / 'python_packages.sha256').write_text('inventory')
        self.refresh()
        self.assertEqual(verify(self.ws)[0], self.install)

    def refresh(self):
        self.identity.write_text(json.dumps(self.info))
        self.marker.write_text(json.dumps(dict(identity_sha256=sha(self.identity),
            install_prefix=str(self.install), setup_sha256=sha(self.install / 'setup.bash'),
            python_inventory_sha256=sha(self.install / 'python_packages.sha256'))))

    def test_foreign_files_and_external_links(self):
        for name in ['lib/message_transformer/ros2qnx', 'lib/nx2app',
                     'share/nav_platform/configs/robot', 'share/robot_extrinsics.json',
                     'share/drivers/launch/01_sensors.launch', 'share/bringup/config/mapping/super_lio.yaml',
                     'bt_console_real.yaml.template', 'apps/lite3_console', 'lab.site.json', 'lab.patrol.json']:
            path = self.install / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
            with self.subTest(name=name), self.assertRaises(ValueError):
                verify(self.ws)
            path.unlink()
        (self.install / 'extra').symlink_to(self.identity)
        with self.assertRaises(ValueError):
            verify(self.ws)

    def test_real_only_declarations_and_legacy_index(self):
        folder = self.install / 'share/nav_platform/framework/fixtures'
        (folder / 'manifests').mkdir(parents=True)
        path = folder / 'manifests/manifest_custom.json'
        for entry in (dict(execution=dict(modes=['real_robot'])),
                      dict(execution=dict(robot_id='robot')), dict(launch=dict(package='message_transformer'))):
            path.write_text(json.dumps(entry))
            with self.assertRaises(ValueError):
                verify(self.ws)
        path.unlink()
        (folder / 'package_index.json').write_text(json.dumps(dict(packages={'message_transformer': {}})))
        with self.assertRaises(ValueError):
            verify(self.ws)

    def test_wrong_target_and_profile(self):
        for key, value in [('target', 'robot'), ('profiles_sha256', '0'*64),
                           ('packages', self.info['packages'] + [dict(name='message_transformer')])]:
            old = self.info[key]
            self.info[key] = value
            self.refresh()
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify(self.ws)
            self.info[key] = old

    def test_changed_install(self):
        for path in (self.identity, self.install / 'setup.bash', self.install / 'python_packages.sha256'):
            raw = path.read_bytes()
            path.write_bytes(raw + b'\n')
            with self.subTest(path=path), self.assertRaises(ValueError):
                verify(self.ws)
            path.write_bytes(raw)


if __name__ == '__main__':
    unittest.main(verbosity=2)
