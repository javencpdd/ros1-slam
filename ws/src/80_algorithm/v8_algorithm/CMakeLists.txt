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
  scripts/run_topic_node.py
  scripts/run_cmd3d_mux.py
  scripts/run_global_far.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION})

install(PROGRAMS planner/topic_node.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION} RENAME v8_global_planner.py)
# 模块闭包（2026-12-04）：入口文件需要同目录的兄弟模块（support_planner 等），
# 只装入口会在安装态 ModuleNotFoundError。R3-02 起局部规划/跟踪已迁出本包
# （lite3_local_planning / lite3_tracking），local_planner 仅余 cmd3d_mux 与
# kinematic3d 两个暂留件（责任包 R3-02 Safety 切片），仍随本目录闭合安装。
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
