cmake_minimum_required(VERSION 3.0.2)
project(navigation_maps_service)

find_package(catkin REQUIRED)
catkin_package()

# 顶层可执行入口（F4：rosrun/roslaunch 只搜 bin 目录顶层，type 不得带子目录）。
catkin_install_python(PROGRAMS
  delta_map_node.py
  map_cache_node.py
  map_delta_relay.py
  map_merge_node.py
  map_node.py
  multi_map_node.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION})

# 模块闭包：入口需要同目录兄弟模块（map_service / map_cache / map_router / ros_map_codec 等）。
# 六个入口必须排除：install(DIRECTORY) 以缺省 0644 复制，会覆盖上面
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
  PATTERN "delta_map_node.py" EXCLUDE
  PATTERN "map_cache_node.py" EXCLUDE
  PATTERN "map_delta_relay.py" EXCLUDE
  PATTERN "map_merge_node.py" EXCLUDE
  PATTERN "map_node.py" EXCLUDE
  PATTERN "multi_map_node.py" EXCLUDE)
