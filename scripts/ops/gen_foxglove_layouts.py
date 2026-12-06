#!/usr/bin/env python3
"""兼容转发（R4-02 切片 A，2026-12-07）：真身已迁入
subprojects/visualization/layouts/foxglove/gen_layouts.py。

旧调用方（docker/foxglove/README 等）无需改动；`--replay` 可生成归档回放布局。
"""
import os
import runpy

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TARGET = os.path.join(ROOT, 'subprojects', 'visualization', 'layouts', 'foxglove',
                      'gen_layouts.py')

if __name__ == '__main__':
    runpy.run_path(TARGET, run_name='__main__')