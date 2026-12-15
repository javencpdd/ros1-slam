# =============================================================================
# ros1-slam 隔离部署沙箱 —— Docker 开发环境
# （不写 # syntax= 指令：那会触发 BuildKit 联网拉 frontend，离线开发环境会卡住）
# -----------------------------------------------------------------------------
# 技术栈：ROS1 Noetic (Ubuntu 20.04 focal) + catkin_make + C++17 + Python3
# 用途：x86 仿真开发；不是 Lite3/M20 原生真机依赖闭包构建器。
# 工程标准真源：note/架构/工程标准.md；只接 x86_sim，拒绝 core/SLIM=1。
#
# 关键约定（不要改，改了编译/运行都会崩）：
#   1. 工作区绝对路径固定为 /opt/ros1-slam/ws
#      —— catkin 的 devel space 把绝对路径烧进了 setup.bash / .cmake 里，
#         编译路径和运行路径必须一致，否则 source devel 失效。
#   2. 用户与家目录固定为 ros1-slam:/home/ros1-slam
#      —— 项目内 scripts/env.sh、scripts/mapping/m_*.sh、.bashrc 里有大量
#         硬编码的 /home/ros1-slam/... 路径，靠家目录里的软链接接住。
#   3. livox_ros_driver2 的 CMakeLists 用 if(ROS_EDITION STREQUAL "ROS1") 分流，
#      必须传 -DROS_EDITION=ROS1，否则走 ROS2 分支必然编译失败。
#   4. Livox-SDK2 必须先安装到 /usr/local/lib/liblivox_lidar_sdk_static.a。
#
# 构建（构建上下文必须是仓库根目录）：
#   docker build -f docker/Dockerfile -t ros1-slam:noetic .
#   docker build -f docker/Dockerfile -t ros1-slam:noetic-sim --build-arg PROFILE=sim .
#
# ★ 基础镜像选择（2026-10-17 实测）：
#   宿主机直连 registry-1.docker.io → 000（超时，被墙）；走 daemon 代理能通但极慢，
#   `docker build` 会在 "load metadata" 阶段 DeadlineExceeded。
#   两条可行路径：
#     A. 零拉取（推荐，本机实测可用）：宿主机已有 fishros2/ros:noetic-desktop-full
#        —— arch=amd64，含 Gazebo 11.10.2 + 234 个 ros-noetic 包 + libpcl-dev /
#        libeigen3-dev / libtbb-dev / libyaml-cpp-dev / libapr1-dev / libboost-all-dev。
#        ★ 注意它缺 libgoogle-glog-dev —— 而 faster_lio 的 cmake/packages.cmake 里
#          find_package(Glog REQUIRED)，不装就编不过。本 Dockerfile 已装。
#        ★ 它还缺 xvfb / mesa-utils / libgl1-mesa-glx / libosmesa6 —— gzserver 无头
#          渲染必需，已在 PROFILE=sim 分支装。
#        ★ 它的 ENTRYPOINT 是 ["/bin/bash"]，直接 docker run <img> bash -lc '...' 会被
#          前置成 `bash bash -lc` 而报 cannot execute binary file —— 需 --entrypoint bash。
#     B. 官方镜像：ROS_BASE_IMAGE=ros + 走代理（HTTP_PROXY/HTTPS_PROXY build-arg），
#        拉取要耐心等（数分钟级）。
# =============================================================================

ARG ROS_BASE_IMAGE=ros
ARG ROS_BASE_TAG=noetic-ros-base-focal

# =============================================================================
# Stage 1 · deps —— 系统依赖 + ROS 依赖（这一层最重，命中缓存最快）
# =============================================================================
FROM ${ROS_BASE_IMAGE}:${ROS_BASE_TAG} AS deps

# Fail before apt/SDK/build work: every supported image includes simulation dependencies.
ARG PROFILE=sim
ARG SLIM=0
RUN set -eu; \
    case "${PROFILE}" in \
        sim|dev) ;; \
        core) echo "[build] PROFILE=core is retired; Lite3 uses the native target helper, not this x86_sim image" >&2; exit 2 ;; \
        *) echo "[build] unknown PROFILE: ${PROFILE}; use sim (dev is an alias)" >&2; exit 2 ;; \
    esac; \
    if [ "${SLIM}" != "0" ]; then \
        echo "[build] SLIM is retired; only SLIM=0 is accepted; package selection comes from profiles.json" >&2; exit 2; \
    fi

