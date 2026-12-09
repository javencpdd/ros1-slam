#!/usr/bin/env bash
# lio_t65_robust_run.sh —— T-65 单跑：新诊断代际 + /tmp 根级 Huber 开关/δ。
set -u
GEN=${GEN:?需要 GEN}
RUN_NAME=${RUN_NAME:?需要 RUN_NAME}
ROBUST_EN=${ROBUST_EN:?需要 ROBUST_EN（1/0）}
ROBUST_DELTA=${ROBUST_DELTA:-0.05}
# 容器基础环境带 ROS_MASTER_URI=localhost:11311，会让 IMU 探针门控死等；显式钉到仿真隔离域。
export ROS_MASTER_URI=http://127.0.0.1:11313
export GAZEBO_MASTER_URI=http://127.0.0.1:11345
ROOT=${T58_ROOT:-/opt/ros1-slam}
BASE="$ROOT/note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_robust/$RUN_NAME"
case "$GEN" in /*) PREFIX="$GEN" ;; *) PREFIX="$ROOT/workspaces/navigation/x86_sim/x86_64/$GEN" ;; esac
mkdir -p "$BASE/cloud"
NAV_INSTALL_PREFIX="$PREFIX/install" \
LIO_IMU_OUT="$BASE" \
STATE_DUMP="$BASE/faster_lio_state.jsonl" \
CLOUD_OUT="$BASE/cloud" \
UPDATE_OUT="$BASE/update_probe.jsonl" \
PLANE_THR="${PLANE_THR:-0.10}" \
PLANE_OUT="$BASE/params.txt" \
ROBUST_EN="$ROBUST_EN" \
ROBUST_DELTA="$ROBUST_DELTA" \
ROBUST_OUT="$BASE/robust_param.txt" \
LIO_IMU_DURATION="${LIO_IMU_DURATION:-420}" \
DIAG_SCRIPT="$ROOT/scripts/verify/lio_t65_robust_diag.sh" \
timeout 1800 bash "$ROOT/scripts/verify/lio_stagea_imu_run.sh" > "$BASE/console.out" 2>&1
RC=$?
if [ -f "$BASE/probe.pid" ]; then P=$(cat "$BASE/probe.pid" 2>/dev/null || true); [ -n "$P" ] && kill -9 "$P" 2>/dev/null || true; fi
if [ -f "$BASE/cloud/probe.pid" ]; then P=$(cat "$BASE/cloud/probe.pid" 2>/dev/null || true); [ -n "$P" ] && kill -INT "$P" 2>/dev/null || true; fi
for i in $(seq 1 30); do
  if [ -f "$BASE/cloud/probe.pid" ]; then P=$(cat "$BASE/cloud/probe.pid" 2>/dev/null || true); [ -n "$P" ] && kill -0 "$P" 2>/dev/null || break; fi
  sleep 0.5
done
if [ -f "$BASE/cloud/probe.pid" ]; then P=$(cat "$BASE/cloud/probe.pid" 2>/dev/null || true); [ -n "$P" ] && kill -0 "$P" 2>/dev/null && kill -KILL "$P" 2>/dev/null || true; fi
echo "$RC" > "$BASE/run.rc"; exit "$RC"
