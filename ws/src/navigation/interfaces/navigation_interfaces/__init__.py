"""navigation/interfaces：公共契约纯 schema 与 stdlib 校验器（R1-02）。

安装：pip install ./navigation/interfaces
导入不触发 ROS；不依赖平台源码路径。
"""
from .validator import *  # noqa: F401,F403
from .validator import __all__  # noqa: F401
