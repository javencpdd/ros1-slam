#!/usr/bin/env python3
"""roslaunch entry shim for the local planning node (R3-02 migration).

roslaunch resolves <node type> only at package top level, so this shim adjusts
sys.path before importing ros_node. Installed closure: this package's lib dir,
the sibling tracking package and the prefix dist-packages (public geometry
distribution provides support_map since R3-03A). devel and source-tree runs both
work; no absolute paths and no implementation copies.
"""
import os
import sys

import rospkg

_HERE = os.path.dirname(os.path.abspath(__file__))
_PACKAGES = rospkg.RosPack()
_PKG = _PACKAGES.get_path('lite3_local_planning')
_SHARE = os.sep + 'share' + os.sep + 'lite3_local_planning'
_PREFIX = os.path.dirname(os.path.dirname(_PKG)) if _PKG.endswith(_SHARE) else None


def _append(candidate):
    if os.path.isdir(candidate) and candidate not in sys.path:
        sys.path.append(candidate)


for _base in ([os.path.join(_PREFIX, 'lib')] if _PREFIX else []) + [os.path.dirname(_PKG), _PKG, _HERE]:
    for _sub in ('', 'lite3_local_planning'):
        _append(os.path.join(_base, _sub))

try:
    _TRACK = _PACKAGES.get_path('lite3_tracking')
except Exception:  # 包未索引（源码树单包直跑）：由 local_native 自身回退解析
    _TRACK = None
if _TRACK:
    _TRACK_SHARE = os.sep + 'share' + os.sep + 'lite3_tracking'
    _TRACK_PREFIX = os.path.dirname(os.path.dirname(_TRACK)) if _TRACK.endswith(_TRACK_SHARE) else None
    for _base in ([os.path.join(_TRACK_PREFIX, 'lib')] if _TRACK_PREFIX else []) + [os.path.dirname(_TRACK), _TRACK]:
        for _sub in ('', 'lite3_tracking'):
            _append(os.path.join(_base, _sub))

try:
    _SUPPORT = _PACKAGES.get_path('lite3_global_planning')
except Exception:  # 包未索引（源码树单包直跑）：由 route_execution 自身回退解析
    _SUPPORT = None
if _SUPPORT:
    _SUPPORT_SHARE = os.sep + 'share' + os.sep + 'lite3_global_planning'
    _SUPPORT_PREFIX = os.path.dirname(os.path.dirname(_SUPPORT)) if _SUPPORT.endswith(_SUPPORT_SHARE) else None
    for _base in ([os.path.join(_SUPPORT_PREFIX, 'lib')] if _SUPPORT_PREFIX else []) + [os.path.dirname(_SUPPORT), _SUPPORT]:
        for _sub in ('', 'lite3_global_planning'):
            _append(os.path.join(_base, _sub))

try:
    _V8 = _PACKAGES.get_path('v8_algorithm')
    _V8_PREFIX = os.path.dirname(os.path.dirname(_V8)) if _V8.endswith(os.sep + 'share' + os.sep + 'v8_algorithm') else None
    if _V8_PREFIX:
        _append(os.path.join(_V8_PREFIX, 'lib', 'python3', 'dist-packages'))
except Exception:
    pass

for _p in (os.path.dirname(_HERE), _HERE):
    _cursor = _p
    while _cursor != os.path.dirname(_cursor):
        _candidate = os.path.join(_cursor, 'navigation', 'algorithms', 'common', 'geometry')
        if os.path.isdir(_candidate):
            _append(_candidate)
            break
        _cursor = os.path.dirname(_cursor)

import ros_node  # noqa: E402

if __name__ == '__main__':
    ros_node.main()
