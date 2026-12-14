#!/usr/bin/env bash
# lio_offline_bag_deskew_replay.sh —— T-20261209-12：离线回放单跑（bag → 仓外诊断二进制）。
# 诊断工装：只读 bag + 仓外 /tmp 编译件；不改仓库 launch/world/阈值/生产配置/安装代际。
# 唯一变量＝环境变量 DESKEW_EN（1=逐点去畸变原样执行；0=UndistortPcl 跳过逐点旋转）。
# 用法（sim 容器内）：
#   RUN_NAME=A1 DESKEW_EN=1 bash scripts/verify/lio_offline_bag_deskew_replay.sh
set -u

RUN_NAME=${RUN_NAME:?需要 RUN_NAME}
# BACKEND=outrepo：仓外 DESKEW_EN 二进制（默认）；BACKEND=gen：安装代际原装二进制（等价性对照，无需 DESKEW_EN）。
BACKEND=${BACKEND:-outrepo}
case "$BACKEND" in outrepo|gen) ;; *) echo "BACKEND 需 outrepo|gen" >&2; exit 2 ;; esac
export BACKEND
if [ "$BACKEND" = "outrepo" ]; then
  DESKEW_EN=${DESKEW_EN:?需要 DESKEW_EN（1/0）}
  case "$DESKEW_EN" in 1|0) ;; *) echo "DESKEW_EN 需 1/0" >&2; exit 2 ;; esac
else
  DESKEW_EN=${DESKEW_EN:-1}
fi

ROOT=${ROOT:-/opt/ros1-slam}
TOPIC_DIR=${TOPIC_DIR:-$ROOT/note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07}
OUT_ROOT=${OUT_ROOT:-$TOPIC_DIR/evidence_offline_bag}
GEN=${GEN:-b4dec08eb242294adb628bdf39bbedb88a5acc60d7cc1e664af3a7d9fabc3373}
BAG=${BAG:-$TOPIC_DIR/evidence_turn_bag/run1/turn_raw.bag}
OUTREPO=${OUTREPO:-/tmp/outrepo_ws}
SIM_PKG=${SIM_PKG:-$ROOT/subprojects/simulation/ws/src/lite3_gazebo_sim}
PORT=${PORT:-11321}
RATE=${RATE:-0.5}
CLOCK_HZ=${CLOCK_HZ:-1000}
PLAY_TIMEOUT=${PLAY_TIMEOUT:-900}
NODE_TIMEOUT=${NODE_TIMEOUT:-180}
PLAY_TOPICS=${PLAY_TOPICS:-/rslidar_points /livox/imu /sim/odom_gt}
REC_TOPICS=${REC_TOPICS:-/Odometry /cloud_registered /sim/odom_gt}
LAUNCH_ARGS=${LAUNCH_ARGS:-}

BASE="$OUT_ROOT/$RUN_NAME"
WORK=${WORK:-/tmp/offline_bag_deskew/$RUN_NAME}
LAUNCH="$WORK/m2_mapping_replay.launch"
PROBE="$BASE/update_probe.jsonl"
mkdir -p "$BASE" "$WORK/Log"
: > "$BASE/run.log"
log() { echo "[$(date -u +%H:%M:%S)] $*" | tee -a "$BASE/run.log"; }
START_UTC=$(date -u +%Y-%m-%dT%H:%M:%SZ)
RC=0

# 独立 master：容器基础环境带 ROS_MASTER_URI=11313/11311，必须显式钉到本卡端口。
export ROS_MASTER_URI="http://127.0.0.1:$PORT"
unset GAZEBO_MASTER_URI || true

# ---------------- 预检（仓外编译件 / 安装代际 / bag） ----------------
{
  echo "== preflight $(date -u +%FT%TZ) =="
  echo "-- backend: $BACKEND"
  echo "-- outrepo_ws sources"
  sha256sum "$OUTREPO/src/faster_lio/include/imu_processing.hpp" "$OUTREPO/src/faster_lio/src/laser_mapping.cc"
  echo "-- outrepo_ws lib"
  sha256sum "$OUTREPO/devel/lib/libfaster_lio.so"
  echo "-- deskew receipts in lib (期望 2)"
  strings "$OUTREPO/devel/lib/libfaster_lio.so" | grep -c "offline-bag] per-point deskew" || true
  echo "-- bag"
  sha256sum "$BAG"
  echo "-- install prefix"
  ls -d "$ROOT/workspaces/navigation/x86_sim/x86_64/$GEN/install"
} > "$BASE/preflight.txt" 2>&1

