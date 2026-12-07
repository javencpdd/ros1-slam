#!/usr/bin/env bash
# M2_SMOKE_HOOK for flypoint attribution: start the recorder and return.
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT="${FLYPOINT_RUN:-/tmp/flypoint_run}"
mkdir -p "$OUT"
python3 "$HERE/flypoint_capture.py" --out "$OUT" \
  --duration "${FLYPOINT_DURATION:-150}" > "$OUT/capture.log" 2>&1 &
echo $! > "$OUT/capture.pid"
echo "[flypoint] recorder pid=$(cat "$OUT/capture.pid") out=$OUT"