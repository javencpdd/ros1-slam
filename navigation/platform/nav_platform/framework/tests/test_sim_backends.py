#!/usr/bin/env python3
"""Simulation carrier decoupling: the app declares the sim backend.

The navigation platform must not know the simulation package or its paths.
These checks pin the app-declared contract and the legacy default it preserves.
"""
import sys as _sys
from pathlib import Path as _Path

_BASE = _Path(__file__).resolve().parent.parent
for _entry in ('', 'nodes', 'tools', 'smokes'):
    _sys.path.insert(0, str(_BASE / _entry) if _entry else str(_BASE))
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
FRAMEWORK = HERE.parent
sys.path.insert(0, str(FRAMEWORK))
sys.path.insert(0, str((Path(__file__).resolve().parents[2] / 'contracts').resolve()))
_PKG_SRC = Path(__file__).resolve().parents[2] / 'src'  # 源码树直跑；安装态由 dist-packages 提供
if _PKG_SRC.is_dir() and str(_PKG_SRC) not in sys.path:
    sys.path.insert(0, str(_PKG_SRC))
from nav_platform.assembly import app_config  # noqa: E402
import app_runner  # noqa: E402
from nav_platform.assembly import config  # noqa: E402

ROOT = app_config.ROOT
SIM_ROOT = ROOT / 'subprojects' / 'simulation' / 'ws'
DECLARATION = 'subprojects/simulation/ws/src/simulation/config/sim_backends.yaml'


def app(world_launch=None, backend='gazebo', declaration=DECLARATION):
    carrier = {'backend': backend}
    if world_launch is not None:
        carrier['world_launch'] = world_launch
    if declaration is not None:
        carrier['simulation_declaration'] = declaration
    return {'carrier': carrier}


@unittest.skipUnless(SIM_ROOT.is_dir(), 'P2 simulation repo not beside P1')
class SimBackendTests(unittest.TestCase):
    def test_declared_world_launch_resolves(self):
        value = app_runner.resolve_sim_launch(
            app('subprojects/simulation/ws/src/gazebo_sim/launch/app_world.launch'), root=ROOT)
        self.assertTrue(value['declared'])
        self.assertTrue(value['argv'][0].endswith('app_world.launch'))

    def test_undeclared_world_launch_rejected(self):
        with self.assertRaises(config.FrameworkError) as caught:
            app_runner.resolve_sim_launch(
                app('subprojects/simulation/ws/src/gazebo_sim/launch/other.launch'), root=ROOT)
        self.assertEqual(caught.exception.code, 'E_EXEC_BACKEND')

    def test_legacy_default_preserved(self):
        value = app_runner.resolve_sim_launch(app(), root=ROOT)
        self.assertFalse(value['declared'])
        self.assertEqual(value['argv'], ['gazebo_sim', 'nist_stairs_120_s020x170.launch'])

    def test_missing_declaration_fails_closed(self):
        with self.assertRaises(config.FrameworkError) as caught:
            app_runner.resolve_sim_launch(app(declaration=None), root=ROOT)
        self.assertEqual(caught.exception.code, 'E_EXEC_BACKEND')

    def test_undeclared_backend_rejected(self):
        with self.assertRaises(config.FrameworkError) as caught:
            app_runner.resolve_sim_launch(app(backend='kinematic'), root=ROOT)
        self.assertEqual(caught.exception.code, 'E_EXEC_BACKEND')
    def test_default_estimator_entries_are_super_lio(self):
        sim = SIM_ROOT / 'src' / 'gazebo_sim' / 'launch'
        for name in ('m1_mapping.launch', 'm2_mapping.launch', 'lio_sim.launch'):
            self.assertIn('<arg name="estimator" default="super_lio"/>', (sim / name).read_text(), name)
        bringup = ROOT / 'navigation' / 'robots' / 'bringup' / 'launch'
        scan = (bringup / 'scan_nav_sim.launch').read_text()
        self.assertIn('<arg name="estimator" default="super_lio"/>', scan)
        for name in ('lio_mapping.launch', 'mode_mapping.launch'):
            text = (bringup / name).read_text()
            self.assertIn('<arg name="estimator" default="super_lio"/>', text, name)
            self.assertIn('super_lio_adapter', text, name)
            self.assertIn('config/mapping/super_lio.yaml', text, name)
        for path in list(sim.glob('*.launch')) + list(bringup.glob('*.launch')):
            self.assertNotIn('default=' + '"faster_lio"', path.read_text(), str(path))


if __name__ == '__main__':
    unittest.main()
