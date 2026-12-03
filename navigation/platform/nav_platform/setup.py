#!/usr/bin/env python3
"""nav_platform 的 Python 安装入口（v9.1）。

只装 `src/nav_platform` 下的正式模块；测试、夹具与开发脚本不进安装空间。
资源（manifest、graph、launch、configs）由 CMake 按所有权安装，Python 侧通过
`nav_platform.resources` 定位，不靠目录上跳猜仓根。
"""
from setuptools import find_packages, setup

from catkin_pkg.python_setup import generate_distutils_setup

setup(
    **generate_distutils_setup(
        packages=find_packages("src"),
        package_dir={"": "src"},
        package_data={"nav_platform": ["resources/*.json", "resources/**/*.json"]},
    )
)
