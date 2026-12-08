#!/usr/bin/env bash
# lio_straight_diag.sh —— T-51 纯直行停车对照：复用 B 组代际/场景/限幅，stageS=直行 4.85 m 后
# 零指令保持（默认 24 s 墙钟，覆盖原转向窗）。生产 launch/URDF/yaml 不改；只经 /tmp 副本设参。
# 用法（容器内）：NAV_INSTALL_PREFIX=<gen>/install LIO_IMU_OUT=<dir> STATE_DUMP=<file> \
#                  DIAG_SCRIPT=/opt/ros1-slam/scripts/verify/lio_straight_diag.sh \
#                  bash scripts/verify/lio_stagea_imu_run.sh
set -eu
SIM_PKG=${SIM_PKG:-/opt/ros1-slam/sim_ws/src/lite3_gazebo_sim}
SRC_G=$SIM_PKG/launch/m2_gazebo.launch
SRC_M=$SIM_PKG/launch/m2_mapping.launch
SRC_S=$SIM_PKG/verify/m2_smoke.sh
OUT_G=${STRAIGHT_GAZEBO_LAUNCH:-/tmp/m2_gazebo_straight.launch}
OUT_M=${STRAIGHT_MAPPING_LAUNCH:-/tmp/m2_mapping_straight.launch}
OUT_S=${STRAIGHT_SMOKE:-/tmp/m2_smoke_straight.sh}
DIFF=${STRAIGHT_DIFF:-/tmp/m2_straight.diff}
DUMP=${STATE_DUMP:-/tmp/faster_lio_state.jsonl}
LIN=${STRAIGHT_LIN_LIMIT:-1.0}
ANG=${STRAIGHT_ANG_LIMIT:-1.0}
DIST=${STRAIGHT_DIST:-4.85}
HOLD=${STRAIGHT_HOLD_WALL:-24.0}

cp "$SRC_G" "$OUT_G"
python3 - "$OUT_G" "$LIN" "$ANG" <<'PY'
import sys
p=sys.argv[1]; lin=sys.argv[2]; ang=sys.argv[3]
s=open(p).read()
if '<launch>' not in s: raise SystemExit('no <launch>')
ins=('  <param name="lite3_planar_drive/lin_accel_limit" value="%s"/>\n'
     '  <param name="lite3_planar_drive/ang_accel_limit" value="%s"/>\n') % (lin, ang)
s=s.replace('<launch>', '<launch>\n'+ins, 1)
open(p,'w').write(s)
PY
cp "$SRC_M" "$OUT_M"
python3 - "$OUT_M" "$DUMP" <<'PY'
import sys
p=sys.argv[1]; dump=sys.argv[2]
s=open(p).read()
needle='  <rosparam command="load" file="$(find lite3_slam)/config/faster_lio_outdoor.yaml"/>'
if needle not in s: raise SystemExit('rosparam line not found')
s=s.replace(needle, needle + '\n  <param name="debug/state_dump_en" value="true"/>' +
            '\n  <param name="debug/state_dump_path" value="' + dump + '"/>', 1)
