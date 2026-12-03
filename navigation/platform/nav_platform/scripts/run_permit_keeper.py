#!/usr/bin/env python3
"""roslaunch 入口 shim（许可申请者）。"""
import os
import sys

import rospkg

sys.path.insert(0, os.path.join(rospkg.RosPack().get_path('nav_platform'), 'framework'))
sys.path.insert(0, os.path.join(rospkg.RosPack().get_path('nav_platform'), 'framework', 'nodes'))

from nodes import permit_keeper_node  # noqa: E402

if __name__ == '__main__':
    permit_keeper_node.main()
