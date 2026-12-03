"""v9.1 Navigation Platform.

职责边界（与 v9.1 冻结设计一致）：
  assembly      组件登记、manifest 解析、组合合法性、graph 校验与 launch 渲染
  runtime       运行会话、组件启动与就绪、健康、进程与停止、受控换选
  orchestration 任务接收与身份、能力调用、任务状态与终态、取消与恢复
  adapters      通用执行协议与设备/仿真边界适配

本包只提供这些职责的实现；安全授权归 Safety，算法实现归 algorithms/*。
"""

__version__ = "9.1.0"
