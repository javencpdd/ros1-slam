#!/usr/bin/env bash
# m2_env_probe.sh —— M2 独立仿真环境 headless 探针（R4-01B）
# 用途：仅用仿真安装产物 + 已安装公共依赖 + 显式场景资产启动 M2 世界/载体/虚拟设备，
#       采集 /clock、点云、IMU、GT 读数与资源来源，然后退净并判定。
# 用法：SIM_INSTALL_PREFIX=/opt/sim-install [PUBLIC_INSTALL_PREFIX=/opt/public-install] \
#       bash m2_env_probe.sh --out /tmp/m2_env --duration 12
# 退出码：0=PASS；1=FAIL；2=前置缺件（明确打印缺哪个件）。
set -u
SIM_PREFIX="${SIM_INSTALL_PREFIX:-}"
PUBLIC_PREFIX="${PUBLIC_INSTALL_PREFIX:-}"
OUT=/tmp/m2_env
DURATION=12
WORLD=""
MODEL_PATH=/usr/share/gazebo-11/models
while [ "$#" -gt 0 ]; do
  case "$1" in
    --out) OUT="$2"; shift ;;
    --duration) DURATION="$2"; shift ;;
    --world) WORLD="$2"; shift ;;
    --model-path) MODEL_PATH="$2"; shift ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
  shift
done
mkdir -p "$OUT"
LOG="$OUT/probe.log"
RESULT="$OUT/probe_result.txt"
: > "$RESULT"
FAIL=0
fail(){ echo "[FAIL] $*" | tee -a "$RESULT"; FAIL=1; }
pass(){ echo "[PASS] $*" | tee -a "$RESULT"; }
missing(){ echo "[MISSING] $*" | tee -a "$RESULT"; FAIL=1; }

if [ -z "$SIM_PREFIX" ] || [ ! -f "$SIM_PREFIX/setup.bash" ]; then
  missing "SIM_INSTALL_PREFIX 未设置或缺少 setup.bash: '${SIM_PREFIX}'"
  exit 2
fi
SIM_SHARE="$SIM_PREFIX/share/gazebo_sim"
WORLD="${WORLD:-$SIM_SHARE/assets/maps/worlds/m1_world.world}"
[ -f "$WORLD" ] || missing "世界文件缺件: $WORLD"
[ -f "$SIM_SHARE/assets/robots/lite3/urdf/lite3_planar.urdf.xacro" ] || missing "载体 URDF 缺件: $SIM_SHARE/assets/robots/lite3/urdf/lite3_planar.urdf.xacro"
[ -f "$SIM_PREFIX/lib/liblite3_planar_drive.so" ] || missing "载体插件缺件: $SIM_PREFIX/lib/liblite3_planar_drive.so"
[ -f "$SIM_PREFIX/lib/liblivox_laser_simulation.so" ] || missing "激雷达插件缺件: $SIM_PREFIX/lib/liblivox_laser_simulation.so"
SCAN_TABLE="$SIM_PREFIX/share/livox_laser_simulation/scan_mode/mid360-real-centr.csv"
[ -f "$SCAN_TABLE" ] || missing "激光扫描表缺件: $SCAN_TABLE"
COLLECTOR="$SIM_PREFIX/lib/gazebo_sim/m2_env_collect.py"
[ -f "$COLLECTOR" ] || missing "采集器缺件: $COLLECTOR"
[ "$FAIL" = 0 ] || { echo "M2_ENV_VERDICT=FAIL_PRECHECK"; exit 2; }

