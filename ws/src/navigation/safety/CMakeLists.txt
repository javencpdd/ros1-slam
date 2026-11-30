cmake_minimum_required(VERSION 3.0.2)
project(navigation_safety)

find_package(catkin REQUIRED COMPONENTS rospy std_msgs geometry_msgs nav_msgs)

catkin_python_setup()
catkin_package()

install(PROGRAMS
  scripts/safety_core_node.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION}
)
install(DIRECTORY launch
  DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION}
)
