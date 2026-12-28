"""Offline, immutable Lite3 map pairs. Only the standard library is needed to read one."""
import hashlib
import json
import math
import os
from pathlib import Path
import re

FILES = ('surface.site.json', 'localization.pcd', 'transform.json', 'quality.json')
PAIR = 'lite3.map_pair/v1'
CAPTURE = 'lite3.capture/v1'


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def canonical(value):
    return (json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True,
                       separators=(',', ':')) + '\n').encode('utf-8')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def valid_name(value):
    return (isinstance(value, str) and bool(re.fullmatch(r'[a-z0-9_]{1,48}', value))
            and not value.startswith(('selfbuilt_', 'mapped_')))


def check_capture(info):
    require(isinstance(info, dict) and set(info) == {
        'schema', 'capture_id', 'source_frame', 'raw_sha256', 'units',
        'calibration_sha256', 'floor_hint_m', 'bounds_ij'
    } and info['schema'] == CAPTURE and valid_name(info['capture_id'])
        and info['units'] == 'm' and info['source_frame'] in ('camera_init', 'survey'),
        '需要明确米制坐标系的 Lite3 原始采集记录')
    for key in ('raw_sha256', 'calibration_sha256'):
        value = info[key]
        if key == 'calibration_sha256' and value is None:
            continue  # Historical scans without the original calibration remain unverified.
        require(isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value), '采集摘要无效')
    z = info['floor_hint_m']
    require(type(z) in (int, float) and math.isfinite(z), '需要原点附近的地面参考高度')
    bounds = info['bounds_ij']
    require(isinstance(bounds, list) and len(bounds) == 4
            and all(type(v) is int and abs(v) <= 100000 for v in bounds)
            and bounds[0] < bounds[2] and bounds[1] < bounds[3], '栅格范围无效')


def field_directory(store):
    root = Path(os.path.abspath(store))
    require(Path(store).resolve() == root and root.resolve() == root, '现场目录不得通过符号链接转到其他库')
    require(not any(parent.parent.name == 'data' and parent.name in ('gazebo', 'mujoco')
                    for parent in (root, *root.parents)), '不能使用仿真数据目录')
    return root


def pair_path(store, site_id, version):
    require(valid_name(site_id) and type(version) is int and version >= 1, '场地或版本无效')
    root = field_directory(store) / 'maps'
    path = root / site_id / str(version)
    require(not any(p.is_symlink() for p in (root, path.parent, path)), '地图目录不能使用符号链接')
    return path


def read_file(folder, name):
    path = folder / name
    require(not path.is_symlink() and path.is_file(), '文件缺失或不是独立文件 ' + name)
    return path.read_bytes()


def load_pair(folder, expected_id, version):
    """Validate all four assets before exposing any one to the offline editor."""
    m = json.loads(read_file(folder, 'manifest.json'))
    require(isinstance(m, dict) and m.get('schema') == PAIR
            and m.get('status') == 'offline_candidate'
            and m.get('site_id') == expected_id and m.get('version') == version
            and m.get('map_frame') == 'map' and set(m.get('files', {})) == set(FILES),
            '现场地图对身份或文件清单不符')
    check_capture(m['capture'])
    contents = {}
    for name in FILES:
        raw = read_file(folder, name)
        require(digest(raw) == m['files'][name], '现场地图对文件摘要不符 ' + name)
        if name.endswith('.json'):
            contents[name] = json.loads(raw)
    site, transform, quality = (contents[k] for k in ('surface.site.json', 'transform.json',
                                                      'quality.json'))
    require(quality.get('neighbour_policy') == 'all_same_side',
            '草图缺少完整的跨格邻域核验，请使用原始点云构建新版本')
    key = digest(canonical(dict(capture=m['capture'], site_id=expected_id, version=version)))
    require(quality['pair_id'] == transform['pair_id'] == site['pair_id'] == key
            and site['survey']['id'] == expected_id and site['survey']['revision'] == version
            and site['survey']['cloud']['sha256'] == m['capture']['raw_sha256']
            and site['transform_sha256'] == m['files']['transform.json']
            and site['quality_sha256'] == m['files']['quality.json']
            and site['prior_sha256'] == m['files']['localization.pcd']
            and transform['source_frame'] == m['capture']['source_frame']
            and transform['map_frame'] == 'map'
            and quality['bounds_ij'] == m['capture']['bounds_ij']
            and quality['cell_m'] == site['cell_m'], '采集、坐标或先验版本不匹配')
    return site, quality, m['files']['surface.site.json']
