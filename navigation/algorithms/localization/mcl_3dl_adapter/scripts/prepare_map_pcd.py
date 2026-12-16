#!/usr/bin/env python3
"""Transform a camera_init-frame PCD into the map frame for mcl_3dl.

The transform convention matches map_from_pcd.py:
p_map = Rz(yaw) * Ry(pitch) * p_src + t, with angles in degrees on the CLI.
"""
import argparse
import math

import numpy as np


def parse_transform(text):
    parts = [part.strip() for part in (text or '').split(',') if part.strip()]
    if len(parts) != 5:
        raise ValueError('transform must be x,y,z,yaw_deg,pitch_deg')
    return tuple(float(part) for part in parts)


def apply_transform(points, transform):
    x, y, z, yaw_deg, pitch_deg = transform
    points = np.asarray(points, dtype=float).reshape(-1, 3)
    yaw, pitch = math.radians(yaw_deg), math.radians(pitch_deg)
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)
    ax = cp * points[:, 0] + sp * points[:, 2]
    ay = points[:, 1]
    az = -sp * points[:, 0] + cp * points[:, 2]
    return np.stack([cy * ax - sy * ay + x,
                     sy * ax + cy * ay + y,
                     az + z], axis=1)


def read_pcd(path):
    with open(path, 'rb') as handle:
        raw = handle.read()
    header = {}
    position = 0
    while True:
        end = raw.find(b'\n', position)
        if end < 0:
            raise ValueError('PCD header has no DATA line')
        line = raw[position:end].decode('ascii', 'ignore').strip()
        position = end + 1
        if not line or line.startswith('#'):
            continue
        parts = line.split()
        key = parts[0].upper()
        header[key] = parts[1:]
        if key == 'DATA':
            data_type = parts[1].lower()
            break
    if data_type != 'binary':
        raise ValueError('only binary PCD is supported')
    fields = header['FIELDS']
    sizes = [int(v) for v in header['SIZE']]
    types = header['TYPE']
    counts = [int(v) for v in header['COUNT']]
    formats = {'F': '<f4', 'U': '<u4', 'I': '<i4', 'f': '<f4', 'u': '<u4', 'i': '<i4'}
    names, dtypes, offsets, offset = [], [], [], 0
    for name, size, kind, count in zip(fields, sizes, types, counts):
        base = {4: formats.get(kind, '<f4')}
        names.append(name)
        dtypes.append((base[4], count) if count > 1 else base[4])
        offsets.append(offset)
        offset += size * count
    row_dtype = np.dtype({'names': names, 'formats': dtypes,
                          'offsets': offsets, 'itemsize': offset})
    rows = np.frombuffer(raw[position:], dtype=row_dtype)
    xyz = np.stack([np.asarray(rows['x'], dtype=np.float64),
                    np.asarray(rows['y'], dtype=np.float64),
                    np.asarray(rows['z'], dtype=np.float64)], axis=1)
    return rows, xyz


def write_pcd(path, points):
    points = np.asarray(points, dtype='<f4')
    header = ('# .PCD v0.7 - Point Cloud Data file format\n'
              'VERSION 0.7\nFIELDS x y z\nSIZE 4 4 4\nTYPE F F F\n'
              'COUNT 1 1 1\nWIDTH %d\nHEIGHT 1\n'
              'VIEWPOINT 0 0 0 1 0 0 0\nPOINTS %d\nDATA binary\n'
              % (len(points), len(points))).encode('ascii')
    with open(path, 'wb') as handle:
        handle.write(header)
        handle.write(points.tobytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--transform', required=True,
                        help='x,y,z,yaw_deg,pitch_deg (camera_init -> map)')
    args = parser.parse_args()
    _table, xyz = read_pcd(args.input)
    mapped = apply_transform(xyz, parse_transform(args.transform))
    write_pcd(args.output, mapped)
    print('wrote %s points=%d' % (args.output, len(mapped)))


if __name__ == '__main__':
    main()
