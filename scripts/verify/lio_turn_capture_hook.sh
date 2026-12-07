#!/usr/bin/env bash
# M2_SMOKE_HOOK: start B0 turn-input capture and return.
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT="${LIO_TURN_OUT:-/tmp/lio_turn}"
mkdir -p "$OUT"
python3 "$HERE/lio_turn_capture.py" --out "$OUT" --duration "${LIO_TURN_DURATION:-120}" > "$OUT/capture.log" 2>&1 &
echo $! > "$OUT/capture.pid"
echo "[lio-turn] pid=$(cat "$OUT/capture.pid") out=$OUT"
