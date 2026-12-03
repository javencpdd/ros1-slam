cmake_minimum_required(VERSION 3.0.2)
project(nav_platform)

find_package(catkin REQUIRED)

# 纯 Python 平台层：没有编译目标。
#
# ★2026-12-03（v9.1 `T-20261203-02`）改口径★ 原来只装 package.xml 与 cmake 配置、
# 让运行期回读源码树（旧注释的理由：节点入口用 devel wrapper，模块就地按源码
# 路径 import）。v9.1 要求 Platform 从目标源码独立构建安装、并在不含源码的环境
# 实载；旧口径装出来的 install 只有 package.xml，rospkg 解析到
# <install>/share/nav_platform 后取不到 framework/ 与 contracts/，节点起不来。
#
# 现在把运行树按包内原有相对布局装进 share/nav_platform。模块之间的相互定位已改成
# 「相对包根」的 parents[K] 写法：源码布局与安装布局共用同一套锚点，不再依赖仓根
# 目录形状。测试目录仍只按源码路径运行，不装。
catkin_package()

set(V8P_RUNTIME_DIRS
  framework
  composer
  registry
  orchestrator
  validator
  adapters
  boundary
  common
  contracts
  configs
  scenarios
  launch
  scripts)

install(DIRECTORY ${V8P_RUNTIME_DIRS}
        DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION}
        PATTERN "__pycache__" EXCLUDE
        PATTERN "*.pyc" EXCLUDE
        PATTERN "tests" EXCLUDE)

install(FILES regression_scenes.py README.md
        DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION})

# rosrun 认可执行位；入口 shim 与节点实现在源码里就是 755，安装按 PROGRAMS 保持。
file(GLOB V8P_SCRIPTS ${CMAKE_CURRENT_SOURCE_DIR}/scripts/*.py)
file(GLOB V8P_NODES ${CMAKE_CURRENT_SOURCE_DIR}/framework/nodes/*.py)
install(PROGRAMS ${V8P_SCRIPTS}
        DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION}/scripts)
install(PROGRAMS ${V8P_NODES}
        DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION}/framework/nodes)
