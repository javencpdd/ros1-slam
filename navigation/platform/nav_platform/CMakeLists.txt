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
#
# ★2026-12-03（G0，T-20261203-02 接续）★ 引入正式 Python 包：src/nav_platform 由
# setuptools 经 catkin_python_setup() 装进 lib/python3/dist-packages，模块以
# `import nav_platform.<组>.<模块>` 消费。下面 share 规则是迁移期兼容：尚未迁入
# src/ 的扁平模块仍按原布局安装，迁完一组删一组，最终只留正式包与资源。
catkin_package()

# ★2026-12-03（G2）实测★ catkin_python_setup() 走 `setup.py install --install-layout=deb`，
# 该参数在 setuptools>=60 已被移除；而本仓公共包（pyproject/PEP 621）又要求 >=61，
# 两者在同一解释器里互斥。因此正式包改用显式目录安装：产物仍是标准
# lib/python3/dist-packages/nav_platform/，模块以绝对包导入消费，不依赖 sys.path 拼接。
install(DIRECTORY src/nav_platform
        DESTINATION ${CATKIN_GLOBAL_PYTHON_DESTINATION}
        PATTERN "__pycache__" EXCLUDE
        PATTERN "*.pyc" EXCLUDE
        PATTERN "test_*.py" EXCLUDE
        PATTERN "tests" EXCLUDE)

set(NAV_RUNTIME_DIRS
  framework
  composer
  registry
  orchestrator
  validator
  adapters
  common
  contracts
  launch
  scripts
  delivery
  probe_mode3)

option(NAV_BUILD_SIMULATION "Build simulation adapters" ON)
if(NAV_BUILD_SIMULATION)
  install(DIRECTORY configs/ DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION}/configs
          PATTERN "robot" EXCLUDE)
  list(APPEND NAV_RUNTIME_DIRS scenarios)
  install(FILES regression_scenes.py DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION})
else()
  list(APPEND NAV_RUNTIME_DIRS configs)
endif()

install(DIRECTORY ${NAV_RUNTIME_DIRS}
        DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION}
        REGEX "/(registry/data|framework/fixtures)/manifests/manifest_[^/]+[.]json$" EXCLUDE
        PATTERN "local_native*.yaml" EXCLUDE
        PATTERN "local_native_graph_smoke.py" EXCLUDE
        PATTERN "__pycache__" EXCLUDE
        PATTERN "*.pyc" EXCLUDE
        PATTERN "tests" EXCLUDE
        PATTERN "test_*.py" EXCLUDE)

# Source aliases point across packages. Resolve them before installation so the
# old readers can open regular files without a source tree in the runtime image.
foreach(manifest_dir registry/data/manifests framework/fixtures/manifests)
  file(GLOB old_manifests CONFIGURE_DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/${manifest_dir}/manifest_*.json")
  foreach(alias IN LISTS old_manifests)
    get_filename_component(declaration "${alias}" REALPATH)
    get_filename_component(legacy_name "${alias}" NAME)
    install(FILES "${declaration}" DESTINATION "${CATKIN_PACKAGE_SHARE_DESTINATION}/${manifest_dir}"
            RENAME "${legacy_name}")
  endforeach()
endforeach()

install(FILES README.md
        DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION})

# rosrun 认可执行位；入口 shim 与节点实现在源码里就是 755，安装按 PROGRAMS 保持。
file(GLOB NAV_SCRIPTS CONFIGURE_DEPENDS ${CMAKE_CURRENT_SOURCE_DIR}/scripts/*.py)
file(GLOB NAV_NODES CONFIGURE_DEPENDS ${CMAKE_CURRENT_SOURCE_DIR}/framework/nodes/*.py)
install(PROGRAMS ${NAV_SCRIPTS}
        DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION}/scripts)
install(PROGRAMS ${NAV_NODES}
        DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION}/framework/nodes)

# Retired fixtures remain available for source-only historical regressions.
install(CODE "
  execute_process(COMMAND \"${PYTHON_EXECUTABLE}\" -B
    \"${CMAKE_CURRENT_SOURCE_DIR}/cmake/gazebo_fixtures.py\"
    \"\$ENV{DESTDIR}\${CMAKE_INSTALL_PREFIX}/${CATKIN_PACKAGE_SHARE_DESTINATION}\"
    \"${NAV_BUILD_SIMULATION}\"
    RESULT_VARIABLE result)
  if(NOT result EQUAL 0)
    message(FATAL_ERROR \"Could not filter retired or out-of-domain declarations\")
  endif()
")
