#!/usr/bin/env bash
# R2-02 最小安全链场景取证：每个场景独立 roscore/节点，避免参数与注册残留。
set -u

SCENARIO="${1:-hold}"
PORT="${2:-11321}"
REPO="${3:-/opt/ros1-slam}"
LOG_DIR="${4:-$REPO/note/进度/00_专题/00_v9.1_R2-02_证据_2026-12-01_复审整改}"

source /opt/ros/noetic/setup.bash
source "$REPO/ws/devel/setup.bash"
mkdir -p "$LOG_DIR"
export ROS_MASTER_URI="http://127.0.0.1:${PORT}"

roscore -p "$PORT" >"$LOG_DIR/roscore_${SCENARIO}.log" 2>&1 &
ROSCORE_PID=$!
for _ in $(seq 1 60); do
    if rostopic list >/dev/null 2>&1; then
        break
    fi
    sleep 0.25
done

ENABLE=true
REQUIRE_HEALTH="[]"
PERMIT_TTL=1.0
case "$SCENARIO" in
    hold)
        ENABLE=false
        ;;
    health)
        REQUIRE_HEALTH="[localization]"
        ;;
    stop_expired)
        PERMIT_TTL=0.3
        ;;
esac

python3 "$REPO/navigation/platform/navigation_safety/scripts/safety_core_node.py" \
    __name:=safety_core \
    "_enable:=${ENABLE}" \
    "_require_health:=${REQUIRE_HEALTH}" \
    "_permit_ttl_s:=${PERMIT_TTL}" \
    >"$LOG_DIR/node_${SCENARIO}.log" 2>&1 &
NODE_PID=$!
sleep 1.2

python3 "$REPO/navigation/platform/navigation_safety/tools/safety_chain_probe.py" "$SCENARIO" \
    >"$LOG_DIR/probe_${SCENARIO}.json"
RC=$?
cat "$LOG_DIR/probe_${SCENARIO}.json"
printf '%s_RC=%s\n' "$SCENARIO" "$RC"

kill "$NODE_PID" >/dev/null 2>&1 || true
kill "$ROSCORE_PID" >/dev/null 2>&1 || true
wait "$NODE_PID" >/dev/null 2>&1 || true
wait "$ROSCORE_PID" >/dev/null 2>&1 || true
exit "$RC"
