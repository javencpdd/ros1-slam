"""Stationary asymmetric room. Keep raw samples and the last Super-LIO pose."""
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / 'tests/replay/components')]
from cases import make_case, points
from isolated_ros import private_master, estimate
from nav_platform.assembly.catalog import catalog
from navigation.maps.geometry.pointcloud import read_cloud, write_cloud


def pack(xyzi):
    records = np.zeros((len(xyzi), 8), dtype='<f4')
    records[:, :3] = xyzi[:, :3]
    records[:, 4] = xyzi[:, 3]
    return records.tobytes()


def scan(case):
    # Additional downward beams sample the floor, including the nadir.
    raw = np.frombuffer(points(case), '<f4').reshape(-1, 8).copy()
    grid = np.mgrid[-1.8:1.8:.06, -1.8:1.8:.06].reshape(2, -1).T
    floor = np.frombuffer(pack(np.c_[grid, np.full(len(grid), -.6), np.ones(len(grid))]),
                          '<f4').reshape(-1, 8).copy()
    floor[:, 5] = np.linspace(0, .099, len(grid))
    joined = np.vstack((raw, floor))
    return joined[np.argsort(joined[:, 5])]


def run(prefix, destination, prior=None, seed=None):
    key = 'nav.fw.hdl_nodelet_group' if prior else 'nav.odometry.super_lio'
    row = catalog(prefix)[key]
    case = make_case(prefix, row['component']['role'])
    raw = scan(case)
    artifacts = {}
    with private_master():
        quality, failure = estimate(prefix, Path(row['path']).parts[1], row, case, artifacts,
                                    measurement=raw.tobytes(), seed=seed,
                                    prior_cloud=pack(read_cloud(prior)[0]) if prior else None)
    if failure:
        raise ValueError(failure)
    if not prior:
        # Single stationary scan, unfiltered before pair production.
        x, y, z, qx, qy, qz, qw = artifacts['last_pose']
        q = np.array([qx, qy, qz])
        xyz = raw[:, :3].astype(float)
        xyz += 2*np.cross(q, np.cross(q, xyz) + qw*xyz) + [x, y, z]
        write_cloud(destination / 'raw.pcd', np.c_[xyz, raw[:, 4]])
    (destination / 'quality.json').write_text(json.dumps(dict(id=key, **quality, **artifacts),
                                                        allow_nan=False))


if __name__ == '__main__':
    args = sys.argv[1:]
    run(Path(args[0]), Path.cwd(), Path(args[1]) if len(args)>1 else None,
        json.loads(args[2]) if len(args)>1 else None)
