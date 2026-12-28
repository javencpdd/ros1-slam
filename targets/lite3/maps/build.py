#!/usr/bin/env python3
"""Build one offline flat-floor candidate from an explicitly identified Lite3 capture."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'navigation/algorithms/common/geometry'))

from navigation.maps.geometry.pointcloud import read_cloud, write_cloud
from navigation.maps.geometry.surfaces import BAND, CELL, HEADROOM, align_flat_floor, rasterize
from navigation_geometry import encode_cells
from targets.lite3.maps.bundle import (FILES, PAIR, canonical, check_capture, digest,
                                       load_pair, pair_path, read_file, require)
from targets.lite3.maps.localization_prior import VOXEL_M, downsample


def surface_site(site_id, version, name, key, source, bounds, support, blocked):
    x0, y0, x1, y1 = bounds
    footprint = dict(min_x=x0*CELL, min_y=y0*CELL, max_x=x1*CELL, max_y=y1*CELL)
    layer = dict(id='m0', z=0., rows=encode_cells(support),
                 properties=dict(thickness_m=2*BAND, representation='elevation_grid',
                                 data_uri='elevation://m0', traversability='supported',
                                 clearance_min_m=HEADROOM, footprint=footprint, edges=[]))
    # Merge only adjacent obstacle cells in the same row. Never box across gaps.
    obstacles = [dict(obstacle_id='o%d' % k, min=[i*CELL, j*CELL, 0.],
                      max=[(i+n)*CELL, (j+1)*CELL, HEADROOM])
                 for k, (j, i, n) in enumerate(encode_cells(blocked))]
    geometry = dict(cell_m=CELL, origin=[x0*CELL, y0*CELL, 0.],
                    size=dict(width=x1-x0, height=y1-y0), stacked=False,
                    layers=[layer], obstacles=obstacles)
    return dict(schema='lite3.site/v1', name=name, pair_id=key,
                survey=dict(id=site_id, revision=version, sha256=digest(canonical(geometry)),
                            cloud=dict(uri='pcd://raw.pcd', sha256=source)), **geometry)


def build_pair(capture, store, site_id, version, name):
    destination = pair_path(store, site_id, version)
    require(not destination.exists(), '地图版本已存在，不能覆盖')
    require(isinstance(name, str) and 0 < len(name.strip()) <= 80, '现场图名称无效')
    info = json.loads(read_file(capture, 'manifest.json'))
    check_capture(info)
    key = digest(canonical(dict(capture=info, site_id=site_id, version=version)))
    raw = capture / 'raw.pcd'
    require(raw.is_file() and not raw.is_symlink(), '需要独立的原始点云 raw.pcd')
    points, source, dropped = read_cloud(raw, info['raw_sha256'])
    bounds = info['bounds_ij']
    # Diagnostic mask in the input frame. Neither output is cropped with it.
    floor = float(np.percentile(points[:, 2], .5)) + .10
    old_keep = points[:, 2] >= floor
    transform = align_flat_floor(points, info['floor_hint_m'], bounds)
    transform.update(pair_id=key, source_frame=info['source_frame'], map_frame='map')
    support, blocked, quality = rasterize(points[:, :3], old_keep, bounds)
    site = surface_site(site_id, version, name, key, source, bounds, support, blocked)
    prior = downsample(points)
    quality.update(pair_id=key, legacy_z_min_m=floor, valid_points=len(points),
                   invalid_points=dropped, prior_points=len(prior), prior_voxel_m=VOXEL_M,
                   calibration_recorded=info['calibration_sha256'] is not None)

    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix='.staging-') as tmp:
        stage = Path(tmp)
        write_cloud(stage / 'localization.pcd', prior)
        (stage / 'transform.json').write_bytes(canonical(transform))
        (stage / 'quality.json').write_bytes(canonical(quality))
        site.update(quality_sha256=digest(read_file(stage, 'quality.json')),
                    prior_sha256=digest(read_file(stage, 'localization.pcd')),
                    transform_sha256=digest(read_file(stage, 'transform.json')))
        (stage / 'surface.site.json').write_bytes(canonical(site))
        files = {k: digest(read_file(stage, k)) for k in FILES}
        manifest = dict(schema=PAIR, status='offline_candidate', map_frame='map',
                        site_id=site_id, version=version, capture=info, files=files)
        (stage / 'manifest.json').write_bytes(canonical(manifest))
        load_pair(stage, site_id, version)
        # Same filesystem. Concurrent writers cannot replace a nonempty revision.
        require(not destination.exists(), '地图版本已存在，不能覆盖')
        stage.rename(destination)
    return destination, quality['summary']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path, help='包含 manifest.json 与 raw.pcd 的实采目录')
    parser.add_argument('site_id')
    parser.add_argument('version', type=int)
    parser.add_argument('--name', required=True)
    parser.add_argument('--store', type=Path, default=ROOT / 'data/lite3')
    args = parser.parse_args()
    try:
        path, results = build_pair(args.capture, args.store, args.site_id, args.version, args.name)
    except (OSError, ValueError, OverflowError) as error:
        parser.error(str(error))
    print('仅限离线复核 ·', path)
    print('支撑 {support} · 障碍 {obstacle} · 未知 {unknown}'.format(**results))


if __name__ == '__main__':
    main()