source /opt/ros/noetic/setup.bash
[ -n "$PUBLIC_PREFIX" ] && [ -f "$PUBLIC_PREFIX/setup.bash" ] && source "$PUBLIC_PREFIX/setup.bash"
source "$SIM_PREFIX/setup.bash"
# Sourcing the sim install may replace (not append) the public install paths; compose explicitly
# so the run sees exactly: sim install first, public deps second, ROS base last.
SIM_DIST="$SIM_PREFIX/lib/python3/dist-packages"
PUBLIC_DIST=""
PUBLIC_SHARE=""
if [ -n "$PUBLIC_PREFIX" ]; then
  PUBLIC_DIST="$PUBLIC_PREFIX/lib/python3/dist-packages"
  PUBLIC_SHARE="$PUBLIC_PREFIX/share"
  export PYTHONPATH="$SIM_DIST:$PUBLIC_DIST:${PYTHONPATH:-}"
  export LD_LIBRARY_PATH="$SIM_PREFIX/lib:$PUBLIC_PREFIX/lib:${LD_LIBRARY_PATH:-}"
  export CMAKE_PREFIX_PATH="$SIM_PREFIX:$PUBLIC_PREFIX:${CMAKE_PREFIX_PATH:-}"
  export ROS_PACKAGE_PATH="$SIM_PREFIX/share:$PUBLIC_SHARE:${ROS_PACKAGE_PATH:-}"
else
  export PYTHONPATH="$SIM_DIST:${PYTHONPATH:-}"
  export LD_LIBRARY_PATH="$SIM_PREFIX/lib:${LD_LIBRARY_PATH:-}"
  export ROS_PACKAGE_PATH="$SIM_PREFIX/share:${ROS_PACKAGE_PATH:-}"
fi

GAZEBO_SETUP=$(rospack find gazebo_ros 2>/dev/null || true)
[ -n "$GAZEBO_SETUP" ] || missing "公共依赖缺 gazebo_ros"
LITE3_DRIVERS=$(rospack find drivers 2>/dev/null || true)
[ -n "$LITE3_DRIVERS" ] || missing "公共依赖缺 drivers（sim_adapter 载体桥）"
SIM_FOUND=$(rospack find gazebo_sim 2>/dev/null || true)
echo "[TRACE] rospack gazebo_sim=$SIM_FOUND" | tee -a "$RESULT"
echo "[TRACE] rospack drivers=$LITE3_DRIVERS" | tee -a "$RESULT"
[ "$SIM_FOUND" = "$SIM_SHARE" ] || fail "rospack gazebo_sim=$SIM_FOUND 期望=$SIM_SHARE"
if [ ! -e /opt/ros1-slam/ws/src ] && [ -z "$(ls -A /opt/ros1-slam/navigation 2>/dev/null)" ]; then
  pass "源码树(/opt/ros1-slam/ws/src)与旧 navigation 已遮蔽"
else
  fail "隔离面未成立：ws/src 或 navigation 内容可见"
