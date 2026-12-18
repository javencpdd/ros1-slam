#!/usr/bin/env bash
# P4 HDL 四工况自动准备链 + 原 p4_judge 一键汇总（x86 仿真，不接真机/ARM）。
# 用法：P4_SUITE_INSTALL_PREFIX=<容器内 install 前缀> P4_SUITE_RUN=<证据目录> bash scripts/verify/p4_hdl_suite.sh
set -u
ROOT=${P4_SUITE_ROOT:-/opt/ros1-slam}
RUN=${P4_SUITE_RUN:-/tmp/p4_suite_run}
GEN=${P4_SUITE_INSTALL_PREFIX:-${NAV_INSTALL_PREFIX:-}}
ROS_PORT=${P4_SUITE_ROS_PORT:-11313}
GAZEBO_PORT=${P4_SUITE_GAZEBO_PORT:-11355}
GRAPH_DIR=${P4_SUITE_GRAPH_DIR:-/tmp/p4graph_console}
FIXTURES="$ROOT/note/进度/00_专题/00_v9.1_R5-01_HDL_RECOVER_2026-12-16/fixtures"
MAP_NAME="../../note/进度/00_专题/00_v9.1_R5-01_T12_HDL_2026-12-16/fixtures/m1_world_scan_map"
mkdir -p "$RUN"
say(){ echo "[$(date '+%T')] $*"; }

if [ -z "$GEN" ]; then
  say "FATAL install prefix empty (set P4_SUITE_INSTALL_PREFIX or container NAV_INSTALL_PREFIX)"
  exit 2
fi
if [ ! -f "$GEN/setup.bash" ]; then
  say "FATAL install prefix missing setup.bash: $GEN"
  exit 2
fi

set +u
source /opt/ros/noetic/setup.bash
source "$GEN/setup.bash"
set -u
export ROS_MASTER_URI="http://127.0.0.1:${ROS_PORT}"
export GAZEBO_MASTER_URI="http://127.0.0.1:${GAZEBO_PORT}"
export ROS_IP=127.0.0.1
unset ROS_HOSTNAME
export P4_WS_SETUP="$GEN/setup.bash"
cd "$ROOT"

mkdir -p "$GRAPH_DIR/configs" "$GRAPH_DIR/graphs"
cp "$FIXTURES/local_native_app_mapped_hdl.yaml" "$GRAPH_DIR/configs/"
cp "$FIXTURES/graph_3d_m1_world_hdl_bt_gated_arrival005.yaml" "$GRAPH_DIR/graphs/"
GRAPH="$GRAPH_DIR/graphs/graph_3d_m1_world_hdl_bt_gated_arrival005.yaml"

PIDS=()
cleanup(){
  say "-- cleanup --"
  rosnode kill -a >/dev/null 2>&1 || true
  sleep 1
  for p in "${PIDS[@]:-}"; do
    [ -n "$p" ] || continue
    kill -- "-$p" 2>/dev/null || true
    kill "$p" 2>/dev/null || true
  done
  sleep 1
}
trap cleanup EXIT

say "== start roscore ${ROS_PORT} =="
setsid roscore -p "$ROS_PORT" > "$RUN/roscore.log" 2>&1 &
PIDS+=($!)
for _ in $(seq 1 30); do rostopic list >/dev/null 2>&1 && break; sleep 1; done
rostopic list >/dev/null 2>&1 || { say "FATAL roscore not up"; exit 2; }

say "== start Gazebo+HDL chain (map=$MAP_NAME) =="
setsid roslaunch "$ROOT/navigation/robots/bringup/launch/mode_sim_hdl.launch" "map_name:=$MAP_NAME" > "$RUN/hdl_chain.log" 2>&1 &
PIDS+=($!)
READY=0
for _ in $(seq 1 90); do
  if rosnode list 2>/dev/null | grep -qx '/hdl_localization_nodelet' \
      && rostopic list 2>/dev/null | grep -qx '/hdl_odom_gated'; then
    READY=1
    break
  fi
  sleep 1
done
if [ "$READY" != 1 ]; then
  say "FATAL HDL/Gazebo chain not ready (see $RUN/hdl_chain.log)"
  tail -20 "$RUN/hdl_chain.log" || true
  exit 9
fi
say "HDL chain ready"

for c in nav obstacle loc cancel; do
  EV="$RUN/$c"
  rm -rf -- "$EV"
  mkdir -p "$EV"
  say "== case $c =="
  timeout 420 env \
    P4_WS_SETUP="$P4_WS_SETUP" HDL_INSTALL=1 EV_ROOT="$EV" GRAPH="$GRAPH" \
    POSE_TOPIC=/hdl_odom_gated ANCHOR_TOPIC=/hdl_odom_gated \
    HDL_GATE_SERVICE=/hdl_gate/set_enabled \
    PLACE_GT_SHIFT_X=0 PLACE_GT_SHIFT_Y=0 \
    START_X=0.05 START_Y=-0.05 GOAL_X=-0.85 GOAL_Y=-1.25 \
    CANCEL_START_X=0.05 CANCEL_START_Y=-0.05 \
    CANCEL_GOAL_X=-0.85 CANCEL_GOAL_Y=-1.25 \
    EXPECT_NODES=9 ONLY="$c" \
    bash "$ROOT/scripts/verify/p4_regression.sh" > "$RUN/$c.stdout.log" 2>&1
  rc=$?
  echo "$rc" > "$RUN/$c.rc"
  tail -12 "$RUN/$c.stdout.log" || true
  say "case $c rc=$rc"
done

JR="$RUN/judge_root"
rm -rf -- "$JR"
mkdir -p "$JR"
for f in nav_arrival.json nav_goal_once.json nav_probe.json \
         obstacle.json obstacle_inmotion.json obstacle_goal_once.json \
         loc_stop.json loc_recovery.json loc_rearm.json loc_goal_once.json \
         cancel.json cancel_replay.json cancel_goal_once.json; do
  for d in nav obstacle loc cancel; do
    if [ -f "$RUN/$d/$f" ]; then cp "$RUN/$d/$f" "$JR/"; fi
  done
done
say "== p4_judge summary =="
python3 "$ROOT/scripts/verify/p4_judge.py" --root "$JR" > "$RUN/p4_judge_summary.txt" 2>&1
JUDGE_RC=$?
cat "$RUN/p4_judge_summary.txt" || true
python3 - "$RUN" "$JUDGE_RC" "$GEN" <<'PY'
import json, sys, time
from pathlib import Path
run = Path(sys.argv[1])
judge_rc = int(sys.argv[2])
gen = sys.argv[3]
summary = (run / 'p4_judge_summary.txt').read_text(encoding='utf-8', errors='replace') \
    if (run / 'p4_judge_summary.txt').is_file() else ''
payload = {
    'ok': judge_rc == 0,
    'judge_rc': judge_rc,
    'install_prefix': gen,
    'generated_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
    'summary': summary,
}
(run / 'suite_summary.json').write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
PY
say "suite_summary=$RUN/suite_summary.json judge_rc=$JUDGE_RC"
exit "$JUDGE_RC"
