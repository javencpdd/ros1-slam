#!/usr/bin/env bash
# =============================================================================
# 统一运行环境入口（v9.1）：安装模式 / 开发模式二选一，不让每个脚本各写一套
#
#   source /opt/ros1-slam/docker/runtime_env.sh
#   ros1_runtime_env          # 幂等；重复调用只生效一次
#
# 判定：
#   NAV_INSTALL_PREFIX 非空 ⇒ 安装模式：只 source 该前缀，Gazebo 插件/模型/资源
#                              一律指向安装树；**不** source ws/devel、sim_ws/devel
#   否则                   ⇒ 开发模式：沿用 ws/devel + sim_ws/devel（旧口径不变）
#
# 身份校验不在这里做（入口 entrypoint 负责），本脚本只负责「按模式加载」。
# 安装模式下前置路径不存在会直接报错退出，不静默回退到 devel/源码。
# =============================================================================

ros1_runtime_env() {
    # ★ 成功之后才置 DONE：中途失败时调用方必须还能看到失败，不能第二次被静默短路
    [ -n "${_ROS1_RUNTIME_ENV_DONE:-}" ] && return 0

    # shellcheck disable=SC1091
    source /opt/ros/noetic/setup.bash

    # ---- 无头显示（2026-12-04）----
    # entrypoint 里的 export DISPLAY 只属于 PID 1；`docker exec` 起的 shell 没有，
    # 于是从 exec 里拉 gzserver 会因无显示导致 OGRE 初始化失败、gazebo_ros 的
    # spawn_sdf_model 等服务根本不注册（表现为 app_runner 等它超时）。
    # 判据是「容器内确实有 Xvfb 在 :99 上跑」，不是猜。
    if [ -z "${DISPLAY:-}" ] && [ -S /tmp/.X11-unix/X99 ]; then
        export DISPLAY=:99
    fi

    # ---- 模型库离线化（2026-12-04）----
    # gzserver 默认会去 models.gazebosim.org 拉模型库；无外网时这一步一直挂着，
    # 世界加载不完 ⇒ gazebo_ros 的 spawn_sdf_model 等服务根本不注册，表现为
    # app_runner 等 spawn 超时。模型资产由 GAZEBO_MODEL_PATH 提供，远端库关掉。
    # ★必须强制置空，不能用 ${VAR:-}：镜像/环境里已经有 models.gazebosim.org 的值，
    #   :- 只在未定义时生效，等于什么都没改（实测子进程里仍是外网地址）。
    export GAZEBO_MODEL_DATABASE_URI=""
    # gzserver 没有 GAZEBO_MASTER_URI 时会一直等 master（日志停在 "Waiting for master"，
    # 世界不加载、gazebo_ros 服务不注册）。exec 起的 shell 拿不到 entrypoint 的值，这里给默认。
    export GAZEBO_MASTER_URI="${GAZEBO_MASTER_URI:-http://127.0.0.1:11345}"


    if [ -n "${NAV_INSTALL_PREFIX:-}" ]; then
        local verifier="${NAV_VERIFY_INSTALL:-/usr/local/bin/verify_install.py}"
        [ -f "$verifier" ] || verifier="/opt/ros1-slam/docker/verify_install.py"
        if [ -f "$verifier" ]; then
            /usr/bin/python3 -B "$verifier" "${NAV_INSTALL_PREFIX}" || {
                echo "[runtime_env] 安装前缀未通过身份校验：${NAV_INSTALL_PREFIX}" >&2
                return 1
            }
        elif [ ! -f "${NAV_INSTALL_PREFIX}/setup.bash" ]; then
            echo "[runtime_env] 安装前缀缺少 setup.bash：${NAV_INSTALL_PREFIX}" >&2
            return 1
        fi
        # shellcheck disable=SC1091
        source "${NAV_INSTALL_PREFIX}/setup.bash"
        local prefix="${NAV_INSTALL_PREFIX}"
        export GAZEBO_PLUGIN_PATH="${prefix}/lib:/opt/ros/noetic/lib"
        export GAZEBO_MODEL_PATH="/usr/share/gazebo-11/models:${prefix}/share"
        export GAZEBO_RESOURCE_PATH="/usr/share/gazebo-11:${prefix}/share"
        if [ -d "${prefix}/lib/python3/dist-packages" ]; then
            case ":${PYTHONPATH:-}:" in
                *":${prefix}/lib/python3/dist-packages:"*) ;;
                *) export PYTHONPATH="${prefix}/lib/python3/dist-packages${PYTHONPATH:+:${PYTHONPATH}}" ;;
            esac
        fi
        export _ROS1_RUNTIME_ENV_DONE=1
        return 0
    fi

    # ---- 开发模式（旧口径，逐字保留）----
    # shellcheck disable=SC1091
    [ -f /opt/ros1-slam/ws/devel/setup.bash ] && source /opt/ros1-slam/ws/devel/setup.bash
    # shellcheck disable=SC1091
    [ -f /opt/ros1-slam/sim_ws/devel/setup.bash ] && source /opt/ros1-slam/sim_ws/devel/setup.bash
    export GAZEBO_PLUGIN_PATH=/opt/ros1-slam/sim_ws/devel/lib:/opt/ros1-slam/ws/devel/lib:/opt/ros/noetic/lib
    export GAZEBO_MODEL_PATH=/usr/share/gazebo-11/models:/opt/ros1-slam/sim_ws/src:/opt/ros1-slam/sim_ws/src/lite3_gazebo_sim/worlds
    export GAZEBO_RESOURCE_PATH=/usr/share/gazebo-11:/opt/ros1-slam/sim_ws/src
    export _ROS1_RUNTIME_ENV_DONE=1
    return 0
}
