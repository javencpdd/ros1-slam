#!/usr/bin/env bash
# lio_t60_reverse_diag.sh —— T-60 反向转诊断：T-54 诊断链 + /tmp smoke 复制件把 turn180 角速度改为 TURN_WZ（默认 -0.6）。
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
OUT_G=${T60_GAZEBO_LAUNCH:-/tmp/m2_gazebo_t60.launch}
OUT_M=${T60_MAPPING_LAUNCH:-/tmp/m2_mapping_t60.launch}
OUT_S=${T60_SMOKE:-/tmp/m2_smoke_t60.sh}
DIFF=${T60_DIFF:-/tmp/m2_t60.diff}
DUMP=${STATE_DUMP:-/tmp/faster_lio_state_t60.jsonl}
LIN=${T60_LIN_LIMIT:-1.0}
ANG=${T60_ANG_LIMIT:-1.0}
CLOUD_OUT=${CLOUD_OUT:-/tmp/t60_cloud}
UPDATE_OUT=${UPDATE_OUT:?需要 UPDATE_OUT（update probe 输出文件）}
PLANE_THR=${PLANE_THR:-0.10}
PLANE_OUT=${PLANE_OUT:?需要 PLANE_OUT（实载参数日志）}
TURN_WZ=${TURN_WZ:--0.6}
TURN_OUT=${TURN_OUT:?需要 TURN_OUT（转向指令日志）}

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
python3 - "$OUT_M" "$DUMP" "$UPDATE_OUT" "$PLANE_THR" <<'PY'
import sys
p=sys.argv[1]; dump=sys.argv[2]; up=sys.argv[3]; thr=sys.argv[4]
s=open(p).read()
needle='  <rosparam command="load" file="$(find lite3_slam)/config/faster_lio_outdoor.yaml"/>'
if needle not in s: raise SystemExit('rosparam line not found')
s=s.replace(needle, needle + '\n  <param name="debug/state_dump_en" value="true"/>' +
            '\n  <param name="debug/state_dump_path" value="' + dump + '"/>' +
            '\n  <param name="debug/update_probe_en" value="true"/>' +
            '\n  <param name="debug/update_probe_path" value="' + up + '"/>' +
            '\n  <param name="esti_plane_threshold" value="' + thr + '"/>', 1)
open(p,'w').write(s)
PY
cp "$SRC_S" "$OUT_S"
sed -i 's|^SIM_PKG=.*|SIM_PKG='"$SIM_PKG"'|' "$OUT_S"
sed -i "s|roslaunch lite3_gazebo_sim m2_gazebo.launch|roslaunch $OUT_G|" "$OUT_S"
sed -i "s|roslaunch lite3_gazebo_sim m2_mapping.launch|roslaunch $OUT_M|" "$OUT_S"
python3 - "$OUT_S" "$TURN_WZ" <<'PY2'
import sys
p=sys.argv[1]; wz=sys.argv[2]
s=open(p).read()
old="phase('turn180', 0.0, 0.6,"
if old not in s: raise SystemExit('turn phase not found')
s=s.replace(old, "phase('turn180', 0.0, "+wz+",", 1)
open(p,'w').write(s)
PY2
mkdir -p "$(dirname "$TURN_OUT")"
echo "turn180_wz=$TURN_WZ" > "$TURN_OUT"
diff -u "$SRC_G" "$OUT_G" > "$DIFF" || true
diff -u "$SRC_M" "$OUT_M" >> "$DIFF" || true
diff -u "$SRC_S" "$OUT_S" >> "$DIFF" || true
sha256sum "$SRC_G" "$OUT_G" "$SRC_M" "$OUT_M" "$SRC_S" "$OUT_S" "$DIFF"

mkdir -p "$CLOUD_OUT"
python3 "$HERE/lio_t52_cloud_probe.py" --out "$CLOUD_OUT" --duration "${CLOUD_DURATION:-320}" \
  > "$CLOUD_OUT/probe.log" 2>&1 &
echo $! > "$CLOUD_OUT/probe.pid"
mkdir -p "$(dirname "$PLANE_OUT")"
(
  for i in $(seq 1 120); do
    V=$(timeout 2 rosparam get /esti_plane_threshold 2>/dev/null || true)
    if [ -n "$V" ]; then
      V2=$(timeout 2 rosparam get /faster_lio_online/esti_plane_threshold 2>/dev/null || true)
      printf 'global=%s private=%s wall=%s\n' "$V" "${V2:-<unset>}" "$(date +%s)" > "$PLANE_OUT"
      break
    fi
    sleep 1
  done
) &
echo "[t60] plane_thr=$PLANE_THR turn_wz=$TURN_WZ update_probe=$UPDATE_OUT cloud=$CLOUD_OUT"
if [ "${T60_DRY:-0}" = "1" ]; then echo "[t57] dry-run ok"; exit 0; fi
exec bash "$OUT_S" stageA