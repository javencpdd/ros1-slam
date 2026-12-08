#!/usr/bin/env bash
# lio_t62_deskew_diag.sh —— T-62 帧内去畸变开关 A/B：T-54 诊断链 + 中继 time 变换（K=1 透传 / K=0 帧尾）。
# /tmp mapping 复制件对 faster_lio 节点 remap /rslidar_points -> /rslidar_points_dsk；源 launch/world 不改。
set -eu
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SIM_PKG=${SIM_PKG:-/opt/ros1-slam/sim_ws/src/lite3_gazebo_sim}
SRC_G=$SIM_PKG/launch/m2_gazebo.launch
SRC_M=$SIM_PKG/launch/m2_mapping.launch
SRC_S=$SIM_PKG/verify/m2_smoke.sh
OUT_G=${T62_GAZEBO_LAUNCH:-/tmp/m2_gazebo_t62.launch}
OUT_M=${T62_MAPPING_LAUNCH:-/tmp/m2_mapping_t62.launch}
OUT_S=${T62_SMOKE:-/tmp/m2_smoke_t62.sh}
DIFF=${T62_DIFF:-/tmp/m2_t62.diff}
DUMP=${STATE_DUMP:-/tmp/faster_lio_state_t62.jsonl}
LIN=${T62_LIN_LIMIT:-1.0}
ANG=${T62_ANG_LIMIT:-1.0}
CLOUD_OUT=${CLOUD_OUT:-/tmp/t62_cloud}
UPDATE_OUT=${UPDATE_OUT:?需要 UPDATE_OUT}
PLANE_THR=${PLANE_THR:-0.10}
PLANE_OUT=${PLANE_OUT:?需要 PLANE_OUT}
DSK_K=${DSK_K:?需要 DSK_K（1=透传 / 0=帧尾）}
DSK_OUT=${DSK_OUT:?需要 DSK_OUT（中继逐帧 JSONL）}
RELAY_DIR=${RELAY_DIR:?需要 RELAY_DIR}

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
node='  <node pkg="faster_lio" type="run_mapping_online" name="faster_lio_online" output="screen"/>'
if node not in s: raise SystemExit('faster_lio node line not found')
rep=('  <node pkg="faster_lio" type="run_mapping_online" name="faster_lio_online" output="screen">\n'
     '    <remap from="/rslidar_points" to="/rslidar_points_dsk"/>\n'
     '  </node>')
s=s.replace(node, rep, 1)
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

mkdir -p "$RELAY_DIR" "$(dirname "$DSK_OUT")"
(
  until timeout 2 rosnode list >/dev/null 2>&1; do sleep 0.3; done
  exec python3 "$HERE/lio_deskew_relay.py" --in /rslidar_points --out /rslidar_points_dsk \
    --k "$DSK_K" --log "$DSK_OUT"
) > "$RELAY_DIR/relay.log" 2>&1 &
echo $! > "$RELAY_DIR/relay.pid"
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
printf 'dsk_k=%s wall=%s\n' "$DSK_K" "$(date +%s)" > "$RELAY_DIR/deskew_param.txt"
echo "[t62] plane_thr=$PLANE_THR dsk_k=$DSK_K update_probe=$UPDATE_OUT cloud=$CLOUD_OUT"
if [ "${T62_DRY:-0}" = "1" ]; then echo "[t62] dry-run ok"; exit 0; fi
exec bash "$OUT_S" stageA