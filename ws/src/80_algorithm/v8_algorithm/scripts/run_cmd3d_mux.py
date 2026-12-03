#!/usr/bin/env python3
"""roslaunch 入口 shim（3D 命令仲裁节点（Gazebo graph 用））。

roslaunch 的 <node type="..."> 只认包内**顶层**可执行名（roslib.find_node 搜
`<pkg>/scripts` 与 devel/lib，不递归子目录），而实现在 `local_planner/` 下。本 shim 与
`nav_platform/scripts/run_*.py` 同一写法：rospkg 定位包路径后改 sys.path，
devel 与真机镜像都成立，不写死绝对路径，也不复制实现。
"""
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

import cmd3d_mux_node  # noqa: E402

if __name__ == '__main__':
    cmd3d_mux_node.main()
