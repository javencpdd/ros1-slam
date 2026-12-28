"""Locate dependencies in a native release or the development source tree."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / 'data/lite3'
NAV = ROOT / 'navigation'
if (ROOT / 'install').is_dir():
    modules = [ROOT / 'install/lib/python3/dist-packages', ROOT / 'install/lib/global_planning']
    GRAPH = ROOT / 'config-defaults/graph_3d_robot_bt.yaml'
else:
    modules = [NAV / 'platform/nav_platform/src', NAV / 'interfaces', NAV / 'maps/nav_maps',
               NAV / 'algorithms/common/geometry', NAV / 'algorithms/common/traversability',
               NAV / 'algorithms/planning/global/3d/support']
    GRAPH = NAV / 'platform/nav_platform/configs/robot/graph_3d_robot_bt.yaml'
for path in modules:
    sys.path.insert(0, str(path))
