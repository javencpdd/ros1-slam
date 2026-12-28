cmake_minimum_required(VERSION 3.0.2)
project(faster_lio_adapter)

find_package(catkin REQUIRED)
catkin_package()

install(DIRECTORY launch
  DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION})

install(DIRECTORY components DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION})
