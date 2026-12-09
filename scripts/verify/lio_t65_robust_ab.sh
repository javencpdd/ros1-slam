#!/usr/bin/env bash
# lio_t65_robust_ab.sh —— T-65 A(关)/B(Huber 0.05) 交替六跑。
set -u
GEN=${GEN:?需要 GEN}
ROOT=${T58_ROOT:-/opt/ros1-slam}
BASE="$ROOT/note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_robust"
for spec in A1:0 B1:1 A2:0 B2:1 A3:0 B3:1; do
  RUN=${spec%%:*}; E=${spec##*:}
  mkdir -p "$BASE/$RUN"
  echo "[t65-ab] === $RUN robust=$E start=$(date -u +%H:%M:%S) ==="
  GEN="$GEN" RUN_NAME="$RUN" ROBUST_EN="$E" ROBUST_DELTA=0.05 bash "$ROOT/scripts/verify/lio_t65_robust_run.sh" > /dev/null 2>&1
  echo "[t65-ab] $RUN rc=$(cat "$BASE/$RUN/run.rc" 2>/dev/null) $(cat "$BASE/$RUN/robust_param.txt" 2>/dev/null) $(grep -o 'lio_loop=[-0-9.]*' "$BASE/$RUN/console.out" 2>/dev/null | head -1)"
  for i in $(seq 1 20); do ss -ltn | grep -qE ':11312|:11345' || break; sleep 1; done
done
echo "[t65-ab] all done $(date -u +%H:%M:%S)"
