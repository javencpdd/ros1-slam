#!/usr/bin/env bash
# lio_t60_reverse_run.sh —— T-60 反向转单跑：同代际 a8a8e75b，/tmp smoke 复制件 turn180 wz=-0.6。
set -eu
GEN=${GEN:?需要 GEN}
RUN_NAME=${RUN_NAME:?需要 RUN_NAME}
ROOT=${T58_ROOT:-/opt/ros1-slam}
BASE="$ROOT/note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_reverse_turn/$RUN_NAME"
case "$GEN" in /*) PREFIX="$GEN" ;; *) PREFIX="$ROOT/workspaces/navigation/x86_sim/x86_64/$GEN" ;; esac
mkdir -p "$BASE/cloud"
NAV_INSTALL_PREFIX="$PREFIX/install" \
LIO_IMU_OUT="$BASE" \
STATE_DUMP="$BASE/faster_lio_state.jsonl" \
CLOUD_OUT="$BASE/cloud" \
UPDATE_OUT="$BASE/update_probe.jsonl" \
PLANE_THR="${PLANE_THR:-0.10}" \
PLANE_OUT="$BASE/params.txt" \
TURN_WZ="${TURN_WZ:--0.6}" \
TURN_OUT="$BASE/turn_wz.txt" \
LIO_IMU_DURATION="${LIO_IMU_DURATION:-420}" \
DIAG_SCRIPT="$ROOT/scripts/verify/lio_t60_reverse_diag.sh" \
bash "$ROOT/scripts/verify/lio_stagea_imu_run.sh"
