#!/usr/bin/env bash
# =============================================================================
# viz.sh —— 仿真过程只读观察入口（在容器内跑）
#
#   bash subprojects/visualization/launchers/viz.sh doctor     # 自检：X / GL / 工具链（不启任何服务）
#   bash subprojects/visualization/launchers/viz.sh gzclient   # Gazebo 客户端：只附着已运行世界
#   bash subprojects/visualization/launchers/viz.sh rviz-raw   # RViz 看雷达原始点云
#   bash subprojects/visualization/launchers/viz.sh rviz-map   # RViz 看建图过程
#   bash subprojects/visualization/launchers/viz.sh rviz-nav   # RViz 看导航
#   python3 subprojects/visualization/launchers/visualization.py replay|attach|status|detach
#
# 纪律（专项08）：可视化只连接/显示/回放，不自动起 roscore、gzserver、建图、
# 规划或导航 app；缺数据就有界等待并提示，不回落到别的图/布局。观察开销可测。
# =============================================================================
set -eo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WS="${ROS1_SLAM_ROOT:-/opt/ros1-slam}"
MODE="${1:-doctor}"

if [ -f "$WS/docker/runtime_env.sh" ]; then
    # shellcheck disable=SC1091
    source "$WS/docker/runtime_env.sh"
    ros1_runtime_env || { echo "[viz] 运行环境加载失败（安装前缀无效？）" >&2; exit 1; }
fi

# 被观察域由部署显式给出；默认只读连 11313（sim 域），不自行改图。
export ROS_MASTER_URI="${OBSERVE_URI:-${ROS_MASTER_URI:-http://127.0.0.1:11313}}"
export GAZEBO_MASTER_URI="${OBSERVE_GAZEBO_URI:-${GAZEBO_MASTER_URI:-http://127.0.0.1:11345}}"

if [ "${VIZ_HOST_X:-0}" = "1" ]; then
    export DISPLAY="${X_DISPLAY:-:1}"
    export LIBGL_ALWAYS_SOFTWARE="${VIZ_GL_SOFTWARE:-1}"
    echo "[viz] 提示：宿主机须先执行 xhost +si:localuser:$USER（容器内 uid=$(id -u)）"
fi

need_master() {
    if ! timeout 10 rosnode list >/dev/null 2>&1; then
        echo "[viz] 未检测到 ROS master ($ROS_MASTER_URI) —— 本工具只附着，不代启生产图。" >&2
        echo "[viz]       先按正式编排起被观察系统，或用 visualization.py replay 打开归档回放。" >&2
        exit 1
    fi
}

case "$MODE" in
    doctor|check)
        exec python3 "$HERE/visualization.py" doctor ;;
    gzclient)
        need_master
        echo "[viz] 只起 gzclient 连同一 GAZEBO_MASTER_URI（不启 gzserver）"
        exec gzclient ;;
    rviz-raw)
        need_master
        echo "[viz] rviz 原始点云视图（Fixed Frame=rslidar，订阅 /rslidar_points）"
        echo "[viz] 注意：/livox/lidar 是 livox_laser_simulation/CustomMsg，rviz 显示不了，故用 /rslidar_points"
        exec rviz -d "$WS/docker/rviz_sim_raw.rviz" ;;
    rviz-map)
        need_master
        echo "[viz] rviz 建图视图（Fixed Frame=camera_init，订阅 /cloud_registered）"
        exec rviz -d "$WS/docker/rviz_sim_map.rviz" ;;
    rviz-nav)
        need_master
        NAV_CFG="$WS/docker/rviz_sim_nav.rviz"
        if [ ! -f "$NAV_CFG" ]; then
            echo "[viz] 缺本项目导航布局 $NAV_CFG —— 不回落第三方布局（不等价）" >&2
            exit 1
        fi
        echo "[viz] rviz 导航视图：$NAV_CFG"
        exec rviz -d "$NAV_CFG" ;;
    *)
        echo "用法: bash $0 {doctor|gzclient|rviz-raw|rviz-map|rviz-nav}" >&2
        exit 2 ;;
esac