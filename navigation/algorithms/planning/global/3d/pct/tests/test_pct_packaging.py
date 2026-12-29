import importlib.util
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest import mock
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve()
PKG = HERE.parents[1]
REPO = PKG.parents[5]
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(PKG.parent / 'support'))
import pct_planner  # noqa: E402
import route_contract  # noqa: E402
import topic_node  # noqa: E402

MANIFESTS = REPO / 'navigation/platform/nav_platform/framework/fixtures/manifests'
INDEX = REPO / 'navigation/platform/nav_platform/framework/fixtures/package_index.json'
PROFILES = REPO / 'tooling/build/profiles.json'
LEGACY_REQUEST = '/nav/global/plan_request'


class PackagingTest(unittest.TestCase):
    def test_native_planner_is_only_declared_for_simulation(self):
        folder = PKG / 'components'
        manifest = json.loads((folder / 'manifest_global_pct.json').read_text())
        component = json.loads((folder / 'component.json').read_text())
        self.assertEqual(manifest['execution']['modes'], ['simulation'])
        self.assertEqual(component['targets'], ['x86_sim'])
        self.assertEqual(manifest, json.loads((MANIFESTS / 'manifest_global_pct.json').read_text()))

    def test_manifest_launch_ports_and_index(self):
        manifest = json.loads((MANIFESTS / 'manifest_global_pct.json').read_text(encoding='utf-8'))
        self.assertEqual(manifest['id'], 'nav.fw.global_pct')
        self.assertEqual(manifest['roles'], ['global_planner'])
        self.assertEqual(manifest['dimensions'], 3)
        self.assertEqual(manifest['launch']['kind'], 'include')
        self.assertEqual(manifest['launch']['package'], 'global_pct')
        launch = PKG / manifest['launch']['launch_file']
        self.assertTrue(launch.is_file())
        root = ET.fromstring(launch.read_text(encoding='utf-8'))
        declared = {arg.get('name') for arg in root.findall('arg')}
        self.assertTrue(set(manifest['launch']['args']) <= declared)
        inputs = {port['name'] for port in manifest['ports']['inputs']}
        outputs = {port['name'] for port in manifest['ports']['outputs']}
        self.assertEqual(inputs, {'map', 'start', 'goal'})
        self.assertEqual(outputs, {'path', 'route', 'status'})
        index = json.loads(INDEX.read_text(encoding='utf-8'))
        entry = index['packages']['global_pct']
        self.assertIn('launch/pct_stack.launch', entry['launches'])
        self.assertEqual(set(entry['executables']), {'pct_node.py', 'run_pct_node.py'})

    def test_profiles_include_pct_for_sim_and_robot(self):
        profiles = json.loads(PROFILES.read_text(encoding='utf-8'))
        self.assertIn('global_pct', profiles['local_packages'])
        for target in ('x86_sim', 'robot'):
            name = profiles['targets'][target]['profile']
            profile = json.loads((REPO / 'deploy/profiles' / (name + '.json')).read_text())
            self.assertEqual(profile['catkin_target'], target)
            self.assertIn('global_pct', profile['roots'])

    def test_package_declares_launch_install_and_no_external_gpl(self):
        package = ET.parse(PKG / 'package.xml').getroot()
        self.assertEqual(package.findtext('name'), 'global_pct')
        cmake = (PKG / 'CMakeLists.txt').read_text(encoding='utf-8')
        for required in ('scripts/run_pct_node.py', 'pct_node.py', 'pct_planner.py',
                         'install(DIRECTORY launch/'):
            self.assertIn(required, cmake)
        for path in PKG.rglob('*'):
            if 'tests' in path.parts:
                continue
            if path.is_file() and path.suffix in ('.py', '.xml', '.txt', '.md'):
                text = path.read_text(encoding='utf-8', errors='ignore')
                self.assertNotIn('import cupy', text)
                self.assertNotIn('import gtsam', text)

    def test_route_contract_accepts_pct_and_requires_surface(self):
        route = {
            'schema_version': 1, 'backend': 'pct',
            'map': {'map_id': 'm', 'map_version': 1},
            'capability': {'robot_id': 'r', 'capability_version': 'v'},
            'path': [{'xyz': [0, 0, 0], 'surface_id': 'low'},
                     {'xyz': [1, 0, 0], 'surface_id': 'low'}],
            'transitions': [],
            'cost_decomposition': {'distance_m': 1.0, 'time_s': None,
                                   'risk_expected_m': None, 'risk_known': False},
        }
        self.assertTrue(route_contract.validate_route(route))
        broken = dict(route, path=[{'xyz': [0, 0, 0]}, {'xyz': [1, 0, 0]}])
        with self.assertRaises(route_contract.RouteError) as raised:
            route_contract.validate_route(broken)
        self.assertEqual(raised.exception.code, 'E_ROUTE_SURFACE')


class NodeInputTest(unittest.TestCase):
    def start_node(self, require_route):
        ros = mock.Mock()
        ros.get_param.side_effect = lambda key, default: (
            require_route if key == '~require_route_binding' else default)
        modules = {'rospy': ros, 'topic_node': topic_node}
        for package, message in (('geometry_msgs', 'PoseStamped'), ('nav_msgs', 'Path'),
                                 ('std_msgs', 'String')):
            modules[package] = ModuleType(package)
            module = modules[package + '.msg'] = ModuleType(package + '.msg')
            setattr(module, message, SimpleNamespace)
        spec = importlib.util.spec_from_file_location('pct_node_under_test', PKG / 'pct_node.py')
        node = importlib.util.module_from_spec(spec)
        with mock.patch.dict(sys.modules, modules):
            spec.loader.exec_module(node)
        node.main()
        callbacks = {call.args[0]: call.args[2] for call in ros.Subscriber.call_args_list}
        return node, callbacks

    def test_bound_node_skips_legacy_request_topic(self):
        _, callbacks = self.start_node(require_route=True)
        self.assertIn('/nav/bt/goal_task', callbacks)
        self.assertNotIn(LEGACY_REQUEST, callbacks)

    def test_legacy_request_waits_until_atomic_goal_is_released(self):
        node, callbacks = self.start_node(require_route=False)
        atomic = SimpleNamespace(data=json.dumps({'frame': 'map', 'x': 4., 'y': 2., 'z': 0.}))
        legacy = SimpleNamespace(data=json.dumps({'map': {}, 'start': [0., 0., 0.],
                                                  'goal': [1., 0., 0.]}))
        with mock.patch.object(node.threading, 'Thread') as worker:
            callbacks['/nav/bt/goal_task'](atomic)
            callbacks[LEGACY_REQUEST](legacy)
            worker.assert_not_called()
            callbacks['/nav/local/cancel'](None)
            callbacks[LEGACY_REQUEST](legacy)
            worker.assert_called_once()


if __name__ == '__main__':
    unittest.main()
