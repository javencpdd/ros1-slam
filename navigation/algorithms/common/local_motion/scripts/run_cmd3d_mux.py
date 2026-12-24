#!/usr/bin/env python3
"""roslaunch 入口 shim：3D 命令仲裁节点（R3-06D 迁入 local_motion）。

Catkin devel space runs this shim through a relay under lib/local_motion,
where another generated relay named cmd3d_mux_node.py would otherwise shadow
the implementation. Resolve the package path through rospkg and prioritize
the source scripts directory when it contains the implementation.
"""
import os
import sys

import rospkg

_HERE = os.path.dirname(os.path.abspath(__file__))
_PKG = rospkg.RosPack().get_path('local_motion')
_CANDS = [os.path.join(_PKG, 'scripts'), _HERE]
for _candidate in _CANDS:
    if os.path.isfile(os.path.join(_candidate, 'cmd3d_mux_node.py')):
        _first = sys.path[0] if sys.path else ''
        if os.path.realpath(_candidate) != os.path.realpath(_first or os.curdir):
            sys.path.insert(0, _candidate)
        break

import cmd3d_mux_node  # noqa: E402

if __name__ == '__main__':
    cmd3d_mux_node.main()
