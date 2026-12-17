#!/usr/bin/env bash
# =============================================================================
# 统一运行环境入口（v9.1）：安装模式 / 开发模式二选一，不让每个脚本各写一套
#
#   source /opt/ros1-slam/docker/runtime_env.sh
#   ros1_runtime_env          # 幂等；重复调用只生效一次
#
# 判定：
#   NAV_INSTALL_PREFIX 非空 ⇒ 安装模式：只 source 该前缀，Gazebo 插件/模型/资源
#                              一律指向安装树；**不** source ws/devel、subprojects/simulation/ws/devel
#   否则                   ⇒ 开发模式：沿用 ws/devel + subprojects/simulation/ws/devel（权威路径）
#
# 身份校验不在这里做（入口 entrypoint 负责），本脚本只负责「按模式加载」。
# 安装模式下前置路径不存在会直接报错退出，不静默回退到 devel/源码。
# =============================================================================


# =============================================================================
# 顶层默认（source 即生效，不依赖 ros1_runtime_env 是否执行过）
# =============================================================================
# gazebo 自带的 /usr/share/gazebo/setup.sh 会无条件 export
# GAZEBO_MODEL_DATABASE_URI=http://models.gazebosim.org ；无外网时 gzserver 会一直挂着
# 等这个库，世界加载不完 ⇒ gazebo_ros 的 spawn_sdf_model 等服务根本不注册。
# 所以必须在 source 之后**再压一次**（且不能用 ${VAR:-}，那只在未定义时生效）。
export GAZEBO_MODEL_DATABASE_URI=""

# entrypoint 的 export DISPLAY 只属于 PID 1；exec 起的 shell 没有，从 exec 拉 gzserver
# 会因无显示导致 OGRE 初始化失败。判据是容器内确有 Xvfb 在 :99。
if [ -z "${DISPLAY:-}" ] && [ -S /tmp/.X11-unix/X99 ]; then
    export DISPLAY=:99
fi

# gzserver 没有 GAZEBO_MASTER_URI 时会一直等 master（世界不加载）。
export GAZEBO_MASTER_URI="${GAZEBO_MASTER_URI:-http://127.0.0.1:11345}"

ros1_runtime_env() {
    # ★ 成功之后才置 DONE：中途失败时调用方必须还能看到失败，不能第二次被静默短路
    [ -n "${_ROS1_RUNTIME_ENV_DONE:-}" ] && return 0

    # shellcheck disable=SC1091
    source /opt/ros/noetic/setup.bash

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
        # 场景模型（如 nist_stairs_120_s020x170）在 data/maps/worlds 下，不在包里；
        # 漏掉这段世界就去找外网模型库（离线必挂），所以一并放上模型搜索面。
        export GAZEBO_MODEL_PATH="/usr/share/gazebo-11/models:/opt/ros1-slam/data/maps/worlds:${prefix}/share"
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

    # ---- 开发模式（权威路径 subprojects/simulation/ws）----
    # shellcheck disable=SC1091
    [ -f /opt/ros1-slam/ws/devel/setup.bash ] && source /opt/ros1-slam/ws/devel/setup.bash
    # shellcheck disable=SC1091
    [ -f /opt/ros1-slam/subprojects/simulation/ws/devel/setup.bash ] && source /opt/ros1-slam/subprojects/simulation/ws/devel/setup.bash --extend
    export GAZEBO_PLUGIN_PATH=/opt/ros1-slam/subprojects/simulation/ws/devel/lib:/opt/ros1-slam/ws/devel/lib:/opt/ros/noetic/lib
    export GAZEBO_MODEL_PATH=/usr/share/gazebo-11/models:/opt/ros1-slam/data/maps/worlds:/opt/ros1-slam/subprojects/simulation/ws/src:/opt/ros1-slam/subprojects/simulation/ws/src/gazebo_sim/assets/maps/worlds
    export GAZEBO_RESOURCE_PATH=/usr/share/gazebo-11:/opt/ros1-slam/subprojects/simulation/ws/src
    export _ROS1_RUNTIME_ENV_DONE=1
    return 0
}
