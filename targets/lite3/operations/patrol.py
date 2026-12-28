"""Field survey, immutable drafts and ordered visit validation."""
from datetime import datetime
import hashlib
import json
from pathlib import Path
import secrets

from targets.lite3.maps.site import check, planner_map
from targets.lite3.maps.bundle import load_pair, pair_path
from targets.lite3.operations.preview import parameters, preview

PATROL = 'lite3.patrol/v1'
MAX_VISITS = 16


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
        return preview(self, task)


def open_pair(store, site_id, version):
    folder = pair_path(store, site_id, version)
    return Survey(folder / 'surface.site.json', lambda: load_pair(folder, site_id, version))


def write_new(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    content = json.dumps(obj, allow_nan=False, ensure_ascii=False, indent=2)
    with path.open('x', encoding='utf-8') as stream:
        stream.write(content + '\n')


def checked_library(path):
    path = Path(path).absolute()
    check(path.resolve() == path, '现场任务目录不得通过链接转到其他库')
    return path


def list_drafts(survey, drafts):
    items = []
    for path in sorted(checked_library(drafts).glob('*.patrol.json'), reverse=True):
        if not path.is_file() or path.is_symlink():
            continue
        try:
            task = json.loads(path.read_bytes())
            survey.validate_draft(task)
        except (OSError, ValueError, OverflowError, RecursionError, TypeError, KeyError):
            continue
        items.append(task)
    return items


def save_draft(survey, drafts, task):
    result = survey.preview(task)
    filename = datetime.now().strftime('%Y%m%d_%H%M%S_') + secrets.token_hex(4)
    path = checked_library(drafts) / (filename + '.patrol.json')
    write_new(path, task)
    return dict(result, saved=path.name)
