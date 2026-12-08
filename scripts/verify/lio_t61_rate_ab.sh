#!/usr/bin/env bash
# lio_t61_rate_ab.sh —— T-61 左转 0.3 rad/s 三跑。
set -u
GEN=${GEN:?需要 GEN}
ROOT=${T58_ROOT:-/opt/ros1-slam}
BASE="$ROOT/note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_rate"
for RUN in S1 S2 S3; do
  mkdir -p "$BASE/$RUN"
  echo "[t61-ab] === $RUN start=$(date -u +%H:%M:%S) ==="
  GEN="$GEN" RUN_NAME="$RUN" TURN_WZ=0.3 bash "$ROOT/scripts/verify/lio_t61_rate_run.sh" > "$BASE/$RUN/console.out" 2>&1
  RC=$?; echo "$RC" > "$BASE/$RUN/run.rc"
  echo "[t61-ab] $RUN rc=$RC $(cat "$BASE/$RUN/turn_wz.txt" 2>/dev/null) $(grep -o 'lio_loop=[-0-9.]*' "$BASE/$RUN/console.out" 2>/dev/null | head -1)"
  for i in $(seq 1 20); do ss -ltn | grep -qE ':11312|:11345' || break; sleep 1; done
done
echo "[t61-ab] all done $(date -u +%H:%M:%S)"
