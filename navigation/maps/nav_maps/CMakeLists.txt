cmake_minimum_required(VERSION 3.0.2)
project(nav_maps)

find_package(catkin REQUIRED)
catkin_package()

catkin_install_python(PROGRAMS scripts/run_map_file.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION})
