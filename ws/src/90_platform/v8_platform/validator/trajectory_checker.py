"""兼容薄转发：轨迹检查真身迁至 navigation/algorithms/common/trajectory_validation。"""
import sys
from pathlib import Path

try:
    from trajectory_validation import CheckerError, check  # noqa: F401
except ModuleNotFoundError:  # 源码树未安装时回退（仅独立包）
    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'navigation' / 'algorithms' / 'common' / 'trajectory_validation'))
    from trajectory_validation import CheckerError, check  # noqa: F401
