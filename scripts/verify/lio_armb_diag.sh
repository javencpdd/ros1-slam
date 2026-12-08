#!/usr/bin/env bash
# lio_armb_diag.sh —— B 组实验：载体加速度限幅（默认关闭的插件开关）＋ state dump。
# 仅在实验 launch 副本里设置 /lite3_planar_drive/{lin,ang}_accel_limit=1.0 与 debug dump；
# 生产 launch/URDF/yaml 不改。输出 temp launch/smoke 的 diff 与 sha 供证据。
set -eu
SIM_PKG=${SIM_PKG:-/opt/ros1-slam/sim_ws/src/lite3_gazebo_sim}
SRC_G=$SIM_PKG/launch/m2_gazebo.launch
SRC_M=$SIM_PKG/launch/m2_mapping.launch
SRC_S=$SIM_PKG/verify/m2_smoke.sh
OUT_G=${ARMB_GAZEBO_LAUNCH:-/tmp/m2_gazebo_armb.launch}
OUT_M=${ARMB_MAPPING_LAUNCH:-/tmp/m2_mapping_armb.launch}
OUT_S=${ARMB_SMOKE:-/tmp/m2_smoke_armb.sh}
DIFF=${ARMB_DIFF:-/tmp/m2_armb.diff}
DUMP=${STATE_DUMP:-/tmp/faster_lio_state.jsonl}
LIN=${ARMB_LIN_LIMIT:-1.0}
ANG=${ARMB_ANG_LIMIT:-1.0}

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
if [ "${ARMB_DRY:-0}" = "1" ]; then echo "[armb] dry-run ok"; exit 0; fi
exec bash "$OUT_S" stageA
