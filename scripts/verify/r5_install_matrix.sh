#!/usr/bin/env bash
# R5-01 安装态 12 计划矩阵：业务包只从正式安装树加载。
# 用法：scripts/verify/r5_install_matrix.sh --workspace <host-ws> --evidence <dir> [--plans "a b c"]
set -uo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/../.." && pwd)
WS=""
EVIDENCE=""
PLANS="mapping localization global_planning local_planning tracking perception terrain traversability navigation safety integration map_views"
while [ $# -gt 0 ]; do
  case "$1" in
    --workspace) WS="$2"; shift 2;;
    --evidence) EVIDENCE="$2"; shift 2;;
    --plans) PLANS="$2"; shift 2;;
    *) echo "unknown arg $1" >&2; exit 2;;
  esac
done
[ -n "$WS" ] && [ -n "$EVIDENCE" ] || { echo "--workspace/--evidence required" >&2; exit 2; }
WS=$(cd "$WS" && pwd)
[ -f "$WS/.profiles/x86_sim/identity.json" ] && [ -f "$WS/.profiles/x86_sim/install.ready.json" ] \
  && [ -f "$WS/install/setup.bash" ] || {
  echo "fixed workspace missing identity/ready/install: $WS" >&2; exit 2;
}
mkdir -p "$EVIDENCE"
EVIDENCE=$(cd "$EVIDENCE" && pwd)
CONTAINER_WS=$(python3 - "$WS" <<'INNER_PY'
import json, sys
from pathlib import Path
ws = Path(sys.argv[1])
data = json.loads((ws / '.profiles/x86_sim/identity.json').read_text())
install = Path(str(data['paths']['install']))
profile = Path(str(data['paths']['profile']))
if install.name != 'install' or install.parent != profile.parent.parent:
    raise SystemExit('invalid fixed workspace identity')
print(install.parent)
INNER_PY
)
INSTALL="$CONTAINER_WS/install"
IMAGE=${R5_BUILDER_IMAGE:-ros1-slam:noetic-sim-builder}
EMPTY=$(mktemp -d)
trap 'rm -rf "$EMPTY"' EXIT

FAIL=0
for plan in $PLANS; do
  docker run --rm \
    -v "$REPO":/opt/harness:ro \
    -v "$WS":"$CONTAINER_WS":ro \
    -v "$EMPTY":/opt/ros1-slam/navigation:ro \
    -v "$EVIDENCE":/evidence \
    -e VERIFY_CONTAINER=1 \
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