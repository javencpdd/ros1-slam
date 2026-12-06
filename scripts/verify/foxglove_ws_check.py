#!/usr/bin/env python3
"""兼容转发（R4-02 切片 A，2026-12-07）：真身已迁入
subprojects/visualization/connections/foxglove_ws_check.py。

新入口新增参数化：--need-topics/--tf-chain/--min-data（默认行为与原脚本一致）。
"""
import os
import runpy

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TARGET = os.path.join(ROOT, 'subprojects', 'visualization', 'connections',
                      'foxglove_ws_check.py')

if __name__ == '__main__':
    runpy.run_path(TARGET, run_name='__main__')