SHELL ["/bin/bash", "-o", "pipefail", "-c"]
ENV DEBIAN_FRONTEND=noninteractive \
    LANG=C.UTF-8 \
    LC_ALL=C.UTF-8 \
    PYTHONNOUSERSITE=1

# ---- 0. ROS apt 源与密钥修复（2026-10-17 实测必需，别删）----
# fishros2/ros 镜像自带的源在这台机器上全残：
#   · mirrors.tuna.tsinghua.edu.cn/ros{,2}/ubuntu  -> 403 Forbidden
#   · packages.ros.org                            -> 可达，但签名 key F42ED6FBAB17C654 已过期
#                                                  （EXPKEYSIG Open Robotics）
# 实测可用：USTC 的 ros 镜像（HTTP 200）+ keyserver.ubuntu.com:80 能刷新该 key（续到 2030-06-01）。
# 为什么非要修：镜像里缺 ros-noetic-move-base-flex / teb-local-planner / costmap-2d /
#              nav-core / move-base / global-planner / base-local-planner / map-server，
#              而 mbf_costmap_nav 是 Stage B 导航的必需件 —— 不修源就装不上，Stage B 直接跑不了。
# 官方 ros: 基础镜像自带 packages.ros.org/ros/ubuntu（本机可达、key 正常），此步自动跳过。
RUN set -eux; \
    # ★2026-12-15（T-20261214-07）★ 官方 ros: base 的 Ubuntu archive/security 源在本机直连慢、
    # 经代理下载 28 分钟后偶发 502（实测）。国内 USTC 源直连 HTTP 200。仅替换主机名，发行版与路径不变。
    if [ -f /etc/apt/sources.list ]; then \
        sed -i -e 's|http://archive.ubuntu.com/ubuntu|https://mirrors.ustc.edu.cn/ubuntu|g' \
               -e 's|http://security.ubuntu.com/ubuntu|https://mirrors.ustc.edu.cn/ubuntu|g' \
               /etc/apt/sources.list; \
        echo "[fix] Ubuntu archive 源已切到 USTC（官方 base 直连慢/代理 502）"; \
    fi; \
    if [ -f /etc/apt/sources.list.d/ros-fish.list ]; then \
        printf '%s\n' "deb [arch=$(dpkg --print-architecture)] https://mirrors.ustc.edu.cn/ros/ubuntu/ focal main" \
            > /etc/apt/sources.list.d/ros-fish.list; \
        echo "[fix] ROS apt 源已切到 USTC（原 tuna 403 / packages.ros.org key 过期）"; \
    fi; \
    apt-key adv --keyserver hkp://keyserver.ubuntu.com:80 --recv-keys F42ED6FBAB17C654 \
        || echo "[warn] OSRF key 刷新失败；若 apt 报 EXPKEYSIG，见 docker/README.md 6.2"

# ---- 0.5 依赖缓存挂载点提示 ----
# 下面 apt-get 走 USTC 国内源（实测 0.2~0.3s），不需要、也不要配 HTTP_PROXY：
# ★ 构建容器里的 127.0.0.1 是容器自己的 loopback，把宿主机代理
#   http://127.0.0.1:7897 传进来只会得到 Connection refused（实测踩过）。

# ---- 0.8 构建期代理自检（2026-10-17 踩坑后加，能省你半小时）----
# 坑：把宿主机代理 http://127.0.0.1:<port> 传进 docker build ——
#     构建容器里的 127.0.0.1 是**容器自己的回环**，那个端口没人监听
#     ⇒ apt 全部 Connection refused ⇒ 满屏 "Unable to locate package"，
#       看起来像"镜像/源坏了"，其实是代理指错了地方。
# 结论：国内源（USTC）直连 0.2~0.3s，默认不要配代理。
#       真要用代理（比如换回官方 ros: 基础镜像走 archive.ubuntu.com），
#       必须填**宿主机局域网 IP**，或给 build 加 network: host。
RUN set -eu; \
    for v in HTTP_PROXY HTTPS_PROXY http_proxy https_proxy; do \
        val="${!v:-}"; \
        case "$val" in \
            127.0.0.1:*|localhost:*) \
                echo "[proxy][FATAL] ${v}=${val} 指向本机回环——构建容器内该端口不存在。"; \
                echo "[proxy][FATAL] apt 会全部 Connection refused。请置空（国内源直连），"; \
                echo "[proxy][FATAL] 或改用宿主机局域网 IP，或 build 加 --network=host。"; \
                exit 1;; \
            "") ;; \
            *) echo "[proxy] ${v}=${val}";; \
        esac; \
    done; \
    echo "[proxy] 未配置构建期代理 —— 国内源直连"

