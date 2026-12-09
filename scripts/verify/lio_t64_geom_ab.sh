#!/usr/bin/env bash
# lio_t64_geom_ab.sh —— T-64 追加两跑（run2/run3）。
set -u
GEN=${GEN:?需要 GEN}
ROOT=${T58_ROOT:-/opt/ros1-slam}
BASE="$ROOT/note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_geom"
for RUN in run2 run3; do
  mkdir -p "$BASE/$RUN"
  echo "[t64] === $RUN start=$(date -u +%H:%M:%S) ==="
  GEN="$GEN" RUN_NAME="$RUN" bash "$ROOT/scripts/verify/lio_t64_geom_run.sh" || true
  echo "[t64] $RUN rc=$(cat "$BASE/$RUN/run.rc" 2>/dev/null) $(grep -o 'lio_loop=[-0-9.]*' "$BASE/$RUN/console.out" 2>/dev/null | head -1)"
  for i in $(seq 1 20); do ss -ltn | grep -qE ':11312|:11345' || break; sleep 1; done
done
echo "[t64] done"
