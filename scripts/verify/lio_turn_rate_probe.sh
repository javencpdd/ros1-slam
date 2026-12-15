#!/usr/bin/env bash
# B0-3 diagnostic: run Stage A with the turn command scaled 0.6 -> TURN_WZ (default 0.3).
# The production m2_smoke.sh is NOT modified; a /tmp copy is patched and its diff is kept.
set -eu
SRC=/opt/ros1-slam/subprojects/simulation/ws/src/gazebo_sim/verify/m2_smoke.sh
OUT=${PROBE_COPY:-/tmp/m2_smoke_turn_probe.sh}
DIFF=${PROBE_DIFF:-/tmp/m2_smoke_turn_probe.diff}
WZ=${TURN_WZ:-0.3}
cp "$SRC" "$OUT"
sed -i \
  -e 's|^SIM_PKG=.*|SIM_PKG=/opt/ros1-slam/subprojects/simulation/ws/src/gazebo_sim|' \
  -e "s|phase('turn180', 0.0, 0.6|phase('turn180', 0.0, ${WZ}|" \
  "$OUT"
diff -u "$SRC" "$OUT" > "$DIFF" || true
sha256sum "$SRC" "$OUT" "$DIFF"
exec bash "$OUT" stageA