# ---------------- 环境：安装代际 +（可选）仓外 faster_lio 覆盖 ----------------
set +u
source /opt/ros/noetic/setup.bash
source "$ROOT/workspaces/navigation/x86_sim/x86_64/$GEN/install/setup.bash"
set -u
if [ "$BACKEND" = "outrepo" ]; then
  export ROS_PACKAGE_PATH="$OUTREPO/src:$ROS_PACKAGE_PATH"
  export LD_LIBRARY_PATH="$OUTREPO/devel/lib:$LD_LIBRARY_PATH"
  export CMAKE_PREFIX_PATH="$OUTREPO/devel:$CMAKE_PREFIX_PATH"
fi
export DESKEW_EN
# roslaunch 默认 cwd=ROS_HOME、roslog 落 ROS_LOG_DIR；容器基础环境指向仓库内 .ros/ 与 logs/，
# 本卡把两者钉到 /tmp 工作区，避免日志与退出时的 traj 落进仓库。
export ROS_HOME="$WORK/ros_home"
export ROS_LOG_DIR="$WORK/roslogs"
mkdir -p "$ROS_HOME/Log" "$ROS_LOG_DIR"

{
  echo "rospack_faster_lio=$(rospack find faster_lio 2>&1)"
  echo "rospack_faster_lio_adapter=$(rospack find faster_lio_adapter 2>&1)
  echo "rospack_lite3_bringup=$(rospack find lite3_bringup 2>&1)""
  python3 -c 'import roslib.packages as p; print("find_node=" + str(p.find_node("faster_lio", "run_mapping_online")))'
} > "$BASE/resolve.txt" 2>&1
if [ "$BACKEND" = "outrepo" ]; then
  if ! grep -q "outrepo_ws/devel/lib/faster_lio/run_mapping_online" "$BASE/resolve.txt"; then
    log "解析失败：run_mapping_online 未指向仓外编译件"; RC=3
  fi
else
  if ! grep -q "x86_sim/x86_64/$GEN/install/lib/faster_lio/run_mapping_online" "$BASE/resolve.txt"; then
    log "解析失败：run_mapping_online 未指向安装代际"; RC=3
  fi
fi

# ---------------- /tmp launch 副本：注入 update probe + 钉外参类型 ----------------
# 背景（T-20261209-12 诊断）：仓内 launch 用 <param value="[1.0, ...]"/> 设零外参，
# roslaunch auto 类型把该值存成**字符串**；节点 nh.param<std::vector<double>> 读不到
# 而回退空 vector，MatFromArray 越界读垃圾 ⇒ 逐点去畸变全 NaN（回放/实跑同源隐患）。
# 本副本按 launch 注释本意（sim_extrinsic_zero=true）改用 <rosparam> YAML 块，参数以列表
# 实载；仅改 /tmp 副本，仓内 launch 一字不动。
if [ "$RC" = "0" ]; then
  cp "$SIM_PKG/launch/m2_mapping.launch" "$LAUNCH"
  python3 - "$LAUNCH" "$PROBE" <<'PY'
import re
import sys
path, probe = sys.argv[1], sys.argv[2]
s = open(path).read()
needle = '  <param name="/publish/tf_imu_frame" value="lio_body_raw"/>'
if needle not in s:
    raise SystemExit('rosparam line not found')
s = s.replace(needle, needle +
              '\n  <param name="debug/update_probe_en" value="true"/>' +
              '\n  <param name="debug/update_probe_path" value="' + probe + '"/>', 1)
s, nr = re.subn(r'<param[^>]*name="mapping/extrinsic_R"[^>]*/>',
                '<rosparam if="$(arg sim_extrinsic_zero)">\n'
                'mapping/extrinsic_R: [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]\n'
                'mapping/extrinsic_T: [0.0, 0.0, 0.0]\n'
                '  </rosparam>', s, count=1, flags=re.S)
