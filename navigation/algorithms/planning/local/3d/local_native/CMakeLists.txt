cmake_minimum_required(VERSION 3.0.2)
project(local_planning)

find_package(catkin REQUIRED)
catkin_package()

# 入口与旧包同名：launch/manifest 只改 pkg，type 名称不变。
catkin_install_python(PROGRAMS path_goal_node.py ros_node.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION})
catkin_install_python(PROGRAMS scripts/run_local_ros_node.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION})
install(PROGRAMS path_goal_node.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION} RENAME path_goal.py)
install(PROGRAMS scripts/run_local_ros_node.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION} RENAME local_planner.py)

# 模块闭包：入口需要同目录兄弟模块（local_native/planner_core/ros_node_*…）。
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
