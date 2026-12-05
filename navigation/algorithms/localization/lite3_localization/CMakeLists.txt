cmake_minimum_required(VERSION 3.0.2)
project(lite3_localization)

catkin_package()

catkin_install_python(PROGRAMS
  scripts/hdl_status_adapter.py
  scripts/loc_status_codec.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION})

install(DIRECTORY launch
        DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION})