#!/usr/bin/env bash
# Console self-check (host, standalone P3). Read-only: starts nothing.
# P1/P2 integration checks run only when the sibling repos are present.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"   # P3 repo root
REPO_ROOT="${ROS1_SLAM_ROOT:-$ROOT/../..}"
export ROS1_SLAM_ROOT="$REPO_ROOT"
FAIL=0
ok() { printf 'PASS  %s\n' "$1"; }
bad() { printf 'FAIL  %s\n' "$1"; FAIL=1; }

command -v docker >/dev/null && ok 'docker' || bad 'docker'
for name in ros1-slam-roscore ros1-slam-rosbridge; do
  if docker ps --format '{{.Names}}' | grep -qx "$name"; then ok "container $name"; else bad "container $name"; fi
done
for path in console/ui/console.html console/ui/assets/console/console.js \
            console/ui/assets/console/patrol.js \
            console/ui/assets/console/rosbridge.js console/ui/assets/console/route_sample.json \
            console/ui/assets/data/maps.json \
            console/ui/assets/data/worlds/worlds.json; do
  [[ -f "$ROOT/$path" ]] && ok "$path" || bad "$path"
done
if curl -fsS --max-time 2 http://127.0.0.1:8780/api/health >/dev/null 2>&1; then
  ok 'agent /api/health'
  curl -fsS --max-time 8 http://127.0.0.1:8780/api/tasks/catalog >/dev/null 2>&1 \
    && ok 'agent /api/tasks/catalog' || bad 'agent /api/tasks/catalog'
  curl -fsS --max-time 2 http://127.0.0.1:8780/api/whoami >/dev/null 2>&1 \
    && ok 'agent /api/whoami' || bad 'agent /api/whoami'
else
  bad 'agent /api/health（bash console/start_agent.sh --start）'
fi
for url in http://127.0.0.1:8780/console.html http://127.0.0.1:8780/assets/data/maps.json \
           http://127.0.0.1:8780/assets/data/worlds/worlds.json; do
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 3 "$url" || true)
  [[ "$code" == 200 ]] && ok "$url" || bad "$url -> $code"
done
if command -v node >/dev/null; then
  node -e "new Function(require('fs').readFileSync('$ROOT/console/ui/assets/console/console.js','utf8'))" \
    && ok 'console.js syntax' || bad 'console.js syntax'
  node -e "new Function(require('fs').readFileSync('$ROOT/console/ui/assets/console/mission_events.js','utf8'))" \
    && ok 'mission_events.js syntax' || bad 'mission_events.js syntax'
  node -e "new Function(require('fs').readFileSync('$ROOT/console/ui/assets/console/map_pick.js','utf8'))" \
    && ok 'map_pick.js syntax' || bad 'map_pick.js syntax'
  node --check "$ROOT/console/ui/assets/console/patrol.js" \
    && ok 'patrol.js syntax' || bad 'patrol.js syntax'
  node "$ROOT/console/test_mission_events.js" >/dev/null 2>&1 \
    && ok 'mission events tests' || bad 'mission events tests'
  node "$ROOT/console/test_map_pick.js" >/dev/null 2>&1 \
    && ok 'map pick tests' || bad 'map pick tests'
fi
python3 -m py_compile "$ROOT/console/agent.py" \
  "$ROOT/console/patrol.py" \
  "$ROOT/console/bt_tree.py" "$ROOT/console/capability.py" \
  "$ROOT/console/capability_runner.py" "$ROOT/console/route_planner.py" "$ROOT/console/scenarios.py" \
  "$ROOT/console/r5_tasks.py" "$ROOT/console/test_tasks.py" "$ROOT/console/live_telemetry.py" \
  "$ROOT/console/sim_tools.py" "$ROOT/console/teleop.py" \
  "$ROOT/console/ops/build_maps_index.py" "$ROOT/console/ops/build_world_scenes.py" \
  "$ROOT/console/ops/world_registry.py" \
  && ok 'python syntax' || bad 'python syntax'
python3 "$ROOT/console/ops/world_registry.py" --check >/dev/null 2>&1 \
  && ok 'world registry' || bad 'world registry'
python3 - "$ROOT" <<'PY'
import json, os, sys
root = sys.argv[1]
for path in ('console/ui/assets/data/maps.json', 'console/ui/assets/data/worlds/worlds.json'):
    data = json.load(open(os.path.join(root, path), encoding='utf-8'))
    assert data.get('schema'), path
print('PASS  json schema')
PY
# --- P1 integration checks (only when the platform repo is beside us) ---
if [[ -d "$REPO_ROOT/navigation/platform/nav_bt" ]]; then
  python3 "$ROOT/console/test_bt_config.py" >/dev/null 2>&1 \
    && ok 'BT config profile keys' || bad 'BT config profile keys'
  python3 -B "$REPO_ROOT/navigation/platform/nav_bt/scripts/test_goal_gate_policy.py" >/dev/null 2>&1 \
    && ok 'BT goal gate policy' || bad 'BT goal gate policy'
  python3 - "$REPO_ROOT" <<'PY'
import json, os, sys
root = sys.argv[1]
path = os.path.join(root, 'web/assets/data/3d_runs.json')
if os.path.exists(path):
    assert json.load(open(path, encoding='utf-8')).get('schema')
    print('PASS  web 3d_runs schema')
else:
    print('SKIP  web 3d_runs')
PY
else
  echo 'SKIP  P1 integration（nav_bt 不在 ROS1_SLAM_ROOT）'
fi
[[ $FAIL -eq 0 ]] && echo 'ALL PASS' || echo 'HAS FAILURES'
exit $FAIL
