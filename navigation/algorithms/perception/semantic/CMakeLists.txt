cmake_minimum_required(VERSION 3.0.2)
project(navigation_semantic)

find_package(catkin REQUIRED)
catkin_package()

# 顶层可执行入口（F4：rosrun/roslaunch 只搜 bin 目录顶层，type 不得带子目录）。
catkin_install_python(PROGRAMS
  semantic_map_node.py
  semantic_obstacle_bridge_node.py
  semantic_support_bridge_node.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION})

# 模块闭包：入口需要同目录兄弟模块（semantic_map / 两桥接）。
# 三个入口必须排除：install(DIRECTORY) 以缺省 0644 复制，会覆盖上面
# catkin_install_python 的 0755 副本，导致 roslib.find_node 的可执行过滤失败。
install(DIRECTORY .
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION}
  PATTERN "__pycache__" EXCLUDE
  PATTERN "tests" EXCLUDE
  PATTERN "test_*.py" EXCLUDE
  PATTERN "*.pyc" EXCLUDE
  PATTERN "CMakeLists.txt" EXCLUDE
  PATTERN "package.xml" EXCLUDE
  PATTERN "README*" EXCLUDE
  PATTERN "pyproject.toml" EXCLUDE
  PATTERN "semantic_map_node.py" EXCLUDE
  PATTERN "semantic_obstacle_bridge_node.py" EXCLUDE
  PATTERN "semantic_support_bridge_node.py" EXCLUDE)
