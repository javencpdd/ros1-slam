#!/usr/bin/env bash
# x86 simulation build wrapper; target selection and cache ownership live in the helper.
# Usage: bash docker/build.sh [--plan | --clean] (WS_DIR/JOBS are explicit inputs).
set -eo pipefail

HERE="$(cd "$(/usr/bin/dirname "${BASH_SOURCE[0]}")" && pwd)"
WS_ROOT="${WS_ROOT:-${HERE%/*}}"
WS_DIR="${WS_DIR:-${WS_ROOT}/ws}"
JOBS="${JOBS:-4}"
ACTION=build
CLEAN=0
while [ "$#" -gt 0 ]; do
    case "$1" in
        --plan) ACTION=plan ;;
        --clean) CLEAN=1 ;;
        *) echo "[build] unknown argument: $1 (use --plan or --clean)" >&2; exit 2 ;;
    esac
    shift
done
if [ "$ACTION" = plan ] && [ "$CLEAN" = 1 ]; then
    echo "[build] --plan is read-only and cannot be combined with --clean" >&2
    exit 2
fi
if ! [[ "$JOBS" =~ ^[1-9][0-9]*$ ]]; then
    echo "[build] JOBS must be a positive integer" >&2
    exit 2
fi
case "${PROFILE:-sim}" in
    sim|dev) ;;
    *) echo "[build] x86_sim requires PROFILE=sim (dev is an alias); core is unsupported. Lite3 uses the native target helper." >&2; exit 2 ;;
esac
if [ "${SLIM:-0}" != 0 ]; then
    echo "[build] SLIM is retired; only SLIM=0 is accepted. Package roots are selected by profiles.json." >&2
    exit 2
fi
if [ "$ACTION" = build ]; then
    mkdir -p "$WS_DIR"
    exec 9>"$WS_DIR/.build.lock"
    if ! flock -n 9; then echo "[build] another build holds $WS_DIR/.build.lock" >&2; exit 3; fi
fi
HELPER="${WS_ROOT}/scripts/build/target_workspace.py"
PROFILES="${WS_ROOT}/tooling/build/profiles.json"
if [ ! -f "$HELPER" ] || [ ! -f "$PROFILES" ]; then
    echo "[build] missing target helper or profiles under ${WS_ROOT}" >&2
    exit 2
fi
ARGS=("$HELPER" "$ACTION" --target x86_sim --workspace "$WS_DIR" --profiles "$PROFILES" --jobs "$JOBS")
if [ "$ACTION" = build ]; then ARGS+=(--install); fi
if [ "$CLEAN" = 1 ]; then ARGS+=(--clean); fi
if [ "$ACTION" = plan ]; then
    exec python3 -B "${ARGS[@]}"
fi
if [ "${ROS_DISTRO:-noetic}" != noetic ] || [ ! -f /opt/ros/noetic/setup.bash ]; then
    echo "[build] ROS1 Noetic is required; --plan works on a host without ROS" >&2
    exit 2
fi
# Preserve system SDKs via default compiler paths/ldconfig, not ambient overlays.
# Only these inputs enter the compiler shell; workspace/jobs/flags stay in argv.
/usr/bin/env -i HOME="${HOME}" \
    PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
    LANG=C.UTF-8 LC_ALL=C.UTF-8 CPATH=/opt/ros/noetic/include \
    /bin/bash --noprofile --norc -c '
        set -eo pipefail
        source /opt/ros/noetic/setup.bash
        exec /usr/bin/python3 -B "$@"
    ' target-build "${ARGS[@]}"
rc=$?
[ "$rc" = 0 ] || exit "$rc"

# R1-04: third-party packages may lack install() rules; stage the exact devel
# libs/executables into install and record hashes. Source trees stay unchanged.
if [ -d "$WS_DIR/install/lib" ] && [ -d "$WS_DIR/devel/lib" ]; then
    _before=$(mktemp)
    _after=$(mktemp)
    (cd "$WS_DIR/install/lib" && find . -type f | sort > "$_before")
    cp -a -n "$WS_DIR/devel/lib/." "$WS_DIR/install/lib/"
    (cd "$WS_DIR/install/lib" && find . -type f | sort > "$_after")
    (cd "$WS_DIR/install/lib" && comm -13 "$_before" "$_after" | while read -r f; do sha256sum "$f"; done) > "$WS_DIR/install/staged_libs.sha256"
    rm -f "$_before" "$_after"
fi

# R1-04: install public pure-Python packages into the target devel view and
# record a reproducible manifest. --no-deps + explicit order; no ROS import.
/usr/bin/env -i HOME="${HOME}" PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin LANG=C.UTF-8 LC_ALL=C.UTF-8 /usr/bin/python3 - "$PROFILES" "$WS_ROOT" "$WS_DIR" <<'PY'
import hashlib
import json
import os
import subprocess
import sys

profiles, root, workspace = sys.argv[1:4]
try:
    packages = json.load(open(profiles, encoding='utf-8')).get('python_packages') or {}
except (OSError, ValueError) as exc:
    print('[build] python_packages skipped: %s' % exc, file=sys.stderr)
    raise SystemExit(0)
if not packages:
    print('[build] python_packages: none declared')
    raise SystemExit(0)
targets = [('devel', os.path.join(workspace, 'devel', 'lib', 'python3', 'dist-packages'))]
install_root = os.path.join(workspace, 'install')
if os.path.isdir(install_root):
    targets.append(('install', os.path.join(install_root, 'lib', 'python3', 'dist-packages')))
for label, target in targets:
    os.makedirs(target, exist_ok=True)
    for name, relative in packages.items():
        source = os.path.join(root, relative)
        subprocess.check_call([sys.executable, '-m', 'pip', 'install', '--quiet', '--no-deps',
                               '--target', target, source])
    manifest = os.path.join(workspace, label, 'python_packages.sha256')
    with open(manifest, 'w', encoding='utf-8') as stream:
        for base, _, files in os.walk(target):
            for filename in sorted(files):
                path = os.path.join(base, filename)
                digest = hashlib.sha256(open(path, 'rb').read()).hexdigest()
                stream.write('%s  %s\n' % (digest, os.path.relpath(path, target)))
print('[build] python_packages installed: %s (%s)' %
      (', '.join(sorted(packages)), ','.join(label for label, _ in targets)))
PY
