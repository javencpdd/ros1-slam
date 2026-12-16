"""Static checks for in-tree FAR packaging/build wiring (T-20261216-05)."""
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve()
REPO = next(parent for parent in HERE.parents if (parent / 'tooling/build/profiles.json').is_file())
FAR = REPO / 'navigation/algorithms/planning/global/spatial/far'
UPSTREAM = REPO / 'navigation/algorithms/planning/global/spatial/far_planner'
MSG = REPO / 'navigation/algorithms/planning/global/spatial/visibility_graph_msg'


class FarPackagingTests(unittest.TestCase):
    def test_upstream_packages_live_under_planning_global(self):
        self.assertTrue((UPSTREAM / 'package.xml').is_file())
        self.assertTrue((UPSTREAM / 'src/far_planner.cpp').is_file())
        self.assertTrue((UPSTREAM / 'config/default.yaml').is_file())
        self.assertTrue((MSG / 'package.xml').is_file())
        self.assertTrue((MSG / 'msg/Graph.msg').is_file())
        self.assertFalse((REPO / 'tooling/far_overlay/src/far_planner').exists())

    def test_build_profiles_and_dependency_closure_include_far(self):
        profiles = json.loads((REPO / 'tooling/build/profiles.json').read_text())
        self.assertIn('far_planner', profiles['local_packages'])
        self.assertIn('visibility_graph_msg', profiles['local_packages'])
        package = (FAR / 'package.xml').read_text()
        self.assertIn('<exec_depend>far_planner</exec_depend>', package)
        cmake = (UPSTREAM / 'CMakeLists.txt').read_text()
        self.assertIn('install(DIRECTORY config/', cmake)

    def test_launch_and_adapter_have_no_external_overlay_dependency(self):
        launch = (FAR / 'launch/far_stack.launch').read_text()
        self.assertIn('$(find far_planner)/config/', launch)
        self.assertNotIn('far_overlay', launch)
        self.assertNotIn('/home/jack/far_overlay', launch)
        node = (FAR / 'far_node.py').read_text()
        self.assertNotIn('far_overlay', node)
        self.assertNotIn('seq=message.header.seq', node)
        self.assertIn('complete_task_identity', node)


if __name__ == '__main__':
    unittest.main()
