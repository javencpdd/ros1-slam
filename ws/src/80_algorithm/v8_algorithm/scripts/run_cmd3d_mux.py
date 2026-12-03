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

# 安装闭包（2026-12-04）：只上**本组件自己的**实现目录与共享 representation。
# ★不能把兄弟目录一起上：planner 与 local_planner 各有 ros_node.py，谁先上就 import 谁；
#   实测因此把“局部”错拉成 v8_support_planner（要 ~map_json，直接崩）。
_HERE = os.path.dirname(os.path.abspath(__file__))
_V8 = rospkg.RosPack().get_path('v8_algorithm')
_PREFIX = os.path.dirname(os.path.dirname(_V8)) if _V8.endswith(os.sep + 'share' + os.sep + 'v8_algorithm') else None
# lib 根用于 `import v8_grid`（模块在 lib/v8_grid/v8_grid/ 下）
_BASES = ([os.path.join(_PREFIX, 'lib'), os.path.join(_PREFIX, 'lib', 'v8_algorithm')] if _PREFIX else []) + [os.path.dirname(_V8), _V8, _HERE]
for _base in _BASES:
    for _sub in ('local_planner', 'representation', ''):
        _cand = os.path.join(_base, _sub)
        if os.path.isdir(_cand) and _cand not in sys.path:
            sys.path.append(_cand)

import cmd3d_mux_node  # noqa: E402

if __name__ == '__main__':
    cmd3d_mux_node.main()
