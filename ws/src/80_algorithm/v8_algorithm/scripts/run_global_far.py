#!/usr/bin/env python3
"""FAR 组件的 roslaunch 入口（归属本组件，2026-12-04）。

平台不再持有 FAR 的专属适配与 launch：`far_stack.launch` 与这个入口都在算法包内。
入口只做「把本包 planner 目录放上 sys.path，再调 far_node.main()」——
因为实现在 <prefix>/lib/v8_algorithm/planner 或源码树 planner/，两种布局都是本包的兄弟目录，
按自身位置推导即可，不问 rospkg、不猜别的包名。
"""
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_PKG = os.path.dirname(_HERE)
_PREFIX = os.path.dirname(os.path.dirname(_PKG)) if _PKG.endswith(os.sep + 'v8_algorithm') else None
for _cand in (os.path.join(_HERE, 'planner'),
              os.path.join(_PKG, 'planner'),
              os.path.join(_PKG, 'representation'),
              os.path.join(_PREFIX, 'lib') if _PREFIX else '',
              _PKG if _PKG.endswith(os.sep + 'v8_algorithm') else ''):
    if os.path.isdir(_cand) and _cand not in sys.path:
        sys.path.append(_cand)

import far_node  # noqa: E402

if __name__ == '__main__':
    far_node.main()
