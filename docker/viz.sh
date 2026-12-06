#!/usr/bin/env bash
# 兼容转发（R4-02 切片 A，2026-12-07）：真身已迁入
# subprojects/visualization/launchers/viz.sh（doctor/gzclient/rviz-*）。
# 旧调用方无需改动；新代码请直接用新路径。
set -eo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
echo "[viz.sh] 转发至 subprojects/visualization/launchers/viz.sh（旧入口保留）" >&2
exec bash "$ROOT/subprojects/visualization/launchers/viz.sh" "$@"