open(p,'w').write(s)
PY
cp "$SRC_S" "$OUT_S"
python3 - "$OUT_S" "$OUT_G" "$OUT_M" "$DIST" "$HOLD" <<'PY'
import sys
p, og, om, dist, hold = sys.argv[1:6]
s=open(p).read()
func = '''# ============ Stage S（T-51 纯直行停车；同场景/同代际/限幅 1.0） ============
stage_s() {
  SEG=S
  roslaunch __OG__ > "$LOGDIR/gazeboA.log" 2>&1 &
  wait_topic /clock 300 || { echo "FAIL S: /clock 未出"; return 1; }
  wait_topic /rslidar_points 480 || { echo "FAIL S: /rslidar_points 未出"; return 1; }
  wait_topic /livox/imu 300 || { echo "FAIL S: /livox/imu 未出"; return 1; }
  roslaunch __OM__ > "$LOGDIR/mappingA.log" 2>&1 &
  wait_topic /cloud_registered 360 || { echo "FAIL S: /cloud_registered 未出"; return 1; }
  if [ -n "${M2_SMOKE_HOOK:-}" ]; then
    echo "[hook] 执行挂载脚本：$M2_SMOKE_HOOK"
    bash "$M2_SMOKE_HOOK" || echo "[hook] 返回非零（不影响判定）"
  fi
  python3 - <<'PYEOF' > "$LOGDIR/stageS.txt" 2>&1
import math, time
import rospy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from sensor_msgs.msg import PointCloud2, Imu
rospy.init_node('m2_stage_s')
pub = rospy.Publisher('/cmd_vel', Twist, queue_size=5)
S = dict(odom=None, lio=None, iq=None, imu0=None, imu1=None, lio_hist=[])
def on_imu(m):
    S['iq'] = m.orientation
    st = m.header.stamp.to_sec()
    if S['imu0'] is None: S['imu0'] = st
    S['imu1'] = st
def on_lio(m):
    S['lio'] = m
    S['lio_hist'].append((m.pose.pose.position.x, m.pose.pose.position.y,
                          qyaw(m.pose.pose.orientation)))
rospy.Subscriber('/sim/odom_gt', Odometry, lambda m: S.update(odom=m), queue_size=2)
rospy.Subscriber('/livox/imu', Imu, on_imu, queue_size=1)
rospy.Subscriber('/Odometry', Odometry, on_lio, queue_size=5)
def qyaw(q): return math.atan2(2*(q.w*q.z+q.x*q.y), 1-2*(q.y*q.y+q.z*q.z))
def wrap(a): return (a + math.pi) % (2*math.pi) - math.pi
def drive(vx, wz): t=Twist(); t.linear.x=vx; t.angular.z=wz; pub.publish(t)
def gt_xy():
    p = S['odom'].pose.pose.position; return (p.x, p.y)
def gt_yaw(): return qyaw(S['odom'].pose.pose.orientation)
w0=time.time()
while (S['odom'] is None or S['iq'] is None or S['lio'] is None) and time.time()-w0<60:
    time.sleep(0.1)
assert S['odom'] is not None and S['iq'] is not None, 'no /sim/odom_gt or /livox/imu'
p0 = gt_xy(); yaw_gt0 = gt_yaw(); yaw_imu0 = qyaw(S['iq'])
print('SMOKE_STRAIGHT start=(%.3f,%.3f) yaw_gt0=%.3f yaw_imu0=%.3f' % (p0[0], p0[1], yaw_gt0, yaw_imu0))
DIST=__DIST__; HOLD=__HOLD__
drive(0,0); time.sleep(0.5)
tw=time.time(); done=False; travel=0.0; last=p0
while not rospy.is_shutdown() and time.time()-tw < 300.0:
    x,y = gt_xy(); travel += math.hypot(x-last[0], y-last[1]); last=(x,y)
    if x - p0[0] >= DIST:
        drive(0,0); done=True; break
    if travel > DIST + 3.0:
        drive(0,0); print('SMOKE_STRAIGHT RUNAWAY %.2f' % travel); break
    drive(0.5, 0.0); time.sleep(0.05)
out_wall = time.time()-tw
p_stop = gt_xy(); yaw_gt_stop = gt_yaw(); lio_stop = S['lio_hist'][-1] if S['lio_hist'] else None
print('SMOKE_STRAIGHT phase_straight_done=%s out_wall=%.2f travel=%.3f' % (done, out_wall, math.hypot(p_stop[0]-p0[0], p_stop[1]-p0[1])))
th=time.time(); hold_pts=[]
while not rospy.is_shutdown() and time.time()-th < HOLD:
    drive(0,0); hold_pts.append((time.time(),)+gt_xy()); time.sleep(0.05)
drive(0,0)
p_end=gt_xy(); yaw_gt_end=gt_yaw(); yaw_imu_end=qyaw(S['iq'])
# 制动滑行（零指令后 ~0.5 s 斜坡停车）不计入静止窗：参考点取零指令后 ≥1.5 s 的首个 GT 样本
hold_ref = next((pt for pt in hold_pts if pt[0]-th >= 1.5), hold_pts[0] if hold_pts else (th,)+p_stop)
hold_after = [pt for pt in hold_pts if pt[0] >= hold_ref[0]]
hold_disp = max([math.hypot(a-hold_ref[1], b-hold_ref[2]) for _,a,b in hold_after] or [0.0])
brake_disp = math.hypot(hold_ref[1]-p_stop[0], hold_ref[2]-p_stop[1])
hold_span = time.time()-th
lio_loop = None; lio_yaw = None
if len(S['lio_hist']) >= 2 and lio_stop:
    lio_loop = math.hypot(S['lio_hist'][-1][0]-S['lio_hist'][0][0], S['lio_hist'][-1][1]-S['lio_hist'][0][1])
    lio_yaw = math.degrees(wrap(S['lio_hist'][-1][2]-S['lio_hist'][0][2]))
rtf = (S['imu1']-S['imu0'])/max(time.time()-w0, 0.001) if S['imu0'] and S['imu1'] else 0.0
print('SMOKE_STRAIGHT travel=%.3f yaw_gt_deg=%.3f yaw_imu_deg=%.3f hold_disp=%.4f brake_disp=%.4f hold_s=%.1f out_wall=%.1f rtf_motion=%.3f lio_loop=%s lio_yaw_deg=%s'
      % (math.hypot(p_end[0]-p0[0], p_end[1]-p0[1]), math.degrees(wrap(yaw_gt_end-yaw_gt0)),
         math.degrees(wrap(yaw_imu_end-yaw_imu0)), hold_disp, brake_disp, hold_span, out_wall, rtf,
         ('%.3f' % lio_loop) if lio_loop is not None else 'NA',
         ('%.2f' % lio_yaw) if lio_yaw is not None else 'NA'))
PYEOF
  cat "$LOGDIR/stageS.txt"
  get() { grep -o "$1=[-0-9.e]*" "$LOGDIR/stageS.txt" | head -1 | cut -d= -f2; }
  le() { awk -v a="$1" -v b="$2" 'BEGIN{exit !(a<=b)}'; }; ge() { awk -v a="$1" -v b="$2" 'BEGIN{exit !(a>=b)}'; }
  TR=$(get travel); YA=$(get yaw_gt_deg); HD=$(get hold_disp); RF=$(get rtf_motion)
  grep -q "phase_straight_done=True" "$LOGDIR/stageS.txt" && mark 1 "S: 直行相位 done" || mark 0 "S: 直行相位未完成"
  [ -n "$TR" ] && ge "$TR" 4.8 && mark 1 "S: GT 行程 $TR m ≥4.8" || mark 0 "S: GT 行程不足/缺失 ($TR)"
  [ -n "$YA" ] && le "${YA#-}" 1.0 && mark 1 "S: GT 航向变化 ${YA}° ≤1°" || mark 0 "S: GT 航向变化超限 ($YA)"
  [ -n "$HD" ] && le "$HD" 0.01 && mark 1 "S: 保持段 GT 位移 $HD m ≤0.01" || mark 0 "S: 保持段未静止 ($HD)"
  if [ -n "$RF" ]; then ge "$RF" 0.25 && mark 1 "S0(前置): RTF $RF ≥0.25" || { echo "[INVALID] S0: RTF $RF <0.25 —— 本轮作废重跑（不计 FAIL）"; INVALID=1; }
  else echo "[INVALID] S0: rtf_motion 缺失 —— 本轮作废重跑（不计 FAIL）"; INVALID=1; fi
}

'''
for _k, _v in (('__OG__', og), ('__OM__', om), ('__DIST__', dist), ('__HOLD__', hold)):
    func = func.replace(_k, _v)
marker = '# ============ Stage B：物理闭环'
if marker not in s: raise SystemExit('stage B marker not found')
s = s.replace(marker, func + marker, 1)
old = '  stageA) stage_a; abort_mark A $? ;;'
if old not in s: raise SystemExit('stageA dispatch not found')
s = s.replace(old, '  stageS) stage_s; abort_mark S $? ;;\n' + old, 1)
open(p,'w').write(s)
PY
sed -i 's|^SIM_PKG=.*|SIM_PKG='"$SIM_PKG"'|' "$OUT_S"
diff -u "$SRC_G" "$OUT_G" > "$DIFF" || true
diff -u "$SRC_M" "$OUT_M" >> "$DIFF" || true
diff -u "$SRC_S" "$OUT_S" >> "$DIFF" || true
sha256sum "$SRC_G" "$OUT_G" "$SRC_M" "$OUT_M" "$SRC_S" "$OUT_S" "$DIFF"
if [ "${STRAIGHT_DRY:-0}" = "1" ]; then echo "[straight] dry-run ok"; exit 0; fi
exec bash "$OUT_S" stageS