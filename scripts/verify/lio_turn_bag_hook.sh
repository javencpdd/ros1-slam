#!/usr/bin/env bash
# lio_turn_bag_hook.sh —— M2_SMOKE_HOOK：同轮启动 jsonl 抽取 + 原始 rosbag 录制。
# 由 lio_turn_bag_run.sh 经 M2_SMOKE_HOOK 挂入 Stage A；本脚本立即返回，后台进程由外层收尾。
set -u
OUT=${LIO_TURN_BAG_OUT:?需要 LIO_TURN_BAG_OUT}
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p "$OUT"
nohup python3 "$HERE/lio_turn_capture.py" --out "$OUT/capture" \
  --duration "${LIO_TURN_DURATION:-420}" > "$OUT/capture.log" 2>&1 &
echo $! > "$OUT/capture.pid"
nohup rosbag record -O "$OUT/turn_raw.bag" \
  /clock /rslidar_points /livox/imu /sim/odom_gt /Odometry /tf /tf_static /cloud_registered /cmd_vel \
  > "$OUT/rosbag.log" 2>&1 &
echo $! > "$OUT/rosbag.pid"
echo "[bag-hook] capture=$(cat "$OUT/capture.pid") rosbag=$(cat "$OUT/rosbag.pid") out=$OUT"