cmake_minimum_required(VERSION 3.0.2)
project(navigation_safety)

find_package(catkin REQUIRED COMPONENTS rospy std_msgs geometry_msgs nav_msgs)

catkin_python_setup()
catkin_package()

# ROS 出入口脚本与 launch 随切片 F（最小仿真安全链）一起安装；
# 在那之前本包只提供纯 Python 策略核心，保证 catkin 构建不引用不存在的文件。
