cmake_minimum_required(VERSION 3.0.2)
project(local_planning)

find_package(catkin REQUIRED)
catkin_package()

# SCAN consumes the single-writer waypoint stream. The retired planner is
# retained as source for historical regressions only, never as a ROS executable.
catkin_install_python(PROGRAMS path_goal_node.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION})
install(PROGRAMS path_goal_node.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION} RENAME path_goal.py)
