#!/usr/bin/env python3
"""Pure-function tests for far_scan_bridge (no ROS imports required)."""
import os
import sys
from types import SimpleNamespace

HK = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HK, '..', 'scripts'))
import far_scan_bridge as bridge  # noqa: E402


def path(points):
    return SimpleNamespace(poses=[
        SimpleNamespace(pose=SimpleNamespace(position=SimpleNamespace(x=x, y=y, z=z)))
        for x, y, z in points])


def check(cond, what):
    print('%s  %s' % ('PASS' if cond else 'FAIL', what))
    return 0 if cond else 1


def main():
    failures = 0
    msg = path([(0.0, 0.0, 0.45), (-0.85, -1.25, 0.45)])
    pts = bridge.extract_points(msg)
    failures += check(pts == [(0.0, 0.0, 0.45), (-0.85, -1.25, 0.45)], 'preserve coordinates')
    flat = bridge.extract_points(msg, path_z=0.0)
    failures += check(flat == [(0.0, 0.0, 0.0), (-0.85, -1.25, 0.0)], 'flatten z to 0.0')
    failures += check(bridge.extract_points(path([])) == [], 'empty path -> []')
    failures += check(bridge.should_publish(None, None, None, (1, 2, 0), (0, 0, 0), 0.0),
                      'first point always published')
    failures += check(not bridge.should_publish((1, 2, 0), (0, 0, 0), 0.0,
                                                (1.01, 2, 0), (0.1, 0, 0), 0.5),
                      'tiny endpoint/start motion suppressed before refresh period')
    failures += check(bridge.should_publish((1, 2, 0), (0, 0, 0), 0.0,
                                            (1.01, 2, 0), (0.3, 0, 0), 1.0),
                      'start refresh after period')
    failures += check(bridge.should_publish((1, 2, 0), (0, 0, 0), 0.0,
                                            (0.8, 2, 0), (0.0, 0, 0), 0.1),
                      'new endpoint publishes immediately')
    failures += check(not bridge.endpoint_changed((1, 2, 0), (1.05, 2, 0), 0.10),
                      'goal throttled when endpoint unchanged')
    failures += check(bridge.endpoint_changed((1, 2, 0), (0.8, 2, 0), 0.10),
                      'goal updated on new waypoint')
    failures += check(bridge._parse_z('none') is None and bridge._parse_z(0.0) == 0.0,
                      'path_z parser handles none/0.0')
    print('FAILED (%d)' % failures if failures else 'ALL PASS')
    return 1 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())
