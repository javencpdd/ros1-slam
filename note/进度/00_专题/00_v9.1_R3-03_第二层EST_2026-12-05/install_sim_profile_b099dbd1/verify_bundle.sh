#!/bin/bash
# Wait for generation readiness, then verify install artifacts. Prints VERIFY_DONE at end.
G=/home/jack/ysc-code/ros1-slam/workspaces/navigation/x86_sim/x86_64/b099dbd16742fba2fa5af94cc02ec6b9a6cce43263d28d3d383c2bbb9b64f53f
DEADLINE=$(( $(date +%s) + 1800 ))
until [ -f "$G/install.ready.json" ]; do
  if [ "$(date +%s)" -gt "$DEADLINE" ]; then echo "TIMEOUT waiting install.ready.json"; exit 1; fi
  sleep 10
done
echo "READY: $(date -u +%FT%TZ)"
cd /home/jack/ysc-code/ros1-slam
echo "--- identity ---"
python3 - <<'EOF'
import json
g='/home/jack/ysc-code/ros1-slam/workspaces/navigation/x86_sim/x86_64/b099dbd16742fba2fa5af94cc02ec6b9a6cce43263d28d3d383c2bbb9b64f53f'
i=json.load(open(g+'/identity.json')); r=json.load(open(g+'/install.ready.json'))
print('build_key', i.get('generation',i).get('build_key'))
print('env_sha256', i.get('generation',i).get('environment_sha256'))
print('sources_sha256', i.get('generation',i).get('package_sources_sha256'))
print('ready_keys', sorted(r))
print('ready_schema', r.get('schema_version'))
EOF
echo "--- verify_install ---"
python3 docker/verify_install.py "$G/install"; echo "verify_rc=$?"
echo "--- extrinsics byte-identity ---"
sha256sum navigation/robots/lite3_calibration/calibration/robot_extrinsics.json "$G/install/share/lite3_calibration/calibration/robot_extrinsics.json"
echo "--- localization package ---"
ls "$G/install/lib/python3/dist-packages/navigation_localization" 2>/dev/null | head -5
echo "--- scripts present ---"
ls "$G/install/share/nav_platform/scripts" 2>/dev/null | head -20
echo "--- plugins ---"
ls "$G/install/lib" | grep -i "\.so$" | head
echo "VERIFY_DONE"