s, nt = re.subn(r'<param[^>]*name="mapping/extrinsic_T"[^>]*/>\s*', '', s, count=1, flags=re.S)
if nr != 1 or nt != 1:
    raise SystemExit('extrinsic param pin failed nr=%d nt=%d' % (nr, nt))
open(path, 'w').write(s)
PY
  diff -u "$SIM_PKG/launch/m2_mapping.launch" "$LAUNCH" > "$BASE/launch.diff" || true
  sha256sum "$SIM_PKG/launch/m2_mapping.launch" "$LAUNCH" >> "$BASE/preflight.txt" 2>&1
fi

# ---------------- 清理 ----------------
kill_tree() {
  local sig=$1; shift
  local p
  for p in "$@"; do
    [ -n "$p" ] || continue
    kill -"$sig" "$p" 2>/dev/null || true
  done
}
sweep() {
  local sig=$1
  local p
  for p in $(pgrep -f "$WORK" 2>/dev/null || true); do kill -"$sig" "$p" 2>/dev/null || true; done
  for p in $(pgrep -f "rosmaster.*$PORT" 2>/dev/null || true); do kill -"$sig" "$p" 2>/dev/null || true; done
  for p in $(pgrep -f "roscore -p $PORT" 2>/dev/null || true); do kill -"$sig" "$p" 2>/dev/null || true; done
  for p in $(pgrep -f "run_mapping_online" 2>/dev/null || true); do
    case "$(readlink /proc/$p/cwd 2>/dev/null || true)" in
      "$WORK"*) kill -"$sig" "$p" 2>/dev/null || true ;;
    esac
  done
}
cleanup() {
  [ "${PLAY_PID:-}" ] && kill -INT "$PLAY_PID" 2>/dev/null || true
  [ "${REC_PID:-}" ] && kill -INT "$REC_PID" 2>/dev/null || true
  [ "${LAUNCH_PID:-}" ] && kill -INT "$LAUNCH_PID" 2>/dev/null || true
  for i in $(seq 1 40); do
    alive=0
    for p in ${PLAY_PID:-} ${REC_PID:-} ${LAUNCH_PID:-}; do
      [ -n "$p" ] && kill -0 "$p" 2>/dev/null && alive=1
    done
    [ "$alive" = "0" ] && break
    sleep 0.5
  done
  sweep INT
  sleep 2
  sweep KILL
  [ "${ROSCORE_PID:-}" ] && kill -INT "$ROSCORE_PID" 2>/dev/null || true
  sleep 1
  [ "${ROSCORE_PID:-}" ] && kill -KILL "$ROSCORE_PID" 2>/dev/null || true
  sweep KILL
  {
    echo "# exitclean @$(date -u +%FT%TZ) run=$RUN_NAME port=$PORT"
    echo "PORT_LISTEN_AFTER=$(ss -ltnup 2>/dev/null | grep -c ":$PORT\b" || true)"
    echo "PROC_WORK_LEFT=$(pgrep -f "$WORK" 2>/dev/null | wc -l)"
    echo "PROC_MASTER_LEFT=$(pgrep -f "rosmaster.*$PORT" 2>/dev/null | wc -l)"
    echo "PROC_MAPPING_LEFT=$(pgrep -f run_mapping_online 2>/dev/null | wc -l)"
    echo "MASTER_REACHABLE=$(timeout 3 rosnode list >/dev/null 2>&1 && echo yes || echo no)"
    echo "--- ss 端口段"
    ss -ltnup 2>/dev/null | grep ":$PORT\b" || echo "(无监听)"
  } > "$BASE/exitclean.txt" 2>&1
}

# ---------------- roscore ----------------
if [ "$RC" = "0" ]; then
  setsid roscore -p "$PORT" > "$BASE/roscore.out" 2>&1 &
  ROSCORE_PID=$!
  for i in $(seq 1 60); do timeout 2 rosnode list >/dev/null 2>&1 && break; sleep 0.5; done
  if ! timeout 3 rosnode list >/dev/null 2>&1; then log "roscore 未起来"; RC=4; fi
