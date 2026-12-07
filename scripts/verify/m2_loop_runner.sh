#!/bin/bash
# R4-01C M2 3D 导航四工况正式运行器（干净检出 + 正式安装产物）
#
# 用法：
#   scripts/verify/m2_loop_runner.sh --case normal|obstacle|cancel|locloss|all \
#       --product <install-prefix> --out <run-dir> [--repo <repo>] [--runs N]
#
# 前置：
#   - 干净 shell（未 source 任何旧工作区）；本脚本自行 source /opt/ros/noetic 与 --product。
#   - 正式安装产物需含 nav_platform/nav_bt/faster_lio/lite3_local_planning/lite3_bringup/lite3_gazebo_sim。
#   - 需要 Xvfb（GPU 射线）与 gazebo_ros gpu_laser 插件（Noetic 标配）。
#
# 产物（每例目录 <out>/<case>[_rN]/）：
#   raw.jsonl（全量话题记录）、runner.log、gz.log、map.log、goal.json、arrival.json、
#   case_events.jsonl（触发事件），result.json（m2_loop_case.py 正式判决）。
set +u

HERE=$(cd "$(dirname "$0")" && pwd)
REPO_DEFAULT=$(cd "$HERE/../.." && pwd)
REPO="$REPO_DEFAULT"
PRODUCT=""
OUT=""
CASE="normal"
RUNS=1
PORT=11537
GAZ_PORT=11345

while [ $# -gt 0 ]; do
  case "$1" in
    --case) CASE="$2"; shift 2;;
    --product) PRODUCT="$2"; shift 2;;
    --out) OUT="$2"; shift 2;;
    --repo) REPO="$2"; shift 2;;
    --runs) RUNS="$2"; shift 2;;
    *) echo "unknown arg $1" >&2; exit 2;;
  esac
done
[ -n "$PRODUCT" ] || { echo "--product required" >&2; exit 2; }
[ -n "$OUT" ] || { echo "--out required" >&2; exit 2; }
PRODUCT=$(cd "$PRODUCT" && pwd)
mkdir -p "$OUT"

source /opt/ros/noetic/setup.bash
source "$PRODUCT/setup.bash"
export NAV_INSTALL_PREFIX="$PRODUCT"
# FAR 规划器独立空间（tooling/far_overlay，干净检出可经其 build.sh 重建）。
# 注意：该空间的 setup.bash 会把 PYTHONPATH 重写为仅自身+underlay，故显式追加三路路径。
if [ -d "$REPO/tooling/far_overlay/devel" ]; then
  export ROS_PACKAGE_PATH="$REPO/tooling/far_overlay/src:$REPO/tooling/far_overlay/devel/share:$ROS_PACKAGE_PATH"
  export LD_LIBRARY_PATH="$REPO/tooling/far_overlay/devel/lib:$LD_LIBRARY_PATH"
  export PYTHONPATH="$REPO/tooling/far_overlay/devel/lib/python3/dist-packages:$PYTHONPATH"
fi
export ROS_MASTER_URI="http://127.0.0.1:$PORT"
export ROS_HOME="${ROS_HOME:-$(mktemp -d)}"
export PYTHONNOUSERSITE=1
export LIBGL_ALWAYS_SOFTWARE=1
mkdir -p "$ROS_HOME"

V="$REPO/scripts/verify"
GRAPH="$REPO/navigation/platform/nav_platform/framework/fixtures/graphs/graph_3d_m2_lio_est_far_r401c.yaml"
APP="$REPO/navigation/platform/nav_platform/framework/fixtures/apps/m2_far_est_r401c.yaml"
TASK="$REPO/data/maps/generated/m2_far_est_v1_task.json"
APP_RUNNER="$REPO/navigation/platform/nav_platform/framework/nodes/app_runner.py"
MAPPING_LAUNCH="$REPO/navigation/robots/lite3_bringup/launch/m2_mapping_sim.launch"
LIO_CONFIG="$REPO/navigation/robots/lite3_bringup/config/faster_lio_sim_c16.yaml"
if [ -n "$PRODUCT" ] && [ -f "$PRODUCT/share/nav_platform/framework/nodes/app_runner.py" ]; then
  APP_RUNNER="$PRODUCT/share/nav_platform/framework/nodes/app_runner.py"
  MAPPING_LAUNCH="$PRODUCT/share/lite3_bringup/launch/m2_mapping_sim.launch"
