"""兼容入口：能力查询/运动学已迁至独立公共模块；失效撤销编排暂留。

- 能力/证据：`robots_capability`（不授运动权）。
- 轨迹运动学：`trajectory_validation.check_kinematics`。
- `on_rejection`/`RejectionTracker` 的运行状态机归 R2-04/R2-05/R3-02，本轮不动。
"""
import sys
from pathlib import Path

try:
    from robots_capability import (  # noqa: F401
        CapabilityError as EnforcementError,
        QUERY_MAX_FIELDS, QUERY_MIN_FIELDS, QUERY_FIELDS,
        authorize_capabilities, assess_capabilities, query_capabilities,
        usable as _usable, validated_robot as _validated_robot)
    from trajectory_validation import check_kinematics  # noqa: F401
except ModuleNotFoundError:  # 源码树未安装时回退（仅独立包）
    _ROOT = Path(__file__).resolve().parents[5] / 'navigation'
    sys.path.insert(0, str(_ROOT / 'robots' / 'capability'))
    sys.path.insert(0, str(_ROOT / 'algorithms' / 'common' / 'trajectory_validation'))
    from robots_capability import (  # noqa: F401
        CapabilityError as EnforcementError,
        QUERY_MAX_FIELDS, QUERY_MIN_FIELDS, QUERY_FIELDS,
        authorize_capabilities, assess_capabilities, query_capabilities,
        usable as _usable, validated_robot as _validated_robot)
    from trajectory_validation import check_kinematics  # noqa: F401


MAX_REJECTIONS = 3  # 连续被拒上限：达限强制停，不无限重规划


def on_rejection(verdict):
    """检查器否决→编排动作（V8-06 Orchestrator 消费）。verdict＝check() 结果。"""
    if verdict.get('ok'):
        raise EnforcementError('E_ENF_NOT_REJECTED', '通过轨迹无撤销动作')
    codes = sorted({v[0] for v in verdict['violations']})
    return {'action': 'stop_chain', 'reason': 'rejected:%s' % ','.join(codes),
            'task_outcome': 'FAILED'}


class RejectionTracker:
    """连续被拒计数：未达限→replan（重规划）；达限→stop（强制停车，A5）。"""

    def __init__(self, limit=MAX_REJECTIONS):
        self.limit = limit
        self.consecutive = 0

    def record(self, verdict):
        if verdict.get('ok'):
            self.consecutive = 0
            return 'accept'
        self.consecutive += 1
        return 'stop' if self.consecutive >= self.limit else 'replan'

    def reset(self):
        self.consecutive = 0
