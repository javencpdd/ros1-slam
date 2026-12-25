#!/usr/bin/env python3
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import nav_isolation as iso


class IsolationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='nav_iso_test_')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.nav = self.root / iso.PLANNING_REL
        live_nav = iso.HERE.parent.parent / iso.PLANNING_REL
        shutil.copytree(live_nav, self.nav)
        self.plugin = self.root / iso.PLUGIN_ARCHIVE_REL
        shutil.copytree(iso.HERE.parent.parent / iso.PLUGIN_ARCHIVE_REL, self.plugin)

    def check(self):
        iso.check_navigation(self.root)

    def reject(self):
        with self.assertRaises((ValueError, OSError, iso.ET.ParseError)):
            self.check()

    def test_current_snapshot(self):
        self.check()

    # ---- 2026-11-22 甲2：插件包位置四态（在位／归档／双份／全缺）
    def test_plugin_live_placement_accepted(self):
        live = self.root / iso.PLUGIN_LIVE_REL
        shutil.copytree(self.plugin, live)
        shutil.rmtree(self.plugin)
        self.check()

    def test_plugin_duplicate_placement_rejected(self):
        shutil.copytree(self.plugin, self.root / iso.PLUGIN_LIVE_REL)
        self.reject()

    def test_plugin_absent_everywhere_rejected(self):
        shutil.rmtree(self.plugin)
        self.reject()

    def test_plugin_archived_content_still_pinned(self):
        p = self.plugin / 'plugins.xml'
        p.write_text(p.read_text().replace('ElevationMergedLayer', 'OtherLayer'))
        self.reject()

    def test_shell_injection_and_recovery(self):
        p = self.nav / 'local/3d/local_native/injected.cpp'
        p.write_text('int x;')
        self.reject()
        p.unlink()
        self.check()

    def test_extra_source_suffixes(self):
        for suffix in sorted(iso.SUFFIXES):
            with self.subTest(suffix=suffix):
                p = self.nav / ('local/3d/local_native/extra' + suffix)
                p.write_text('int x;')
                self.reject()
                p.unlink()

    def test_unapproved_package(self):
        p = self.nav / 'extra'
        p.mkdir()
        (p / 'package.xml').write_text('<package><name>extra</name></package>')
        self.reject()

    def test_missing_source(self):
        p = self.nav / 'local/3d/local_native/injected.cpp'
        p.write_text('int x;')
        self.reject()
        p.unlink()
        self.check()

    def test_empty_source(self):
        (self.nav / 'local/3d/local_native/empty.cpp').write_text('')
        self.reject()

    def test_absent_planning_root_rejected(self):
        # canonical planning 壳层必须存在且四包齐；缺席不能再当零包达标。
        shutil.rmtree(self.nav)
        self.reject()

    def test_present_root_with_retired_package_rejected(self):
        p = self.nav / 'lite3_navigation'
        p.mkdir()
        (p / 'package.xml').write_text('<package><name>lite3_navigation</name></package>')
        self.reject()

    def test_package_rename(self):
        p = self.plugin / 'package.xml'
        p.write_text(p.read_text().replace('<name>lite3_costmap_layers</name>', '<name>other</name>'))
        self.reject()

    def test_comment_not_cmake_declaration(self):
        p = self.plugin / 'CMakeLists.txt'
        p.write_text(p.read_text().replace('add_library(', '# add_library('))
        self.reject()

    def test_dead_cmake_declaration(self):
        p = self.plugin / 'CMakeLists.txt'
        p.write_text('if(FALSE)\n' + p.read_text() + '\nendif()\n')
        self.reject()

    def test_missing_export(self):
        p = self.plugin / 'package.xml'
        p.write_text(p.read_text().replace('<costmap_2d plugin="${prefix}/plugins.xml"/>', ''))
        self.reject()

    def test_plugin_wrong_class(self):
        p = self.plugin / 'plugins.xml'
        p.write_text(p.read_text().replace('ElevationMergedLayer', 'OtherLayer'))
        self.reject()

    def test_plugin_extra_class(self):
        p = self.plugin / 'plugins.xml'
        p.write_text(p.read_text().replace('</library>', '<class type="Other"/></library>'))
        self.reject()

    def test_malformed_xml(self):
        (self.plugin / 'plugins.xml').write_text('<library>')
        self.reject()

    def test_source_symlink(self):
        p = self.nav / 'local/3d/local_native/linked.cpp'
        p.symlink_to(iso.HERE / 'nav_isolation.py')
        self.reject()

    def test_directory_symlink(self):
        (self.nav / 'hidden').symlink_to(iso.HERE, target_is_directory=True)
        self.reject()

    def test_root_symlink(self):
        dest = self.root / 'outside'
        self.nav.rename(dest)
        self.nav.symlink_to(dest, target_is_directory=True)
        self.reject()

    def test_legacy_ws_src_layout_rejected(self):
        legacy = self.root / iso.LEGACY_PLANNING_REL
        legacy.mkdir(parents=True)
        self.reject()
        legacy.rmdir()
        self.check()

    def test_legacy_plugin_live_path_rejected(self):
        legacy = self.root / iso.LEGACY_PLUGIN_LIVE_REL
        legacy.mkdir(parents=True)
        self.reject()
        legacy.rmdir()
        self.check()

    def test_legacy_approved_snapshot(self):
        raw = (iso.HERE / 'v3_isolation.sh').read_bytes()
        approved = '6a0405f5807faf234ee60d416ed38d60627d8660ca6331e8431fed8edbe0e92e'
        self.assertEqual(iso.LEGACY_SHA, approved)
        self.assertEqual(iso.sha(raw), approved)
        self.assertIn('say "[9] canonical shell/source/plugin boundary', iso.derive_legacy(raw))

    def test_legacy_mutation_rejected(self):
        raw = (iso.HERE / 'v3_isolation.sh').read_bytes()
        with self.assertRaisesRegex(ValueError, 'legacy ISO hash mismatch; refusing a different base'):
            iso.derive_legacy(raw + b'\n')

    def test_full_main_refuses_mutated_base(self):
        from unittest.mock import patch
        raw = (iso.HERE / 'v3_isolation.sh').read_bytes()
        with patch.object(Path, 'read_bytes', return_value=raw + b'\n'), \
                patch.object(iso.subprocess, 'run') as execute:
            self.assertEqual(iso.main([]), 1)
            execute.assert_not_called()

    def test_only_section_nine_changes(self):
        raw = (iso.HERE / 'v3_isolation.sh').read_bytes()
        old = raw.decode()
        new = iso.derive_legacy(raw)
        self.assertEqual(old[:old.index('say "[9] ')], new[:new.index('say "[9] ')])
        self.assertEqual(old[old.index('say "[10] '):], new[new.index('say "[10] '):])

    def rospack_fixture(self, found):
        # Run the unchanged [4] section so rejection cannot be supplied by [10].
        derived = iso.derive_legacy((iso.HERE / 'v3_isolation.sh').read_bytes())
        section = derived[derived.index('say "[4] '):derived.index('say "[5] ')]
        script = ('FAIL=0\nsay() { printf "%s\\n" "$1"; }\n'
                  + 'rospack() { printf "%s\\n" "$ISO_TEST_ROSPACK_PATH"; }\n'
                  + section + '\nexit "$FAIL"\n')
        return subprocess.run(['bash', '-c', script],
                              env=dict(os.environ, ISO_ROOT='/opt/ros1-slam',
                                       ISO_TEST_ROSPACK_PATH=found),
                              capture_output=True, text=True, timeout=10)

    def test_rospack_descendant_roots_accepted(self):
        for root in ('/home/ros1-slam', '/opt/ros1-slam'):
            with self.subTest(root=root):
                result = self.rospack_fixture(root + '/ws/src/30_3rd/faster-lio')
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertNotIn('BAD:', result.stdout)

    def test_rospack_exterior_prefix_rejected(self):
        for root in ('/home/ros1-slam', '/opt/ros1-slam'):
            for found in (root + '-outside/ws/src/faster_lio',
                          '/outside' + root + '/ws/src/faster_lio'):
                with self.subTest(found=found):
                    result = self.rospack_fixture(found)
                    self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                    self.assertIn('BAD: faster_lio -> ' + found, result.stdout)

    def test_rospack_bare_roots_rejected(self):
        for root in ('/home/ros1-slam', '/opt/ros1-slam'):
            with self.subTest(root=root):
                result = self.rospack_fixture(root)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn('BAD: faster_lio -> ' + root, result.stdout)

    def full_fixture(self, extra_env=None):
        home = self.root / 'home'
        home.mkdir(exist_ok=True)
        sim_src = self.root / 'subprojects/simulation/ws/src'
        sim_src.mkdir(parents=True, exist_ok=True)
        bindir = self.root / 'bin'
        bindir.mkdir(exist_ok=True)
        rospack = bindir / 'rospack'
        package = self.root / iso.PLANNING_REL / 'local/3d/local_native'
        rospack.write_text('#!/bin/bash\nif [ "$1" = list ]; then printf "local_planning %s\\n" "' + str(package)
                           + '"; else printf "%s\\n" "' + str(package) + '"; fi\n')
        rospack.chmod(0o700)
        df = bindir / 'df'
        df.write_text('#!/bin/bash\nprintf "Filesystem 1G-blocks Used Available Use%% Mounted\\nfixture 100G 1G 99G 1%% /\\n"\n')
        df.chmod(0o700)
        verify = self.root / 'scripts/verify'
        verify.mkdir(parents=True, exist_ok=True)
        for name in ('nav_isolation.py', 'v3_isolation.sh'):
            shutil.copy2(iso.HERE / name, verify / name)
        (self.root / 'iso_fake.py').write_text('')
        (home / '.bashrc').write_text('')
        script = self.root / 'derived.sh'
        script.write_text(iso.derive_legacy((iso.HERE / 'v3_isolation.sh').read_bytes())
                          .replace('/home/ros1-slam', str(home))
                          .replace('/opt/ros1-slam', str(self.root)))
        env = dict(os.environ, PATH=str(bindir) + ':' + os.environ['PATH'],
                   ISO_ROOT=str(self.root), ISO_HOME=str(home),
                   ISO_ALLOW=str(self.root) + ':/usr:/opt/ros/noetic',
                   ROS_PACKAGE_PATH=str(self.root), PYTHONPATH=str(self.root),
                   LD_LIBRARY_PATH='', CMAKE_PREFIX_PATH='', ISO10_MODULES='iso_fake')
        env.update(extra_env or {})
        return subprocess.run(['bash', str(script)], env=env, capture_output=True, text=True, timeout=30)

    def test_full_derived_baseline_and_environment_negative(self):
        baseline = self.full_fixture()
        self.assertEqual(baseline.returncode, 0, baseline.stdout + baseline.stderr)
        bad = self.full_fixture({'PYTHONPATH': str(self.root) + ':/outside-v8-test'})
        self.assertEqual(bad.returncode, 1, bad.stdout + bad.stderr)
        self.assertIn('首条越界=/outside-v8-test', bad.stdout)
        self.assertIn('[9-v8] approved', bad.stdout)
        restored = self.full_fixture()
        self.assertEqual(restored.returncode, 0, restored.stdout + restored.stderr)

    def test_full_derived_legacy_layout_negative_and_recovery(self):
        baseline = self.full_fixture()
        self.assertEqual(baseline.returncode, 0, baseline.stdout + baseline.stderr)
        legacy = self.root / iso.LEGACY_PLANNING_REL
        legacy.mkdir(parents=True)
        bad = self.full_fixture()
        self.assertEqual(bad.returncode, 1, bad.stdout + bad.stderr)
        self.assertIn('[9-layout] legacy ws/src layout present', bad.stdout)
        self.assertNotIn('[9-v8] approved', bad.stdout)
        shutil.rmtree(legacy)
        restored = self.full_fixture()
        self.assertEqual(restored.returncode, 0, restored.stdout + restored.stderr)

    def test_full_derived_source_negative(self):
        baseline = self.full_fixture()
        self.assertEqual(baseline.returncode, 0, baseline.stdout + baseline.stderr)
        (self.nav / 'local/3d/local_native/injected.cpp').write_text('int x;')
        bad = self.full_fixture()
        self.assertEqual(bad.returncode, 1)
        self.assertIn('source set mismatch', bad.stderr)

    def test_entrypoint_fixed_target_and_exit_propagation(self):
        verify = self.root / 'scripts/verify'
        verify.mkdir(parents=True)
        for name in ('nav_window_preflight.sh', 'v_window_preflight_x86_variant.sh', '_iso_alt_wrapper.sh'):
            shutil.copy2(iso.HERE / name, verify / name)
        (verify / 'v_window_preflight.sh').write_text('bash "$VPF_ISO"\n')
        (verify / 'nav_isolation.sh').write_text('printf "v8-target\\n"; exit 5\n')
        p = subprocess.run(['bash', str(verify / 'nav_window_preflight.sh')],
                           env=dict(os.environ, ISO_TARGET='/not-authorized', VPF_ISO='/not-authorized'),
                           capture_output=True, text=True, timeout=10)
        self.assertEqual(p.returncode, 5, p.stdout + p.stderr)
        self.assertIn('v8-target', p.stdout)

    def test_preflight_argument_cannot_skip_full_check(self):
        p = subprocess.run(['bash', str(iso.HERE / 'nav_window_preflight.sh'), '--selftest-hg'],
                           capture_output=True, timeout=10)
        self.assertEqual(p.returncode, 9)

    def test_independent_cmake_suffix_cases(self):
        for suffix in ('.c++', '.CPP'):
            p = self.nav / ('local/3d/local_native/injected' + suffix)
            p.write_text('int x;')
            self.reject()
            p.unlink()
        self.check()

    def test_public_iso_rejects_partial_check(self):
        p = subprocess.run(['bash', str(iso.HERE / 'nav_isolation.sh'), '--navigation', str(self.root)],
                           env=dict(os.environ, PYTHONPATH='/outside-v8-test'),
                           capture_output=True, timeout=10)
        self.assertEqual(p.returncode, 9)

    def test_full_main_lifecycle_and_rc(self):
        from unittest.mock import patch
        scripts = []
        def execute(argv, env):
            self.assertEqual(argv[0], 'bash')
            script = Path(argv[1])
            scripts.append(script)
            self.assertEqual(script.read_text(), iso.derive_legacy((iso.HERE / 'v3_isolation.sh').read_bytes()))
            self.assertEqual(env['ISO_ROOT'], str(iso.HERE.parent.parent))
            return subprocess.CompletedProcess(argv, 5)
        with patch.dict(os.environ, {}, clear=True), patch.object(iso.subprocess, 'run', side_effect=execute):
            self.assertEqual(iso.main([]), 5)
        self.assertEqual(len(scripts), 1)
        self.assertFalse(scripts[0].exists())


if __name__ == '__main__':
    unittest.main(verbosity=2)
