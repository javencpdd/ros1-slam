#!/usr/bin/env bash
# lio_stagea_imu_run.sh —— 提前启动 IMU 探针（覆盖初始化），再跑带 state dump 的 Stage A。
# 用法：LIO_IMU_OUT=<dir> STATE_DUMP=<path> [STATE_LAUNCH/SMOKE/DIFF] bash lio_stagea_imu_run.sh
# 探针为“既存进程”（非 smoke 派生），退净判据按 R26 只算本跑派生。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT=${LIO_IMU_OUT:?需要 LIO_IMU_OUT}
mkdir -p "$OUT"
export ROS_MASTER_URI=${ROS_MASTER_URI:-http://127.0.0.1:11313}
unset M2_SMOKE_HOOK
(
  until timeout 2 rosnode list >/dev/null 2>&1; do sleep 0.3; done
  sleep 0.2
  exec python3 "$HERE/lio_stagea_imu_probe.py" --out "$OUT" --duration "${LIO_IMU_DURATION:-240}"
) > "$OUT/probe.log" 2>&1 &
PROBE=$!
echo $PROBE > "$OUT/probe.pid"
bash "${DIAG_SCRIPT:-$HERE/lio_state_dump_diag.sh}"
RC=$?
wait "$PROBE" 2>/dev/null || true
exit "$RC"
