#!/usr/bin/env bash
# Diagnostic only: run Stage A with faster_lio's Velodyne handler on the installed
# /rslidar_points layout. Production launch/yaml/third-party source are not modified; a /tmp
# launch + smoke copy is generated and its diff is kept.
set -eu
SRC_L=/opt/ros1-slam/subprojects/simulation/ws/src/gazebo_sim/launch/m2_mapping.launch
SRC_S=/opt/ros1-slam/subprojects/simulation/ws/src/gazebo_sim/verify/m2_smoke.sh
OUT_L=${VELO_LAUNCH:-/tmp/m2_mapping_velo.launch}
OUT_S=${VELO_SMOKE:-/tmp/m2_smoke_velo.sh}
DIFF=${VELO_DIFF:-/tmp/m2_velo_diag.diff}
cp "$SRC_L" "$OUT_L"
python3 - "$OUT_L" <<'PY'
import sys
from pathlib import Path
p=Path(sys.argv[1]); s=p.read_text()
needle='  <param name="/publish/tf_imu_frame" value="lio_body_raw"/>'
if needle not in s: raise SystemExit('rosparam line not found')
s=s.replace(needle, needle+'\n  <param name="preprocess/lidar_type" value="2"/>\n  <param name="preprocess/time_scale" value="1000.0"/>')
p.write_text(s)
PY
cp "$SRC_S" "$OUT_S"
sed -i 's|^SIM_PKG=.*|SIM_PKG=/opt/ros1-slam/subprojects/simulation/ws/src/gazebo_sim|' "$OUT_S"
sed -i "s|roslaunch gazebo_sim m2_mapping.launch|roslaunch $OUT_L|" "$OUT_S"
diff -u "$SRC_L" "$OUT_L" > "$DIFF" || true
diff -u "$SRC_S" "$OUT_S" >> "$DIFF" || true
sha256sum "$SRC_L" "$OUT_L" "$SRC_S" "$OUT_S" "$DIFF"
exec bash "$OUT_S" stageA
