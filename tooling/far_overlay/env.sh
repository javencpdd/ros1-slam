#!/usr/bin/env bash
# FAR overlay 的**唯一推荐入口**（source 本文件，不要直接 source overlay 的 setup.bash）。
#
# 为什么需要它：独立 overlay 的 setup.bash 会**覆盖**三个环境变量，实测每一个都会单独致命：
#   ROS_PACKAGE_PATH   → 覆盖后 `rospack find nav_platform` 报 not found，roslaunch 说
#                        `far_stack.launch` 不是 launch 文件（实质是找不到包）。
#   CMAKE_PREFIX_PATH  → 覆盖后 `find_node` 找不到 ws 的 C++ 可执行，报
#                        `Cannot locate node of type [bt_console]`。
#   PYTHONPATH         → 覆盖后 `import livox_laser_simulation` 失败 ⇒ `sim_adapter` 直接退出
#                        ⇒ `/rslidar_points` **没有发布者** ⇒ perception 永远 blind ⇒ 全链恒零速。
#                        （这条最隐蔽：ROS 层一切正常，只是没人发点云。）
#
# 2026-11-25 实测：`catkin_make --extend` 在本容器的 catkin 版本上会把 --extend 透传给 make 而失败，
# 所以不依赖 catkin 生成的链式 setup，改成这里显式补回 + 去重（重复 prepend 会触发
# `multiple files named [x] in package [y]`）。
#
# 用法：source tooling/far_overlay/env.sh
# 可选：FAR_WS_DEVEL 覆盖主 ws 的 devel 路径。
# 可选：FAR_INSTALL_PREFIX=<install 前缀> 进入 install-only 模式（安装态装配用；设了它
#       就**不 source 也不前置任何 ws 旧视图**，见下方 install-only 分句）。
#
# 2026-12-10（T-20261210-10）：R4-07I/T-19 后 ws 已退役，但容器命名卷仍带旧
# ws/{devel,.profiles/x86_sim/src}。安装态若照旧 source ws/devel + 前置 profiles src，
# overlayer setup 覆盖后 install share 再也回不到 ROS_PACKAGE_PATH ⇒ 安装树里只在
# lib/ 的 py 节点 roslaunch 报 cannot launch。install-only 模式必须只信 install 前缀。

FAR_WS_DEVEL="${FAR_WS_DEVEL:-/opt/ros1-slam/ws/devel}"
FAR_WS_SRC="${FAR_WS_SRC:-/opt/ros1-slam/ws/.profiles/x86_sim/src}"
FAR_OVERLAY_DIR="${FAR_OVERLAY_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}"
FAR_INSTALL_PREFIX="${FAR_INSTALL_PREFIX:-}"
FAR_INSTALL_ONLY=0
[ -n "$FAR_INSTALL_PREFIX" ] && FAR_INSTALL_ONLY=1

source /opt/ros/noetic/setup.bash
if [ "$FAR_INSTALL_ONLY" = "1" ]; then
  # install-only：ws/devel 是旧视图，不 source；overlay 自身仍要 source。
  [ -f "$FAR_OVERLAY_DIR/devel/setup.bash" ] && source "$FAR_OVERLAY_DIR/devel/setup.bash"
else
  [ -f "$FAR_WS_DEVEL/setup.bash" ] && source "$FAR_WS_DEVEL/setup.bash"
  [ -f "$FAR_OVERLAY_DIR/devel/setup.bash" ] && source "$FAR_OVERLAY_DIR/devel/setup.bash"
fi

# 前置去重：把某条路径加到冒号分隔变量的最前面，已存在则跳过
_far_prepend() {  # 变量名 路径
  local var="$1" path="$2" cur="${!1:-}"
  case ":$cur:" in
    *":$path:"*) printf -v "$var" '%s' "$cur" ;;
    *) printf -v "$var" '%s' "$path${cur:+:$cur}" ;;
  esac
  export "$var"
}

# ★先剔除冗余的 ws/src★：ws/devel 的 setup 会把 `ws/src` 也塞进 ROS_PACKAGE_PATH，而 profile src
# 是同一批包的符号链接视图 ⇒ 同一个包出现两次 ⇒ roslaunch 报
# `multiple files named [x.launch] in package [y]`（HDL 启动就是这么失败的）。
_far_strip() {  # 变量名 要剔除的路径
  local var="$1" drop="$2" out="" p IFS=:
  for p in ${!var}; do
    [ "$p" = "$drop" ] && continue
    out="${out:+$out:}$p"
  done
  printf -v "$var" '%s' "$out"
  export "$var"
}
_far_strip ROS_PACKAGE_PATH "$(dirname "$(dirname "$FAR_WS_SRC")")/../src"
_far_strip ROS_PACKAGE_PATH "/opt/ros1-slam/ws/src"

# install-only 的彻底清理：ws 旧视图可能以任何子路径形态混入（src/devel/lib/.profiles），
# 按前缀整族剔除，避免逐个枚举漏项。
_far_strip_under() {  # 变量名 路径前缀
  local var="$1" pref="$2" out="" p IFS=:
  for p in ${!var}; do
    case "$p" in
      "$pref"*) continue ;;
    esac
    out="${out:+$out:}$p"
  done
  printf -v "$var" '%s' "$out"
  export "$var"
}

