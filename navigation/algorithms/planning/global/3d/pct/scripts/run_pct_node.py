#!/usr/bin/env python3
"""ROS entry point for the in-tree PCT global planner node."""
import os
import sys

import rospy  # noqa: F401  (initialises ROS package lookup before local import)


def main():
    try:
        import rospkg
        pkg = rospkg.RosPack().get_path('global_pct')
        source = os.path.join(pkg, 'pct_node.py')
        if os.path.isfile(source):
            sys.path.insert(0, pkg)
        for extra in ('global_planning', 'global_planning_support'):
            try:
                lib = rospkg.RosPack().get_path(extra)
            except Exception:  # noqa: BLE001
                continue
            for path in (lib, os.path.join(lib, os.pardir, os.pardir, 'lib', 'global_planning')):
                path = os.path.abspath(path)
                if os.path.isdir(path) and path not in sys.path:
                    sys.path.append(path)
    except Exception:  # noqa: BLE001
        pass
    import pct_node
    pct_node.main()


if __name__ == '__main__':
    main()
