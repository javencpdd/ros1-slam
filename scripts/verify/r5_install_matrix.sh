#!/usr/bin/env bash
# R5-01 安装态 12 计划矩阵：业务包只从正式安装树加载。
# 用法：scripts/verify/r5_install_matrix.sh --generation <host-gen> --evidence <dir> [--plans "a b c"]
set -uo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/../.." && pwd)
GEN=""
EVIDENCE=""
PLANS="mapping localization global_planning local_planning tracking perception terrain traversability navigation safety integration map_views"
while [ $# -gt 0 ]; do
  case "$1" in
    --generation) GEN="$2"; shift 2;;
    --evidence) EVIDENCE="$2"; shift 2;;
    --plans) PLANS="$2"; shift 2;;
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
print(json.loads((Path(sys.argv[1]) / 'identity.json').read_text())['paths']['profile'])
PY
)
INSTALL="$CONTAINER_GEN/install"
IMAGE=${R5_BUILDER_IMAGE:-ros1-slam:noetic-sim-builder}
EMPTY=$(mktemp -d)
trap 'rm -rf "$EMPTY"' EXIT

FAIL=0
for plan in $PLANS; do
  docker run --rm \
    -v "$REPO":/opt/harness:ro \
    -v "$GEN":"$CONTAINER_GEN":ro \
    -v "$EMPTY":/opt/ros1-slam/navigation:ro \
    -v "$EVIDENCE":/evidence \
    -e V8_VERIFY_CONTAINER=1 \
    -e PYTHONPATH=/opt/harness/navigation/verification \
    --entrypoint bash "$IMAGE" -lc "source /opt/ros/noetic/setup.bash; \
      python3 -B -m verification verify $plan \
        --install-prefix $INSTALL --install-evidence /evidence" \
    > "$EVIDENCE/$plan.out" 2>&1
  rc=$?
  echo "$rc" > "$EVIDENCE/$plan.rc"
  [ "$rc" -eq 0 ] || FAIL=1
  verdict=$(grep -o '"verdict": "[A-Z]*"' "$EVIDENCE/$plan.out" | tail -1 || true)
  echo "$plan rc=$rc ${verdict:-}"
done
exit "$FAIL"