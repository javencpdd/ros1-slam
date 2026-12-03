"""Common trajectory validation: support/clearance/collision/continuity/time + kinematics (pure, no ROS)."""
from .checker import CheckerError, check  # noqa: F401
from .kinematics import KinematicsError, check_kinematics  # noqa: F401

__all__ = ['CheckerError', 'check', 'KinematicsError', 'check_kinematics']
