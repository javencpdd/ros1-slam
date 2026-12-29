cmake_minimum_required(VERSION 3.0.2)
project(global_pct)

find_package(catkin REQUIRED)
catkin_package()

# PCT 断层规划器与独立进程适配：入口、节点与规划实现同层安装，route_contract 运行期从 Support 包解析。
catkin_install_python(PROGRAMS scripts/run_pct_node.py pct_node.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION})
install(FILES pct_planner.py pct_native.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION})
install(DIRECTORY launch/
  DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION}/launch
  PATTERN "__pycache__" EXCLUDE)

install(DIRECTORY components DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION})
