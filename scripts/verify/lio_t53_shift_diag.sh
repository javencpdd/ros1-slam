#!/usr/bin/env bash
# lio_t53_shift_diag.sh —— T-53 转向位置对照：仅把 stageA 转向触发 4.85→2.4（默认），其余同 T-52。
# 在 B 组同 Stage A 轨迹上，除既有 imu/gt/odom/cmd 探针与 state dump 外，起
# /rslidar_points 时间契约探针（header/到达时/逐点 time 范围），并保留 mapping 日志。
# 生产 launch/URDF/yaml 不改；只经 /tmp 副本设限幅与 dump。
# 用法（容器内）：NAV_INSTALL_PREFIX=<gen>/install LIO_IMU_OUT=<dir> STATE_DUMP=<file> \
#   CLOUD_OUT=<dir> DIAG_SCRIPT=/opt/ros1-slam/scripts/verify/lio_t52_turn_diag.sh \
#   bash scripts/verify/lio_stagea_imu_run.sh
set -eu
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SIM_PKG=${SIM_PKG:-/opt/ros1-slam/sim_ws/src/lite3_gazebo_sim}
SRC_G=$SIM_PKG/launch/m2_gazebo.launch
SRC_M=$SIM_PKG/launch/m2_mapping.launch
SRC_S=$SIM_PKG/verify/m2_smoke.sh
OUT_G=${T53_GAZEBO_LAUNCH:-/tmp/m2_gazebo_t53.launch}
OUT_M=${T53_MAPPING_LAUNCH:-/tmp/m2_mapping_t53.launch}
OUT_S=${T53_SMOKE:-/tmp/m2_smoke_t53.sh}
DIFF=${T53_DIFF:-/tmp/m2_t53.diff}
TURN_DIST=${T53_TURN_DIST:-2.4}
DUMP=${STATE_DUMP:-/tmp/faster_lio_state_t53.jsonl}
LIN=${T53_LIN_LIMIT:-1.0}
ANG=${T53_ANG_LIMIT:-1.0}
CLOUD_OUT=${CLOUD_OUT:-/tmp/t53_cloud}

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
sed -i 's|^SIM_PKG=.*|SIM_PKG='"$SIM_PKG"'|' "$OUT_S"
# 仅改 stageA 转向触发距离（4.85→TURN_DIST），并断言恰一处
python3 - "$OUT_S" "$TURN_DIST" <<'PY'
import sys
p=sys.argv[1]; dist=sys.argv[2]
s=open(p).read()
old="S['odom'].pose.pose.position.x - sx >= 4.85"
if s.count(old)!=1: raise SystemExit('turn trigger count != 1: %d'%s.count(old))
s=s.replace(old,"S['odom'].pose.pose.position.x - sx >= "+dist,1)
open(p,'w').write(s)
PY
sed -i "s|roslaunch lite3_gazebo_sim m2_gazebo.launch|roslaunch $OUT_G|" "$OUT_S"
sed -i "s|roslaunch lite3_gazebo_sim m2_mapping.launch|roslaunch $OUT_M|" "$OUT_S"
diff -u "$SRC_G" "$OUT_G" > "$DIFF" || true
diff -u "$SRC_M" "$OUT_M" >> "$DIFF" || true
diff -u "$SRC_S" "$OUT_S" >> "$DIFF" || true
sha256sum "$SRC_G" "$OUT_G" "$SRC_M" "$OUT_M" "$SRC_S" "$OUT_S" "$DIFF"

mkdir -p "$CLOUD_OUT"
python3 "$HERE/lio_t52_cloud_probe.py" --out "$CLOUD_OUT" --duration "${CLOUD_DURATION:-320}" \
  > "$CLOUD_OUT/probe.log" 2>&1 &
echo $! > "$CLOUD_OUT/probe.pid"
echo "[t53] turn_dist=$TURN_DIST cloud probe pid=$(cat "$CLOUD_OUT/probe.pid") out=$CLOUD_OUT"
if [ "${T53_DRY:-0}" = "1" ]; then echo "[t53] dry-run ok"; exit 0; fi
exec bash "$OUT_S" stageA