# ---- 1. 系统级构建/运行依赖 ----
# libpcl-dev        : faster_lio / livox_ros_driver2 / pcd2grid / ndt_omp 都要 PCL>=1.8
# libeigen3-dev     : faster_lio(Sophus/IKFoM) / fast_gicp / kindr
# libgoogle-glog-dev: faster_lio cmake/packages.cmake 里 find_package(Glog REQUIRED)
# libyaml-cpp-dev   : faster_lio find_package(yaml-cpp REQUIRED)
# libtbb-dev        : faster_lio 并行稀疏体素（ivox）需要 TBB
# libapr1-dev       : livox_ros_driver2 pkg_check_modules(APR apr-1)
# libpcap-dev       : 00_drivers/lslidar_driver 的 include/lslidar_driver/input.h 要 pcap.h
#                     （2026-10-17 实测：漏了它，编译推进到 lslidar_driver 才报出来）
# libnlopt-dev      : 30_3rd SCAN 规划器 bspline_opt 需要 NLopt
# libboost-all-dev  : livox_ros_driver2 find_package(Boost COMPONENTS system thread chrono)
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential cmake pkg-config ninja-build \
        git ca-certificates wget curl \
        libpcl-dev libeigen3-dev libgoogle-glog-dev libyaml-cpp-dev \
        libtbb-dev libapr1-dev libpcap-dev libboost-all-dev \
        libnlopt-dev libnlopt-cxx-dev libomp-dev \
        libgtest-dev \
        python3-pip python3-dev python3-setuptools python3-wheel \
        python3-numpy python3-yaml python3-scipy python3-opencv \
        tmux screen nano vim-tiny less procps psmisc \
        net-tools iputils-ping iproute2 dnsutils lsof \
        acl \
    && rm -rf /var/lib/apt/lists/*

# ★ `acl`（getfacl／setfacl）为什么在依赖面里（2026-10-17 x86 侧实测）：
#   门禁串成员 VAR＝scripts/verify/v_evidence_reachability.sh 要用 getfacl 判 effective 权限，
#   缺它时该件直接 `[前置缺失] getfacl 不可用 ⇒ 无法判 effective` 报 **rc=9**，
#   异机批末串因此少一件。补装后同一调用式现跑＝`VAR VERDICT: PASS=8 FAIL=0`／rc=0。
#   （Lite3 侧本来就有 acl——JetPack 桌面基线带的；本机基座 fishros2/ros 没带。）

# ---- 1.2 ROS Noetic 依赖（按 ws/src 各包 package.xml 反推）----
# ★2026-11-18：本段加了 teleop-twist-keyboard（键盘遥控）。原先容器里没有，
#   交互调试只能靠 rostopic pub 手发速度；加上后可直接 rosrun 该包。
#   ★注意：不要在下面的续行里写 # 注释——shell 会把它当行内注释，
#   把该行之后的参数一并吞掉（包就静默装不上）。★
RUN apt-get update && apt-get install -y --no-install-recommends \
        ros-${ROS_DISTRO}-catkin \
        ros-${ROS_DISTRO}-roscpp ros-${ROS_DISTRO}-rospy ros-${ROS_DISTRO}-rostest \
        ros-${ROS_DISTRO}-std-msgs ros-${ROS_DISTRO}-sensor-msgs \
        ros-${ROS_DISTRO}-geometry-msgs ros-${ROS_DISTRO}-nav-msgs \
        ros-${ROS_DISTRO}-visualization-msgs ros-${ROS_DISTRO}-std-srvs \
        ros-${ROS_DISTRO}-tf ros-${ROS_DISTRO}-tf2 ros-${ROS_DISTRO}-tf2-ros \
        ros-${ROS_DISTRO}-eigen-conversions \
        ros-${ROS_DISTRO}-pcl-ros ros-${ROS_DISTRO}-pcl-conversions \
        ros-${ROS_DISTRO}-rosbag ros-${ROS_DISTRO}-roslaunch \
        ros-${ROS_DISTRO}-robot-state-publisher ros-${ROS_DISTRO}-joint-state-publisher \
        ros-${ROS_DISTRO}-xacro \
        ros-${ROS_DISTRO}-teleop-twist-keyboard \
        ros-${ROS_DISTRO}-costmap-2d ros-${ROS_DISTRO}-nav-core \
        ros-${ROS_DISTRO}-global-planner ros-${ROS_DISTRO}-base-local-planner \
        ros-${ROS_DISTRO}-move-base ros-${ROS_DISTRO}-move-base-flex \
        ros-${ROS_DISTRO}-teb-local-planner \
        ros-${ROS_DISTRO}-dwa-local-planner \
        ros-${ROS_DISTRO}-mpc-local-planner \
        ros-${ROS_DISTRO}-spatio-temporal-voxel-layer \
        ros-${ROS_DISTRO}-sob-layer \
        ros-${ROS_DISTRO}-smach ros-${ROS_DISTRO}-smach-ros \
        ros-${ROS_DISTRO}-map-server \
        ros-${ROS_DISTRO}-grid-map \
    && rm -rf /var/lib/apt/lists/*

# ★ grid-map 为什么补装（R563／批219，真人裁10 预授权「判可装即走」）：
#   容器内实测 grid_map_core / grid_map_ros / grid_map_msgs 三件全缺，
#   而原 40_navigation/lite3_navigation/package.xml（2026-12-05 R3-06F 已随 2D 栈退役）里那三条 exec_depend 声明一直在
#   （代码零使用）⇒ 声明与实装不一致，属"依赖声明类"补装。
#   可装性已判：ros-noetic-grid-map 候选 1.6.4-1focal（USTC 源 focal/main）。
#   注意：R59 §8.1 那句「grid_map_msgs 全族在装可导入」是 tegra194 真机读数、不是本镜像。\

# ★ 上面三枚（dwa / spatio-temporal-voxel-layer / sob-layer）为什么不能省（2026-10-17 x86 侧实测）：
#   它们由**本项目自己的 costmap 配置**点名，却不在任何 package.xml 里声明 ⇒
#   没有任何工具（rosdep / catkin / 本 Dockerfile 的反推清单）能替你发现它们。
#   原真身：40_navigation/lite3_navigation/config/{global,local}_costmap_params.yaml 的 plugins 行（现存于 git 历史）
#         {name: stvl_obstacle_layer, type: "spatio_temporal_voxel_layer/SpatioTemporalVoxelLayer"}
#         {name: sob_layer,  type: "sob_layer::SobLayer"}
#         与 mbf_navigation.yaml 的 controllers: [{name: DWAPlannerROS, ...}]
#   缺装时的症状不是"少一层障碍"，而是**整条导航链起不来**：
#     terminate called after throwing an instance of 'pluginlib::LibraryLoadException'
#       what(): the class spatio_temporal_voxel_layer/SpatioTemporalVoxelLayer with base class
#               type costmap_2d::Layer does not exist. Declared types are costmap_2d::{Inflation,
#               Obstacle,Static,Voxel}Layer
#     [move_base_flex-9] process has died [exit code -6]
#   ⇒ mbf_costmap_nav 直接 abort，合成动作 /move_base_flex/move_base 的 goal 面根本不 advertise，
#     异机侧照 Lite3 在册式子写的 goal 客户端会 `wait_for_server` 超时——**看起来像"异机接口差"，
#     实际是缺包**。★修法是补装依赖，不是去改那两份 costmap 配置（costmap_common.yaml 属红线件）。

# ---- 1.3 x86_sim 必需：仿真域（Gazebo 11）；sim/dev 均安装 ----
# ★ 仿真能不能跑，关键就在这一层。三个不能省的点：
#   ① m1/m2_gazebo.launch 里 headless="false"（不传 gzserver -r）⇒ gzserver 会初始化
#      Ogre 渲染引擎，容器内无 X、无 GPU 时必须靠 Mesa 软件渲染 + Xvfb，否则直接
#      "Unable to open display" / GL context 创建失败。
#   ② 世界件用了 model://sun 与 model://ground_plane ⇒ 必须有本地模型库
#      （gazebo11-common 提供 /usr/share/gazebo-11/models），否则 Gazebo 会去联网
#      拉 model database，离线环境必挂。
#   ③ 本项目的雷达是 <sensor type="ray">（CPU 光线投射），不是 gpu_ray
#      ⇒ 仿真本身不需要 NVIDIA GPU / --gpus，纯 CPU + 软件渲染即可。
RUN set -e; \
        apt-get update && apt-get install -y --no-install-recommends \
            gazebo11 libgazebo11-dev gazebo11-common \
            ros-${ROS_DISTRO}-gazebo-ros-pkgs ros-${ROS_DISTRO}-gazebo-ros-control \
            ros-${ROS_DISTRO}-gazebo-plugins ros-${ROS_DISTRO}-gazebo-msgs \
            ros-${ROS_DISTRO}-gazebo-ros \
            libgl1-mesa-glx libgl1-mesa-dri libglu1-mesa libosmesa6 mesa-utils \
            xvfb xauth x11vnc \
            ros-${ROS_DISTRO}-rosbridge-suite \
        && rm -rf /var/lib/apt/lists/*

# Gazebo 资源/模型/插件搜索路径（离线跑仿真的前提：模型只能从本地来）
# ★ 2026-11-16 修：GAZEBO_PLUGIN_PATH 原为 ws/devel/lib 优先。2026-12-15 起仿真源码唯一权威路径
#   为 /opt/ros1-slam/subprojects/simulation/ws（历史别名已退役）；仿真插件编在该工作区
#   devel/lib，而 ws/devel/lib 里可能残留分仓前旧 liblivox_laser_simulation.so；
#   两份符号集相同、源码同一份，差别只在编译期烧进 .so 的 __FILE__ ⇒ 旧件的 CSV 路径
#   （旧 ws/src/95_simulation）已不存在 ⇒ 插件读 CSV 失败即 return，/livox/lidar 静默零数据。
#   （compose 的 sim/sim-viz 不吃镜像 ENV，走 sim.sh/viz.sh 同名变量；三处必须一致。）
ENV GAZEBO_MODEL_PATH=/usr/share/gazebo-11/models:/opt/ros1-slam/subprojects/simulation/ws/src:/opt/ros1-slam/subprojects/simulation/ws/src/gazebo_sim/worlds \
    GAZEBO_RESOURCE_PATH=/usr/share/gazebo-11:/opt/ros1-slam/subprojects/simulation/ws/src \
    GAZEBO_PLUGIN_PATH=/opt/ros1-slam/subprojects/simulation/ws/devel/lib:/opt/ros1-slam/ws/devel/lib:/opt/ros/noetic/lib \
    LIBGL_ALWAYS_SOFTWARE=1 \
    USE_XVFB=0

# ---- 1.4 可选：rviz 可视化 —— WITH_RVIZ=1 时安装 ----
ARG WITH_RVIZ=0
RUN if [ "${WITH_RVIZ}" = "1" ]; then \
        apt-get update && apt-get install -y --no-install-recommends \
            ros-${ROS_DISTRO}-rviz ros-${ROS_DISTRO}-rqt ros-${ROS_DISTRO}-rqt-graph \
            ros-${ROS_DISTRO}-rqt-tf-tree ros-${ROS_DISTRO}-rqt-plot \
        && rm -rf /var/lib/apt/lists/* ; \
    fi

# ---- 1.5 rosdep 初始化（便于后续按需装包）----
RUN rosdep init || true && rosdep update || true

# ---- 1.6 T1 环境锚对齐（异机基线）----
# 目标串真身＝Lite3 侧在册值（随导出包到达的 deps/versions.tsv，契约＝av 稿 §2.4）。
# 放在 deps 层最末：前面的 apt 层全部保住缓存，只有本层之后的阶段重跑。
#
# ① 点版本串：/etc/os-release 的 PRETTY_NAME 由 base-files 这一个包生成。基座停在
#    20.04.4，focal-updates 的 base-files 11ubuntu5.8 写出来就是 "Ubuntu 20.04.6 LTS"
#    ＝在册值。★只 --only-upgrade 它一个，不跑 dist-upgrade —— 后者会让整片 ROS
#    依赖面跟着漂移，基线反而更不可控。
# ② numpy／scipy 两串：在册值是「版本＋路径」两道闸（1.19.4 与 1.5.3 都要落在
#    /usr/local/lib/python3.8/dist-packages/…/__init__.py）。apt 面那一对
#    （python3-numpy 1.17.4／python3-scipy 1.3.3）在 /usr/lib/python3/dist-packages，
#    ★不卸载也不升级，让 /usr/local 在 sys.path 上自然遮蔽它。
#    已实测：装上之后 cv2 4.2.0 / rospy / cv_bridge 全部仍可 import。
# ③ gazebo11 那串 ★装不出来，本件不假装对齐：在册值 11.11.0-1~focal 在
#    OSRF ubuntu-stable 与 USTC ros 镜像的 pool 里都已不存在，focal 只有 11.15.1
#    （同目录另有 11.9.0，那是 buster 包，跨发行版不可用）。★不为此从源码编 Gazebo，
#    差值如实登记回报。
ARG PIP_INDEX_URL=https://mirrors.aliyun.com/pypi/simple
RUN apt-get update \
    && apt-get install -y --only-upgrade base-files \
    && rm -rf /var/lib/apt/lists/* \
    && pip3 install --no-cache-dir -i "${PIP_INDEX_URL}" "numpy==1.19.4" "scipy==1.5.3" \
    && python3 -c 'import numpy, scipy; print("[T1] numpy", numpy.__version__, numpy.__file__); print("[T1] scipy", scipy.__version__, scipy.__file__)' \
    && grep PRETTY_NAME /etc/os-release

# ---- 构建工具版本（2026-12-04，deps 段：builder 与 runtime 都继承）----
# 目标构建器用 pip 装公共 Python 包；setuptools<61 不认 [project] 元数据，会产出
# UNKNOWN-0.0.0 空壳（模块一个都没有）。这里把版本钉进镜像层，避免"每次手工补装"。
# 索引走国内源，超时重试；装不上就构建失败，不带病出镜像。
ARG SETUPTOOLS_VERSION=69.5.1
RUN pip3 install --no-cache-dir --retries 3 --timeout 60 -i "${PIP_INDEX_URL}" \
        "setuptools==${SETUPTOOLS_VERSION}" \
    && python3 -c "import setuptools,sys; v=tuple(int(x) for x in setuptools.__version__.split('.')[:2]); sys.exit(0 if v>=(61,0) else 1)"

# =============================================================================
# Stage 2 · livox-sdk —— 编译 Livox-SDK2（第三方源码，原样编译不改）
# =============================================================================
FROM deps AS livox-sdk
ARG JOBS=4
COPY opt/3rdparty/Livox_SDK2 /opt/src/Livox_SDK2
RUN mkdir -p /opt/src/Livox_SDK2/build \
    && cd /opt/src/Livox_SDK2/build \
    && cmake .. -DCMAKE_BUILD_TYPE=Release \
    && make -j"${JOBS}" \
    && make install \
    && ldconfig \
    && rm -rf /opt/src/Livox_SDK2/build
# ★ 硬校验：livox_ros_driver2 的 find_library 会在 /usr/local/lib 找这个静态库
RUN test -f /usr/local/lib/liblivox_lidar_sdk_static.a \
    && echo "[OK] liblivox_lidar_sdk_static.a installed" \
    || { echo "[FAIL] Livox-SDK2 静态库缺失，检查 opt/3rdparty/Livox_SDK2 是否完整"; exit 1; }

# =============================================================================
# Stage 2b · BT.CPP 3.8.8 —— Nav2 式编排层的运行时依赖
#   在镜像内编译，真机不再依赖宿主挂载的 /opt/ros1-slam/opt/btcpp_v3。
#   SHA256 与 scripts/ops/bootstrap_bt_demo.sh 同一枚 pin；构建需要网络。
# =============================================================================
FROM livox-sdk AS btcpp
ARG BTCPP_TAG=3.8.8
ARG BTCPP_SHA=7b87e4819f0c482639c30fa6a6f06ab4c83c10e3362032cfc3beff4d827205af
ARG JOBS=4
RUN set -eux; \
    cd /tmp; \
    curl -L --fail --retry 3 -o btcpp.tar.gz \
      "https://gh-proxy.com/https://github.com/BehaviorTree/BehaviorTree.CPP/archive/refs/tags/${BTCPP_TAG}.tar.gz"; \
    echo "${BTCPP_SHA}  btcpp.tar.gz" | sha256sum -c -; \
    tar xzf btcpp.tar.gz; \
    cd "BehaviorTree.CPP-${BTCPP_TAG}"; \
    cmake -S . -B build -DCMAKE_BUILD_TYPE=Release \
      -DCMAKE_INSTALL_PREFIX=/opt/btcpp_v3 \
      -DBUILD_EXAMPLES=OFF -DBUILD_UNIT_TESTS=OFF -DBUILD_TOOLS=OFF \
      -DBUILD_MANUAL_SELECTOR=OFF; \
    cmake --build build -j"${JOBS}"; \
    cmake --install build; \
    rm -rf /tmp/btcpp.tar.gz "/tmp/BehaviorTree.CPP-${BTCPP_TAG}"

# =============================================================================
# Stage 3 · builder —— 编译 catkin 工作区
# =============================================================================
FROM btcpp AS builder
# The shared target helper owns closure, the source view and all cache identity.
ARG JOBS=4
ENV WS_ROOT=/opt/ros1-slam \
    WS_DIR=/opt/ros1-slam/ws \
    JOBS=${JOBS} \
    CPATH=/opt/ros/noetic/include \
    ROS1_SLAM_EXTERNAL_ROOTS=/opt/ros1-slam/thirdparty/navigation

# ★ 为什么加 CPATH（2026-10-17 实测，别删）：
#   gazebo_sim/CMakeLists.txt 只写了 find_package(gazebo REQUIRED) 和
#   include_directories(${GAZEBO_INCLUDE_DIRS} ${catkin_INCLUDE_DIRS})，
#   没有把 tf 声明成 catkin 组件 ⇒ /opt/ros/noetic/include 不在编译路径上
#   ⇒ src/planar_drive.cpp:14 #include <tf/transform_broadcaster.h> 直接
#     fatal error: No such file or directory（头文件明明装在 /opt/ros/noetic/include/tf/ 下）。
#   这里用 CPATH 补上 ROS 总包含目录，**不改项目源码**：
#     · 项目有隔离纪律与门禁（第三方包"一字不改"、判据载体不可擅动），
#       动 CMakeLists 属于改被测件，可能触发代际/验收问题；
#     · 编译子 shell 固定 CPATH 为 Noetic include；runtime 常驻环境不继承，
#       runtime 重编译仍经同一 wrapper 显式设置。
#   "正规"修法（需要你权衡后再动）：
#     gazebo_sim/CMakeLists.txt 里把 find_package(catkin REQUIRED COMPONENTS tf ...)
#     补上，并把 tf 加进 package.xml 的 build_depend。

# 只拷源码空间：build/ devel/ 由本阶段生成
# R4-07I-5：主仓 ws/src 已物理清空，源码只来自 navigation 与仿真分仓。
COPY navigation ${WS_ROOT}/navigation
# ★2026-12-15（T-20261214-07）★ 当前仓布局：livox_laser_simulation/scan_mode 是相对软链
#   → data/third_party_profiles；镜像不拷 data 时 install 后处理报 broken external symlinks。
#   只拷该数据子目录（PCD/地图等运行数据仍不入镜像）。
COPY data/third_party_profiles ${WS_ROOT}/data/third_party_profiles

# ★2026-12-14（T-20261214-06）：第三方树已迁出构建上下文，经 named context `thirdparty`
#   带入同构根 /opt/ros1-slam/thirdparty/navigation。构建必须传
#   --build-context thirdparty=/home/jack/ros1-slam-archive/third_party；缺该参数本层直接失败。
#   不要加 `# syntax=` 行（见本文件头部 2026-11-xx 注记：会触发联网拉 frontend）。
COPY --from=thirdparty navigation ${WS_ROOT}/thirdparty/navigation

# ★2026-11-18：仿真侧源码也要进镜像★
#   target_workspace.py:430 把 subprojects/simulation/ws/src 作为**默认额外源**
#   （x86_sim 的 roots 里有 gazebo_sim，源码在权威路径 subprojects/simulation/ws）。
#   宿主机上有这个目录所以构建通；镜像里原先没 COPY ⇒ 报
#   `target root missing/ignored: gazebo_sim`、builder 阶段 exit 2。
#   ★这个失败长期被镜像层缓存掩盖：只有改到 apt 层、迫使后续层重跑时才暴露。★
COPY subprojects/simulation/ws/src ${WS_ROOT}/subprojects/simulation/ws/src

# Keep source immutable. The helper selects ROS1 metadata inside its generated view.
COPY scripts/build ${WS_ROOT}/scripts/build
COPY tooling/build ${WS_ROOT}/tooling/build
COPY docker/build.sh docker/catkin_build.sh ${WS_ROOT}/docker/
COPY docker/catkin_build.sh /usr/local/bin/catkin_build.sh
RUN chmod 0755 /usr/local/bin/catkin_build.sh \
    && /usr/local/bin/catkin_build.sh

# 编译产物自检：仿真关键件必须齐
RUN bash -lc 'source /opt/ros/${ROS_DISTRO}/setup.bash \
    && source ${WS_DIR}/devel/setup.bash \
    && for p in livox_ros_driver2 livox_laser_simulation gazebo_sim faster_lio faster_lio_adapter drivers bringup; do \
         rospack find "$p" >/dev/null 2>&1 && echo "[OK]   $p" || { echo "[MISS] $p（仿真关键件，必须修）" >&2; exit 1; }; \
       done \
    && ls -1 ${WS_DIR}/devel/lib/liblite3_planar_drive.so \
    && ls -1 ${WS_DIR}/devel/lib/liblivox_laser_simulation.so \
    && ls -1 ${WS_DIR}/devel/lib/livox_ros_driver2/livox_ros_driver2_node'

# =============================================================================
# Stage 4 · runtime —— 最终运行镜像
# 注意：这里 FROM livox-sdk 而不是 FROM deps —— 否则 --build-arg PROFILE=sim
#       装的 gazebo 包与 WITH_RVIZ=1 装的 rviz 只存在于 deps 层，runtime 层会丢。
# =============================================================================
FROM btcpp AS runtime

# ★ 变量名必须避开 UID/GID —— bash 启动时会把 UID/EUID 强制写成只读内置变量，
#   传 ARG UID=1000 在 RUN 里 ${UID} 恒等于 0，chown 会全部落到 root 上。
ARG HOST_UID=1000
ARG HOST_GID=1000
ARG USERNAME=ros1-slam

ENV WS_ROOT=/opt/ros1-slam \
    WS_DIR=/opt/ros1-slam/ws \
    ROS_HOME=/opt/ros1-slam/.ros \
    ROS_LOG_DIR=/opt/ros1-slam/logs \
    ROS1_MASTER_URI=http://127.0.0.1:11311 \
    ROS1_SLAM_EXTERNAL_ROOTS=/opt/ros1-slam/thirdparty/navigation \
    PYTHONNOUSERSITE=1 \
    TERM=xterm-256color

# ---- 4.1 接住编译产物（Livox SDK 已在 /usr/local，随 livox-sdk 层继承）----
COPY --from=builder ${WS_DIR} ${WS_DIR}
COPY --from=builder ${WS_ROOT}/navigation ${WS_ROOT}/navigation
COPY --from=builder ${WS_ROOT}/data ${WS_ROOT}/data
COPY --from=builder ${WS_ROOT}/subprojects ${WS_ROOT}/subprojects
COPY --from=thirdparty navigation ${WS_ROOT}/thirdparty/navigation
# Preserve the same helper/configuration in a pure image, without Compose bind mounts.
COPY scripts/build ${WS_ROOT}/scripts/build
COPY tooling/build ${WS_ROOT}/tooling/build
COPY docker/build.sh docker/catkin_build.sh ${WS_ROOT}/docker/
COPY docker/catkin_build.sh /usr/local/bin/catkin_build.sh
RUN chmod 0755 /usr/local/bin/catkin_build.sh
RUN ldconfig

# ---- 4.2 建用户 + 家目录软链接（接住项目里的 /home/ros1-slam/... 硬编码）----
RUN groupadd -g "${HOST_GID}" -o "${USERNAME}" 2>/dev/null || true \
    && useradd -m -u "${HOST_UID}" -g "${HOST_GID}" -o -s /bin/bash "${USERNAME}" 2>/dev/null || true \
    && mkdir -p "${WS_ROOT}/logs" "${WS_ROOT}/.ros" "${WS_ROOT}/data/maps" "${WS_ROOT}/data/waypoints" \
    && for d in ws scripts docker data note opt; do \
         ln -sfn "${WS_ROOT}/${d}" "/home/${USERNAME}/${d}"; \
       done \
    && ln -sfn "${WS_ROOT}/logs" "/home/${USERNAME}/logs" \
    && chown -R "${HOST_UID}:${HOST_GID}" "${WS_ROOT}" "/home/${USERNAME}"

# ---- 4.3 入口 ----
COPY docker/entrypoint.sh /usr/local/bin/entrypoint.sh
COPY docker/profile.d-ros1-runtime.sh /etc/profile.d/ros1-runtime.sh
COPY docker/verify_install.py /usr/local/bin/verify_install.py
COPY docker/env.sh        /usr/local/bin/ros1_env.sh
RUN chmod 0755 /usr/local/bin/entrypoint.sh /usr/local/bin/ros1_env.sh /usr/local/bin/verify_install.py

WORKDIR ${WS_ROOT}
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["bash", "-lc", "sleep infinity"]

# 常用端口说明（docker run 时 -p 暴露）：
#   11311/11312/11313 : ROS Master（本项目默认 11312）
#   11345             : Gazebo master
#   56301/56401  UDP  : Livox Mid-360 点云/IMU 上行
