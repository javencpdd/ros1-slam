"""V8-08 第三切片：高程建图算法设计层（R651）。

全链：合成点云 → XY 格桶 → z 聚类分层（**全部保留，不丢层**）→ 同层连通聚类成面
（小簇拒绝，噪声不冒充支撑）→ edges 咨询建议（advisory_only，绝不自动成边）。
传感面（真实雷达/深度数据、滤波与配准）归仿真阶段；本层以合成点云验证算法语义。

A3 落点：extract 层同 XY 多 z 簇全保留（数据级不丢层）；面提取要求最小支撑域
（min_cells），孤立小簇如实列入 dropped_clusters 不冒充；edges 只经 suggest_edges
出咨询候选。
"""
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
# 2026-11-18（M2）：格索引改由 nav_grid 提供——全仓七个栅格化口径的唯一实现。
# 这里用 cell_floor 口径（绝对索引、无 epsilon），与原 `int(x // resolution)` 逐字等价；
# 等价性由 nav_grid/tests/test_differential.py 的 oracle 差分锁死，不是靠"看起来一样"。
sys.path.insert(0, str(HERE.parents[4] / 'navigation/algorithms/common/geometry'))
import support_map as rep  # noqa: E402
from nav_grid import indexing as _grid  # noqa: E402


def _cluster_z(sorted_zs, tol):
    """相邻 gap>tol 即分层；返回 [(z 均值, 点数), ...]。"""
    clusters = []
    current = [sorted_zs[0]]
    for z in sorted_zs[1:]:
        if z - current[-1] > tol:
            clusters.append(current)
            current = [z]
        else:
            current.append(z)
    clusters.append(current)
    return [(round(sum(c) / len(c), 6), len(c)) for c in clusters]


def extract_columns(points, resolution, z_tol=0.05):
    """点云→XY 格桶→z 聚类分层。同格多簇**全保留**（A3-1 数据级保证）。"""
    cells = defaultdict(list)
    for x, y, z in points:
        # 2026-11-18（M6 Phase B）：由 cell_floor 改 cell_snap，与 support_map 对齐。
        # 依据：实证统计——两种口径在均匀随机点上分歧 0.0000%，但在**按格对齐生成的坐标**
        # （k*res 形式：地图像素中心、静态障碍角点、人工构造格点）上分歧 47.9%，
        # 且 res=0.25（二进制可精确表示）时分歧为 0 ⇒ 根源是 res 不可精确表示，
        # 不是逻辑错。elevation 建列与 support_map 判"点是否在支撑面内"是同一批数据的两端，
        # 口径不一致会让边界点归属差一格、支撑面边缘漏判。
        # ★这是 Phase B 的唯一改动★：只统一这一对，其余站点（support_planner /
        # open_data_import / publisher）各自服务不同数据源，不在本次裁决范围内。
        cells[(_grid.cell_snap(x, resolution), _grid.cell_snap(y, resolution))].append(z)
    return {cell: _cluster_z(sorted(zs), z_tol) for cell, zs in cells.items()}


def _connected_cells(cells):
    """格集合的 8 邻接连通分量。"""
    remaining = set(cells)
    components = []
    while remaining:
        start = remaining.pop()
        stack, component = [start], [start]
        while stack:
            cx, cy = stack.pop()
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    nxt = (cx + dx, cy + dy)
                    if nxt in remaining:
                        remaining.remove(nxt)
                        stack.append(nxt)
                        component.append(nxt)
        components.append(sorted(component))
    return components


def extract_surfaces(columns, resolution, z_tol=0.05, min_cells=4, z_band=None):
    """分层→同层连通聚类→支撑面（足迹＝格并集外接框）；小簇拒绝并如实报数。

    z_band: cells are grouped into one layer when their z means differ by no more
    than this. Defaults to z_tol. Exact equality only works on synthetic clouds;
    real lidar z noise makes every cell mean unique and fragments the floor.

    返回 (surfaces, dropped)：surfaces 元素含 surface_id/z_reference/footprint/data_uri
    （适配 build_support_map 输入形）；dropped＝被拒小簇 [(z, 格数), ...]。
    """
    if z_band is None:
        z_band = z_tol
    items = [(z_mean, cell) for cell, layers in columns.items() for z_mean, _ in layers]
    items.sort(key=lambda item: item[0])
    bands = []
    index = 0
    while index < len(items):
        seed = items[index][0]
        end = index
        while end < len(items) and items[end][0] - seed <= z_band:
            end += 1
        bands.append(items[index:end])
        index = end
    surfaces, dropped = [], []
    for band in bands:
        z_ref = round(sum(z for z, _ in band) / len(band), 6)
        component_cells = [cell for _, cell in band]
        for component in _connected_cells(component_cells):
            if len(component) < min_cells:
                dropped.append((z_ref, len(component)))
                continue
            xs = [c[0] for c in component]
            ys = [c[1] for c in component]
            surfaces.append({
                'surface_id': 's%d' % len(surfaces),
                'z_reference': z_ref,
                'footprint': {'min_x': min(xs) * resolution,
                              'min_y': min(ys) * resolution,
                              'max_x': (max(xs) + 1) * resolution,
                              'max_y': (max(ys) + 1) * resolution},
                # Real occupied cells (absolute index = floor(x/res)).
                # footprint above stays as the enclosing box; consumers that
                # understand cells must prefer them over the box.
                'cells': [list(cell) for cell in component],
                'data_uri': 'elevation://s%d' % len(surfaces),
            })
    return surfaces, dropped


def mapping_pipeline(points, resolution, z_tol=0.05, min_cells=4,
                     advisory_gap=0.0, advisory_step=0.5):
    """全链：点云→列→面→edges 咨询建议（不自动成边）。"""
    columns = extract_columns(points, resolution, z_tol)
    surfaces, dropped = extract_surfaces(columns, resolution, z_tol, min_cells)
    advisory = rep.suggest_edges(surfaces, advisory_gap, advisory_step)
    return {'columns': {str(k): v for k, v in sorted(columns.items())},
            'surfaces': surfaces,
            'advisory_edges': advisory,
            'dropped_clusters': dropped}


def to_height_columns(result):
    """管线结果→HeightColumn 视图（面已赋 id；被拒小簇层仍保留在列上，数据不丢）。"""
    columns = {}
    for cell_text, layers in result['columns'].items():
        cx, cy = (int(p) for p in cell_text.strip('()').split(','))
        column = rep.HeightColumn(cx, cy)
        surface_z = {s['z_reference']: s['surface_id'] for s in result['surfaces']}
        for z_mean, _count in layers:
            column.add(z_mean, surface_z.get(z_mean, 'unsurfaced'))
        columns[(cx, cy)] = column
    return columns
