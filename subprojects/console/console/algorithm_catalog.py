"""Unified algorithm-role catalog for Console task/scenario selection.

Role options are declared once here and validated against the component
manifests in the platform fixtures/registry. Scenarios no longer own
algorithm option lists; they only provide environment/task defaults and an
explicit execution adapter.
"""
from __future__ import annotations

import json
from pathlib import Path

import paths

ROLE_ORDER = ('mapping', 'localization', 'global', 'local')
DEFAULT_ROLES = {
    'mapping': 'prebuilt_map',
    'localization': 'carrier',
    'global': 'support',
    'local': 'local_native',
}

# id -> (label, manifest component ids or adapter reference)
_ROLE_ALGORITHMS = {
    'mapping': (
        ('prebuilt_map', 'prebuilt_map（预置地图）', ('nav.fw.map_file',)),
        ('super_lio', 'super_lio（默认）', ('nav.odometry.super_lio',)),
        ('faster_lio', 'faster_lio', ('nav.odometry.faster_lio', 'nav.fw.faster_lio')),
    ),
    'localization': (
        ('carrier', 'carrier（仿真真值位姿）', ('nav.fw.carrier', 'nav.fw.localization_source')),
        ('hdl', 'HDL（原生 global_localization）', ('nav.fw.hdl_localization', 'nav.global_localization.hdl')),
        ('mcl_3dl', 'mcl_3dl', ('nav.fw.localization_source',)),
        ('lio', 'LIO 里程计（SCAN 仿真前馈）', ('nav.odometry.super_lio', 'nav.odometry.faster_lio')),
    ),
    'global': (
        ('support', 'Support 3D 支撑图', ('nav.fw.global3d_topic',)),
        ('pct', 'PCT 断层（洁净室 CPU）', ('nav.fw.global_pct',)),
        ('far', 'FAR（滚动航点）', ('nav.fw.global_far',)),
        ('far_scan', 'FAR 全局（滚动航点，SCAN 参考路径）', ('nav.fw.global_far',)),
        ('hdl_arrival005', 'HDL arrival005 全局链', ('nav.fw.global3d_topic',)),
        ('scan_internal', 'SCAN 内置 A*/参考路径', ('nav.local_planner.scan_planner',)),
    ),
    'local': (
        ('local_native', 'local_native（3D 步进规划）', ('nav.fw.local_native',)),
        ('scan_planner', 'scan_planner（SCAN 局部）', ('nav.local_planner.scan_planner',)),
    ),
}

_MANIFEST_DIRS = (
    'navigation/platform/nav_platform/framework/fixtures/manifests',
    'navigation/platform/nav_platform/registry/data/manifests',
)


_CODE_ROOT = Path(__file__).resolve().parents[3]


def _manifest_ids(root=None):
    candidates = [Path(root or paths.REPO_ROOT), _CODE_ROOT]
    ids = set()
    for base in candidates:
        local = set()
        for rel in _MANIFEST_DIRS:
            directory = base / rel
            if not directory.is_dir():
                continue
            for file in sorted(directory.glob('manifest_*.json')):
                try:
                    value = json.loads(file.read_text(encoding='utf-8'))
                except (OSError, ValueError):
                    continue
                ident = value.get('id') if isinstance(value, dict) else None
                if isinstance(ident, str) and ident:
                    local.add(ident)
        if local:
            return local
    return ids


def validate(root=None):
    manifests = _manifest_ids(root)
    missing = []
    for role in ROLE_ORDER:
        for ident, _label, refs in _ROLE_ALGORITHMS[role]:
            if not any(ref in manifests for ref in refs):
                missing.append((role, ident, refs))
    if missing:
        raise RuntimeError('algorithm catalog manifest references missing: %r' % missing)
    return True


def _entries(role, root=None):
    validate(root)
    return _ROLE_ALGORITHMS[role]


def options(role, root=None):
    if role not in ROLE_ORDER:
        raise KeyError('unknown algorithm role: %r' % role)
    return [
        {'id': ident, 'name': ident, 'label': label}
        for ident, label, _refs in _entries(role, root)
    ]


def ids(role, root=None):
    if role not in ROLE_ORDER:
        raise KeyError('unknown algorithm role: %r' % role)
    return [ident for ident, _label, _refs in _entries(role, root)]


def manifest_refs(role, ident, root=None):
    for entry_id, _label, refs in _entries(role, root):
        if entry_id == ident:
            return tuple(refs)
    raise KeyError('unknown algorithm %s/%s' % (role, ident))


def resolve(role, value, root=None):
    for option in options(role, root):
        if value in {option['id'], option['name'], option['label']}:
            return option['id']
    raise ValueError('invalid %s: %r' % (role, value))


def catalog(root=None):
    validate(root)
    return {role: options(role, root) for role in ROLE_ORDER}
