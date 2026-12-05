cmake_minimum_required(VERSION 3.0.2)
project(v8_algorithm)

find_package(catkin REQUIRED)

# 纯 Python 过渡包：地图/高程表示与 local_planner 两个暂留入口。
# 全局规划已于 R3-01 迁往 navigation/algorithms/planning/global/lite3_global_planning。
catkin_package()

catkin_install_python(PROGRAMS
  scripts/run_cmd3d_mux.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION})

# 模块闭包：representation 仍被其它组件按过渡依赖引用（R3-03 迁地图表示）；
# local_planner 仅余 cmd3d_mux 与 kinematic3d 两个暂留件（责任包 R3-02 Safety 切片），
# 仍随本目录闭合安装。
install(DIRECTORY local_planner representation
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION}
  PATTERN "__pycache__" EXCLUDE
  PATTERN "tests" EXCLUDE
  PATTERN "test_*.py" EXCLUDE
  PATTERN "*.pyc" EXCLUDE)
