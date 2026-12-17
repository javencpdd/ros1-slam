#!/usr/bin/env bash
# 楼梯滑动诊断·实时复现（只读）：Gazebo 世界 + HDL 载入指定地图 + 记录原始 est/gt
# 用法：stair_live.sh <tag> <world_name> <map_name_arg> <out_dir> [seconds]
set -u
TAG=${1:?tag}; W=${2:?world}; MAPARG=${3:?map arg}; OUT=${4:?out dir}; SECS=${5:-45}
PREFIX=/opt/ros1-slam/workspaces/navigation/x86_sim/x86_64/00c103552cb8e10efe65a155482a4fff926892ef26ab92488167c34870e613e6/install
WORLD=/opt/ros1-slam/subprojects/simulation/ws/src/gazebo_sim/assets/maps/worlds/${W}.world
mkdir -p "$OUT"

source /opt/ros/noetic/setup.bash
export NAV_INSTALL_PREFIX=$PREFIX
source "$PREFIX/setup.bash"
export ROS_MASTER_URI=http://127.0.0.1:11313
export GAZEBO_MASTER_URI=http://127.0.0.1:11355
export GAZEBO_PLUGIN_PATH="$PREFIX/lib:/opt/ros/noetic/lib"
export ROS_HOME=/tmp/stair_ros_home
mkdir -p "$ROS_HOME"

PIDS=()
cleanup() {
  for p in "${PIDS[@]:-}"; do kill -INT "$p" 2>/dev/null || true; done
  sleep 2
  for p in "${PIDS[@]:-}"; do kill -KILL "$p" 2>/dev/null || true; done
}
trap cleanup EXIT
say() { echo "[live] $*" | tee -a "$OUT/run.log"; }
wait_topic() {
  local t=$1 dt=${2:-60} i=0
  while [ "$i" -lt "$dt" ]; do
    rostopic list 2>/dev/null | grep -qx "$t" && return 0
    sleep 1; i=$((i + 1))
  done
  return 1
}

say "tag=$TAG world=$W map_arg=$MAPARG secs=$SECS"
roscore -p 11313 > "$OUT/roscore.log" 2>&1 &
PIDS+=($!)
sleep 3
roslaunch gazebo_sim m2_gazebo.launch gui:=false world:="$WORLD" \
  model_path:=/opt/ros1-slam/data/maps/worlds > "$OUT/gazebo.log" 2>&1 &
PIDS+=($!)
wait_topic /clock 60 || { say "no /clock"; exit 11; }
wait_topic /rslidar_points 90 || { say "no /rslidar_points"; exit 11; }
wait_topic /sim/odom_gt 60 || { say "no gt"; exit 11; }

python3 /tmp/stair_logger.py "$OUT/est_gt_log.json" > "$OUT/logger.log" 2>&1 &
LOGPID=$!; PIDS+=("$LOGPID")

roslaunch localization hdl_localization.launch \
  map_name:="$MAPARG" use_imu:=false publish_extrinsic:=false \
  tf_x:=0.0 tf_y:=0.0 tf_z:=0.34 tf_pitch:=0.2617993877991494 \
  manager_required:=false > "$OUT/hdl.log" 2>&1 &
HPID=$!; PIDS+=("$HPID")
wait_topic /hdl_odom 90 || { say "no /hdl_odom"; exit 12; }
say "recording ${SECS}s wall"
sleep "$SECS"
kill -INT "$LOGPID" 2>/dev/null || true
sleep 3
kill -INT "$HPID" 2>/dev/null || true
sleep 2
say "done"
exit 0