cmake_minimum_required(VERSION 3.0.2)
project(lite3_global_far)

find_package(catkin REQUIRED)
catkin_package()

# FAR 自己的适配入口与实现同层安装；route_contract 在运行期从 Support 包解析。
catkin_install_python(PROGRAMS scripts/run_global_far.py far_node.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION})

# FAR 专属 launch 归属本组件；平台只经 manifest 引用，不持有算法装配资源。
install(DIRECTORY launch
  DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION}
  PATTERN "__pycache__" EXCLUDE)
