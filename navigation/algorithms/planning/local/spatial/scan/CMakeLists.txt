cmake_minimum_required(VERSION 3.0.2)
project(scan)
find_package(catkin REQUIRED)
catkin_package()
catkin_install_python(PROGRAMS
        scripts/scan_arrival_monitor.py
        scripts/scan_bt_bridge.py
        scripts/scan_local_bridge.py
        scripts/far_scan_bridge.py
        scripts/scan_cloud_ground_filter.py
        scripts/scan_cloud_ground_segment.py
        DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION})
install(DIRECTORY launch scripts
        DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION})
if(CATKIN_ENABLE_TESTING)
  install(DIRECTORY verify
          DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION})
endif()
