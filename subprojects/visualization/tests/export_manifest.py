#!/usr/bin/env python3
"""Emit a delivery manifest for a visualization export (VIS-T09).

Records: source evidence path+sha256, replay rate, client/layout hashes, capture
environment, and explicit display-loss/coordinate/GT annotations so a screenshot
never masquerades as formal evidence.

usage: export_manifest.py --image <png> --source <raw> --layout <rviz> --out <json>
"""
import argparse
import hashlib
import json
import os
import sys


def sha256(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for block in iter(lambda: handle.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--image', required=True)
    ap.add_argument('--source', required=True)
    ap.add_argument('--layout', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--rate', default='2.0')
    ap.add_argument('--client', default='rviz (ROS1 Noetic, container r4c-run)')
    ap.add_argument('--notes', default='')
    args = ap.parse_args()
    manifest = {
        'image': {'path': os.path.abspath(args.image), 'sha256': sha256(args.image),
                  'bytes': os.path.getsize(args.image)},
        'source': {'path': os.path.abspath(args.source), 'sha256': sha256(args.source)},
        'layout': {'path': os.path.abspath(args.layout), 'sha256': sha256(args.layout)},
        'replay_rate': args.rate,
        'client': args.client,
        'domains': {'est': 'EST pose/TF from recording (display-only derived TF)',
                    'gt': '/sim/odom_gt independent layer, layout default hidden',
                    'commands': '/cmd_vel mirrored under /visualization/replay/ (display-only)'},
        'display_loss': ['no point cloud in R4-01C recording (none displayed)',
                         'numeric precision limited by layout rendering',
                         'screenshot is not formal evidence; criteria stay with the RunRecord'],
        'annotations': args.notes,
    }
    with open(args.out, 'w', encoding='utf-8') as handle:
        json.dump(manifest, handle, ensure_ascii=False, indent=1)
    print(json.dumps(manifest, ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())