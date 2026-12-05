cmake_minimum_required(VERSION 3.0.2)
project(navigation_safety)

find_package(catkin REQUIRED COMPONENTS rospy std_msgs geometry_msgs nav_msgs)

catkin_package()

# 显式安装 Python 包，不走 catkin_python_setup()：
# 构建环境的 setuptools>=61 已不认 Debian 的 --install-layout=deb，
# catkin 的 python_distutils_install.sh 会在 install 阶段失败。
# 这里只装运行包，tests/__pycache__ 不进安装树。
install(DIRECTORY safety_core
  DESTINATION ${CATKIN_GLOBAL_PYTHON_DESTINATION}
  PATTERN "__pycache__" EXCLUDE
  PATTERN "*.pyc" EXCLUDE
)

catkin_install_python(PROGRAMS
  scripts/safety_core_node.py
  scripts/safe_cmd_vel_mux.py
  scripts/health_monitor.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION}
)
install(PROGRAMS
  scripts/velocity_limit.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION}
)
install(DIRECTORY launch config
  DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION}
)
