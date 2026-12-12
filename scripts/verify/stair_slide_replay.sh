#!/usr/bin/env bash
# 楼梯滑动诊断驱动（只读）：bag 回放喂 /rslidar_points + HDL 载入指定地图 + 记录原始 est/gt
# 用法：stair_replay.sh <tag> <bag_dir_name> <map_name_arg> <out_dir>
set -u
TAG=${1:?tag}; BAGDIR=${2:?bag dir}; MAPARG=${3:?map arg}; OUT=${4:?out dir}
PREFIX=/opt/ros1-slam/workspaces/navigation/x86_sim/x86_64/00c103552cb8e10efe65a155482a4fff926892ef26ab92488167c34870e613e6/install
BAG=/tmp/stairbags/$BAGDIR/replay.bag
mkdir -p "$OUT"

source /opt/ros/noetic/setup.bash
export NAV_INSTALL_PREFIX=$PREFIX
source "$PREFIX/setup.bash"
export ROS_MASTER_URI=http://127.0.0.1:11313
export ROS_HOME=/tmp/stair_ros_home
mkdir -p "$ROS_HOME"

PIDS=()
cleanup() {
  for p in "${PIDS[@]:-}"; do kill -INT "$p" 2>/dev/null || true; done
  sleep 2
  for p in "${PIDS[@]:-}"; do kill -KILL "$p" 2>/dev/null || true; done
}
trap cleanup EXIT
say() { echo "[stair] $*" | tee -a "$OUT/run.log"; }
wait_topic() {
  local t=$1 dt=${2:-60} i=0
  while [ "$i" -lt "$dt" ]; do
    rostopic list 2>/dev/null | grep -qx "$t" && return 0
    sleep 1; i=$((i + 1))
  done
  return 1
}

say "tag=$TAG bag=$BAG map_arg=$MAPARG"
roscore -p 11313 > "$OUT/roscore.log" 2>&1 &
PIDS+=($!)
sleep 3
rosparam set /use_sim_time true
python3 /tmp/stair_logger.py "$OUT/est_gt_log.json" > "$OUT/logger.log" 2>&1 &
LOGPID=$!; PIDS+=("$LOGPID")

roslaunch lite3_localization hdl_localization.launch \
  map_name:="$MAPARG" use_imu:=false publish_extrinsic:=false \
  tf_x:=0.0 tf_y:=0.0 tf_z:=0.34 tf_pitch:=0.2617993877991494 \
  manager_required:=false > "$OUT/hdl.log" 2>&1 &
HPID=$!; PIDS+=("$HPID")
wait_topic /hdl_odom 90 || { say "hdl_odom topic not up"; exit 12; }
say "hdl node up"
sleep 2
rosbag play "$BAG" --clock --topics /clock /tf /tf_static /rslidar_points \
  /sim/odom_gt /livox/imu /livox/lidar > "$OUT/bagplay.log" 2>&1
say "bag play rc=$?"
sleep 2
kill -INT "$LOGPID" 2>/dev/null || true
sleep 3
kill -INT "$HPID" 2>/dev/null || true
sleep 2
say "done"
exit 0