fi
GOAL_X=3.9; GOAL_Y=2.45; START_X=5.2; START_Y=2.45; TOL=0.15

clean_stack() {
  pkill -9 -f 'app_runner.py' 2>/dev/null
  pkill -9 -f 'run_permit_keeper' 2>/dev/null
  pkill -9 -f 'safety_core_node' 2>/dev/null
  pkill -9 -f 'bt_console' 2>/dev/null
  pkill -9 -f 'run_local_ros_node|run_mapping_online|sim_adapter|run_cmd3d_mux|gate_relay' 2>/dev/null
  pkill -9 -f 'run_global_far|path_goal3d' 2>/dev/null
  pkill -9 -f 'gzserver|gzclient' 2>/dev/null
  pkill -9 -f 'rosmaster|roslaunch|rosout|rosparam' 2>/dev/null
  pkill -9 -f 'm2_gpu3d_cloud|m2_loop_record|m2_goal_retry|m2_wait_pose|m2_idle_obstacles|m2_case_wait|m2_obstacle_inject|m2_cancel_trigger|m2_loc_loss_trigger|m2_lio_motion_probe' 2>/dev/null
  sleep 3
}

wait_topic() { # topic seconds
  local t="$1" s="${2:-120}" i
  for i in $(seq 1 "$s"); do rostopic list 2>/dev/null | grep -qx "$t" && return 0; sleep 1; done
  return 1
}

stage_payload() { # case_dir -> echo payload dir
  local case="$1" pd="$1/payload"
  mkdir -p "$pd/urdf"
  python3 - "$PRODUCT/share/lite3_gazebo_sim/urdf/lite3_planar.urdf.xacro" "$pd/urdf/lite3_planar.urdf.xacro" <<'PY'
import re, sys
src, dst = sys.argv[1], sys.argv[2]
text = open(src).read()
gpu = '''<sensor type="gpu_ray" name="laser_block">
      <pose>0 0 0 0 0 0</pose>
      <visualize>false</visualize>
      <always_on>true</always_on>
      <update_rate>10</update_rate>
      <ray>
        <scan>
          <horizontal>
            <samples>720</samples>
            <resolution>1</resolution>
            <min_angle>-3.1415926535897931</min_angle>
            <max_angle>3.1415926535897931</max_angle>
          </horizontal>
          <vertical>
            <samples>32</samples>
            <resolution>1</resolution>
            <min_angle>-0.1222</min_angle>
            <max_angle>0.9076</max_angle>
          </vertical>
        </scan>
        <range>
          <min>0.1</min>
          <max>40</max>
          <resolution>1</resolution>
        </range>
      </ray>
      <plugin name="gazebo_ros_gpu_laser" filename="libgazebo_ros_gpu_laser.so">
        <topicName>/gpu/lidar</topicName>
        <frameName>rslidar</frameName>
      </plugin>
    </sensor>'''
pat = re.compile(r'<sensor type="ray" name="laser_livox">.*?</sensor>', re.S)
assert pat.search(text), 'livox sensor block not found in URDF'
text = pat.sub(gpu, text, count=1)
open(dst, 'w').write(text)
print('payload staged: gpu_ray 720x32 ->', dst)
PY
  echo "$pd"
}

settle_gz() { # case_dir payload
  local case="$1" pd="$2" i stable=0 z
  export DISPLAY=:99
  pgrep -x Xvfb >/dev/null || { Xvfb :99 -screen 0 1280x800x24 > "$case/xvfb.log" 2>&1 & sleep 2; }
  roslaunch lite3_gazebo_sim m2_gazebo.launch gui:=false payload_dir:="$pd" \
    world:="$PRODUCT/share/lite3_gazebo_sim/worlds/m1_world.world" \
    model_path:="$PRODUCT/share/lite3_gazebo_sim" \
    gt_odom_frame:=gt_odom gt_base_frame:=gt_base gt_odom_topic:=/sim/odom_gt \
    spawn_x:=$START_X spawn_y:=$START_Y > "$case/gz.log" 2>&1 &
  python3 "$V/m2_gpu3d_cloud.py" --h 720 > "$case/relay.log" 2>&1 &
  wait_topic /rslidar_points 180 || { echo GZ_TOPIC_TIMEOUT; return 1; }
  for i in $(seq 1 140); do
    z=$(timeout 4 rostopic echo -n1 /sim/odom_gt 2>/dev/null | awk '/position:/{f=1} f&&/z:/{print $2; exit}')
    if [ -n "$z" ] && python3 -c "import sys; sys.exit(0 if abs(float('$z')-0.110)<=0.006 else 1)"; then
      stable=$((stable+1)); else stable=0; fi
    [ "$stable" -ge 3 ] && { echo GZ_SETTLED z=$z; return 0; }
    sleep 1
  done
  echo GZ_SETTLE_TIMEOUT; return 1
}

