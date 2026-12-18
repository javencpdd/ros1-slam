#!/usr/bin/env bash
set -u
ROOT=${FAR_SCAN_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../../../../.." && pwd)}
RUN=${FAR_SCAN_RUN:-/tmp/far_scan_run}
mkdir -p "$RUN"
LOG="$RUN/harness.log"
say(){ echo "[$(date '+%T')] $*" | tee -a "$LOG"; }
note(){ echo "$*" | tee -a "$LOG"; }
set +u
source /opt/ros/noetic/setup.bash
GEN=${FAR_SCAN_INSTALL_PREFIX:-${NAV_INSTALL_PREFIX:-}}
if [ -n "$GEN" ] && [ -f "$GEN/setup.bash" ]; then source "$GEN/setup.bash"; fi
set -u
export ROS_MASTER_URI=http://127.0.0.1:${FAR_SCAN_ROS_PORT:-11313}
export GAZEBO_MASTER_URI=http://127.0.0.1:${FAR_SCAN_GAZEBO_PORT:-11345}
export ROS_IP=127.0.0.1
unset ROS_HOSTNAME
export NAV_INSTALL_PREFIX="$GEN"
export PYTHONNOUSERSITE=1
cd "$ROOT"
PIDS=()
cleanup(){
  say "-- teardown --"
  rosnode kill -a >/dev/null 2>&1 || true
  sleep 2
  for p in "${PIDS[@]:-}"; do kill "$p" 2>/dev/null || true; done
  pkill -f 'roslaunch.*scan_far_sim' 2>/dev/null || true
  pkill -f 'roslaunch.*m2_gazebo' 2>/dev/null || true
  pkill -f 'roslaunch.*m2_mapping' 2>/dev/null || true
  pkill -f 'roslaunch.*70_scan' 2>/dev/null || true
  pkill -f 'roslaunch.*60_safety' 2>/dev/null || true
  pkill -f 'roslaunch.*mcl_3dl' 2>/dev/null || true
  pkill -f far_scan_bridge.py 2>/dev/null || true
  pkill -f p4_nav_probe.py 2>/dev/null || true
  pkill -f gzserver 2>/dev/null || true
  pkill -f scan_planner_node 2>/dev/null || true
  pkill -f closed_loop_controller 2>/dev/null || true
  pkill -f safe_cmd_vel_mux 2>/dev/null || true
  sleep 2
}
trap cleanup EXIT
MAP_PCD=${FAR_SCAN_MAP_PCD:-/tmp/m1_map.pcd}
if [ ! -f "$MAP_PCD" ]; then
  python3 "$ROOT/navigation/algorithms/localization/mcl_3dl_adapter/scripts/prepare_map_pcd.py" \
    --input "$ROOT/data/maps/collections/m1_world_20261211_175756/scan.pcd" \
    --output "$MAP_PCD" --transform 0,0,0.45,0,15 || { note "FATAL map pcd prepare failed"; exit 2; }
fi
say "== [0] start roscore ${ROS_MASTER_URI##*:} =="
roscore -p "${ROS_MASTER_URI##*:}" > "$RUN/roscore.log" 2>&1 &
PIDS+=($!)
for i in $(seq 1 30); do rostopic list >/dev/null 2>&1 && break; sleep 1; done
rostopic list >/dev/null 2>&1 || { note "FATAL roscore not up"; exit 2; }
say "== [1] launch FAR+SCAN stack =="
roslaunch "$ROOT/navigation/robots/bringup/launch/scan_far_sim.launch" map_pcd:="$MAP_PCD" > "$RUN/stack.log" 2>&1 &
PIDS+=($!)
wait_topic(){
  local t=$1 deadline=$((SECONDS + ${2:-180}))
  while [ $SECONDS -lt $deadline ]; do
    if rostopic list 2>/dev/null | grep -qx "$t"; then
      timeout 6 rostopic echo -n1 "$t" >/dev/null 2>&1 && return 0
    fi
    sleep 2
  done
  return 1
}
for t in /clock /rslidar_points /Odometry /sim/odom_gt /mcl_3dl/amcl_pose /nav/local/pose /LIO/odom_vehicle /grid_map/occupancy /nav/bt/status /nav/3d/global/status; do
  if wait_topic "$t" 180; then note "topic ready: $t"; else note "topic MISSING: $t"; fi
done
say "== [2] start far_scan_bridge =="
python3 "$ROOT/navigation/algorithms/planning/local/spatial/scan/scripts/far_scan_bridge.py" \
  _far_path_topic:=/nav/3d/global/path _initial_path_topic:=/initial_path \
  _scan_goal_topic:=/scan_planner/goal _frame:=world _path_z:=0.0 > "$RUN/bridge.log" 2>&1 &
PIDS+=($!)
sleep 2
say "== [3] start probe and send goal =="
python3 "$ROOT/scripts/verify/p4_nav_probe.py" --goal-x ${FAR_SCAN_GOAL_X:--0.85} --goal-y ${FAR_SCAN_GOAL_Y:--1.25} --duration ${FAR_SCAN_PROBE_S:-70} --pose-topic /nav/local/pose --out "$RUN/probe.json" > "$RUN/probe_stdout.txt" 2>&1 &
PROBE_PID=$!
sleep 4
python3 "$ROOT/scripts/verify/bt_goal_once.py" --x ${FAR_SCAN_GOAL_X:--0.85} --y ${FAR_SCAN_GOAL_Y:--1.25} --z 0.0 --frame map \
  --goal-topic /nav/bt/goal --status-topic /nav/bt/status --out "$RUN/goal.json" > "$RUN/goal_stdout.txt" 2>&1 || true
say "goal sent"
wait $PROBE_PID || true
say "probe done"
cat "$RUN/probe.json" | tee -a "$LOG" || true
echo "--- status snapshots ---" > "$RUN/status.txt"
for t in /nav/3d/global/status /nav/bt/status /scan_planner/goal /initial_path /planning/bspline /robot/scan/arrived; do
  echo "== $t" >> "$RUN/status.txt"
  timeout 4 rostopic echo -n1 "$t" >> "$RUN/status.txt" 2>&1 || true
done
echo "--- rosnode list ---" > "$RUN/nodes.txt"
rosnode list >> "$RUN/nodes.txt" 2>&1 || true
echo "--- topic list /cmd_vel info ---" >> "$RUN/nodes.txt"
rostopic info /cmd_vel >> "$RUN/nodes.txt" 2>&1 || true
echo "--- bridge log tail ---" >> "$RUN/bridge.log"
VERDICT=$(python3 - "$RUN/probe.json" <<'PY'
import json, sys
try:
    print(json.load(open(sys.argv[1], encoding='utf-8')).get('verdict', 'INVALID'))
except Exception:
    print('INVALID')
PY
)
note "FAR+SCAN 结论 = $VERDICT|probe=$RUN/probe.json"
case "$VERDICT" in
  PASS) exit 0;;
  FAIL) exit 1;;
  *) exit 9;;
esac
