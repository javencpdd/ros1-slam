#!/usr/bin/env bash
# lio_t62_deskew_ab.sh —— T-62 A(K=1)/B(K=0) 交替六跑。
set -u
GEN=${GEN:?需要 GEN}
ROOT=${T58_ROOT:-/opt/ros1-slam}
BASE="$ROOT/note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_deskew"
for spec in A1:1 B1:0 A2:1 B2:0 A3:1 B3:0; do
  RUN=${spec%%:*}; K=${spec##*:}
  mkdir -p "$BASE/$RUN"
  echo "[t62-ab] === $RUN K=$K start=$(date -u +%H:%M:%S) ==="
  GEN="$GEN" RUN_NAME="$RUN" DSK_K="$K" bash "$ROOT/scripts/verify/lio_t62_deskew_run.sh" > "$BASE/$RUN/console.out" 2>&1
  RC=$?; echo "$RC" > "$BASE/$RUN/run.rc"
  echo "[t62-ab] $RUN rc=$RC $(cat "$BASE/$RUN/relay/deskew_param.txt" 2>/dev/null) $(grep -o 'lio_loop=[-0-9.]*' "$BASE/$RUN/console.out" 2>/dev/null | head -1) $(cat "$BASE/$RUN/relay/relay_time.jsonl.summary.json" 2>/dev/null)"
  for i in $(seq 1 20); do ss -ltn | grep -qE ':11312|:11345' || break; sleep 1; done
done
echo "[t62-ab] all done $(date -u +%H:%M:%S)"
