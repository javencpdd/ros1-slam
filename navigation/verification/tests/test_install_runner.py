"""Unit tests for install-state scenario selection and import environment."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from verification import catalog, runner, spec  # noqa: E402

GUARD = Path(__file__).resolve().parents[3] / 'scripts/verify/install_guard'


class InstallSpecTests(unittest.TestCase):
    def test_install_full_scenario(self):
        run = spec.build_run_spec('navigation', install_prefix='/opt/inst')
        self.assertEqual(run.scenario_id, 'install_full')
        self.assertEqual(run.install_prefix, '/opt/inst')
        self.assertIn('install_full', catalog.SCENARIO_BY_ID)

    def test_install_explicit_scenario(self):
        run = spec.build_run_spec(
            'navigation', only=('navigation.app',), install_prefix='/opt/inst')
        self.assertEqual(run.scenario_id, 'install_explicit')

    def test_install_env_uses_install_and_test_fixtures_only(self):
        suite = catalog.SUITE_BY_ID['local.pose_mux']
        env = runner._env(suite, '/opt/inst', '/tmp/logs')
        parts = env['PYTHONPATH'].split(os.pathsep)
        self.assertTrue(parts[0].endswith('scripts/verify/install_guard'))
        self.assertIn('/opt/inst/lib/python3/dist-packages', parts)
        fixture = [
            p for p in parts
            if 'tests' in Path(p).parts and '/navigation/' in p
        ]
        self.assertTrue(fixture)
        source_business = [
            p for p in parts
            if '/navigation/' in p and 'tests' not in Path(p).parts
        ]
        self.assertEqual(source_business, [])
        self.assertEqual(env['NAV_INSTALL_PREFIX'], '/opt/inst')
        self.assertEqual(env['ROS_PACKAGE_PATH'].split(os.pathsep)[0],
                         '/opt/inst/share')
        self.assertTrue(env['NAV_INSTALL_IMPORT_LOG'].endswith(
            'local.pose_mux.imports.json'))


class GuardTests(unittest.TestCase):
    def _run(self, tmp, code):
        prefix = Path(tmp) / 'install'
        dist = prefix / 'lib/python3/dist-packages'
        (dist / 'demo_pkg').mkdir(parents=True)
        (dist / 'demo_pkg/__init__.py').write_text('VALUE = 1\n')
        repo = Path(tmp) / 'repo'
        (repo / 'navigation').mkdir(parents=True)
        (repo / 'navigation/business.py').write_text('VALUE = 2\n')
        log = Path(tmp) / 'imports.json'
        env = dict(os.environ)
        env.update({
            'PYTHONPATH': str(GUARD),
            'PYTHONDONTWRITEBYTECODE': '1',
            'NAV_INSTALL_PREFIX': str(prefix),
            'NAV_INSTALL_EXTRA_PATHS': '',
            'NAV_INSTALL_IMPORT_LOG': str(log),
            'NAV_REPO_ROOT': str(repo),
        })
        proc = subprocess.run([sys.executable, '-B', '-c', code], env=env,
                              capture_output=True, text=True)
        return proc, log, prefix

    def test_installed_module_wins_even_with_source_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            code = (
                "import sys\n"
                "sys.path.insert(0, %r)\n"
                "import demo_pkg\n"
                "print(demo_pkg.__file__)\n" % str(Path(tmp) / 'repo/navigation'))
            proc, log, prefix = self._run(tmp, code)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn(str(prefix), proc.stdout)
            data = json.loads(log.read_text())
            self.assertEqual(data['outside'], [])
            self.assertEqual(data['source_business'], [])

    def test_source_business_import_fails_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            code = (
                "import sys\n"
                "sys.path.insert(0, %r)\n"
                "import business\n" % str(Path(tmp) / 'repo/navigation'))
            proc, log, _ = self._run(tmp, code)
            self.assertEqual(proc.returncode, 97)
            data = json.loads(log.read_text())
            self.assertTrue(data['source_business'])


if __name__ == '__main__':
    unittest.main()