start_runner() { # case_dir
  local case="$1" i
  cd "$REPO" || return 1
  python3 "$APP_RUNNER" \
    --app "$APP" --no-gazebo --execute --interactive --port "$PORT" --timeout-s 600 \
    --out "$case/runner_nav.json" --trace-out "$case/runner_trace.json" \
    > "$case/runner.log" 2>&1 &
  for i in $(seq 1 60); do ss -ltn 2>/dev/null | grep -q ":$PORT " && break; sleep 1; done
  ( for i in $(seq 1 300); do rosparam set /use_sim_time true >/dev/null 2>&1; sleep 0.1; done ) &
  for i in $(seq 1 240); do grep -q INTERACTIVE_READY "$case/runner.log" && return 0; sleep 1; done
  echo RUNNER_NOT_READY; return 1
}

start_mapping() { # case_dir
  local case="$1" i
  roslaunch "$MAPPING_LAUNCH" \
    lio_config:="$LIO_CONFIG" \
    spawn_x:=$START_X spawn_y:=$START_Y > "$case/map.log" 2>&1 &
  for i in $(seq 1 90); do
    if rostopic list 2>/dev/null | grep -qx /Odometry && timeout 5 rostopic echo -n1 /Odometry >/dev/null 2>&1; then
      echo BASE_READY; return 0; fi
    sleep 2
  done
  echo MAPPING_TIMEOUT; return 1
}

run_one() { # case name dir
  local case="$1" dir="$2"
  rm -rf "$dir"
  mkdir -p "$dir"
  clean_stack
  local pd; pd=$(stage_payload "$dir") || return 1
  start_runner "$dir" || return 1
  settle_gz "$dir" "$pd" || return 1
  python3 "$V/m2_loop_record.py" --seconds 600 --out-jsonl "$dir/raw.jsonl" \
    --out-summary "$dir/summary.json" --goal-x $GOAL_X --goal-y $GOAL_Y > "$dir/record.log" 2>&1 &
  local RECPID=$!
  start_mapping "$dir" || return 1
  python3 "$V/m2_idle_obstacles.py" > "$dir/idle_obstacles.log" 2>&1 &
  python3 "$V/m2_case_wait.py" loc --timeout 120 > "$dir/loc_ready.json" 2>&1
  python3 "$V/m2_wait_pose.py" --x $START_X --y $START_Y --tol 0.3 --timeout 30 > "$dir/start_pose.json" 2>&1
  echo START_POSE=$(head -c 200 "$dir/start_pose.json")

  case "$case" in
    normal)
      python3 "$V/m2_goal_retry.py" --x $GOAL_X --y $GOAL_Y --events "$dir/m2_goal_retry.jsonl" > "$dir/goal.json" 2>&1
      cat "$dir/goal.json"
      python3 "$V/m2_case_wait.py" arrival --timeout 160 --settle-s 6 --tol $TOL \
        --x $GOAL_X --y $GOAL_Y --out "$dir/arrival.json" > "$dir/arrival_stdout.json" 2>&1
      echo ARR_RC=$?; sleep 8
      ;;
    obstacle)
      python3 "$V/m2_obstacle_inject.py" --events "$dir/obstacle_events.jsonl" > "$dir/obstacles.log" 2>&1 &
      python3 "$V/m2_goal_retry.py" --x $GOAL_X --y $GOAL_Y --events "$dir/m2_goal_retry.jsonl" > "$dir/goal.json" 2>&1
      cat "$dir/goal.json"
      python3 "$V/m2_case_wait.py" arrival --timeout 90 --settle-s 6 --tol $TOL \
        --x $GOAL_X --y $GOAL_Y --out "$dir/arrival.json" > "$dir/arrival_stdout.json" 2>&1
      echo ARR_RC=$?; sleep 25
      ;;
    cancel)
      python3 "$V/m2_cancel_trigger.py" --events "$dir/cancel_events.jsonl" > "$dir/cancel_trigger.log" 2>&1 &
      python3 "$V/m2_goal_retry.py" --x $GOAL_X --y $GOAL_Y --events "$dir/m2_goal_retry.jsonl" > "$dir/goal.json" 2>&1
      cat "$dir/goal.json"
      # 等取消事件真正发生（运动中触发），再等 6 s 让旧任务重放窗口过去
      for i in $(seq 1 120); do grep -q 'cancel_sent' "$dir/cancel_events.jsonl" 2>/dev/null && break; sleep 1; done
      echo CANCEL_EVENT=$(cat "$dir/cancel_events.jsonl" 2>/dev/null | head -c 160)
      # 观察窗 10 s（仿真）满后再发合法新任务：24 s 墙钟 ≈ 12 s 仿真（RTF≈0.5）
      sleep 24
      # 合法新任务：以更高 mission 下发同目标（mission 9），验证可正常启动
      python3 "$V/m2_operator_goal.py" --x $GOAL_X --y $GOAL_Y --mission 9 > "$dir/new_task.json" 2>&1
      cat "$dir/new_task.json"
      # 轮询 GT 位移（新任务实际启动的证据），最多 90 s 墙钟
      python3 - "$dir" > "$dir/new_task_watch.json" 2>&1 <<'PYT'
