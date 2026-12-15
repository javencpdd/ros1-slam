#!/usr/bin/env bash
# _iso_alt_wrapper.sh —— canonical ISO 包装件（T-20261215-11 重基单一路径后的布局）
#
# 原乙式只服务旧 x86 路径形差（/home/ros1-slam/ws/src 顶替 devel 的 /opt/ros1-slam/ws/src）。
# T-08 单一路径收敛 + T-11 载体重基后：
#   · 不再向 ROS_PACKAGE_PATH 注入已退役的 /home/ros1-slam/ws/src；
#   · 在册 v3_isolation.sh 已按 canonical 源根（navigation/ + subprojects/simulation/ws/src）
#     与 canonical 包名重写，路径环境由 v_window_preflight.sh 按 NAV_INSTALL_PREFIX/规范工作区加载；
#   · 本包装件只补 ISO_ALLOW（canonical 仓根 / ROS / 系统面）并 exec 在册 ISO，不改任何判据。
set -u
SELF=$(readlink -f "${BASH_SOURCE[0]}")
HERE=$(cd "$(dirname "$SELF")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
ISO=${ISO_TARGET:-$HERE/v3_isolation.sh}
[ -f "$ISO" ] || { echo "[前置缺失] 在册 ISO 件不在位＝$ISO"; exit 9; }
export ISO_ALLOW="$ROOT:/opt/ros/noetic:/usr:/opt/3rdparty:/etc"
exec bash "$ISO" "$@"
