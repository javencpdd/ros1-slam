#!/usr/bin/env python3
"""roslaunch 入口 shim（运动请求适配）。与其它 shim 同一模式：type 只接受纯文件名。"""
import os
import sys

import rospkg

sys.path.insert(0, os.path.join(rospkg.RosPack().get_path('nav_platform'), 'framework'))
sys.path.insert(0, os.path.join(rospkg.RosPack().get_path('nav_platform'), 'framework', 'nodes'))

from nodes import safety_candidate_node  # noqa: E402

if __name__ == '__main__':
    safety_candidate_node.main()
