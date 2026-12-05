#!/usr/bin/env python3
"""roslaunch 入口 shim（全局规划器的 topic 接口（plan 请求/路径发布））。

roslaunch 的 <node type="..."> 只认包内**顶层**可执行名，实现就是本包根目录的
`topic_node.py`。本 shim 与 lite3_local_planning 的 run_local_ros_node.py 同一写法：
rospkg 定位本包路径后改 sys.path，源码树、devel 与安装空间都成立，不写死绝对路径，
也不复制实现。
"""
import os
import sys

import rospkg

# 安装闭包：只上**本组件自己的**实现目录与 prefix dist-packages（support_map/v8_grid 随几何公共包）。
# ★不能把兄弟包目录一起上：lite3_local_planning 也有 ros_node.py，谁先上就 import 谁。
_HERE = os.path.dirname(os.path.abspath(__file__))
_PKG = rospkg.RosPack().get_path('lite3_global_planning')
_V8 = rospkg.RosPack().get_path('v8_algorithm')
_SHARE_SUFFIX = os.sep + 'share' + os.sep
_PREFIX = os.path.dirname(os.path.dirname(_PKG)) if _PKG.endswith(_SHARE_SUFFIX + 'lite3_global_planning') else None
if _PREFIX is None and _V8.endswith(_SHARE_SUFFIX + 'v8_algorithm'):
    _PREFIX = os.path.dirname(os.path.dirname(_V8))
_CANDS = [os.path.dirname(_PKG), _PKG, _HERE]
if _PREFIX:
    _CANDS += [os.path.join(_PREFIX, 'lib'),
               os.path.join(_PREFIX, 'lib', 'python3', 'dist-packages')]
for _cand in _CANDS:
    if os.path.isdir(_cand) and _cand not in sys.path:
        sys.path.append(_cand)

import topic_node  # noqa: E402

if __name__ == '__main__':
    topic_node.main()
