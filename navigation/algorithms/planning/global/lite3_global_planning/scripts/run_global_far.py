#!/usr/bin/env python3
"""FAR 组件的 roslaunch 入口（随 R3-01 迁入本包）。

平台不持有 FAR 的专属适配与 launch：`far_stack.launch` 与这个入口都在全局规划包内。
入口只做「把本包实现目录放上 sys.path，再调 far_node.main()」——
源码树实现在 scripts/ 的上一层，安装空间实现在 <prefix>/lib/lite3_global_planning
与本入口同层；support_map/v8_grid 随几何公共包（navigation/algorithms/common/geometry）
由 far_node 链内的 support_planner 自行定位。
"""
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_PKG = os.path.dirname(_HERE)
for _cand in (_HERE, _PKG):
    if os.path.isdir(_cand) and _cand not in sys.path:
        sys.path.append(_cand)

import far_node  # noqa: E402

if __name__ == '__main__':
    far_node.main()
