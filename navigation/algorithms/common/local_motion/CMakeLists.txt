cmake_minimum_required(VERSION 3.0.2)
project(local_motion)

find_package(catkin REQUIRED)
catkin_package()

# 纯 Python 包（pyproject，pip 安装 local_motion 模块）+ 本 catkin 载体：
# 仅安装 3D 命令仲裁入口；模块本体不走 catkin。
catkin_install_python(PROGRAMS
  scripts/run_cmd3d_mux.py
  scripts/cmd3d_mux_node.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION})
