#!/usr/bin/env bash
# lio_t59_fix_diag.sh —— T-59 修复 A A/B：T-54 诊断链 + /tmp 根级 debug/valid_corr_clear_en 与 esti_plane_threshold 覆盖，实载值入日志。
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
OUT_G=${T59_GAZEBO_LAUNCH:-/tmp/m2_gazebo_t59.launch}
OUT_M=${T59_MAPPING_LAUNCH:-/tmp/m2_mapping_t59.launch}
OUT_S=${T59_SMOKE:-/tmp/m2_smoke_t59.sh}
DIFF=${T59_DIFF:-/tmp/m2_t59.diff}
DUMP=${STATE_DUMP:-/tmp/faster_lio_state_t59.jsonl}
LIN=${T59_LIN_LIMIT:-1.0}
ANG=${T59_ANG_LIMIT:-1.0}
CLOUD_OUT=${CLOUD_OUT:-/tmp/t59_cloud}
UPDATE_OUT=${UPDATE_OUT:?需要 UPDATE_OUT（update probe 输出文件）}
PLANE_THR=${PLANE_THR:-0.10}
PLANE_OUT=${PLANE_OUT:?需要 PLANE_OUT（实载参数日志）}
FIX_A=${FIX_A:?需要 FIX_A（0=关 / 1=开）}
FIX_OUT=${FIX_OUT:?需要 FIX_OUT（实载开关日志）}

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
python3 - "$OUT_M" "$DUMP" "$UPDATE_OUT" "$PLANE_THR" "$FIX_A" <<'PY'
import sys
p=sys.argv[1]; dump=sys.argv[2]; up=sys.argv[3]; thr=sys.argv[4]; fix=sys.argv[5]
fixbool = 'true' if str(fix).strip() == '1' else 'false'
s=open(p).read()
needle='  <rosparam command="load" file="$(find lite3_slam)/config/faster_lio_outdoor.yaml"/>'
if needle not in s: raise SystemExit('rosparam line not found')
s=s.replace(needle, needle + '\n  <param name="debug/state_dump_en" value="true"/>' +
            '\n  <param name="debug/state_dump_path" value="' + dump + '"/>' +
            '\n  <param name="debug/update_probe_en" value="true"/>' +
            '\n  <param name="debug/update_probe_path" value="' + up + '"/>' +
            '\n  <param name="esti_plane_threshold" value="' + thr + '"/>' +
            '\n  <param name="debug/valid_corr_clear_en" value="' + fixbool + '"/>', 1)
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
mkdir -p "$(dirname "$PLANE_OUT")" "$(dirname "$FIX_OUT")"
(
  for i in $(seq 1 120); do
    V=$(timeout 2 rosparam get /esti_plane_threshold 2>/dev/null || true)
    if [ -n "$V" ]; then
      V2=$(timeout 2 rosparam get /faster_lio_online/esti_plane_threshold 2>/dev/null || true)
      F=$(timeout 2 rosparam get /debug/valid_corr_clear_en 2>/dev/null || true)
      F2=$(timeout 2 rosparam get /faster_lio_online/debug/valid_corr_clear_en 2>/dev/null || true)
      printf 'plane_global=%s plane_private=%s fix_global=%s fix_private=%s wall=%s\n' "$V" "${V2:-<unset>}" "${F:-<unset>}" "${F2:-<unset>}" "$(date +%s)" > "$PLANE_OUT"
      case "$F" in 1|True|true) FN=1;; *) FN=0;; esac
      case "$F2" in 1|True|true) FN2=1;; *) FN2=0;; esac
      printf 'fix_global=%s fix_private=%s wall=%s\n' "$FN" "$FN2" "$(date +%s)" > "$FIX_OUT"
      break
    fi
    sleep 1
  done
) &
echo "[t59] plane_thr=$PLANE_THR fix_a=$FIX_A update_probe=$UPDATE_OUT cloud=$CLOUD_OUT"
if [ "${T59_DRY:-0}" = "1" ]; then echo "[t57] dry-run ok"; exit 0; fi
exec bash "$OUT_S" stageA