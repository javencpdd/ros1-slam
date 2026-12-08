#!/usr/bin/env bash
# lio_t60_reverse_ab.sh —— T-60 反向转三跑顺序执行。
set -u
GEN=${GEN:?需要 GEN}
ROOT=${T58_ROOT:-/opt/ros1-slam}
BASE="$ROOT/note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_reverse_turn"
for RUN in R1 R2 R3; do
  mkdir -p "$BASE/$RUN"
  echo "[t60-ab] === $RUN start=$(date -u +%H:%M:%S) ==="
  GEN="$GEN" RUN_NAME="$RUN" bash "$ROOT/scripts/verify/lio_t60_reverse_run.sh" > "$BASE/$RUN/console.out" 2>&1
  RC=$?; echo "$RC" > "$BASE/$RUN/run.rc"
  echo "[t60-ab] $RUN rc=$RC $(cat "$BASE/$RUN/turn_wz.txt" 2>/dev/null) $(grep -o 'lio_loop=[-0-9.]*' "$BASE/$RUN/console.out" 2>/dev/null | head -1)"
  for i in $(seq 1 20); do ss -ltn | grep -qE ':11312|:11345' || break; sleep 1; done
done
echo "[t60-ab] all done $(date -u +%H:%M:%S)"
