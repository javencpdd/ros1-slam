#!/usr/bin/env python3
"""roslaunch 入口 shim（局部规划器）。"""
import os
import sys

import rospkg

# 安装闭包：模块装在 <prefix>/lib/v8_algorithm/local_planner，shim 也在同目录 ⇒ 先按自身位置找，
# 再退到源码树（scripts/../local_planner），最后才问 rospkg 的 share（旧布局）。
_HERE = os.path.dirname(os.path.abspath(__file__))
_CANDIDATES = [os.path.join(_HERE, 'local_planner'),
               os.path.join(os.path.dirname(_HERE), 'local_planner'),
               os.path.join(rospkg.RosPack().get_path('v8_algorithm'), 'local_planner')]
for _cand in _CANDIDATES:
    if os.path.isdir(_cand):
        sys.path.insert(0, _cand)
        break

import ros_node as local_planner_node  # noqa: E402

if __name__ == '__main__':
    local_planner_node.main()
