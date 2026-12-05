#!/usr/bin/env python3
"""roslaunch 入口 shim：3D 命令仲裁节点（R3-06D 迁入 local_motion）。

实现在同目录 cmd3d_mux_node.py；roslaunch 只认包内顶层可执行名，
Python 执行脚本时同目录在 sys.path 首位，直接 import 即可，
devel 与安装态都成立，不写死绝对路径，也不复制实现。
"""
import cmd3d_mux_node

if __name__ == '__main__':
    cmd3d_mux_node.main()
