#!/usr/bin/env bash
# 卡 B 诊断：Stage A 同场景启用 faster_lio 只读状态 dump。
# 生产 launch/yaml/third-party source 不改；/tmp launch + smoke 副本，diff 与 sha 入证据。
set -eu
SRC_L=/opt/ros1-slam/subprojects/simulation/ws/src/gazebo_sim/launch/m2_mapping.launch
SRC_S=/opt/ros1-slam/subprojects/simulation/ws/src/gazebo_sim/verify/m2_smoke.sh
OUT_L=${STATE_LAUNCH:-/tmp/m2_mapping_state.launch}
OUT_S=${STATE_SMOKE:-/tmp/m2_smoke_state.sh}
DIFF=${STATE_DIFF:-/tmp/m2_state_diag.diff}
DUMP=${STATE_DUMP:-/tmp/faster_lio_state.jsonl}
cp "$SRC_L" "$OUT_L"
python3 - "$OUT_L" "$DUMP" <<'PY'
import sys
from pathlib import Path
p = Path(sys.argv[1]); dump = sys.argv[2]
s = p.read_text()
needle = '  <param name="/publish/tf_imu_frame" value="lio_body_raw"/>'
if needle not in s:
    raise SystemExit('rosparam line not found')
s = s.replace(needle, needle + '\n  <param name="debug/state_dump_en" value="true"/>' +
              '\n  <param name="debug/state_dump_path" value="' + dump + '"/>')
p.write_text(s)
PY
cp "$SRC_S" "$OUT_S"
sed -i 's|^SIM_PKG=.*|SIM_PKG=/opt/ros1-slam/subprojects/simulation/ws/src/gazebo_sim|' "$OUT_S"
sed -i "s|roslaunch gazebo_sim m2_mapping.launch|roslaunch $OUT_L|" "$OUT_S"
diff -u "$SRC_L" "$OUT_L" > "$DIFF" || true
diff -u "$SRC_S" "$OUT_S" >> "$DIFF" || true
sha256sum "$SRC_L" "$OUT_L" "$SRC_S" "$OUT_S" "$DIFF"
exec bash "$OUT_S" stageA