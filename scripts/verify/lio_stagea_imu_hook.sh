#!/usr/bin/env bash
# M2_SMOKE_HOOK：启动 Stage A IMU 输入探针（只读），立即返回。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT="${LIO_IMU_OUT:-/tmp/lio_stagea_imu}"
mkdir -p "$OUT"
python3 "$HERE/lio_stagea_imu_probe.py" --out "$OUT" --duration "${LIO_IMU_DURATION:-120}" \
  > "$OUT/probe.log" 2>&1 &
echo $! > "$OUT/probe.pid"
echo "[lio-imu] pid=$(cat "$OUT/probe.pid") out=$OUT"
