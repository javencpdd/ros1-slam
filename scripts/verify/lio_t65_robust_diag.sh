#!/usr/bin/env bash
# lio_t65_robust_diag.sh —— T-65 Huber 高残差加权 A/B：T-54 诊断链 + /tmp 根级 debug/robust_residual_en/delta 覆盖。
set -eu
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SIM_PKG=${SIM_PKG:-/opt/ros1-slam/subprojects/simulation/ws/src/lite3_gazebo_sim}
SRC_G=$SIM_PKG/launch/m2_gazebo.launch
SRC_M=$SIM_PKG/launch/m2_mapping.launch
SRC_S=$SIM_PKG/verify/m2_smoke.sh
OUT_G=${T65_GAZEBO_LAUNCH:-/tmp/m2_gazebo_t65.launch}
OUT_M=${T65_MAPPING_LAUNCH:-/tmp/m2_mapping_t65.launch}
OUT_S=${T65_SMOKE:-/tmp/m2_smoke_t65.sh}
DIFF=${T65_DIFF:-/tmp/m2_t65.diff}
DUMP=${STATE_DUMP:-/tmp/faster_lio_state_t65.jsonl}
LIN=${T65_LIN_LIMIT:-1.0}
ANG=${T65_ANG_LIMIT:-1.0}
CLOUD_OUT=${CLOUD_OUT:-/tmp/t65_cloud}
UPDATE_OUT=${UPDATE_OUT:?需要 UPDATE_OUT}
PLANE_THR=${PLANE_THR:-0.10}
PLANE_OUT=${PLANE_OUT:?需要 PLANE_OUT}
ROBUST_EN=${ROBUST_EN:?需要 ROBUST_EN（1/0）}
ROBUST_DELTA=${ROBUST_DELTA:-0.05}
ROBUST_OUT=${ROBUST_OUT:?需要 ROBUST_OUT}
case "$ROBUST_EN" in 1|true) ROBEN=true ;; 0|false) ROBEN=false ;; *) echo "ROBUST_EN 需 1/0" >&2; exit 2 ;; esac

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
python3 - "$OUT_M" "$DUMP" "$UPDATE_OUT" "$PLANE_THR" "$ROBEN" "$ROBUST_DELTA" <<'PY'
import sys
p=sys.argv[1]; dump=sys.argv[2]; up=sys.argv[3]; thr=sys.argv[4]; en=sys.argv[5]; delta=sys.argv[6]
s=open(p).read()
needle='  <rosparam command="load" file="$(find lite3_slam)/config/faster_lio_outdoor.yaml"/>'
if needle not in s: raise SystemExit('rosparam line not found')
s=s.replace(needle, needle + '\n  <param name="debug/state_dump_en" value="true"/>' +
            '\n  <param name="debug/state_dump_path" value="' + dump + '"/>' +
            '\n  <param name="debug/update_probe_en" value="true"/>' +
            '\n  <param name="debug/update_probe_path" value="' + up + '"/>' +
            '\n  <param name="esti_plane_threshold" value="' + thr + '"/>', 1)
s=s.replace('</launch>',
            '  <param name="debug/robust_residual_en" value="' + en + '"/>\n'
            '  <param name="debug/robust_residual_delta" value="' + delta + '"/>\n</launch>', 1)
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
mkdir -p "$(dirname "$PLANE_OUT")" "$(dirname "$ROBUST_OUT")"
(
  for i in $(seq 1 120); do
    V=$(timeout 2 rosparam get /esti_plane_threshold 2>/dev/null || true)
    if [ -n "$V" ]; then
      V2=$(timeout 2 rosparam get /faster_lio_online/esti_plane_threshold 2>/dev/null || true)
      E=$(timeout 2 rosparam get /debug/robust_residual_en 2>/dev/null || true)
      E2=$(timeout 2 rosparam get /faster_lio_online/debug/robust_residual_en 2>/dev/null || true)
      D=$(timeout 2 rosparam get /debug/robust_residual_delta 2>/dev/null || true)
      printf 'plane_global=%s plane_private=%s robust_global=%s robust_private=%s delta=%s wall=%s\n' \
        "$V" "${V2:-<unset>}" "${E:-<unset>}" "${E2:-<unset>}" "${D:-<unset>}" "$(date +%s)" > "$PLANE_OUT"
      printf 'robust_global=%s robust_private=%s delta=%s wall=%s\n' "${E:-<unset>}" "${E2:-<unset>}" "${D:-<unset>}" "$(date +%s)" > "$ROBUST_OUT"
      break
    fi
    sleep 1
  done
) &
echo "[t65] plane_thr=$PLANE_THR robust_en=$ROBEN delta=$ROBUST_DELTA update_probe=$UPDATE_OUT cloud=$CLOUD_OUT"
if [ "${T65_DRY:-0}" = "1" ]; then echo "[t65] dry-run ok"; exit 0; fi
exec bash "$OUT_S" stageA