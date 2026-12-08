#!/usr/bin/env bash
# lio_t59_fix_ab.sh —— T-59 A/B 交替六跑（A=修复关，B=开），每跑独立目录与 console。
# 用法（sim 容器内）：GEN=<build_key> bash scripts/verify/lio_t59_fix_ab.sh
set -u
GEN=${GEN:?需要 GEN}
ROOT=${T58_ROOT:-/opt/ros1-slam}
BASE="$ROOT/note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_fix_a"
for spec in A1:0 B1:1 A2:0 B2:1 A3:0 B3:1; do
  RUN=${spec%%:*}; FIX=${spec##*:}
  mkdir -p "$BASE/$RUN"
  echo "[t59-ab] === $RUN fix=$FIX start=$(date -u +%H:%M:%S) ==="
  GEN="$GEN" RUN_NAME="$RUN" FIX_A="$FIX" \
    bash "$ROOT/scripts/verify/lio_t59_fix_run.sh" > "$BASE/$RUN/console.out" 2>&1
  RC=$?
  echo "$RC" > "$BASE/$RUN/run.rc"
  echo "[t59-ab] $RUN rc=$RC plane=$(grep -o 'plane_global=[^ ]*' "$BASE/$RUN/params.txt" 2>/dev/null) fix=$(grep -o 'fix_global=[^ ]*' "$BASE/$RUN/fix_param.txt" 2>/dev/null)"
  for i in $(seq 1 20); do
    ss -ltn | grep -qE ':11312|:11345' || break
    sleep 1
  done
done
echo "[t59-ab] all runs done $(date -u +%H:%M:%S)"