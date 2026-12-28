"""Offline Lite3 survey and patrol documents. No ROS, runtime or task dispatcher."""
import hashlib
import json
import math
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
NAV = ROOT / 'navigation'
for path in (HERE.parent / 'src', NAV / 'interfaces', NAV / 'maps/nav_maps',
             NAV / 'algorithms/common/geometry', NAV / 'algorithms/common/traversability',
             NAV / 'algorithms/planning/global/3d/support'):
    sys.path.insert(0, str(path))

from nav_maps import registry
from navigation_interfaces import validator
from nav_platform.assembly.config import load_yaml
import support_planner

DATA = ROOT / 'data/lite3'
SITE = 'lite3.site/v1'
PATROL = 'lite3.patrol/v1'
GRAPH = HERE.parent / 'configs/robot/graph_3d_robot_bt.yaml'
MAX_VISITS = 16  # nav_bt default pending queue


def check(ok, message):
    if not ok:
        raise ValueError(message)


def read_site_archive(directory, map_id, version, name, root=ROOT):
    """One-way migration of a registered Lite3 survey. Never scan a shared catalog."""
    base = (root / 'data/maps').resolve()
    directory = Path(directory).resolve()
    check(directory.parent == base and directory.name.startswith('real_'),
          '只接受 data/maps/real_* 下的实采档案')
    index = directory / 'registry.json'
    check(not index.is_symlink(), '现场登记文件必须在档案内')
    entry = registry.resolve_entry(registry.load_registry(index), map_id, version)
    check((root / entry['path']).resolve().parent == directory and not entry.get('selfbuilt')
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


def planner_map(site):
    """Build only the in-memory geometry required by the navigation algorithm."""
    check(isinstance(site, dict) and site.get('schema') == SITE, '需要 Lite3 现场地图')
    survey = site['survey']
    cloud = survey['cloud']
    check(re.fullmatch(r'[a-z0-9_]{1,48}', survey['id'])
          and not survey['id'].startswith(('selfbuilt_', 'mapped_'))
          and re.fullmatch(r'[a-f0-9]{64}', survey['sha256'])
          and re.fullmatch(r'[a-f0-9]{64}', cloud.get('sha256', ''))
          and cloud['uri'].startswith('pcd://'), '需要带来源和校验值的现场点云')
    layers = [dict(layer['properties'], surface_id=layer['id'], z_reference=layer['z'],
                   cells=dict(encoding='rle', runs=layer['rows'])) for layer in site['layers']]
    check(layers and all(s['cells']['runs'] for s in layers), '缺少实测栅格')
    value = dict(schema_version=3, map_id=survey['id'], map_version=survey['revision'],
                 frame='map', kind='support_map', source=cloud, origin=site['origin'],
                 resolution=site['cell_m'], extent=site['size'], surfaces=layers,
                 cell_states=['free', 'occupied', 'unknown'], unknown_policy='unknown_not_traversable',
                 multiple_surfaces_per_xy=site['stacked'], obstacles=site['obstacles'])
    validator.validate('map', value, allow_obstacles=True)
    return value


def parameters():
    graph, _ = load_yaml(GRAPH)
    check(graph['execution_mode'] == 'real_robot' and graph['robot_id'] == 'robot',
          '需要 Lite3 真机导航配置')
    node = next(i for i in graph['instances'] if i['id'] == 'global')
    check(node['component'] == 'nav.fw.global3d_topic', '当前预览只支持 Support 全局规划器')
    return {k: node['params'][k] for k in
            ('budget', 'min_clearance_m', 'robot_radius_m', 'robot_height_m')}


class Survey:
    def __init__(self, path, pair_reader=None):
        self.path = path
        raw = path.read_bytes()
        self.digest = hashlib.sha256(raw).hexdigest()
        self.site = json.loads(raw)
        self.pair_reader = pair_reader
        self.quality = None
        if pair_reader:
            _, self.quality, digest = pair_reader()
            check(digest == self.digest, '加载过程中现场图已变化')
        else:
            check('pair_id' not in self.site, '请用 serve-pair 加载整套现场地图')
        self.mapping = planner_map(self.site)
        self.heights = {s['surface_id']: s['z_reference'] for s in self.mapping['surfaces']
                        if s['traversability'] == 'supported'}
        check(self.heights, '没有可用的支撑面')
        self.params = parameters()

    def pose(self, point):
        check(isinstance(point, dict) and set(point) == {'layer', 'cell', 'yaw_deg', 'dwell_s'},
              '点位格式不正确')
        layer, cell = point['layer'], point['cell']
        check(isinstance(layer, str) and layer in self.heights, '未知支撑面')
        check(isinstance(cell, list) and len(cell) == 2 and all(type(v) is int for v in cell),
              '请选择栅格中心')
        for key, lo, hi in [('yaw_deg', -180, 180), ('dwell_s', 0, 3600)]:
            v = point[key]
            check(type(v) in (int, float) and lo <= v <= hi, '朝向或停留时间超出范围')
        xy = [(i + .5) * self.site['cell_m'] for i in cell]
        return tuple(xy + [self.heights[layer]])

    def validate_draft(self, task):
        check(isinstance(task, dict) and set(task) ==
              {'schema', 'site_sha256', 'name', 'start', 'stops', 'laps'}
              and task['schema'] == PATROL and task['site_sha256'] == self.digest,
              '任务格式或现场地图版本不匹配')
        check(isinstance(task['name'], str) and 1 <= len(task['name'].strip()) <= 48,
              '任务名称需为 1 至 48 个字符')
        stops, laps = task['stops'], task['laps']
        check(isinstance(stops, list) and len(stops) >= 2 and type(laps) is int
              and 1 <= laps and laps * len(stops) <= MAX_VISITS,
              '请设置至少两个巡航点，总到访次数不超过 %d' % MAX_VISITS)
        self.pose(task['start'])
        check(task['start']['dwell_s'] == 0, '起点不能设置停留')
        for point in stops:
            self.pose(point)

    def preview(self, task):
        check(hashlib.sha256(self.path.read_bytes()).hexdigest() == self.digest,
              '现场地图已更新，请重启编辑台并重新选点')
        if self.pair_reader:
            _, _, digest = self.pair_reader()
            check(digest == self.digest, '现场地图对已更新，请重新核对')
        self.validate_draft(task)
        stops, laps, prev = task['stops'], task['laps'], task['start']
        start = self.pose(prev)
        paths, cache = [], {}
        distance = 0
        for i, point in enumerate(stops * laps, 1):
            end = self.pose(point)
            key = (start, prev['layer'], end, point['layer'])
            # WaitArrival in navigate_with_planner.xml is 0.2 m.
            check(math.dist(start, end) > .2, '第 %d 次到访与前一点过近' % i)
            if key not in cache:
                try:
                    route = support_planner.plan(self.mapping, start, end, **self.params,
                                                 start_surface_id=prev['layer'],
                                                 goal_surface_id=point['layer'])
                except support_planner.PlannerError as error:
                    raise ValueError('第 %d 段不可用 · %s' % (i, error)) from error
                cache[key] = route
                paths.append(route['path'])
            distance += cache[key]['length']
            prev, start = point, end
        return dict(paths=paths, distance_m=round(distance, 2), visits=len(stops) * laps,
                    dwell_s=sum(p['dwell_s'] for p in stops) * laps)
