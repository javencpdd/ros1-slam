cmake_minimum_required(VERSION 3.0.2)
project(navigation_global_planar)

find_package(catkin REQUIRED COMPONENTS costmap_2d geometry_msgs nav_core nav_msgs pluginlib roscpp tf2_ros xmlrpcpp)
catkin_package()

add_executable(planar_planner_node src/planar_planner_node.cpp)
target_compile_features(planar_planner_node PRIVATE cxx_std_14)
target_include_directories(planar_planner_node PRIVATE ${catkin_INCLUDE_DIRS})
target_link_libraries(planar_planner_node ${catkin_LIBRARIES})
add_dependencies(planar_planner_node ${catkin_EXPORTED_TARGETS})

install(TARGETS planar_planner_node
  RUNTIME DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION})

if(CATKIN_ENABLE_TESTING)
  catkin_add_gtest(footprint_sweep_test test/footprint_sweep_test.cpp)
  if(TARGET footprint_sweep_test)
    target_compile_features(footprint_sweep_test PRIVATE cxx_std_14)
    target_include_directories(footprint_sweep_test PRIVATE ${catkin_INCLUDE_DIRS})
    target_link_libraries(footprint_sweep_test ${catkin_LIBRARIES})
  endif()
endif()