import json, math, sys, time
import rospy
from nav_msgs.msg import Odometry
state = {'p': None}
def cb(m):
    p = m.pose.pose.position
    state['p'] = (p.x, p.y)
rospy.init_node('m2_new_task_watch', anonymous=True)
rospy.Subscriber('/sim/odom_gt', Odometry, cb, queue_size=20)
deadline = time.monotonic() + 90
base = None
while not rospy.is_shutdown() and time.monotonic() < deadline:
    p = state['p']
    if p is not None:
        if base is None:
            base = p
        elif math.hypot(p[0]-base[0], p[1]-base[1]) > 0.2:
            print(json.dumps({'ok': True, 'moved_m': round(math.hypot(p[0]-base[0], p[1]-base[1]), 3)}))
            break
    time.sleep(0.2)
else:
    print(json.dumps({'ok': False, 'reason': 'E_NEW_TASK_NO_MOTION'}))
PYT
      ;;
    locloss)
      python3 "$V/m2_loc_loss_trigger.py" --events "$dir/locloss_events.jsonl" \
        --restart-log "$dir/locloss_lio_restart.log" > "$dir/locloss_trigger.log" 2>&1 &
      python3 "$V/m2_goal_retry.py" --x $GOAL_X --y $GOAL_Y --events "$dir/m2_goal_retry.jsonl" > "$dir/goal.json" 2>&1
      cat "$dir/goal.json"
      sleep 60
      ;;
    *) echo "unknown case $case" >&2; return 2;;
  esac

  {
    echo "PRODUCT=$PRODUCT"
    echo "ROS_PACKAGE_PATH=$ROS_PACKAGE_PATH"
    for pkg in nav_platform nav_maps lite3_local_planning nav_bt navigation_safety hdl_localization livox_laser_simulation; do
      printf '%-24s ' "$pkg"; rospack find "$pkg" 2>&1 || true
    done
    echo "--- node executables ---"
    ps -eo pid,args | grep -E '(run_local|run_topic|run_global|app_runner|sim_adapter|run_mapping|run_cmd3d|gate_relay|gazebo|roslaunch)' | grep -v grep || true
  } > "$dir/runtime_identity.txt" 2>&1

  pkill -INT -f 'app_runner.py' 2>/dev/null
  sleep 3
  kill $RECPID 2>/dev/null; wait $RECPID 2>/dev/null
  clean_stack
  python3 "$V/m2_loop_case.py" --case "$case" --dir "$dir" \
    --goal-x $GOAL_X --goal-y $GOAL_Y --tol $TOL > "$dir/result.json" 2>&1
  echo "RESULT_$(basename "$dir")=$(cat "$dir/result.json")"
}

case "$CASE" in
  all) CASES="normal obstacle cancel locloss";;
  normal|obstacle|cancel|locloss) CASES="$CASE";;
  *) echo "bad case $CASE" >&2; exit 2;;
esac

for c in $CASES; do
  for r in $(seq 1 "$RUNS"); do
    d="$OUT/${c}_r${r}"
    echo "=== CASE $c RUN $r -> $d ==="
    run_one "$c" "$d"
  done
done
echo LOOP_RUNNER_DONE