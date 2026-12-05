cmake_minimum_required(VERSION 3.0.2)
project(v8_algorithm)

find_package(catkin REQUIRED)

# 纯 Python 过渡包：calibration 资产与表示层测试暂留。
# local_planner 已于 R3-06D 拆分迁出：cmd3d_mux -> navigation/algorithms/common/local_motion，
# kinematic3d -> navigation/algorithms/tracking/lite3_tracking；本包不再安装运行入口。
catkin_package()
