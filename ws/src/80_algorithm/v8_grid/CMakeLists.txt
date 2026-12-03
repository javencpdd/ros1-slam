cmake_minimum_required(VERSION 3.0.2)
project(v8_grid)
find_package(catkin REQUIRED)
catkin_package()
# 无编译目标、无 catkin_python_setup（全仓零先例，刻意不用）。
# Python 模块躺源码树（v8_grid/v8_grid/），消费者 sys.path.insert 指向本包根后
# `from v8_grid import indexing`。catkin_make 只 configure 本包、产物为零。

# 安装闭包（2026-12-04）：安装态没有源码树，消费者（representation/planner）仍 import v8_grid。
# 把模块目录装到 lib/v8_grid/v8_grid/，并把它父目录 lib/ 作为导入根（shim 负责上路径）。
install(DIRECTORY v8_grid
  DESTINATION ${CATKIN_PACKAGE_LIB_DESTINATION}
  PATTERN "__pycache__" EXCLUDE
  PATTERN "test_*.py" EXCLUDE
  PATTERN "*.pyc" EXCLUDE)
