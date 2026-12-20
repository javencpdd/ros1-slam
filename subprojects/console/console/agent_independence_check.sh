#!/usr/bin/env bash
# R4-03E: kill the console agent mid-run; the autonomous normal task must still arrive.
set -uo pipefail
PRODUCT="$1"; OUT="$2"
REPO=/opt/ros1-slam
mkdir -p "$OUT"
source /opt/noetic/setup.bash 2>/dev/null || source /opt/ros/noetic/setup.bash
export ROS_MASTER_URI=http://127.0.0.1:11537

echo "=== runner ==="
bash "$REPO/scripts/verify/m2_loop_runner.sh" --case normal --product "$PRODUCT" \
  --out "$OUT/run" --runs 1 > "$OUT/runner_console.log" 2>&1 &
RUNNER=$!
for _ in $(seq 1 320); do grep -q INTERACTIVE_READY "$OUT/run/normal_r1/runner.log" 2>/dev/null && break; sleep 2; done

python3 - "$OUT" <<'PY'
import json, math, sys, time
import rospy
from nav_msgs.msg import Odometry
state = {'p': None}
def cb(m):
    q = m.pose.pose.position; state['p'] = (q.x, q.y)
rospy.init_node('agent_indep_motion', anonymous=True)
rospy.Subscriber('/sim/odom_gt', Odometry, cb, queue_size=20)
deadline = time.time() + 200; base = None
while not rospy.is_shutdown() and time.time() < deadline:
    p = state['p']
    if p is not None:
        base = base or p
        if math.hypot(p[0]-base[0], p[1]-base[1]) > 0.1:
            json.dump({'moving': True}, open(sys.argv[1] + '/motion.json', 'w')); break
    time.sleep(0.2)
else:
    json.dump({'moving': False}, open(sys.argv[1] + '/motion.json', 'w'))
PY

echo "=== start agent mid-run ==="
ROS1_SLAM_CONSOLE_RUN="$OUT/agent_state" python3 "$REPO/subprojects/console/console/agent.py" \
  --bind 127.0.0.1 --port 18790 > "$OUT/agent.log" 2>&1 &
AGENT=$!
for _ in $(seq 1 40); do curl -sf http://127.0.0.1:18790/api/health >/dev/null 2>&1 && break; sleep 0.5; done
curl -s http://127.0.0.1:18790/api/whoami > "$OUT/whoami_before_kill.json" || true
kill "$AGENT" 2>/dev/null; wait "$AGENT" 2>/dev/null
sleep 1
ps -p "$AGENT" > "$OUT/agent_after_kill.txt" 2>&1 || true

echo "=== wait runner ==="
wait "$RUNNER"
echo RUNNER_RC=$? > "$OUT/runner_rc.txt"
cp "$OUT/run/normal_r1/result.json" "$OUT/result.json" 2>/dev/null || echo MISSING > "$OUT/result.json"
python3 - "$OUT" <<'PY'
import json, sys
d = json.load(open(sys.argv[1] + '/result.json'))
print(json.dumps({'ok': d.get('ok'), 'gt_distance': d.get('readings', {}).get('gt_distance'),
                  'stopped': d.get('checks', {}).get('stopped_last_1s'),
                  'cmd_zero': d.get('checks', {}).get('cmd_zero')}, ensure_ascii=False))
PY
echo AGENT_INDEP_DONE
