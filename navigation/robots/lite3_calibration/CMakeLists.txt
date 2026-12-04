cmake_minimum_required(VERSION 3.0.2)
project(lite3_calibration)

find_package(catkin REQUIRED)
catkin_package()

install(DIRECTORY calibration
        DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION})
