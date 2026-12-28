cmake_minimum_required(VERSION 3.0.2)
project(global_planning)

find_package(catkin REQUIRED)
catkin_package()

# 支撑面全局规划入口；兼容包名沿用 global_planning，launch/manifest 的 type 不变。
catkin_install_python(PROGRAMS scripts/run_topic_node.py
  topic_node.py ros_node.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION})
install(PROGRAMS topic_node.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION} RENAME global_planner.py)

# 模块闭包：入口需要同目录兄弟模块（ros_node/support_planner/route_contract…）。
install(DIRECTORY .
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION}
  PATTERN "components" EXCLUDE
  PATTERN "__pycache__" EXCLUDE
  PATTERN "tests" EXCLUDE
  PATTERN "test_*.py" EXCLUDE
  PATTERN "scripts" EXCLUDE
  PATTERN "*.pyc" EXCLUDE
  PATTERN "CMakeLists.txt" EXCLUDE
  PATTERN "package.xml" EXCLUDE
  PATTERN "README*" EXCLUDE)

install(DIRECTORY components DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION})
