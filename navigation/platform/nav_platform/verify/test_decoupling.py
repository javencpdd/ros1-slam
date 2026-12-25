#!/usr/bin/env python3
"""Three-project boundary guards after the physical repo split.

P1 navigation platform plus P2 simulation and P3 mapping/navigation
visualization under subprojects/. Each keeps its own workspace and release; the
platform repo is the single remote. Roots default to subprojects/simulation and
subprojects/console; the simulation path is canonical subprojects/simulation/ws.
"""
import os
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
P1 = REPO / 'navigation/platform/nav_platform'
SIM_ROOT = REPO / 'subprojects' / 'simulation'
CONSOLE_ROOT = Path(os.environ.get('CONSOLE_ROOT') or (REPO / 'subprojects' / 'console'))
P2 = SIM_ROOT / 'ws/src/simulation'
CONSOLE = CONSOLE_ROOT / 'console'
RUNTIME_DIRS = ('framework', 'registry', 'composer', 'contracts', 'orchestrator',
                )


def python_files(root):
    root = Path(root)
    if not root.is_dir():
        return
    for path in root.rglob('*.py'):
        if '__pycache__' in path.parts:
            continue
        if path.name.startswith('test_') or 'fixtures' in path.parts:
            continue
        yield path


class DecouplingTests(unittest.TestCase):
    def test_projects_live_under_subprojects(self):
        self.assertFalse((REPO / 'ws/src/95_simulation').exists(),
                         'P2 must live under subprojects/, not ws/src/95_simulation')
        self.assertFalse((REPO / 'scripts/console').exists(),
                         'P3 must live under subprojects/, not scripts/console')
        self.assertTrue((REPO / 'subprojects' / 'simulation').is_dir(), 'P2 subproject')
        self.assertTrue((REPO / 'subprojects' / 'console').is_dir(), 'P3 subproject')
        self.assertTrue((P2 / 'package.xml').is_file(), P2)
        self.assertTrue((CONSOLE / 'agent.py').is_file(), CONSOLE)

    def test_p2_has_own_workspace_and_release(self):
        self.assertTrue((SIM_ROOT / 'ws/src').is_dir(), SIM_ROOT)
        self.assertTrue((SIM_ROOT / 'Makefile').is_file(), SIM_ROOT)
        self.assertTrue((SIM_ROOT / 'scripts/release_manifest.py').is_file(), SIM_ROOT)
        self.assertTrue((SIM_ROOT / 'README.md').is_file(), SIM_ROOT)

    def test_p3_has_own_workspace_and_release(self):
        self.assertTrue((CONSOLE_ROOT / 'Makefile').is_file(), CONSOLE_ROOT)
        self.assertTrue((CONSOLE / 'paths.py').is_file(), CONSOLE)
        self.assertTrue((CONSOLE_ROOT / 'scripts/release_manifest.py').is_file(), CONSOLE_ROOT)
        self.assertTrue((CONSOLE_ROOT / 'README.md').is_file(), CONSOLE_ROOT)

    def test_sim_runtime_has_no_platform_source_dependency(self):
        for path in python_files(P2 / 'scripts'):
            text = path.read_text(encoding='utf-8')
            for token in ('import nav_platform', 'from nav_platform', 'rospkg', '_source_entry'):
                self.assertNotIn(token, text, path)

    def test_platform_runtime_has_no_hardcoded_sim_path(self):
        for name in RUNTIME_DIRS:
            directory = P1 / name
            if not directory.is_dir():
                continue
            for path in python_files(directory):
                text = path.read_text(encoding='utf-8')
                for token in ('ws/src/95_simulation', 'ros1-slam-simulation', 'subprojects/simulation'):
                    self.assertNotIn(token, text, path)

    def test_platform_runtime_has_no_sim_import(self):
        for name in RUNTIME_DIRS:
            directory = P1 / name
            if not directory.is_dir():
                continue
            for path in python_files(directory):
                text = path.read_text(encoding='utf-8')
                for token in ('import simulation', 'from simulation'):
                    self.assertNotIn(token, text, path)

    def test_sim_launch_has_no_platform_package_reference(self):
        for path in Path(SIM_ROOT).rglob('*'):
            if path.suffix not in ('.launch', '.xml') or not path.is_file():
                continue
            self.assertNotIn('$(find nav_platform)', path.read_text(encoding='utf-8'), path)

    def test_console_sources_have_no_platform_or_sim_import(self):
        for path in Path(CONSOLE).rglob('*.py'):
            if '__pycache__' in path.parts:
                continue
            text = path.read_text(encoding='utf-8')
            for token in ('import nav_platform', 'from nav_platform',
                          'import simulation', 'from simulation'):
                self.assertNotIn(token, text, '%s: %s' % (path, token))

    def test_console_agent_is_read_only(self):
        # task_executor.py is the separately launched ROS bridge. Tests may
        # create publishers to observe it. The agent production sources must
        # remain read-only.
        for path in Path(CONSOLE).rglob('*.py'):
            if '__pycache__' in path.parts:
                continue
            if path.name.startswith('test_') or path.name == 'task_executor.py':
                continue
            text = path.read_text(encoding='utf-8')
            for token in ('rospy.Publisher', 'advertise(', 'rostopic pub'):
                self.assertNotIn(token, text, '%s: %s' % (path, token))


if __name__ == '__main__':
    unittest.main()