fi
case "$SIM_FOUND" in
  /opt/ros1-slam/ws/*|/opt/ros1-slam/navigation/*) fail "仿真包解析到源码/旧空间: $SIM_FOUND" ;;
esac
[ "$FAIL" = 0 ] || { echo "M2_ENV_VERDICT=FAIL_PRECHECK"; exit 2; }

export ROS_MASTER_URI=http://127.0.0.1:11313
export GAZEBO_MASTER_URI=http://127.0.0.1:11345
export NAV_INSTALL_PREFIX="$SIM_PREFIX"
export GAZEBO_PLUGIN_PATH="$SIM_PREFIX/lib:/opt/ros/noetic/lib"
export GAZEBO_MODEL_PATH="$MODEL_PATH:/usr/share/gazebo-11/models"
export ROS_HOME="$OUT/ros_home"; mkdir -p "$ROS_HOME"
if ss -ltn 2>/dev/null | grep -qE ':(11313|11345)\b'; then
  fail "端口 11313/11345 已被占用，拒绝启动"
  echo "M2_ENV_VERDICT=FAIL_PORTS"; exit 2
fi

roslaunch gazebo_sim m2_gazebo.launch \
  gui:=false world:="$WORLD" model_path:="$MODEL_PATH" \
  gt_odom_frame:=gt_odom gt_base_frame:=gt_base gt_odom_topic:=/sim/odom_gt \
  > "$LOG" 2>&1 &
LAUNCH_PID=$!
cleanup(){
  kill -INT "$LAUNCH_PID" 2>/dev/null || true
  for _ in $(seq 1 20); do kill -0 "$LAUNCH_PID" 2>/dev/null || break; sleep 0.5; done
  kill -TERM "$LAUNCH_PID" 2>/dev/null || true
  sleep 2
  pkill -INT -f "rosmaster --core -p 11313" 2>/dev/null || true
  pkill -INT -f "gzserver.*m1_world" 2>/dev/null || true
  sleep 3
  pkill -TERM -f "rosmaster --core -p 11313" 2>/dev/null || true
  pkill -TERM -f "gzserver.*m1_world" 2>/dev/null || true
  sleep 1
}
trap cleanup EXIT INT TERM

READY=0
for _ in $(seq 1 60); do
  if rostopic list >/dev/null 2>&1 && rostopic list 2>/dev/null | grep -qx /clock; then READY=1; break; fi
  kill -0 "$LAUNCH_PID" 2>/dev/null || break
  sleep 1
done
if [ "$READY" != 1 ]; then
  fail "启动窗内未出现 /clock；tail:"
  tail -40 "$LOG" | tee -a "$RESULT"
  echo "M2_ENV_VERDICT=FAIL_START"; exit 1
fi

# 资源来源：世界、模型、插件、激光扫描表（先等虚拟设备出帧再采，避开启动装配窗口）
for _ in $(seq 1 90); do
  if rostopic list 2>/dev/null | grep -qx /livox/imu && rostopic list 2>/dev/null | grep -qx /livox/lidar; then break; fi
  kill -0 "$LAUNCH_PID" 2>/dev/null || break
  sleep 1
done
sleep 3
GZSERVER_PIDS=$(pgrep -f "gzserver.*m1_world" || true)
if [ -n "$GZSERVER_PIDS" ]; then
  : > "$OUT/resource_sources.txt"
  for _pid in $GZSERVER_PIDS; do
    echo "[TRACE] gzserver_pid=$_pid" | tee -a "$RESULT" "$OUT/resource_sources.txt"
    tr '\0' ' ' < "/proc/$_pid/cmdline" | tee -a "$OUT/resource_sources.txt"; echo | tee -a "$OUT/resource_sources.txt"
    grep -aoE '/[^ ]*liblite3_planar_drive\.so' "/proc/$_pid/maps" 2>/dev/null | sort -u | tee -a "$RESULT" "$OUT/resource_sources.txt"
    grep -aoE '/[^ ]*liblivox_laser_simulation\.so' "/proc/$_pid/maps" 2>/dev/null | sort -u | tee -a "$RESULT" "$OUT/resource_sources.txt"
  done
else
  fail "未找到 gzserver 进程"
fi
grep -a "load csv file name:" "$LOG" | tail -1 | tee -a "$RESULT" "$OUT/resource_sources.txt" || fail "日志未见激光扫描表加载行"
sha256sum "$WORLD" "$SIM_SHARE/assets/robots/lite3/urdf/lite3_planar.urdf.xacro" "$SIM_PREFIX/lib/liblite3_planar_drive.so" "$SIM_PREFIX/lib/liblivox_laser_simulation.so" "$SCAN_TABLE" 2>/dev/null | tee -a "$OUT/resource_sources.txt" || true
timeout 10 rosservice call /gazebo/get_world_properties "{}" > "$OUT/world_properties.txt" 2>&1 || timeout 10 gz model -m > "$OUT/world_properties.txt" 2>&1 || true
grep -q "lite3_planar" "$OUT/world_properties.txt" || fail "世界模型清单未见 lite3_planar（见 world_properties.txt）"
rosnode list > "$OUT/nodes.txt" 2>&1 || true
if grep -qE 'faster_lio|hdl_|move_base|teb|bt_|safety|cmd_vel_mux|scan_planner|global_planner' "$OUT/nodes.txt"; then
  fail "出现业务节点：$(grep -E 'faster_lio|hdl_|move_base|teb|bt_|safety|cmd_vel_mux|scan_planner|global_planner' "$OUT/nodes.txt" | tr '\n' ' ')"
else
  pass "仅仿真节点（$(tr '\n' ' ' < "$OUT/nodes.txt")）"
fi

python3 "$COLLECTOR" --duration "$DURATION" --out "$OUT/collect.json" > "$OUT/collect.stdout" 2>&1
COLLECT_RC=$?
[ "$COLLECT_RC" = 0 ] || fail "采集器 rc=$COLLECT_RC（见 collect.stdout）"

python3 - "$OUT/collect.json" <<'PY' | tee -a "$RESULT"
import json, sys
d = json.load(open(sys.argv[1]))
t = d['topics']
def show(name):
    v = t.get(name, {})
    print('%s count=%s rate_src=%s frames=%s' % (name, v.get('count'), v.get('rate_by_source_stamp_hz'), v.get('frames')))
show('clock'); show('livox_lidar'); show('rslidar_points'); show('livox_imu'); show('sim_odom_gt')
print('tf_gt_odom_to_gt_base=%s child=%s' % (d.get('tf_gt_odom_to_gt_base'), t.get('sim_odom_gt', {}).get('child_frames')))
PY

python3 - "$OUT/collect.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1])); t = d['topics']; bad = []
clock = t.get('clock', {})
if not clock.get('count') or clock.get('last_stamp') is None or clock.get('last_stamp') <= clock.get('first_stamp'):
    bad.append('clock 未推进')
for name, minimum in (('livox_lidar', 10), ('rslidar_points', 10), ('livox_imu', 600)):
    v = t.get(name, {})
    if (v.get('count') or 0) < minimum:
        bad.append('%s 帧数 %s < %s' % (name, v.get('count'), minimum))
    if (v.get('rate_by_source_stamp_hz') or 0) < (5 if name != 'livox_imu' else 100):
        bad.append('%s 源时间戳频率 %.2f 过低' % (name, v.get('rate_by_source_stamp_hz') or 0))
for name in ('livox_lidar', 'rslidar_points', 'livox_imu'):
    frames = t.get(name, {}).get('frames') or []
    if frames != ['rslidar']:
        bad.append('%s 坐标系 %s 期望 [rslidar]' % (name, frames))
odom = t.get('sim_odom_gt', {})
if odom.get('frames') != ['gt_odom'] or odom.get('child_frames') != ['gt_base']:
    bad.append('GT 帧域 %s/%s 期望 gt_odom/gt_base' % (odom.get('frames'), odom.get('child_frames')))
if not d.get('tf_gt_odom_to_gt_base'):
    bad.append('TF gt_odom->gt_base 不可查')
print('COLLECT_BAD=' + ('; '.join(bad) if bad else 'NONE'))
raise SystemExit(1 if bad else 0)
PY
[ "$?" = 0 ] || FAIL=1

cleanup
trap - EXIT INT TERM
LEFT_PORTS=$(ss -ltn 2>/dev/null | grep -E ':(11313|11345)\b' || true)
LEFT_PROCS=$(pgrep -af 'rosmaster --core -p 11313|gzserver.*m1_world|m2_env_collector|sim_adapter.py' || true)
[ -z "$LEFT_PORTS" ] && pass "端口 11313/11345 已释放" || fail "端口未释放: $LEFT_PORTS"
[ -z "$LEFT_PROCS" ] && pass "本次进程已退净" || fail "进程未退净: $LEFT_PROCS"

if [ "$FAIL" = 0 ]; then
  echo "M2_ENV_VERDICT=PASS" | tee -a "$RESULT"
else
  echo "M2_ENV_VERDICT=FAIL" | tee -a "$RESULT"
fi
exit "$FAIL"