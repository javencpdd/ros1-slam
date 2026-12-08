#!/usr/bin/env bash
# lio_t58_gate_run.sh —— T-58 原 4.85 m 复现跑：T-57 诊断链 + update probe gp（新诊断代际）。
# 在 sim 容器内运行（仓库挂载 /opt/ros1-slam）。输出到 evidence_gate_probe/<RUN_NAME>/。
# 用法：GEN=<build_key 或绝对前缀> [RUN_NAME=run1] [PLANE_THR=0.10] bash scripts/verify/lio_t58_gate_run.sh
set -eu
GEN=${GEN:?需要 GEN（build_key 目录名或绝对前缀）}
RUN_NAME=${RUN_NAME:-run1}
ROOT=${T58_ROOT:-/opt/ros1-slam}
BASE="$ROOT/note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_gate_probe/$RUN_NAME"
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
PLANE_OUT="$BASE/params.txt" \
PLANE_THR="${PLANE_THR:-0.10}" \
LIO_IMU_DURATION="${LIO_IMU_DURATION:-420}" \
DIAG_SCRIPT="$ROOT/scripts/verify/lio_t57_plane_diag.sh" \
bash "$ROOT/scripts/verify/lio_stagea_imu_run.sh"