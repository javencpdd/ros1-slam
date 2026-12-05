cmake_minimum_required(VERSION 3.0.2)
project(lite3_global_planning)

find_package(catkin REQUIRED)
catkin_package()

# 入口与旧包同名：launch/manifest 只改 pkg，type 名称不变。
catkin_install_python(PROGRAMS scripts/run_topic_node.py scripts/run_global_far.py
  topic_node.py ros_node.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION})
install(PROGRAMS topic_node.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION} RENAME v8_global_planner.py)

# 模块闭包：入口需要同目录兄弟模块（ros_node/support_planner/route_contract…）。
install(DIRECTORY .
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION}
  PATTERN "__pycache__" EXCLUDE
  PATTERN "tests" EXCLUDE
  PATTERN "test_*.py" EXCLUDE
  PATTERN "scripts" EXCLUDE
  PATTERN "launch" EXCLUDE
  PATTERN "*.pyc" EXCLUDE
  PATTERN "CMakeLists.txt" EXCLUDE
  PATTERN "package.xml" EXCLUDE
  PATTERN "README*" EXCLUDE)

# FAR 专属 launch 归属本组件；平台只经 manifest 引用，不持有算法装配资源。
install(DIRECTORY launch
  DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION}
  PATTERN "__pycache__" EXCLUDE)