fi
if [ "$RC" = "0" ]; then
  timeout 5 rosparam set /use_sim_time true
  PORT_UP=$(ss -ltn 2>/dev/null | grep -c ":$PORT\b" || true)
  echo "PORT_LISTEN_WHILE_UP=$PORT_UP" > "$BASE/port_positive_control.txt"
fi

# ---------------- roslaunch（mapping + 静态 TF） ----------------
if [ "$RC" = "0" ]; then
  # shellcheck disable=SC2086
  ( cd "$WORK" && exec setsid roslaunch "$LAUNCH" $LAUNCH_ARGS ) > "$BASE/console.out" 2>&1 &
  sleep 2
  LAUNCH_PID=$(pgrep -f "roslaunch $LAUNCH" | head -1 || true)
  NODE_PID=""
  for i in $(seq 1 $((NODE_TIMEOUT * 2))); do
    if timeout 3 rosnode list 2>/dev/null | grep -q faster_lio_online; then
      NODE_PID=$(pgrep -f run_mapping_online | head -1 || true)
      [ -n "$NODE_PID" ] && break
    fi
    sleep 0.5
  done
  if [ -z "$NODE_PID" ]; then log "mapping 节点未就绪"; RC=5; fi
fi

# ---------------- 参数实载与库路径 ----------------
if [ "$RC" = "0" ]; then
  LIB=$(grep -m1 -o '/[^ ]*libfaster_lio.so' "/proc/$NODE_PID/maps" 2>/dev/null || true)
  {
    for k in /use_sim_time /esti_plane_threshold /faster_lio_online/esti_plane_threshold \
             /debug/update_probe_en /debug/update_probe_path /debug/robust_residual_en \
             /debug/state_dump_en /common/lid_topic /common/imu_topic /common/time_sync_en \
             /preprocess/lidar_type /preprocess/scan_line /preprocess/time_scale /preprocess/blind \
             /filter_size_surf /max_iteration /mapping/extrinsic_est_en \
             /mapping/extrinsic_R /mapping/extrinsic_T \
             /pcd_save/pcd_save_en /publish/tf_imu_frame; do
      printf '%s=%s\n' "$k" "$(timeout 3 rosparam get "$k" 2>/dev/null || echo '<unset>')"
    done
    python3 - <<'PY' 2>&1 || true
import rospy
for k in ('/mapping/extrinsic_R', '/mapping/extrinsic_T'):
    print('type%s=%s size=%s' % (k, type(rospy.get_param(k, None)).__name__,
                                 len(rospy.get_param(k, []) or [])))
PY
    printf 'BACKEND=%s\n' "$BACKEND"
    printf 'LAUNCH_ARGS=%s\n' "${LAUNCH_ARGS:-<none>}"
    printf 'DESKEW_EN_env=%s\n' "${DESKEW_EN:-<unset>}"
    printf 'node_pid=%s\n' "$NODE_PID"
    printf 'node_cwd=%s\n' "$(readlink /proc/$NODE_PID/cwd 2>/dev/null || echo '<unknown>')"
    printf 'libfaster_lio_map=%s\n' "${LIB:-<unknown>}"
    [ -n "$LIB" ] && sha256sum "$LIB"
  } > "$BASE/params.txt" 2>&1
  if [ "$BACKEND" = "outrepo" ]; then
    if [ -z "$LIB" ] || ! printf '%s' "$LIB" | grep -q outrepo_ws; then
      log "实载库不是仓外编译件：$LIB"; RC=6
    fi
  else
    if [ -z "$LIB" ] || ! printf '%s' "$LIB" | grep -q "x86_sim/x86_64/$GEN/install"; then
      log "实载库不是安装代际：$LIB"; RC=6
    fi
  fi
fi

