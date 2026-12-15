#!/usr/bin/env python3
"""VIS-T07 checks: sha guard, pause/resume, rate and seek-with-clear.

Runs against an isolated replay (visualization.py replay). Publishes control
commands on /visualization/replay/command and verifies client-visible effects:
no data while paused, flow resumes, seek emits an empty Path (clear) and then
continues from the requested source time. Usage:
  replay_control_check.py --input <raw> --out <dir>
"""
import argparse
import json
import os
import subprocess
import sys
import time

import rospy
from nav_msgs.msg import Path
from std_msgs.msg import String

HERE = os.path.dirname(os.path.abspath(__file__))
VIZ = os.path.dirname(HERE)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--input', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--master-port', type=int, default=11477)
    ap.add_argument('--gateway-port', type=int, default=19130)
    ap.add_argument('--seek-t', type=float, default=22.0)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    src = os.path.abspath(args.input)
    sha = __import__('hashlib').sha256(open(src, 'rb').read()).hexdigest()
    replay = os.path.join(VIZ, 'replay', 'replay_jsonl.py')
    bad = subprocess.run([sys.executable, replay, '--input', src, '--dry-run',
                          '--expect-sha256', 'deadbeef'], capture_output=True, text=True)
    good = subprocess.run([sys.executable, replay, '--input', src, '--dry-run',
                           '--expect-sha256', sha], capture_output=True, text=True)

    start = subprocess.run(
        [sys.executable, os.path.join(VIZ, 'launchers', 'visualization.py'), 'replay',
         '--input', src, '--rate', '2.0', '--master-port', str(args.master_port),
         '--bridge-port', '0', '--no-bridge', '--gateway-port', str(args.gateway_port),
         '--log-dir', os.path.join(args.out, 'logs')],
        capture_output=True, text=True)
    if start.returncode != 0:
        print(json.dumps({'error': 'replay_start_failed', 'stderr': start.stderr[-400:]}))
        return 2
    os.environ['ROS_MASTER_URI'] = 'http://127.0.0.1:%d' % args.master_port

    events = []
    poses = []
    paths = []

    def on_pose(msg):
        poses.append((time.monotonic(), msg.header.stamp.to_sec()))

    def on_path(msg):
        paths.append((time.monotonic(), len(msg.poses)))

    status = []
    rospy.init_node('replay_control_check', anonymous=True)
    rospy.Subscriber('/nav/local/pose', __import__('geometry_msgs.msg', fromlist=['PoseStamped']).PoseStamped, on_pose)
    rospy.Subscriber('/nav/3d/global/path', Path, on_path)
    rospy.Subscriber('/visualization/replay/control_status', String,
                     lambda m: status.append((time.monotonic(), m.data)))
    cmd_pub = rospy.Publisher('/visualization/replay/command', String, queue_size=10)
    rospy.sleep(1.0)

    def send(op, **kw):
        payload = {'op': op}
        payload.update(kw)
        cmd_pub.publish(String(data=json.dumps(payload)))
        return time.monotonic()

    time.sleep(1.5)
    t_pause = send('pause')
    time.sleep(2.0)
    t_resume = send('resume')
    time.sleep(1.5)
    send('rate', rate=3.0)
    time.sleep(0.5)
    t_seek = send('seek', t=args.seek_t)
    time.sleep(2.0)
    seek_done = [json.loads(d) for _, d in status if 'seek_done' in d]
    clear_seen = [p for p in paths if p[0] > t_seek]
    prepause_window = [p for p in poses if p[0] < t_pause - 0.1]
    pause_window = [p for p in poses if t_pause + 0.35 <= p[0] <= t_pause + 1.9]
    resume_window = [p for p in poses if t_resume + 0.35 <= p[0] <= t_resume + 1.2]
    after_seek = [p for p in poses if p[0] > t_seek + 0.35]
    checks = {
        'sha_bad_rejected': bad.returncode == 2 and 'sha256 不符' in (bad.stderr + bad.stdout),
        'sha_good_accepted': good.returncode == 0,
        'prepause_flow': len(prepause_window) > 0,
        'pause_zero_data': len(pause_window) == 0,
        'resume_flow': len(resume_window) > 0,
        'seek_done_event': bool(seek_done),
        'seek_clear_path': any(n == 0 for _, n in clear_seen),
        'seek_resumes_data': len(after_seek) > 0,
        'seek_forward_stamp': bool(after_seek) and max(p[1] for p in after_seek) >= args.seek_t,
    }
    # wait for replay to finish and read the summary for control records
    summary_path = os.path.join(args.out, 'logs', 'replay_summary.json')
    for _ in range(60):
        try:
            summary = json.load(open(summary_path))
            break
        except Exception:  # noqa: BLE001
            time.sleep(0.5)
    else:
        summary = None
    controls = [c['op'] for c in (summary or {}).get('controls', [])]
    checks['controls_recorded'] = all(op in controls for op in ('pause', 'resume', 'rate', 'seek'))
    if summary:
        checks['rate_applied'] = abs(summary.get('rate', 0) - 3.0) < 1e-6
    ok = all(checks.values())
    result = {'checks': checks, 'ok': ok,
              'readings': {'prepause_poses': len(prepause_window),
                           'pause_window_poses': len(pause_window),
                           'resume_window_poses': len(resume_window),
                           'seek_clear_events': [n for _, n in clear_seen][:5],
                           'after_seek_poses': len(after_seek),
                           'last_pose_stamp_after_seek': max((p[1] for p in after_seek), default=None),
                           'controls': controls}}
    with open(os.path.join(args.out, 'control_result.json'), 'w', encoding='utf-8') as handle:
        json.dump(result, handle, ensure_ascii=False, indent=1)
    print(json.dumps(result, ensure_ascii=False, indent=1))
    rospy.signal_shutdown('done')
    subprocess.run([sys.executable, os.path.join(VIZ, 'launchers', 'visualization.py'),
                    'detach'], capture_output=True, text=True)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())