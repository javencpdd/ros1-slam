"""Recompute the October survey regression. Local inputs only, no robot or registry writes."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'navigation/platform/nav_platform/patrol_console'))
import field
import serve
from navigation.maps.geometry.pointcloud import read_cloud
from targets.lite3.maps.bundle import require

RAW = '768b576a72eb714f4bcde6586bf67fe64c59c3d8e36dc390d8aa37d954fc6a2b'
OLD = 'aaa09362c5f1aef93d2cbbb36f4b71f42ce32a5c98083f6c379c39cb27146f34'


def select(points):
    x, y, z = points[:, :3].T
    return points[(x >= 2.7) & (x < 3.6) & (y >= -1.5) & (y < 5.7)
                  & (z >= -.2) & (z <= 0.)]


def cells(runs):
    return {(i+k, j) for j, i, width in runs for k in range(width)}


def loop(survey, coords):
    start, *stops = [dict(layer='m0', cell=list(c), yaw_deg=0, dwell_s=0) for c in coords]
    return survey.preview(dict(name='离线复验', schema=field.PATROL, site_sha256=survey.digest,
                               start=start, stops=stops, laps=2))


def inspect(raw_path, old_path, old_site, store):
    original, _, _ = read_cloud(raw_path, RAW)
    polished, _, _ = read_cloud(old_path, OLD)
    archive = json.loads(old_site.read_bytes())
    require(archive['source']['sha256'] == OLD and archive['map_id'] == 'lite3_real'
            and archive['map_version'] == 4 and archive['resolution'] == .15, '历史图来源不符')
    old_floor = next(s for s in archive['surfaces'] if s['surface_id'] == 'm0')
    region = {(i, j) for i in range(18, 24) for j in range(-10, 38)}
    before = select(original)
    old_min = float(np.percentile(original[:, 2], .5)) + .10
    counts = dict(ground=len(before), below=int((before[:, 2] < old_min).sum()),
                  retained=len(select(polished)), cells=len(region),
                  old_support=len(region & cells(old_floor['cells']['runs'])))
    require(counts == dict(ground=28356, below=28273, retained=71, cells=288, old_support=0),
            '旧图裁剪对照不符')
    require({tuple(x) for x in np.floor(before[:, :2]/.15).astype(int)} == region, '原始覆盖变化')

    survey = serve.open_pair(store, 'lite3_real', 5)
    require(survey.site['survey']['cloud']['sha256'] == RAW and survey.site['cell_m'] == .15,
            '候选图实采来源或分辨率不符')
    transform = json.loads((survey.path.parent/'transform.json').read_bytes())
    a, b, c = transform['floor_plane_z']
    xy = (np.array(sorted(region)) + .5)*.15
    xyz = np.column_stack((xy, xy @ [a, b] + c))
    mapped = xyz @ np.asarray(transform['rotation']).T + transform['translation_m']
    target = {tuple(p) for p in np.floor(mapped[:, :2]/.15 + 1e-9).astype(int)}
    require(len(target) == len(region), '中心点重投影发生合并')
    labels = {(i,j): status for i,j,status,*_ in survey.quality['cells']}
    current = Counter(labels[p] for p in target)
    shown = cells(survey.site['layers'][0]['rows'])
    require(shown == {p for p in labels if labels[p] == 'support'}, '页面行程编码与实测证据不符')
    require(current['support'] > 0 and current['obstacle'] > 0
            and sum(current.values()) > current['support'] + current['obstacle'],
            '未恢复支撑或没有保留障碍和未知')
    route = loop(survey, [(22, -6), (27, 4), (19, 12)])
    require(route['visits'] == 4 and len(route['paths']) == 3, '未验证跨圈衔接')
    try:
        loop(survey, [(-1, -3), (-4, 3), (-11, -3)])
    except ValueError as error:
        require('E_PLAN_GOAL_INVALID' in str(error), '旧点位被拒绝的原因变化')
    else:
        raise ValueError('旧样本中的不支持点仍被接受')
    return dict(legacy=counts, floor_min_m=old_min, roi_v5=current, site_sha256=survey.digest,
                visible_support=len(shown), visits=route['visits'], distance_m=route['distance_m'],
                prior_points=survey.quality['prior_points'], legacy_goal_rejected=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('raw', 'polished', 'old_site', 'store'):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(inspect(args.raw, args.polished, args.old_site, args.store), indent=2))
    except OSError as error:
        sys.exit('INVALID: %s' % error)
    except (ValueError, KeyError) as error:
        sys.exit('FAIL: %s' % error)
