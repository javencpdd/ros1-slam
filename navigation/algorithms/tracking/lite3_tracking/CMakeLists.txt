cmake_minimum_required(VERSION 3.0.2)
project(lite3_tracking)

find_package(catkin REQUIRED)
catkin_package()

catkin_install_python(PROGRAMS pose_mux_node.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION})

# 模块闭包：pose_mux_node 依赖同目录 pose_mux；lite3_track 依赖 local_motion。
install(DIRECTORY .
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION}
  PATTERN "__pycache__" EXCLUDE
  PATTERN "tests" EXCLUDE
  PATTERN "test_*.py" EXCLUDE
  PATTERN "*.pyc" EXCLUDE
  PATTERN "CMakeLists.txt" EXCLUDE
  PATTERN "package.xml" EXCLUDE)
