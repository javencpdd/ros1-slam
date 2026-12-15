#!/usr/bin/env bash
# 运行中途断流探针（仿真底座专用）：
#   正常发布 → kill gzserver → 记录 cloud/obstacles/status → 由调用方重启底座恢复。
# 只读观察，不写地图；rc 由各段 timeout 决定，结论看落盘证据。
set -u
EV=${1:?usage: stream_break_probe.sh <evidence-dir>}
OUT="$EV/stream_break.txt"
source /opt/ros/noetic/setup.bash
export ROS_MASTER_URI=${ROS_MASTER_URI:-http://127.0.0.1:11313}
now() { date +%s.%N; }

{
  echo "== phase=normal t=$(now)"
  timeout 6 rostopic hz /nav/local/obstacles 2>&1 | tail -2
  echo "== status_normal"
  timeout 4 rostopic echo -n1 /nav/3d/perception/status 2>&1 | head -3
} >> "$OUT"

pkill -x gzserver
echo "== phase=broken t=$(now) (gzserver killed)" >> "$OUT"
sleep 3
{
  echo "== cloud_after"
  timeout 6 rostopic hz /rslidar_points 2>&1 | tail -2
  echo "== obstacles_after"
  timeout 8 rostopic hz /nav/local/obstacles 2>&1 | tail -2
  echo "== status_after_3s"
  timeout 5 rostopic echo -n1 /nav/3d/perception/status 2>&1 | head -5
} >> "$OUT"
echo "stream_break_probe done -> $OUT"
