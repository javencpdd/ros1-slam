"""PCD input for offline map builders. No ROS, simulation or installation paths."""
import hashlib
import io
from pathlib import Path

import numpy as np


def read_cloud(path, expected_sha256=None, *, with_intensity=True):
    """Read XYZ[I] by field name and return finite rows, file digest and discarded count."""
    raw = Path(path).read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if expected_sha256 is not None and digest != expected_sha256:
        raise ValueError('原始 PCD 摘要不符')
    header, offset = {}, 0
    while 'DATA' not in header:
        end = raw.find(b'\n', offset, 65536)
        if end < 0:
            raise ValueError('PCD 缺少 DATA 行')
        parts = raw[offset:end].decode('ascii').split()
        offset = end + 1
        if not parts or parts[0].startswith('#'):
            continue
        key = parts[0].upper()
        if key in header or len(parts) < 2:
            raise ValueError('PCD 头重复或缺值')
        header[key] = parts[1:]

    if not {'FIELDS', 'TYPE', 'SIZE', 'POINTS'} <= header.keys():
        raise ValueError('PCD 缺少字段或点数')
    fields = header['FIELDS']
    kinds, sizes = header['TYPE'], list(map(int, header['SIZE']))
    repeats = list(map(int, header.get('COUNT', ['1'] * len(fields))))
    n = int(header['POINTS'][0])
    width = int(header.get('WIDTH', [n])[0])
    height = int(header.get('HEIGHT', [1])[0])
    if (not len(fields) == len(kinds) == len(sizes) == len(repeats)
            or n < 1 or width < 1 or height < 1 or width * height != n
            or any(fields.count(axis) != 1 for axis in ('x', 'y', 'z'))
            or fields.count('intensity') > 1):
        raise ValueError('PCD 维度或 XYZ 字段不合法')

    columns, offsets, formats = {}, {}, {}
    stride, count = 0, 0
    for name, size, kind, repeat in zip(fields, sizes, kinds, repeats):
        if (repeat < 1 or kind not in ('F', 'I', 'U') or size not in (1, 2, 4, 8)
                or (kind == 'F' and size < 4)):
            raise ValueError('PCD 字段类型或长度无效')
        if name in ('x', 'y', 'z', 'intensity'):
            if repeat != 1:
                raise ValueError('PCD 坐标及强度须为标量')
            columns[name], offsets[name] = count, stride
            formats[name] = '<' + kind.lower() + str(size)
        count += repeat
        stride += size * repeat
    axes = ['x', 'y', 'z'] + (['intensity'] if with_intensity and 'intensity' in columns else [])
    mode = header['DATA'][0].lower()
    if mode == 'binary':
        if n * stride != len(raw) - offset:
            raise ValueError('PCD 二进制长度与点数不符')
        dtype = np.dtype(dict(names=axes, formats=[formats[a] for a in axes],
                              offsets=[offsets[a] for a in axes], itemsize=stride))
        rows = np.frombuffer(raw, dtype=dtype, offset=offset, count=n)
        values = np.column_stack([rows[a] for a in axes]).astype(np.float64, copy=False)
    elif mode == 'ascii':
        rows = np.loadtxt(io.BytesIO(raw[offset:]), ndmin=2)
        if rows.shape != (n, count):
            raise ValueError('PCD 文本行列数不符')
        values = rows[:, [columns[a] for a in axes]]
    else:
        raise ValueError('不支持的 PCD 编码 ' + mode)
    keep = np.isfinite(values[:, :3]).all(axis=1)
    if not keep.any():
        raise ValueError('PCD 没有有效坐标')
    dropped = int(n - keep.sum())
    if dropped:
        values = values[keep]
    if values.shape[1] == 4 and not np.isfinite(values[:, 3]).all():
        raise ValueError('PCD 含无效强度')
    return values, digest, dropped


def write_cloud(path, points):
    """Write uncompressed PCD, retaining intensity if present."""
    n, dims = points.shape
    if not n or dims not in (3, 4):
        raise ValueError('需要非空 XYZ 或 XYZI')
    data = np.asarray(points, dtype='<f4', order='C')
    if not np.isfinite(data).all():
        raise ValueError('输出 PCD 存在无效点')
    fields = 'x y z' + (' intensity' if dims == 4 else '')
    with Path(path).open('xb') as stream:
        stream.write((f'VERSION 0.7\nFIELDS {fields}\nSIZE' + ' 4' * dims
                      + '\nTYPE' + ' F' * dims + '\nCOUNT' + ' 1' * dims
                      + f'\nWIDTH {n}\nHEIGHT 1\nVIEWPOINT 0 0 0 1 0 0 0\n'
                      + f'POINTS {n}\nDATA binary\n').encode('ascii'))
        data.tofile(stream)
