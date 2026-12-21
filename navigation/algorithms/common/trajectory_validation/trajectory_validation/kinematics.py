"""纯轨迹运动学约束检查（R1-03 从平台 enforcement 抽取）。

检查台阶/坡度/制动上限；需要机器人能力/证据，但**不授运动权**。
"""
import math
import sys
from pathlib import Path

try:
    from robots_capability import CapabilityError, usable, validated_robot
except ModuleNotFoundError:  # 源码树未安装时回退（仅独立包）
    sys.path.insert(0, str(Path(__file__).resolve().parents[4] / 'robots' / 'capability'))
    from robots_capability import CapabilityError, usable, validated_robot

KinematicsError = CapabilityError


def check_kinematics(trajectory, robot_profile, slope_tol_deg=1e-6):
    """时戳轨迹 [(x,y,z[,t]),...] 对 robot.v1 能力/制动上限核验；返回违例列表。"""
    validated_robot(robot_profile)
    max_step = usable(robot_profile['capability']['max_step_height_m'], 'max_step_height_m')
    max_slope = usable(robot_profile['capability']['max_slope_deg'], 'max_slope_deg')
    max_decel = usable(robot_profile['brake'], 'brake.max_decel_mps2')
    return check_kinematics_limits(trajectory, max_step, max_slope, max_decel,
                                   slope_tol_deg=slope_tol_deg)


def check_kinematics_limits(trajectory, max_step, max_slope, max_decel,
                            slope_tol_deg=1e-6, step_split_m=0.06,
                            step_indices=None):
    """Check timestamps/step/slope/brake against already-resolved limits."""
    if len(trajectory) < 2:
        raise CapabilityError('E_ENF_TRAJ_TOO_SHORT', '运动学核验至少两个点')
    if any(len(p) < 4 for p in trajectory):
        raise CapabilityError('E_ENF_NEED_TIMESTAMPS', '运动学核验需带时戳轨迹')
    violations = []
    declared_steps = set(step_indices or ())
    prev_v = None
    for index in range(1, len(trajectory)):
        a, b = trajectory[index - 1], trajectory[index]
        dz = b[2] - a[2]
        dxy = math.hypot(b[0] - a[0], b[1] - a[1])
        dt = b[3] - a[3]
        if dt <= 0:
            violations.append(('E_TRAJ_TIME', index, '时戳非单调'))
            continue
        if abs(dz) > max_step + 1e-9:
            violations.append(('E_TRAJ_STEP', index,
                               '|dz|=%.3f > max_step_height_m=%.3f' % (abs(dz), max_step)))
        if (dxy > 1e-9 and index not in declared_steps
                and (abs(dz) <= step_split_m + 1e-9 or dxy > max_step + 1e-9)):
            slope = math.degrees(math.atan2(abs(dz), dxy))
            if slope > max_slope + slope_tol_deg:
                violations.append(('E_TRAJ_SLOPE', index,
                                   '坡角 %.1f° > max_slope_deg=%.1f°' % (slope, max_slope)))
        v = math.hypot(dxy, dz) / dt
        if prev_v is not None:
            decel = (prev_v - v) / dt
            if decel > max_decel + 1e-9:
                violations.append(('E_TRAJ_DECEL', index,
                                   '减速度 %.2f > brake.max_decel_mps2=%.2f' % (decel, max_decel)))
        prev_v = v
    return violations


__all__ = ['KinematicsError', 'check_kinematics', 'check_kinematics_limits']
