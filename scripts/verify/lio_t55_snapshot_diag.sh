#!/usr/bin/env bash
# lio_t55_snapshot_diag.sh —— T-55 快照时间基线 A/B：T-54 诊断链 + time 清零 relay，mapping 经 /tmp lid_topic 消费 relayed 话题。
# 在 B 组同 Stage A 轨迹上，除既有 imu/gt/odom/cmd 探针与 state dump 外，起
# /rslidar_points 时间契约探针（header/到达时/逐点 time 范围），并保留 mapping 日志。
# 生产 launch/URDF/yaml 不改；只经 /tmp 副本设限幅与 dump。
# 用法（容器内）：NAV_INSTALL_PREFIX=<gen>/install LIO_IMU_OUT=<dir> STATE_DUMP=<file> \
#   CLOUD_OUT=<dir> DIAG_SCRIPT=/opt/ros1-slam/scripts/verify/lio_t54_update_diag.sh \
#   bash scripts/verify/lio_stagea_imu_run.sh
set -eu
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SIM_PKG=${SIM_PKG:-/opt/ros1-slam/sim_ws/src/lite3_gazebo_sim}
SRC_G=$SIM_PKG/launch/m2_gazebo.launch
SRC_M=$SIM_PKG/launch/m2_mapping.launch
SRC_S=$SIM_PKG/verify/m2_smoke.sh
OUT_G=${T55_GAZEBO_LAUNCH:-/tmp/m2_gazebo_t55.launch}
OUT_M=${T55_MAPPING_LAUNCH:-/tmp/m2_mapping_t55.launch}
OUT_S=${T55_SMOKE:-/tmp/m2_smoke_t55.sh}
DIFF=${T55_DIFF:-/tmp/m2_t55.diff}
DUMP=${STATE_DUMP:-/tmp/faster_lio_state_t55.jsonl}
LIN=${T55_LIN_LIMIT:-1.0}
ANG=${T55_ANG_LIMIT:-1.0}
CLOUD_OUT=${CLOUD_OUT:-/tmp/t55_cloud}
UPDATE_OUT=${UPDATE_OUT:?需要 UPDATE_OUT（update probe 输出文件）}
RELAY_LOG=${RELAY_LOG:?需要 RELAY_LOG（time 清零 relay 日志）}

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
python3 - "$OUT_M" "$DUMP" "$UPDATE_OUT" <<'PY'
import sys
p=sys.argv[1]; dump=sys.argv[2]; up=sys.argv[3]
s=open(p).read()
needle='  <rosparam command="load" file="$(find lite3_slam)/config/faster_lio_outdoor.yaml"/>'
if needle not in s: raise SystemExit('rosparam line not found')
s=s.replace(needle, needle + '\n  <param name="debug/state_dump_en" value="true"/>' +
            '\n  <param name="debug/state_dump_path" value="' + dump + '"/>' +
            '\n  <param name="debug/update_probe_en" value="true"/>' +
            '\n  <param name="debug/update_probe_path" value="' + up + '"/>' +
            '\n  <param name="common/lid_topic" value="/rslidar_points_snap"/>', 1)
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
  --topic /rslidar_points_snap > "$CLOUD_OUT/probe.log" 2>&1 &
echo $! > "$CLOUD_OUT/probe.pid"
mkdir -p "$(dirname "$RELAY_LOG")"
python3 "$HERE/cloud_time_zero_relay.py" --in /rslidar_points --out /rslidar_points_snap \
  --log "$RELAY_LOG" > "$(dirname "$RELAY_LOG")/relay.log" 2>&1 &
echo $! > "$(dirname "$RELAY_LOG")/relay.pid"
echo "[t55] update_probe=$UPDATE_OUT relay=$RELAY_LOG cloud=$CLOUD_OUT"
if [ "${T55_DRY:-0}" = "1" ]; then echo "[t55] dry-run ok"; exit 0; fi
exec bash "$OUT_S" stageA