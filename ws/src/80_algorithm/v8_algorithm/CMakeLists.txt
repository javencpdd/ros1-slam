cmake_minimum_required(VERSION 3.0.2)
project(v8_algorithm)

find_package(catkin REQUIRED)

# 纯 Python 算法层：节点入口安装到 devel/lib/<pkg>；框架/矩阵的 rosrun 用子路径，
# roslaunch 的 <node type> 用包根别名（原 nav_platform 的同名安装随目录迁移）。
catkin_package()

catkin_install_python(PROGRAMS
  planner/topic_node.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION}/planner)

catkin_install_python(PROGRAMS
  local_planner/path_goal_node.py
  local_planner/ros_node.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION}/local_planner)

catkin_install_python(PROGRAMS
  scripts/run_topic_node.py
  scripts/run_local_ros_node.py
  scripts/run_cmd3d_mux.py
  scripts/run_global_far.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION})

install(PROGRAMS planner/topic_node.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION} RENAME v8_global_planner.py)
install(PROGRAMS local_planner/path_goal_node.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION} RENAME v8_path_goal.py)
install(PROGRAMS local_planner/ros_node.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION} RENAME v8_local_planner.py)

# 模块闭包（2026-12-04）：入口文件需要同目录的兄弟模块（support_planner、local_native…），
# 只装入口会在安装态 ModuleNotFoundError。把两个实现目录整片装到 lib/<pkg>/<sub>，
# 与入口同层，shim 按自身位置即可找到；不装 tests，避免把测试件带进运行面。
install(DIRECTORY planner local_planner representation
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION}
  PATTERN "__pycache__" EXCLUDE
  PATTERN "tests" EXCLUDE
  PATTERN "test_*.py" EXCLUDE
  PATTERN "*.pyc" EXCLUDE)

# FAR 专属 launch 归属本组件（2026-12-04）：平台不再持有算法专属装配资源。
install(DIRECTORY launch
  DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION}
  PATTERN "__pycache__" EXCLUDE)
