#!/usr/bin/env bash
# Start the Console simulation container and host agent on a host without NVIDIA GPU.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
CONTAINER=ros1-slam-sim-viz
PORT="${CONSOLE_AGENT_PORT:-8780}"
BIND="${CONSOLE_AGENT_BIND:-0.0.0.0}"
case "$BIND" in
  0.0.0.0|::|"") ACCESS_HOST=127.0.0.1 ;;
  *) ACCESS_HOST="$BIND" ;;
esac
case "$ACCESS_HOST" in
  *:*) URL_HOST="[$ACCESS_HOST]" ;;
  *) URL_HOST="$ACCESS_HOST" ;;
esac

command -v docker >/dev/null 2>&1 || { echo '[nogpu] docker 不可用' >&2; exit 2; }
command -v python3 >/dev/null 2>&1 || { echo '[nogpu] python3 不可用（Console agent 需要 Python 3.8+）' >&2; exit 2; }
docker info >/dev/null 2>&1 || { echo '[nogpu] 无法连接 Docker daemon' >&2; exit 2; }

(
  cd "$ROOT/docker"
  if ! compose_error="$(docker compose -f docker-compose.yml -f docker-compose.nogpu.yml config -q 2>&1)"; then
    echo '[nogpu] Compose 配置解析失败；无 GPU 覆盖需要 Docker Compose v2.24+（支持 !reset）' >&2
    printf '%s\n' "$compose_error" >&2
    exit 2
  fi
  docker compose -f docker-compose.yml -f docker-compose.nogpu.yml \
    --profile viz up -d --no-build sim-viz
)

ready=0
for _ in $(seq 1 40); do
  if timeout 3 docker exec "$CONTAINER" bash -lc 'test "${USE_XVFB:-0}" = 1 && test "${LIBGL_ALWAYS_SOFTWARE:-0}" = 1 && test -S /tmp/.X11-unix/X99 && pgrep -x Xvfb >/dev/null' >/dev/null 2>&1; then
    ready=1
    break
  fi
  sleep 0.5
done
[ "$ready" = 1 ] || { echo '[nogpu] sim-viz 未在 20 秒内就绪；查看 docker logs ros1-slam-sim-viz' >&2; exit 1; }

requests="$(docker inspect --format '{{json .HostConfig.DeviceRequests}}' "$CONTAINER")"
if [ -n "$requests" ] && [ "$requests" != 'null' ] && [ "$requests" != '[]' ]; then
  echo "[nogpu] $CONTAINER 仍带设备请求: $requests" >&2
  exit 1
fi

renderer="$(timeout 10 docker exec "$CONTAINER" bash -lc 'glxinfo -B 2>/dev/null | sed -n "s/^OpenGL renderer string: //p" | head -1')"
case "$renderer" in
  *llvmpipe*|*softpipe*) ;;
  *) echo "[nogpu] 未确认软件 OpenGL renderer，当前值: ${renderer:-missing}" >&2; exit 1 ;;
esac
echo "[nogpu] $CONTAINER 已启动，OpenGL renderer=${renderer}"

bash "$ROOT/subprojects/console/console/start_agent.sh" --start
python3 - "$URL_HOST" "$PORT" <<'PY'
import json, sys, time, urllib.request
url = 'http://%s:%s/api/health' % (sys.argv[1], sys.argv[2])
last = None
for _ in range(40):
    try:
        with urllib.request.urlopen(url, timeout=1) as response:
            data = json.load(response)
        if data.get('ok'):
            print('[nogpu] Console agent 正常:', url)
            break
    except Exception as error:  # noqa: BLE001
        last = error
    time.sleep(0.5)
else:
    raise SystemExit('[nogpu] Console agent 健康检查失败: %s' % last)
PY
echo "[nogpu] 控制台: http://${URL_HOST}:${PORT}/console.html"
