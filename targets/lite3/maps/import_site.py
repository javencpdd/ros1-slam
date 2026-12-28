"""Explicit migration only. Live field readers never discover legacy archives."""
from pathlib import Path

from targets.lite3.maps.site import ROOT, SITE, check, planner_map
from nav_maps import registry
from navigation_interfaces import validator


def read_site_archive(directory, map_id, version, name, root=ROOT):
    """One-way migration of a registered Lite3 survey. Never scan a shared catalog."""
    base = root.resolve() / 'data/maps'
    directory = Path(directory).absolute()
    check(directory.resolve() == directory and base.resolve() == base, '历史档案不能经由链接')
    check(directory.parent == base and directory.name.startswith('real_'),
          '只接受 data/maps/real_* 下的实采档案')
    index = directory / 'registry.json'
    check(not index.is_symlink(), '现场登记文件必须在档案内')
    entry = registry.resolve_entry(registry.load_registry(index), map_id, version)
    file = root.resolve() / entry['path']
    check(file.resolve() == file and file.parent == directory and not entry.get('selfbuilt')
          and not any(k in entry for k in ('world', 'world_path', 'bt_app'))
          and entry.get('sha256'), '请使用已登记校验值的现场地图')
    mapping, _, digest = registry.load_map(entry, root)
    validator.validate('map', mapping, allow_obstacles=True)
    check(mapping['schema_version'] == 3 and mapping['kind'] == 'support_map'
          and mapping['frame'] == 'map', '需要 map 坐标系下的实测 v3 支撑图')
    layers = []
    for surface in mapping['surfaces']:
        cells = surface.get('cells') or {}
        check(cells.get('encoding') == 'rle' and cells.get('runs'), '现场图缺少实测栅格')
        layers.append(dict(id=surface['surface_id'], z=surface['z_reference'], rows=cells['runs'],
                           properties={k: v for k, v in surface.items()
                                       if k not in ('surface_id', 'z_reference', 'cells')}))
    site = dict(schema=SITE, name=name, survey=dict(id=map_id, revision=version, sha256=digest,
                cloud=mapping['source']), cell_m=mapping['resolution'], origin=mapping['origin'],
                size=mapping['extent'], stacked=mapping['multiple_surfaces_per_xy'],
                layers=layers, obstacles=mapping.get('obstacles', []))
    # Prove the conversion preserved all fields used by the planner.
    check(planner_map(site) == dict(mapping, obstacles=site['obstacles']), '现场图有不支持的字段')
    return site
