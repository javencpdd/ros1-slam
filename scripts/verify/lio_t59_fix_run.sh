#!/usr/bin/env bash
# lio_t59_fix_run.sh —— T-59 修复 A 单跑：新代际 + /tmp 开关 debug/valid_corr_clear_en + 4.85 m Stage A。
# 用法（sim 容器内）：GEN=<build_key> RUN_NAME=A1 FIX_A=0 bash scripts/verify/lio_t59_fix_run.sh
set -eu
GEN=${GEN:?需要 GEN}
RUN_NAME=${RUN_NAME:?需要 RUN_NAME}
FIX_A=${FIX_A:?需要 FIX_A（0/1）}
ROOT=${T58_ROOT:-/opt/ros1-slam}
BASE="$ROOT/note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_fix_a/$RUN_NAME"
case "$GEN" in
  /*) PREFIX="$GEN" ;;
  *)  PREFIX="$ROOT/workspaces/navigation/x86_sim/x86_64/$GEN" ;;
esac
mkdir -p "$BASE/cloud"
NAV_INSTALL_PREFIX="$PREFIX/install" \
LIO_IMU_OUT="$BASE" \
STATE_DUMP="$BASE/faster_lio_state.jsonl" \
CLOUD_OUT="$BASE/cloud" \
UPDATE_OUT="$BASE/update_probe.jsonl" \
PLANE_THR="${PLANE_THR:-0.10}" \
PLANE_OUT="$BASE/params.txt" \
FIX_A="$FIX_A" \
FIX_OUT="$BASE/fix_param.txt" \
LIO_IMU_DURATION="${LIO_IMU_DURATION:-420}" \
DIAG_SCRIPT="$ROOT/scripts/verify/lio_t59_fix_diag.sh" \
bash "$ROOT/scripts/verify/lio_stagea_imu_run.sh"