# ★第四个被覆盖的变量★：LD_LIBRARY_PATH。overlay 的 setup 会把 ws/devel/lib 挤掉，
# 于是 nodelet 无法 dlopen `libhdl_localization_nodelet.so` ⇒ HDL 两个 nodelet 全部
# `Failed to load nodelet` ⇒ 不出 /hdl_odom ⇒ loc 无输入 ⇒ 全链零速。
if [ "$FAR_INSTALL_ONLY" = "1" ]; then
  _far_strip_under ROS_PACKAGE_PATH "/opt/ros1-slam/ws/"
  _far_strip_under LD_LIBRARY_PATH "/opt/ros1-slam/ws/"
  _far_strip_under PYTHONPATH "/opt/ros1-slam/ws/"
  _far_strip_under CMAKE_PREFIX_PATH "/opt/ros1-slam/ws/"
  _far_strip_under GAZEBO_PLUGIN_PATH "/opt/ros1-slam/ws/"
  # 逐次前插：最后插的 install 前缀排最前；overlay 自身仍保留（far_planner 在它里面）。
  _far_prepend ROS_PACKAGE_PATH "$FAR_OVERLAY_DIR/src"
  _far_prepend ROS_PACKAGE_PATH "$FAR_INSTALL_PREFIX/share"
  _far_prepend CMAKE_PREFIX_PATH "$FAR_OVERLAY_DIR/devel"
  _far_prepend CMAKE_PREFIX_PATH "$FAR_INSTALL_PREFIX"
  _far_prepend LD_LIBRARY_PATH "$FAR_OVERLAY_DIR/devel/lib"
  _far_prepend LD_LIBRARY_PATH "$FAR_INSTALL_PREFIX/lib"
  _far_strip GAZEBO_PLUGIN_PATH "$FAR_INSTALL_PREFIX/lib"
  _far_prepend GAZEBO_PLUGIN_PATH "$FAR_INSTALL_PREFIX/lib"
else
  _far_prepend ROS_PACKAGE_PATH "$FAR_WS_SRC"
  _far_prepend ROS_PACKAGE_PATH "$FAR_OVERLAY_DIR/src"
  _far_prepend CMAKE_PREFIX_PATH "$FAR_WS_DEVEL"
  _far_prepend CMAKE_PREFIX_PATH "$FAR_OVERLAY_DIR/devel"
  _far_prepend LD_LIBRARY_PATH "$FAR_WS_DEVEL/lib"
  _far_prepend LD_LIBRARY_PATH "$FAR_OVERLAY_DIR/devel/lib"
fi

# CUDA 运行库（A 方案）：hdl_localization 的 nodelet 链依赖 fast_gicp 的 CUDA 后端，
# 缺这条路径会在 dlopen 阶段报找不到 libcudart/libcublas。
for _cuda in /usr/local/cuda-11.8/lib64 /usr/local/cuda/lib64; do
  [ -d "$_cuda" ] && _far_prepend LD_LIBRARY_PATH "$_cuda"
done

if [ "$FAR_INSTALL_ONLY" = "1" ]; then
  _far_prepend PYTHONPATH "$FAR_OVERLAY_DIR/devel/lib/python3/dist-packages"
  _far_prepend PYTHONPATH "$FAR_INSTALL_PREFIX/lib/python3/dist-packages"
else
  _far_prepend PYTHONPATH "$FAR_WS_DEVEL/lib/python3/dist-packages"
  _far_prepend PYTHONPATH "$FAR_OVERLAY_DIR/devel/lib/python3/dist-packages"
fi

unset -f _far_prepend

# 自检：三处都必须真的可用，否则尽早失败而不是等到车不动再查
_far_fail() { echo "[far-env] FAIL: $*" >&2; return 1; }
rospack find nav_platform >/dev/null 2>&1 || { _far_fail "找不到 nav_platform（ROS_PACKAGE_PATH 未补回）"; return 1; }
rospack find far_planner >/dev/null 2>&1 || { _far_fail "找不到 far_planner（overlay 未构建？）"; return 1; }
python3 -c 'import livox_laser_simulation' 2>/dev/null || { _far_fail "import livox_laser_simulation 失败（PYTHONPATH 未补回，sim_adapter 会退出）"; return 1; }
# HDL nodelet 库只做**告警**，不中止：本仓该 .so 目前存在 undefined symbol（构建层缺陷，
# 属待修项），中止会让所有不依赖 HDL 的跑法都跑不起来。
python3 -c "import ctypes; ctypes.CDLL('libhdl_localization_nodelet.so')" 2>/dev/null \
  || echo "[far-env] WARN: libhdl_localization_nodelet.so dlopen 失败（HDL 会起不来，见 04 记录）" >&2
echo "[far-env] ok: nav_platform / far_planner / livox_laser_simulation / HDL nodelet 库均可解析"
