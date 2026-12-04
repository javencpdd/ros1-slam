cmake_minimum_required(VERSION 3.0.2)
project(lite3_drivers)

catkin_package()

# ★安装闭包（2026-12-04，R3-03 安装态核查）★：本包只有 launch/config/scripts，
# 过去 CMakeLists 只写 catkin_package()，于是 install 空间里只剩 cmake 与 package.xml，
# `roslaunch lite3_gazebo_sim m1_gazebo.launch` 起 sim_adapter 时报
# "Cannot locate node of type [sim_adapter.py] in package [lite3_drivers]"，
# /rslidar_points 永远没有生产者。这里把三样都装进去；脚本走 catkin_install_python
# 以保留可执行位与 shebang 重写，节点落到 lib/lite3_drivers/ 供 roslaunch 解析。
install(DIRECTORY launch config
        DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION})
catkin_install_python(PROGRAMS scripts/sim_adapter.py
        DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION})
