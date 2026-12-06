#!/usr/bin/env python3
"""Measure LiDAR content-vs-stamp lag: forward wall range vs GT pose time.

Subscribes the GPU ray LaserScan and the GT odom, records the forward range
to the x-normal feature wall (x=2.675 face) each scan and the GT pose series,
then fits tau that aligns x_from_scan(t) with x_gt(t - tau).  A positive tau
means the scan content corresponds to an earlier robot pose than its stamp.
"""
import argparse
import json
import math
import time

import numpy as np
import rospy
from nav_msgs.msg import Odometry
from sensor_msgs.msg import LaserScan


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--scan-topic', default='/gpu/lidar')
    ap.add_argument('--gt-topic', default='/sim/odom_gt')
    ap.add_argument('--seconds', type=float, default=60.0)
    ap.add_argument('--out', required=True)
    ap.add_argument('--h', type=int, default=1440)
    ap.add_argument('--v', type=int, default=32)
    ap.add_argument('--vmin', type=float, default=-0.1222)
    ap.add_argument('--vmax', type=float, default=0.9076)
    ap.add_argument('--wall-x', type=float, default=2.675)
    ap.add_argument('--ring', type=int, default=2,
                    help='vertical ring index to sample (0..7 see the wall face at az 180)')
    ap.add_argument('--azimuth-deg', type=float, default=180.0,
                    help='azimuth of the wall (robot reverses toward -x, wall behind)')
    args = ap.parse_args()

    scans = []
    gts = []
    meta = {}

    def on_scan(msg):
        if not meta:
            meta['angle_min'] = msg.angle_min
            meta['angle_increment'] = msg.angle_increment
            meta['n'] = len(msg.ranges)
        r = np.asarray(msg.ranges, dtype=np.float64)
        n = r.size
        if n % args.v != 0:
            return
        h = n // args.v
        ring = int(args.ring)
        az = math.radians(args.azimuth_deg)
        span = 2.0 * math.pi
        j = int(round(((az - meta['angle_min']) % span) / meta['angle_increment'])) % h
        lo = (j - 6) % h
        idx = [(ring * h + ((lo + k) % h)) for k in range(13)]
        seg = r[np.array(idx)]
        seg = seg[np.isfinite(seg) & (seg > 1.0) & (seg < 12.0)]
        if seg.size == 0:
            return
        fwd = float(np.median(seg))
        scans.append([msg.header.stamp.to_sec(), fwd, ring, h])

    def on_gt(msg):
        p = msg.pose.pose.position
        gts.append([msg.header.stamp.to_sec(), p.x, p.y])

    rospy.init_node('m2_scan_timing_probe', anonymous=True)
    rospy.Subscriber(args.scan_topic, LaserScan, on_scan, queue_size=50)
    rospy.Subscriber(args.gt_topic, Odometry, on_gt, queue_size=200)
    deadline = time.monotonic() + args.seconds
    rate = rospy.Rate(10.0)
    while not rospy.is_shutdown() and time.monotonic() < deadline:
        rate.sleep()

    gts.sort(key=lambda v: v[0])
    scans.sort(key=lambda v: v[0])
    fit = {}
    if len(scans) > 10 and len(gts) > 10:
        ts = np.array([s[0] for s in scans])
        xs = np.array([args.wall_x + s[1] for s in scans])
        gt_t = np.array([g[0] for g in gts])
        gt_x = np.array([g[1] for g in gts])
        best = None
        m0 = (np.min(gt_t) + 0.5 < ts) & (ts < np.max(gt_t) - 0.5)
        for tau in np.arange(-1.0, 1.01, 0.02):
            q = np.interp(ts - tau, gt_t, gt_x)
            if m0.sum() < 8:
                continue
            c = float(np.corrcoef(xs[m0], q[m0])[0, 1])
            if best is None or c > best[1]:
                best = (float(tau), c)
        if best and best[1] > 0.5:
            q = np.interp(ts - best[0], gt_t, gt_x)
            A = np.vstack([q[m0], np.ones(m0.sum())]).T
            slope, intercept = np.linalg.lstsq(A, xs[m0], rcond=None)[0]
            fit = {'tau_s': best[0], 'corr': best[1], 'slope': float(slope),
                   'intercept': float(intercept),
                   'span_scan_x': [float(xs.min()), float(xs.max())]}
    out = {
        'meta': meta, 'fit': fit,
        'n_scans': len(scans), 'n_gt': len(gts),
        'scans_head': scans[:5], 'gt_head': gts[:5],
        'scans': scans, 'gts': gts,
    }
    with open(args.out, 'w') as fh:
        json.dump(out, fh)
    print('TIMING_PROBE scans=%d gt=%d fit=%s' % (len(scans), len(gts), fit))


if __name__ == '__main__':
    main()