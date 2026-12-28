cmake_minimum_required(VERSION 3.0.2)
project(mcl_3dl_adapter)

find_package(catkin REQUIRED)
catkin_package()

catkin_install_python(PROGRAMS scripts/mcl_status_bridge.py scripts/prepare_map_pcd.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION})
install(FILES scripts/mcl_status_policy.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION})
install(DIRECTORY launch config
  DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION}
  PATTERN "__pycache__" EXCLUDE)

install(DIRECTORY components DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION})
