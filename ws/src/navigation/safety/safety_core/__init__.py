"""v9.1 安全核心：授权、仲裁、限幅、守护、停止、看门狗（纯 stdlib，不 import ROS）。

目标树位置：`ws/src/navigation/safety`，对应 05 号设计的 safety/{authorization,arbiter,
limits,guards,stop,supervisor}。ROS 出入口只放在 `nodes/`，本包保持可脱离 ROS 独立验证。
"""
from . import contracts  # noqa: F401
from .authorization import AuthorizationCore, PreflightFacts, SafetyState  # noqa: F401

__all__ = ['contracts', 'AuthorizationCore', 'PreflightFacts', 'SafetyState']
