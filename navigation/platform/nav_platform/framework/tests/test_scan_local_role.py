"""Local-role override wiring for nav.fw.scan_local on sim and real graphs."""
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[5]
PLATFORM = REPO / 'navigation/platform/nav_platform'
FRAMEWORK = PLATFORM / 'framework'
MANIFESTS = FRAMEWORK / 'fixtures/manifests'
sys.path.insert(0, str(FRAMEWORK / 'nodes'))
sys.path.insert(0, str(PLATFORM / 'src'))

from nav_platform.assembly.config import FrameworkError, load_components, load_graph  # noqa: E402
from nav_platform.assembly import graph as graph_mod  # noqa: E402
from app_runner_prepare import apply_graph_overrides  # noqa: E402


class ScanLocalRoleTests(unittest.TestCase):
    def test_two_floor_scan_local_override_keeps_graph_connected(self):
        catalog = load_components(str(MANIFESTS))
        graph = load_graph(
            REPO / 'subprojects/simulation/ws/src/gazebo_sim/scenarios/two_floor_nav/graphs/navigation_bt.yaml',
            catalog)
        apply_graph_overrides(graph, REPO, local='scan_planner')
        report = graph_mod.check(graph, catalog)
        self.assertEqual(report['instances']['local']['component'], 'nav.fw.scan_local')
        self.assertEqual(graph['instances']['local']['params'].get('cancel_topic'), '/nav/local/cancel')
        self.assertNotIn('config', graph['instances']['local'])

    def test_real_robot_bt_graph_selects_scan_local_without_running(self):
        catalog = load_components(str(MANIFESTS))
        graph = load_graph(
            PLATFORM / 'configs/robot/graph_3d_robot_bt.yaml', catalog)
        apply_graph_overrides(graph, REPO, local='scan_planner')
        report = graph_mod.check(graph, catalog)
        self.assertEqual(report['execution_mode'], 'real_robot')
        self.assertEqual(report['instances']['local']['component'], 'nav.fw.scan_local')
        manifest = catalog['components']['nav.fw.scan_local']
        self.assertIn('real_robot', manifest['execution']['modes'])

    def test_retired_local_selector_rejected(self):
        catalog = load_components(str(MANIFESTS))
        graph = load_graph(
            PLATFORM / 'configs/robot/graph_3d_robot_bt.yaml', catalog)
        with self.assertRaisesRegex(FrameworkError, 'unknown local algorithm'):
            apply_graph_overrides(graph, REPO, local='local_native')

    def test_real_domain_cannot_default_to_simulation(self):
        catalog = load_components(str(MANIFESTS))
        for name in ('graph_3d_robot.yaml', 'graph_3d_robot_bt.yaml'):
            graph = load_graph(PLATFORM / 'configs/robot' / name, catalog)
            graph_mod.check(graph, catalog)
            self.assertIn('local.cloud', {x['to'] for x in graph['external']})
            del graph['instances']['local']['params']['execution_domain']
            with self.assertRaisesRegex(FrameworkError, 'SCAN execution domain'):
                graph_mod.check(graph, catalog)


if __name__ == '__main__':
    unittest.main()
