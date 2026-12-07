#!/usr/bin/env bash
# R5-01 安装态代表用例：仅安装树运行导航装配、定位与局部规划入口。
# 用法：
#   scripts/verify/r5_install_probe.sh --generation <host-generation-dir> \
#     --evidence <host-dir> [--repo <repo>] [--case all|platform|localization|local_planning]
# 产物：<evidence>/platform/、<evidence>/<suite>.imports.json、<evidence>/<case>.out
set -uo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/../.." && pwd)
GEN=""
EVIDENCE=""
CASE="all"
while [ $# -gt 0 ]; do
  case "$1" in
    --generation) GEN="$2"; shift 2;;
    --evidence) EVIDENCE="$2"; shift 2;;
    --repo) REPO="$2"; shift 2;;
    --case) CASE="$2"; shift 2;;
    *) echo "unknown arg $1" >&2; exit 2;;
  esac
done
[ -n "$GEN" ] && [ -n "$EVIDENCE" ] || { echo "--generation/--evidence required" >&2; exit 2; }
GEN=$(cd "$GEN" && pwd)
mkdir -p "$EVIDENCE"
EVIDENCE=$(cd "$EVIDENCE" && pwd)

CONTAINER_GEN=$(python3 - "$GEN" <<'PY'
import json, sys
from pathlib import Path
data = json.loads((Path(sys.argv[1]) / 'identity.json').read_text())
print(data['paths']['profile'])
PY
)
INSTALL="$CONTAINER_GEN/install"
IMAGE=${R5_BUILDER_IMAGE:-ros1-slam:noetic-sim-builder}
EMPTY=$(mktemp -d)
trap 'rm -rf "$EMPTY"' EXIT

FAIL=0
run() { # name, command
  local name="$1" cmd="$2" rc
  docker run --rm \
    -v "$REPO":/opt/harness:ro \
    -v "$GEN":"$CONTAINER_GEN":ro \
    -v "$EMPTY":/opt/ros1-slam/navigation:ro \
    -v "$EVIDENCE":/evidence \
    -e V8_VERIFY_CONTAINER=1 \
    -e PYTHONPATH=/opt/harness/navigation/verification \
    --entrypoint bash "$IMAGE" -lc "$cmd" > "$EVIDENCE/$name.out" 2>&1
  rc=$?
  echo "$rc" > "$EVIDENCE/$name.rc"
  [ "$rc" -eq 0 ] || FAIL=1
}

case "$CASE" in
  all|platform)
    run platform "source /opt/ros/noetic/setup.bash
      source $INSTALL/setup.bash
      python3 /opt/harness/scripts/verify/v_platform_install_smoke.py \
        --install-prefix $INSTALL --evidence /evidence/platform"
    ;;
esac

case "$CASE" in
  all|localization)
    run localization "source /opt/ros/noetic/setup.bash
      python3 -B -m verification verify localization \
        --only localization.pose_contract \
        --install-prefix $INSTALL --install-evidence /evidence"
    ;;
esac

case "$CASE" in
  all|local_planning)
    run local_planning "source /opt/ros/noetic/setup.bash
      python3 -B -m verification verify local_planning \
        --only local.contracts \
        --install-prefix $INSTALL --install-evidence /evidence"
    ;;
esac

echo "install=$INSTALL evidence=$EVIDENCE"
for f in "$EVIDENCE"/*.out; do
  verdict=$(grep -o '"verdict": "[A-Z]*"' "$f" | tail -1 || true)
  echo "$(basename "$f") ${verdict:-} rc=$(cat "${f%.out}.rc" 2>/dev/null || echo '?')"
done
exit "$FAIL"