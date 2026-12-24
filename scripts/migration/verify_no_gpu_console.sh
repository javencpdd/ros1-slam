#!/usr/bin/env bash
# Verify the no-GPU Compose path, running container, software GL and Console live endpoint.
# Optional argument: a Console run id whose live telemetry must be present.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
CONTAINER=ros1-slam-sim-viz
PORT="${CONSOLE_AGENT_PORT:-8780}"
RUN_ID="${1:-${CONSOLE_RUN_ID:-}}"
BIND="${CONSOLE_AGENT_BIND:-0.0.0.0}"
case "$BIND" in
  0.0.0.0|::|"") ACCESS_HOST=127.0.0.1 ;;
  *) ACCESS_HOST="$BIND" ;;
esac
case "$ACCESS_HOST" in
  *:*) URL_HOST="[$ACCESS_HOST]" ;;
  *) URL_HOST="$ACCESS_HOST" ;;
esac

command -v docker >/dev/null 2>&1 || { echo '[verify] docker 不可用' >&2; exit 2; }
command -v python3 >/dev/null 2>&1 || { echo '[verify] python3 不可用' >&2; exit 2; }

python3 - "$ROOT" <<'PY'
import json, os, subprocess, sys
from pathlib import Path
root = Path(sys.argv[1])
env_file = root / 'docker/.env'
if not env_file.is_file():
    env_file = root / 'docker/.env.example'
cmd = ['docker', 'compose', '--env-file', str(env_file),
       '-f', str(root / 'docker/docker-compose.yml'),
       '-f', str(root / 'docker/docker-compose.nogpu.yml'),
       '--profile', 'viz', 'config', '--format', 'json']
result = subprocess.run(cmd, env={**os.environ, 'PROFILE': 'sim', 'SLIM': '0'},
                        capture_output=True, text=True, timeout=60)
if result.returncode:
    raise SystemExit('compose config failed (need Compose v2.24+):\n' + result.stderr)
services = json.loads(result.stdout)['services']
for name in ('slam', 'sim-viz'):
    deploy = services[name].get('deploy') or {}
    devices = (((deploy.get('resources') or {}).get('reservations') or {}).get('devices') or [])
    if devices:
        raise SystemExit('%s still requests GPU devices: %r' % (name, devices))
viz = services['sim-viz']
expected = {'USE_XVFB': '1', 'LIBGL_ALWAYS_SOFTWARE': '1', 'DISPLAY': ':99'}
for key, value in expected.items():
    actual = (viz.get('environment') or {}).get(key)
    if actual != value:
        raise SystemExit('sim-viz %s=%r, expected %r' % (key, actual, value))
if viz.get('container_name') != 'ros1-slam-sim-viz':
    raise SystemExit('Console container name changed: %r' % viz.get('container_name'))
if any(mount.get('target') == '/tmp/.X11-unix' for mount in (viz.get('volumes') or [])):
    raise SystemExit('sim-viz still bind-mounts host /tmp/.X11-unix')
print('[verify] compose: GPU reservations and host X11 mount removed, Xvfb/Mesa defaults active')
PY

python3 - "$CONTAINER" <<'PY'
import json, subprocess, sys
name = sys.argv[1]
raw = subprocess.check_output(['docker', 'inspect', name], text=True)
info = json.loads(raw)[0]
if not info.get('State', {}).get('Running'):
    raise SystemExit('%s is not running' % name)
requests = info.get('HostConfig', {}).get('DeviceRequests') or []
if requests:
    raise SystemExit('%s still has DeviceRequests: %r' % (name, requests))
mounts = info.get('Mounts') or []
if any(item.get('Destination') == '/tmp/.X11-unix' for item in mounts):
    raise SystemExit('%s still mounts host /tmp/.X11-unix' % name)
env = dict(item.split('=', 1) for item in info.get('Config', {}).get('Env', []) if '=' in item)
expected = {'USE_XVFB': '1', 'LIBGL_ALWAYS_SOFTWARE': '1', 'DISPLAY': ':99'}
for key, value in expected.items():
    if env.get(key) != value:
        raise SystemExit('%s env %s=%r, expected %r' % (name, key, env.get(key), value))
print('[verify] container: running with no NVIDIA DeviceRequests and software-render env')
PY

renderer="$(timeout 10 docker exec "$CONTAINER" bash -lc 'glxinfo -B 2>/dev/null | sed -n "s/^OpenGL renderer string: //p" | head -1')"
case "$renderer" in
  *llvmpipe*|*softpipe*) echo "[verify] OpenGL renderer: $renderer" ;;
  *) echo "[verify] expected llvmpipe/softpipe, got: ${renderer:-missing}" >&2; exit 1 ;;
esac

python3 - "$URL_HOST" "$PORT" "$RUN_ID" <<'PY'
import json, sys, urllib.request
from pathlib import Path
host, port, run_id = sys.argv[1], sys.argv[2], sys.argv[3]
base = 'http://%s:%s' % (host, port)
with urllib.request.urlopen(base + '/api/health', timeout=3) as response:
    health = json.load(response)
if not health.get('ok'):
    raise SystemExit('Console agent health failed: %r' % health)
print('[verify] Console agent health: ok')
if run_id:
    with urllib.request.urlopen(base + '/api/tasks/runs/%s' % run_id, timeout=3) as response:
        task_payload = json.load(response)
    run = task_payload.get('run') or {}
    if (run.get('status') != 'done' or run.get('success') is not True
            or run.get('returncode') != 0 or run.get('error')):
        raise SystemExit('task did not succeed: status=%r success=%r returncode=%r error=%r' % (
            run.get('status'), run.get('success'), run.get('returncode'), run.get('error')))
    output_path = Path(str(run.get('output_path') or ''))
    if not output_path.is_file():
        raise SystemExit('task result missing: %s' % output_path)
    task_result = json.loads(output_path.read_text(encoding='utf-8'))
    if task_result.get('ok') is not True or task_result.get('validation_error'):
        raise SystemExit('task result rejected: ok=%r validation_error=%r' % (
            task_result.get('ok'), task_result.get('validation_error')))
    print('[verify] task: done returncode=0 result.ok=true')
    with urllib.request.urlopen(base + '/api/tasks/runs/%s/live' % run_id, timeout=3) as response:
        payload = json.load(response)
    live = payload.get('live') or {}
    received = live.get('received') or {}
    required = ('pose', 'global_path', 'local_trajectory', 'bt_status')
    missing = [key for key in required if not received.get(key)]
    global_points = len(((live.get('global_path') or {}).get('points') or []))
    local_points = len(((live.get('local_trajectory') or {}).get('points') or []))
    if live.get('schema') != 'console_live/v1' or missing or not global_points or not local_points:
        raise SystemExit('live telemetry incomplete: schema=%r missing=%r global_points=%d local_points=%d' % (
            live.get('schema'), missing, global_points, local_points))
    print('[verify] live telemetry: schema=%s channels=4 global_points=%d local_points=%d' % (
        live['schema'], global_points, local_points))
PY
