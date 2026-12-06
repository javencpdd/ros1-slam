#!/usr/bin/env python3
"""Offline structural guard for Foxglove layout files (VIS-T03 support / T01).

This is NOT a client-import proof; it enforces the export shape that the real
client requires and that we have seen fail before: exact top-level keys, panel
type prefixes, the layout tree referencing existing panels, and topics bound to
names present in a recorded roster. GT must default hidden in replay layouts.

usage: layout_check.py --layout L1 [--layout L2 ...] --roster topics.txt [--replay]
"""
import argparse
import json
import os
import sys

TOP_KEYS = {'configById', 'globalVariables', 'userNodes', 'playbackConfig', 'layout'}
PANEL_PREFIXES = ('3D!', 'RawMessages!', 'Plot!', 'Image!', 'Table!', 'Publish!')
IGNORED_TOPICS = {'/tf', '/tf_static'}


def check_layout(path, roster, replay):
    problems = []
    try:
        data = json.load(open(path, encoding='utf-8'))
    except Exception as error:  # noqa: BLE001
        return ['unreadable: %s' % error]
    if set(data) != TOP_KEYS:
        problems.append('top-level keys %s != %s' % (sorted(data), sorted(TOP_KEYS)))
    try:
        tree = json.loads(data.get('layout', ''))
    except Exception:
        problems.append('layout is not a JSON string')
        tree = None
    config = data.get('configById') or {}
    for key, value in config.items():
        if not key.startswith(PANEL_PREFIXES):
            problems.append('panel %r has unknown type prefix' % key)
        if not isinstance(value, dict):
            problems.append('panel %r config is not an object' % key)
    def walk(node):
        if isinstance(node, dict):
            for key in ('first', 'second', 'reference'):
                if isinstance(node.get(key), str) and node[key] not in config:
                    problems.append('tree references missing panel %r' % node[key])
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)
    if tree is not None:
        walk(tree)
    topics = set()
    for key, value in config.items():
        if key.startswith('3D!'):
            topics.update((value.get('topics') or {}).keys())
        elif key.startswith('RawMessages!'):
            if value.get('topicName'):
                topics.add(value['topicName'])
    unknown = [t for t in sorted(topics)
               if t not in IGNORED_TOPICS and t not in roster
               and not t.startswith('/visualization/replay/')]
    if unknown:
        problems.append('topics not in roster: %s' % unknown[:6])
    if replay and any(k.startswith('3D!') and
                      (v.get('topics') or {}).get('/sim/odom_gt', {}).get('visible')
                      for k, v in config.items()):
        problems.append('GT must default hidden in replay layout')
    return problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--layout', action='append', required=True)
    ap.add_argument('--roster', required=True)
    ap.add_argument('--replay', action='store_true')
    args = ap.parse_args()
    roster = {line.strip() for line in open(args.roster, encoding='utf-8')
              if line.strip()}
    ok = True
    results = {}
    for path in args.layout:
        problems = check_layout(path, roster, args.replay)
        results[os.path.basename(path)] = problems
        if problems:
            ok = False
    print(json.dumps({'ok': ok, 'layouts': results}, ensure_ascii=False, indent=1))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())