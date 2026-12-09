#!/usr/bin/env bash
# lio_t63_ext_ab.sh —— T-63 A(est=true)/B(est=false) 交替六跑。
set -u
GEN=${GEN:?需要 GEN}
ROOT=${T58_ROOT:-/opt/ros1-slam}
BASE="$ROOT/note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_extrinsic"
for spec in A1:1 B1:0 A2:1 B2:0 A3:1 B3:0; do
  RUN=${spec%%:*}; E=${spec##*:}
  mkdir -p "$BASE/$RUN"
  echo "[t63-ab] === $RUN ext=$E start=$(date -u +%H:%M:%S) ==="
  GEN="$GEN" RUN_NAME="$RUN" EXT_EST="$E" bash "$ROOT/scripts/verify/lio_t63_ext_run.sh" > "$BASE/$RUN/console.out" 2>&1
  RC=$?; echo "$RC" > "$BASE/$RUN/run.rc"
  echo "[t63-ab] $RUN rc=$RC $(cat "$BASE/$RUN/ext_param.txt" 2>/dev/null) $(grep -o 'lio_loop=[-0-9.]*' "$BASE/$RUN/console.out" 2>/dev/null | head -1)"
  for i in $(seq 1 20); do ss -ltn | grep -qE ':11312|:11345' || break; sleep 1; done
done
echo "[t63-ab] all done $(date -u +%H:%M:%S)"
