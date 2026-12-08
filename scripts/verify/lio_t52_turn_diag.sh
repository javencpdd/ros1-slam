#!/usr/bin/env bash
# lio_t52_turn_diag.sh —— T-52 同条件转向补录：复用 B 组代际/场景/限幅，只加诊断记录。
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
OUT_G=${T52_GAZEBO_LAUNCH:-/tmp/m2_gazebo_t52.launch}
OUT_M=${T52_MAPPING_LAUNCH:-/tmp/m2_mapping_t52.launch}
OUT_S=${T52_SMOKE:-/tmp/m2_smoke_t52.sh}
DIFF=${T52_DIFF:-/tmp/m2_t52.diff}
DUMP=${STATE_DUMP:-/tmp/faster_lio_state_t52.jsonl}
LIN=${T52_LIN_LIMIT:-1.0}
ANG=${T52_ANG_LIMIT:-1.0}
CLOUD_OUT=${CLOUD_OUT:-/tmp/t52_cloud}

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
echo "[t52] cloud probe pid=$(cat "$CLOUD_OUT/probe.pid") out=$CLOUD_OUT"
if [ "${T52_DRY:-0}" = "1" ]; then echo "[t52] dry-run ok"; exit 0; fi
exec bash "$OUT_S" stageA