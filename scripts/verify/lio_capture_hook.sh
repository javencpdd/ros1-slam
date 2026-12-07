#!/usr/bin/env bash
# M2_SMOKE_HOOK: start LIO A1/A4 capture and return.
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT="${LIO_CAPTURE_OUT:-/tmp/lio_capture}"
mkdir -p "$OUT"
python3 "$HERE/lio_sensor_capture.py" --out "$OUT" --duration "${LIO_CAPTURE_DURATION:-120}" > "$OUT/capture.log" 2>&1 &
echo $! > "$OUT/capture.pid"
echo "[lio-capture] pid=$(cat "$OUT/capture.pid") out=$OUT"
