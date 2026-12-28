"""Repository roots for the standalone console repo (host-only)."""
from __future__ import annotations

import os
from pathlib import Path

CONSOLE_DIR = Path(__file__).resolve().parent
P3_ROOT = CONSOLE_DIR.parent
_PARENT = P3_ROOT.parent

REPO_ROOT = Path(os.environ.get('ROS1_SLAM_ROOT') or _PARENT).resolve()
SIM_ROOT = (REPO_ROOT / 'subprojects/simulation').resolve()
CONTAINER_ROOT = os.environ.get('ROS1_SLAM_CONTAINER_ROOT', '/opt/ros1-slam')
DATA_DIR = Path(os.environ.get('ROS1_SLAM_CONSOLE_DATA') or (REPO_ROOT / 'data' / 'gazebo'))
RUN_DIR = Path(os.environ.get('ROS1_SLAM_CONSOLE_RUN') or '/tmp/ros1-slam-console')
FOXGLOVE_DIR = Path(os.environ.get('ROS1_SLAM_FOXGLOVE_DIR') or (REPO_ROOT / 'docker' / 'foxglove'))