# ---------------- 订阅门控 ----------------
SUB_OK=0
if [ "$RC" = "0" ]; then
  for i in $(seq 1 120); do
    A=$(timeout 3 rostopic info /rslidar_points 2>/dev/null | grep -c faster_lio_online || true)
    B=$(timeout 3 rostopic info /livox/imu 2>/dev/null | grep -c faster_lio_online || true)
    if [ "${A:-0}" -ge 1 ] && [ "${B:-0}" -ge 1 ]; then SUB_OK=1; break; fi
    sleep 0.5
  done
  {
    echo "== rostopic list -v =="; timeout 5 rostopic list -v 2>&1
    echo "== rostopic info /rslidar_points =="; timeout 5 rostopic info /rslidar_points 2>&1
    echo "== rostopic info /livox/imu =="; timeout 5 rostopic info /livox/imu 2>&1
    echo "== rosnode list =="; timeout 5 rosnode list 2>&1
    echo "sub_gate_ok=$SUB_OK"
  } > "$BASE/topics.txt" 2>&1
  if [ "$SUB_OK" != "1" ]; then log "订阅门控未过"; RC=7; fi
fi

# ---------------- 录 + 放 ----------------
if [ "$RC" = "0" ]; then
  # shellcheck disable=SC2086
  setsid rosbag record -O "$WORK/replay_out.bag" $REC_TOPICS > "$BASE/record.out" 2>&1 &
  sleep 3
  REC_PID=$(pgrep -f "rosbag record.*replay_out.bag" | head -1 || true)
  log "play 开始 rate=$RATE clock_hz=$CLOCK_HZ topics=$PLAY_TOPICS"
  # bag 必须放在 --topics 之前：rosbag play 的 --topics 回调会吞掉其后所有非选项参数。
  # shellcheck disable=SC2086
  setsid rosbag play "$BAG" --clock --hz "$CLOCK_HZ" -r "$RATE" -d 1 --queue 1000 \
    --wait-for-subscribers --topics $PLAY_TOPICS > "$BASE/play.out" 2>&1 &
  PLAY_PID=$!
  for i in $(seq 1 $((PLAY_TIMEOUT * 2))); do
    kill -0 "$PLAY_PID" 2>/dev/null || break
    sleep 0.5
  done
  if kill -0 "$PLAY_PID" 2>/dev/null; then
    log "play 超时，强制结束"; RC=8
    kill -INT "$PLAY_PID" 2>/dev/null || true
    sleep 2
    kill -KILL "$PLAY_PID" 2>/dev/null || true
  fi
  wait "$PLAY_PID" 2>/dev/null || true
  log "play 结束 rc=$?"
  sleep 3
fi

cleanup

# ---------------- 收尾：录包信息 ----------------
if [ -f "$WORK/replay_out.bag" ]; then
  timeout 120 rosbag info "$WORK/replay_out.bag" > "$BASE/rosbag_info.txt" 2>&1 || true
  sha256sum "$WORK/replay_out.bag" > "$BASE/replay_out.bag.sha256" 2>&1 || true
else
  echo "replay_out.bag 缺失" > "$BASE/rosbag_info.txt"
  [ "$RC" = "0" ] && RC=9
fi

END_UTC=$(date -u +%Y-%m-%dT%H:%M:%SZ)
python3 - "$BASE" "$RUN_NAME" "$DESKEW_EN" "$GEN" "$PORT" "$RATE" "$CLOCK_HZ" "$START_UTC" "$END_UTC" "$RC" "$WORK" "$BAG" <<'PY'
import json, os, sys
base, run, deskew, gen, port, rate, hz, start, end, rc, work, bag = sys.argv[1:13]
meta = {
    "run_id": run,
    "backend": os.environ.get("BACKEND", "outrepo"),
    "deskew_en": int(deskew),
    "generation": gen,
    "master_port": int(port),
    "play_rate": float(rate),
    "clock_hz": float(hz),
    "play_topics": ["/rslidar_points", "/livox/imu", "/sim/odom_gt"],
    "record_topics": ["/Odometry", "/cloud_registered", "/sim/odom_gt"],
    "bag": bag,
    "work_dir": work,
    "started_utc": start,
    "ended_utc": end,
    "rc": int(rc),
    "note": "离线回放；唯一变量 DESKEW_EN；launch 仅注入 update probe",
}
open(os.path.join(base, "meta.json"), "w").write(json.dumps(meta, ensure_ascii=False, indent=1) + "\n")
PY
echo "$RC" > "$BASE/run.rc"
log "run=$RUN_NAME deskew=$DESKEW_EN rc=$RC"
exit "$RC"
