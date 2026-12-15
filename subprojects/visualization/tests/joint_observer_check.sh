#!/usr/bin/env bash
# R4-02 slice C: attach a read-only observer mid-run, close it, verify the
# formal navigation run still arrives and stops, and that the production graph
# is unchanged before attach vs after observer close.
#
# usage: joint_observer_check.sh --product <install-prefix> --out <evidence-dir>
set -uo pipefail

PRODUCT=""; OUT=""; MEASURE=0; RVIZMODEL=0
while [ $# -gt 0 ]; do
    case "$1" in
        --product) PRODUCT="$2"; shift 2;;
        --out) OUT="$2"; shift 2;;
        --measure) MEASURE=1; shift;;
        --rviz-model) RVIZMODEL=1; shift;;
        *) echo "usage: $0 --product <prefix> --out <dir> [--measure]" >&2; exit 2;;
    esac
done
[ -n "$PRODUCT" ] && [ -n "$OUT" ] || { echo "--product and --out required" >&2; exit 2; }
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
OUT="$(mkdir -p "$OUT" && cd "$OUT" && pwd)"
VIZ="$REPO/subprojects/visualization"
MASTER=http://127.0.0.1:11537
GW_PORT=19114
export ROS_MASTER_URI="$MASTER"

source /opt/ros/noetic/setup.bash

echo "=== start formal runner (normal) ==="
bash "$REPO/scripts/verify/m2_loop_runner.sh" --case normal --product "$PRODUCT" \
    --out "$OUT/run" --runs 1 > "$OUT/runner_console.log" 2>&1 &
RUNNER=$!

# wait for the production graph to exist
for _ in $(seq 1 320); do
    rostopic list 2>/dev/null | grep -qx /sim/odom_gt && break
    sleep 2
done
for _ in $(seq 1 320); do
    grep -q INTERACTIVE_READY "$OUT/run/normal_r1/runner.log" 2>/dev/null && break
    sleep 2
done

# wait until the carrier is actually moving (>0.1 m from start pose)
python3 - "$OUT" <<'PY' || { echo MISSING_MOTION > "$OUT/attach_motion.json"; }
import json, math, sys, time
import rospy
from nav_msgs.msg import Odometry
state = {'p': None}
def cb(m):
    q = m.pose.pose.position
    state['p'] = (q.x, q.y)
rospy.init_node('joint_motion_probe', anonymous=True)
rospy.Subscriber('/sim/odom_gt', Odometry, cb, queue_size=20)
deadline = time.time() + 180
base = None
while not rospy.is_shutdown() and time.time() < deadline:
    p = state['p']
    if p is not None:
        if base is None:
            base = p
        moved = math.hypot(p[0] - base[0], p[1] - base[1])
        if moved > 0.1:
            json.dump({'moving': True, 'moved_m': round(moved, 3), 'pose': p},
                      open(sys.argv[1] + '/attach_motion.json', 'w'))
            break
    time.sleep(0.2)
else:
    json.dump({'moving': False}, open(sys.argv[1] + '/attach_motion.json', 'w'))
PY

rostopic list | sort > "$OUT/topics_before_attach.txt" 2>&1
rosnode list | sort > "$OUT/nodes_before_attach.txt" 2>&1
if [ "$MEASURE" = "1" ]; then
    python3 "$VIZ/tests/phase_sampler.py" --seconds 4 --label pre_attach \
        --out "$OUT/phase_pre_attach.json" > "$OUT/phase_pre_attach.stdout" 2>&1 || true
fi

echo "=== attach observer ==="
python3 "$VIZ/connections/readonly_gateway.py" --port "$GW_PORT" > "$OUT/gateway_prod.log" 2>&1 &
GW=$!
sleep 2
timeout 45 python3 "$VIZ/connections/foxglove_ws_check.py" "ws://127.0.0.1:$GW_PORT" \
    --need-topics /nav/local/pose,/nav/bt/status,/nav/local/status,/nav/3d/global/path \
    --tf-chain map:base_link --timeout 35 > "$OUT/probe_prod.out" 2>&1
