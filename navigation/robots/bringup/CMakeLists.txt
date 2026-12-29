cmake_minimum_required(VERSION 3.0.2)
project(bringup)
find_package(catkin REQUIRED)

catkin_package()

if(NAV_BUILD_SIMULATION)
  install(DIRECTORY launch config DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION}
          PATTERN "mode_mapping.launch" EXCLUDE
          PATTERN "mode_localize.launch" EXCLUDE
          PATTERN "lio_mapping.launch" EXCLUDE
          PATTERN "super_lio.yaml" EXCLUDE)
else()
  install(DIRECTORY launch config DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION}
          PATTERN "*sim*" EXCLUDE)
endif()
