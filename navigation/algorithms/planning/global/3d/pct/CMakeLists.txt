cmake_minimum_required(VERSION 3.0.2)
project(global_pct)

find_package(catkin REQUIRED)
catkin_package()

# 洁净室 PCT 断层规划器（CPU）：入口、节点与规划实现同层安装，route_contract 运行期从 Support 包解析。
catkin_install_python(PROGRAMS scripts/run_pct_node.py pct_node.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION})
install(FILES pct_planner.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION})
install(DIRECTORY launch/
  DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION}/launch
  PATTERN "__pycache__" EXCLUDE)

install(DIRECTORY components DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION})
