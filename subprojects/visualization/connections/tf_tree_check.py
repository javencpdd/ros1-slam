#!/usr/bin/env python3
"""Client-side TF integrity check for observation (VIS-T04).

Subscribes to /tf and /tf_static exactly like a visualization client, then checks
the chain it is asked to display: edge presence, multiple parents per child,
cycles, and staleness of dynamic transforms. The check runs in the observed
graph but only reads.

usage: tf_tree_check.py --chain map:base_link [--seconds 6] [--max-age 10]
"""
import argparse
import json
import math
import sys
import time

import rospy
from tf2_msgs.msg import TFMessage


def stamp_secs(header):
    return header.stamp.to_sec() if header.stamp else 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--chain', default='map:base_link')
    ap.add_argument('--seconds', type=float, default=6.0)
    ap.add_argument('--max-age', type=float, default=10.0)
    args = ap.parse_args()
    parent_frame, child_frame = args.chain.split(':', 1)

    state = {'edges': {}, 'last_recv': {}, 'static': set()}

    def on_tf(msg, static=False):
        now = time.time()
        for tr in msg.transforms:
            child = tr.child_frame_id
            parent = tr.header.frame_id
            if not child or not parent:
                continue
            key = (parent, child)
            state['edges'][key] = stamp_secs(tr.header)
            state['last_recv'][key] = now
            if static:
                state['static'].add(key)

    rospy.init_node('tf_tree_check', anonymous=True)
    rospy.Subscriber('/tf', TFMessage, lambda m: on_tf(m, False), queue_size=200)
    rospy.Subscriber('/tf_static', TFMessage, lambda m: on_tf(m, True), queue_size=200)
    deadline = time.time() + args.seconds
    while not rospy.is_shutdown() and time.time() < deadline:
        time.sleep(0.1)

    parents = {}
    for (parent, child) in state['edges']:
        parents.setdefault(child, set()).add(parent)
    multi_parent = {c: sorted(ps) for c, ps in parents.items() if len(ps) > 1}

    cycles = []
    color = {}

    def _dfs(node):
        color[node] = 1
        for parent in sorted(parents.get(node, ())):
            if color.get(parent) == 1:
                cycles.append(node)
                return True
            if color.get(parent) is None and _dfs(parent):
                return True
        color[node] = 2
        return False

    for child in list(parents):
        if color.get(child) is None:
            _dfs(child)
    cycles = sorted(set(cycles))

    stale = []
    now = time.time()
    for key in state['edges']:
        if key in state['static']:
            continue
        age = now - state['last_recv'].get(key, now)
        if age > args.max_age:
            stale.append({'edge': list(key), 'age_s': round(age, 2)})

    reachable = False
    node, hops = child_frame, 0
    while node in parents and hops < 50:
        if parent_frame in parents[node]:
            reachable = True
            break
        node = sorted(parents[node])[0]
        hops += 1

    verdict_ok = reachable and not multi_parent and not cycles and not stale
    print(json.dumps({
        'chain': args.chain,
        'edges': [list(e) for e in sorted(state['edges'])],
        'edge_count': len(state['edges']),
        'chain_reachable': reachable,
        'multi_parent': multi_parent,
        'cycles': cycles,
        'stale': stale,
        'verdict': 'PASS' if verdict_ok else 'FAIL',
    }, ensure_ascii=False, indent=1))
    return 0 if verdict_ok else 1


if __name__ == '__main__':
    sys.exit(main())