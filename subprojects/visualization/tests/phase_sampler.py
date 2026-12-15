#!/usr/bin/env python3
"""Sample CPU / RSS / topic rates / sim-time factor for observer phases (VIS-T06).

Runs in the observed graph: counts messages on a few read-only topics, samples
container CPU and /clock-based RTF, and sums RSS of navigation-family processes
(production side) separately from observation-family processes.

usage: phase_sampler.py --seconds 4 --topics /nav/local/pose,/cmd_vel,/sim/odom_gt,/rslidar_points --label attached
"""
import argparse
import json
import os
import re
import sys
import time

import rospy
from rosgraph_msgs.msg import Clock
from rospy import AnyMsg

NAV_PAT = re.compile(r'gzserver|faster_lio|app_runner|safety_core|local_native|nav_bt|'
                     r'mission_|nav_msgs|planner|map_server|robot_state|'
                     r'tf_|rviz|spawn|m2_|lio|record|supervisor|mux')
OBS_PAT = re.compile(r'readonly_gateway|foxglove_ws_check|replay_jsonl|phase_sampler|'
                     r'rosbridge|roscore|rosmaster')


def proc_rss():
    nav, obs = 0, 0
    try:
        pids = [p for p in os.listdir('/proc') if p.isdigit()]
    except OSError:
        return nav, obs
    for pid in pids:
        try:
            with open('/proc/%s/cmdline' % pid, 'rb') as handle:
                cmd = handle.read().replace(b'\0', b' ').decode(errors='replace')
            with open('/proc/%s/status' % pid) as handle:
                rss = 0
                for line in handle:
                    if line.startswith('VmRSS:'):
                        rss = int(line.split()[1])
                        break
        except OSError:
            continue
        if not rss:
            continue
        if OBS_PAT.search(cmd):
            obs += rss
        elif NAV_PAT.search(cmd):
            nav += rss
    return round(nav / 1024.0, 1), round(obs / 1024.0, 1)


def cpu_total():
    with open('/proc/stat') as handle:
        values = [int(v) for v in handle.readline().split()[1:]]
    idle = values[3] + (values[4] if len(values) > 4 else 0)
    return sum(values), idle


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seconds', type=float, default=4.0)
    ap.add_argument('--topics', default='/nav/local/pose,/cmd_vel,/sim/odom_gt,/rslidar_points')
    ap.add_argument('--label', default='phase')
    ap.add_argument('--out', default=None)
    args = ap.parse_args()
    topics = [t for t in args.topics.split(',') if t]

    rospy.init_node('phase_sampler', anonymous=True, disable_signals=True)
    counts = {t: 0 for t in topics}
    clocks = []
    for topic in topics:
        rospy.Subscriber(topic, AnyMsg, lambda _m, t=topic: counts.__setitem__(t, counts[t] + 1),
                         queue_size=200)
    rospy.Subscriber('/clock', Clock, lambda m: clocks.append(m.clock.to_sec()))

    c0, i0 = cpu_total()
    t0 = time.monotonic()
    time.sleep(args.seconds)
    wall = time.monotonic() - t0
    c1, i1 = cpu_total()
    cpu = 100.0 * (1.0 - (i1 - i0) / max(c1 - c0, 1))
    rtf = None
    if len(clocks) >= 2:
        rtf = round((clocks[-1] - clocks[0]) / wall, 3)
    nav_rss, obs_rss = proc_rss()
    result = {'label': args.label, 'seconds': round(wall, 2),
              'cpu_pct': round(cpu, 2), 'rtf': rtf,
              'topic_hz': {t: round(counts[t] / wall, 2) for t in topics},
              'nav_rss_mb': nav_rss, 'observer_rss_mb': obs_rss}
    print(json.dumps(result, ensure_ascii=False))
    if args.out:
        with open(args.out, 'w', encoding='utf-8') as handle:
            json.dump(result, handle, ensure_ascii=False, indent=1)
    rospy.signal_shutdown('done')
    return 0


if __name__ == '__main__':
    sys.exit(main())