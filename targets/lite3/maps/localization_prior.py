"""Make a matching prior from measured returns, independently of the support mask."""
import numpy as np

VOXEL_M = .05


def downsample(cloud, voxel=VOXEL_M):
    # Deterministic first return per voxel. Never synthesize centroid heights
    # across a surface discontinuity. Keep the source intensity when available.
    indices = np.floor(cloud[:, :3] / voxel).astype(np.int64)
    indices -= indices.min(axis=0)
    keys = np.ravel_multi_index(indices.T, tuple(indices.max(axis=0) + 1))
    _, first = np.unique(keys, return_index=True)
    return cloud[np.sort(first)]