echo PROBE_RC=$? >> "$OUT/probe_prod.out"
rostopic list | sort > "$OUT/topics_attached.txt" 2>&1
rosnode list | sort > "$OUT/nodes_attached.txt" 2>&1
if [ "$RVIZMODEL" = "1" ]; then
    rosparam get /robot_description 2>/dev/null | head -c 200 > "$OUT/robot_description_head.txt"
    rosparam list 2>/dev/null | grep -c robot_description > "$OUT/robot_description_params.txt" || true
    DISPLAY=:99 DISABLE_ROS1_EOL_WARNINGS=1 rviz -d "$VIZ/layouts/rviz/production_model.rviz" \
        > "$OUT/rviz_model.log" 2>&1 &
    RVIZPID=$!
    sleep 12
    xwd -root -display :99 > /tmp/joint_model.xwd 2> "$OUT/xwd_model.err" && \
        convert xwd:/tmp/joint_model.xwd "png:$OUT/rviz_production_model.png" 2>> "$OUT/xwd_model.err" || echo XWD_FAIL >> "$OUT/xwd_model.err"
    kill $RVIZPID 2>/dev/null || true
fi
if [ "$MEASURE" = "1" ]; then
    # 第二个客户端：运动中再挂一个只读观察者
    timeout 8 python3 "$VIZ/connections/foxglove_ws_check.py" "ws://127.0.0.1:$GW_PORT" \
        --need-topics /nav/local/pose,/nav/bt/status --tf-chain map:base_link \
        --timeout 6 > "$OUT/probe_second_client.out" 2>&1 || true
    python3 "$VIZ/tests/phase_sampler.py" --seconds 4 --label attached \
        --out "$OUT/phase_attached.json" > "$OUT/phase_attached.stdout" 2>&1 || true
fi

echo "=== close observer while running ==="
kill "$GW" 2>/dev/null; wait "$GW" 2>/dev/null
sleep 2
ps -ef | grep -E "readonly_gateway.py --port $GW_PORT" | grep -v grep > "$OUT/gateway_after_close.txt" || true
rostopic list | sort > "$OUT/topics_after_close.txt" 2>&1
rosnode list | sort > "$OUT/nodes_after_close.txt" 2>&1
if [ "$MEASURE" = "1" ]; then
    python3 "$VIZ/tests/phase_sampler.py" --seconds 4 --label post_close \
        --out "$OUT/phase_post_close.json" > "$OUT/phase_post_close.stdout" 2>&1 || true
fi
diff -q "$OUT/topics_before_attach.txt" "$OUT/topics_after_close.txt" > "$OUT/topics_diff.txt" 2>&1; echo TOPICS_DIFF_RC=$? >> "$OUT/topics_diff.txt"
diff -q "$OUT/nodes_before_attach.txt" "$OUT/nodes_after_close.txt" > "$OUT/nodes_diff.txt" 2>&1; echo NODES_DIFF_RC=$? >> "$OUT/nodes_diff.txt"

echo "=== wait for runner to finish ==="
wait "$RUNNER"
echo RUNNER_RC=$? > "$OUT/runner_rc.txt"
cp "$OUT/run/normal_r1/result.json" "$OUT/result.json" 2>/dev/null || echo MISSING_RESULT > "$OUT/result.json"
cp "$OUT/run/normal_r1/arrival.json" "$OUT/arrival.json" 2>/dev/null || true
python3 - "$OUT" <<'PY'
import json, sys
out = sys.argv[1]
res = json.load(open(out + '/result.json'))
summary = {'ok': res.get('ok'), 'checks': res.get('checks'),
           'readings': {k: res.get(k) for k in
                        ('gt_end', 'gt_distance_m', 'stopped', 'last_cmd_vx')}}
print(json.dumps(summary, ensure_ascii=False, indent=1))
PY
echo JOINT_DONE