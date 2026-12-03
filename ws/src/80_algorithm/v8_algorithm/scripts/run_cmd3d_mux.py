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

# 安装闭包（2026-12-04）：算法实现在 <prefix>/lib/v8_algorithm/<子包>，v8_grid 在
# <prefix>/lib/v8_grid/v8_grid；shim 自身可能在 nav_platform/scripts 也可能在 lib/v8_algorithm。
# 判据全从 rospkg 的真实位置推，不数层数、不写死绝对路径。
_V8 = rospkg.RosPack().get_path('v8_algorithm')
_PREFIX = os.path.dirname(os.path.dirname(_V8)) if _V8.endswith(os.sep + 'share' + os.sep + 'v8_algorithm') else None
_ROOTS = ([os.path.join(_PREFIX, 'lib')] if _PREFIX else []) + [os.path.dirname(_V8), _V8]
_ALG = ([os.path.join(_PREFIX, 'lib', 'v8_algorithm')] if _PREFIX else []) + [_V8]
for _base in _ROOTS + _ALG:
    if not os.path.isdir(_base):
        continue
    for _cand in [_base] + [os.path.join(_base, _s) for _s in
                            ('planner', 'local_planner', 'representation', 'tracking')]:
        if os.path.isdir(_cand) and _cand not in sys.path:
            sys.path.append(_cand)

import cmd3d_mux_node  # noqa: E402

if __name__ == '__main__':
    cmd3d_mux_node.main()
