#!/usr/bin/env bash
# lio_turn_bag_run.sh —— T-20261209-04：Stage A 4.85 m 同轮录制 jsonl 抽取 + 原始 rosbag。
# 复用诊断代际（默认 b4dec08e），不改 launch/world/判据/阈值/安装代际；仅新增采集。
# 用法（sim 容器内）：GEN=<build_key> [RUN_NAME=run1] bash scripts/verify/lio_turn_bag_run.sh
set -u
GEN=${GEN:?需要 GEN（build_key 或绝对前缀）}
RUN_NAME=${RUN_NAME:-run1}
ROOT=${T58_ROOT:-/opt/ros1-slam}
BASE="$ROOT/note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_turn_bag/$RUN_NAME"
case "$GEN" in
  /*) PREFIX="$GEN" ;;
  *)  PREFIX="$ROOT/workspaces/navigation/x86_sim/x86_64/$GEN" ;;
esac
mkdir -p "$BASE/cloud"
START=$(date -u +%Y-%m-%dT%H:%M:%SZ)

export ROS_MASTER_URI=${ROS_MASTER_URI:-http://127.0.0.1:11313}
export M2_SMOKE_HOOK="$ROOT/scripts/verify/lio_turn_bag_hook.sh"
export LIO_TURN_BAG_OUT="$BASE"
export LIO_TURN_DURATION=${LIO_TURN_DURATION:-420}
export UPDATE_OUT="$BASE/update_probe.jsonl"
export STATE_DUMP="$BASE/faster_lio_state.jsonl"
export CLOUD_OUT="$BASE/cloud"
export PLANE_THR=${PLANE_THR:-0.10}
export PLANE_OUT="$BASE/params.txt"
export NAV_INSTALL_PREFIX="$PREFIX/install"

echo "[bag-run] gen=$GEN run=$RUN_NAME out=$BASE start=$START"
bash "$ROOT/scripts/verify/lio_t57_plane_diag.sh"
RC=$?
echo "[bag-run] diag rc=$RC; stopping capture/rosbag/probes"

stop_pid() {
  local f=$1 sig=${2:-INT}
  if [ -f "$f" ]; then
    local p; p=$(cat "$f" 2>/dev/null || true)
    [ -n "$p" ] && kill -"$sig" "$p" 2>/dev/null || true
  fi
}
stop_pid "$BASE/rosbag.pid" INT
stop_pid "$BASE/capture.pid" INT
stop_pid "$BASE/cloud/probe.pid" INT
for i in $(seq 1 60); do
  alive=0
  for f in "$BASE/rosbag.pid" "$BASE/capture.pid" "$BASE/cloud/probe.pid"; do
    [ -f "$f" ] || continue
    p=$(cat "$f" 2>/dev/null || true)
    [ -n "$p" ] && kill -0 "$p" 2>/dev/null && alive=1
  done
  [ "$alive" = "0" ] && break
  sleep 0.5
done
for f in "$BASE/rosbag.pid" "$BASE/capture.pid" "$BASE/cloud/probe.pid"; do
  [ -f "$f" ] || continue
  p=$(cat "$f" 2>/dev/null || true)
  [ -n "$p" ] && kill -0 "$p" 2>/dev/null && kill -KILL "$p" 2>/dev/null || true
done
END=$(date -u +%Y-%m-%dT%H:%M:%SZ)
python3 - "$BASE" "$GEN" "$RUN_NAME" "$RC" "$START" "$END" <<'PY'
import json, os, sys
base, gen, run, rc, start, end = sys.argv[1:7]
meta = {"run_id": run, "generation": gen, "install_prefix": os.environ.get("NAV_INSTALL_PREFIX"),
        "started_utc": start, "ended_utc": end, "diag_rc": int(rc),
        "topics": ["/clock", "/rslidar_points", "/livox/imu", "/sim/odom_gt", "/Odometry",
                   "/tf", "/tf_static", "/cloud_registered", "/cmd_vel"],
        "bag": "turn_raw.bag", "jsonl_out": "capture/", "note": "sim time base; replay use --clock"}
open(os.path.join(base, "meta.json"), "w").write(json.dumps(meta, ensure_ascii=False, indent=1) + "\n")
print(json.dumps(meta, ensure_ascii=False, indent=1))
PY
echo "$RC" > "$BASE/run.rc"
exit "$RC"