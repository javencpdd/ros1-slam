cmake_minimum_required(VERSION 3.0.2)
project(lite3_safety)

catkin_package()

catkin_install_python(PROGRAMS
        scripts/safe_cmd_vel_mux.py
        DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION})

install(FILES scripts/velocity_limit.py
        DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION})

install(DIRECTORY launch config
        DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION})
