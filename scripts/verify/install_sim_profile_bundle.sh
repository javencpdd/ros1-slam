#!/bin/bash
# Wait for fixed workspace install readiness, then verify install artifacts. Prints VERIFY_DONE at end.
WS=${ROS1_SLAM_DATA_ROOT:-/data/ros1-slam}/ws
G=${G:-$WS}
export G
DEADLINE=$(( $(date +%s) + 1800 ))
until [ -f "$G/.profiles/x86_sim/install.ready.json" ]; do
  if [ "$(date +%s)" -gt "$DEADLINE" ]; then echo "TIMEOUT waiting install.ready.json"; exit 1; fi
  sleep 10
done
echo "READY: $(date -u +%FT%TZ)"
cd /home/jack/ysc-code/ros1-slam
echo "--- identity ---"
python3 - <<'EOF'
import json
import os
g=os.environ['G']
i=json.load(open(g+'/.profiles/x86_sim/identity.json')); r=json.load(open(g+'/.profiles/x86_sim/install.ready.json'))
print('target', i.get('target'), 'workspace', i.get('workspace'))
print('identity_keys', sorted(i))

print('ready_keys', sorted(r))
print('ready_schema', r.get('schema_version'))
EOF
echo "--- verify_install ---"
python3 docker/verify_install.py "$G/install"; echo "verify_rc=$?"
echo "--- extrinsics byte-identity ---"
sha256sum navigation/robots/calibration/calibration/robot_extrinsics.json "$G/install/share/calibration/calibration/robot_extrinsics.json"
echo "--- localization package ---"
ls "$G/install/lib/python3/dist-packages/navigation_localization" 2>/dev/null | head -5
echo "--- scripts present ---"
ls "$G/install/share/nav_platform/scripts" 2>/dev/null | head -20
echo "--- plugins ---"
ls "$G/install/lib" | grep -i "\.so$" | head
echo "VERIFY_DONE"
