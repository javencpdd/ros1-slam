#!/usr/bin/env bash
# lio_t64_geom_run.sh —— T-64 几何桶单跑：新代际 + update probe，输出 evidence_geom/<RUN>。
set -u
GEN=${GEN:?需要 GEN}
RUN_NAME=${RUN_NAME:?需要 RUN_NAME}
ROOT=${T58_ROOT:-/opt/ros1-slam}
BASE="$ROOT/note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_geom/$RUN_NAME"
case "$GEN" in /*) PREFIX="$GEN" ;; *) PREFIX="$ROOT/workspaces/navigation/x86_sim/x86_64/$GEN" ;; esac
mkdir -p "$BASE/cloud"
NAV_INSTALL_PREFIX="$PREFIX/install" \
LIO_IMU_OUT="$BASE" \
STATE_DUMP="$BASE/faster_lio_state.jsonl" \
CLOUD_OUT="$BASE/cloud" \
UPDATE_OUT="$BASE/update_probe.jsonl" \
PLANE_THR="${PLANE_THR:-0.10}" \
PLANE_OUT="$BASE/params.txt" \
LIO_IMU_DURATION="${LIO_IMU_DURATION:-420}" \
DIAG_SCRIPT="$ROOT/scripts/verify/lio_t57_plane_diag.sh" \
bash "$ROOT/scripts/verify/lio_stagea_imu_run.sh" > "$BASE/console.out" 2>&1
RC=$?
if [ -f "$BASE/cloud/probe.pid" ]; then P=$(cat "$BASE/cloud/probe.pid" 2>/dev/null || true); [ -n "$P" ] && kill -INT "$P" 2>/dev/null || true; fi
for i in $(seq 1 30); do
  if [ -f "$BASE/cloud/probe.pid" ]; then P=$(cat "$BASE/cloud/probe.pid" 2>/dev/null || true); [ -n "$P" ] && kill -0 "$P" 2>/dev/null || break; fi
  sleep 0.5
done
if [ -f "$BASE/cloud/probe.pid" ]; then P=$(cat "$BASE/cloud/probe.pid" 2>/dev/null || true); [ -n "$P" ] && kill -0 "$P" 2>/dev/null && kill -KILL "$P" 2>/dev/null || true; fi
echo "$RC" > "$BASE/run.rc"; exit "$RC"
