#!/usr/bin/env bash
# lio_t62_deskew_run.sh —— T-62 单跑：同代际 a8a8e75b，中继 K=1/0，左转 0.6。
set -u
GEN=${GEN:?需要 GEN}
RUN_NAME=${RUN_NAME:?需要 RUN_NAME}
DSK_K=${DSK_K:?需要 DSK_K（1/0）}
ROOT=${T58_ROOT:-/opt/ros1-slam}
BASE="$ROOT/note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_deskew/$RUN_NAME"
case "$GEN" in /*) PREFIX="$GEN" ;; *) PREFIX="$ROOT/workspaces/navigation/x86_sim/x86_64/$GEN" ;; esac
mkdir -p "$BASE/cloud" "$BASE/relay"
NAV_INSTALL_PREFIX="$PREFIX/install" \
LIO_IMU_OUT="$BASE" \
STATE_DUMP="$BASE/faster_lio_state.jsonl" \
CLOUD_OUT="$BASE/cloud" \
UPDATE_OUT="$BASE/update_probe.jsonl" \
PLANE_THR="${PLANE_THR:-0.10}" \
PLANE_OUT="$BASE/params.txt" \
DSK_K="$DSK_K" \
DSK_OUT="$BASE/relay/relay_time.jsonl" \
RELAY_DIR="$BASE/relay" \
LIO_IMU_DURATION="${LIO_IMU_DURATION:-420}" \
DIAG_SCRIPT="$ROOT/scripts/verify/lio_t62_deskew_diag.sh" \
bash "$ROOT/scripts/verify/lio_stagea_imu_run.sh"
RC=$?
for f in "$BASE/relay/relay.pid" "$BASE/cloud/probe.pid"; do
  [ -f "$f" ] || continue
  P=$(cat "$f" 2>/dev/null || true)
  [ -n "$P" ] && kill -INT "$P" 2>/dev/null || true
done
for i in $(seq 1 30); do
  A=0
  for f in "$BASE/relay/relay.pid" "$BASE/cloud/probe.pid"; do
    [ -f "$f" ] || continue
    P=$(cat "$f" 2>/dev/null || true)
    [ -n "$P" ] && kill -0 "$P" 2>/dev/null && A=1
  done
  [ "$A" = "0" ] && break
  sleep 0.5
done
for f in "$BASE/relay/relay.pid" "$BASE/cloud/probe.pid"; do
  [ -f "$f" ] || continue
  P=$(cat "$f" 2>/dev/null || true)
  [ -n "$P" ] && kill -0 "$P" 2>/dev/null && kill -KILL "$P" 2>/dev/null || true
done
echo "$RC" > "$BASE/run.rc"
exit "$RC"
