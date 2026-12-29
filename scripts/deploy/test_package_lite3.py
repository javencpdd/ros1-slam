"""Check the actual committed native archive, never a live robot."""
import json
import hashlib
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest

import package_lite3 as lite3


class NativeExportTests(unittest.TestCase):
    def test_reject_unrelated_links(self):
        alias = tarfile.TarInfo('navigation/platform/nav_platform/registry/data/manifests/manifest_a.json')
        for link in ('/tmp/manifest_a.json', '../../../../../../components/manifest_a.json',
                     '../../../../../algorithms/a/components/other.json',
                     '../../../../../algorithms/tests/components/manifest_a.json'):
            alias.linkname = link
            with self.assertRaises(ValueError):
                lite3.manifest_source(alias)

    def test_committed_source_closure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bundle = root / 'source.tar.gz'
            lite3.package(bundle)
            with tarfile.open(bundle) as archive:
                for member in archive:
                    path = Path(member.name)
                    self.assertTrue(member.isfile())
                    self.assertFalse(path.is_absolute() or '..' in path.parts)
                    if path.parts[0] == 'targets':
                        self.assertIn(member.name, lite3.MAP_FILES + lite3.FIELD_FILES)
                    elif path.parts[0] in ('apps', 'deploy'):
                        self.assertIn(member.name, lite3.TOOLS)
                    else:
                        self.assertIn(path.parts[0], {'LICENSE', 'navigation', 'tooling', 'scripts',
                                                      'lite3-source.json'})
                    self.assertFalse(set(path.parts) & {'docker', 'regression', 'verify', 'tests',
                                                       'test', 'failtest', 'examples', 'training'})
                    self.assertNotRegex(member.name.lower(),
                                        r'gazebo|mujoco|kinematic3d_node|sim_adapter|go2_kinematic_sim'
                                        r'|\.local\.|\.pcd$|/test_|_test\.|/mode_sim|dockerfile')
                    file = root / path
                    file.parent.mkdir(parents=True, exist_ok=True)
                    file.write_bytes(archive.extractfile(member).read())
            for name in lite3.MAP_FILES + lite3.FIELD_FILES + (
                    'navigation/platform/nav_observation/src/nav_observation/projector.py',
                    'navigation/platform/nav_bt/src/patrol_tree.cpp',
                    'navigation/platform/nav_bt/trees/headless/patrol_leg.xml',
                    'navigation/platform/nav_platform/src/nav_platform/orchestration/operations.py'):
                self.assertTrue((root / name).is_file(), name)
            old = lite3.PLATFORM / 'registry/data/manifests/manifest_local_native.json'
            canonical = 'navigation/algorithms/planning/local/3d/local_native/components'
            self.assertEqual((root / old).read_bytes(), (root / canonical / old.name).read_bytes())
            subprocess.run([sys.executable, '-B', 'targets/lite3/maps/build.py', '--help'],
                           cwd=root, env={'PATH': '/usr/bin:/bin'}, check=True,
                           stdout=subprocess.DEVNULL)
            manifest = json.loads((root / 'lite3-source.json').read_text())
            self.assertFalse((root / lite3.PLATFORM / 'patrol_console').exists())
            self.assertFalse(manifest['arm64_verified'])
            self.assertEqual(manifest['files'], {
                str(f.relative_to(root)): hashlib.sha256(f.read_bytes()).hexdigest()
                for f in root.rglob('*') if f.is_file() and f.name not in (bundle.name, 'lite3-source.json')})
            plan = lite3.plan(root)
            self.assertEqual(manifest['packages'], [p['name'] for p in plan['packages']])
            self.assertIn('nav_bt', manifest['packages'])
            self.assertFalse(plan['tests_enabled'])
            self.assertEqual(plan['extra_sources'], [])
            subprocess.run([sys.executable, '-B', str(lite3.EDITOR / 'server.py'), '--help'],
                           cwd=root, env={'PATH': '/usr/bin:/bin'}, check=True,
                           stdout=subprocess.DEVNULL)


if __name__ == '__main__':
    unittest.main()
