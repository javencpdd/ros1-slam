"""地图**视图**：把一张已登记的地图压成可核对、可比较的只读摘要。

为什么需要它（R3-03 二.1）：登记表（`data/maps/registry.json` + `registry.py`）解决
"这张图是谁、哪一版、字节对不对"，但不回答"这张图里有什么、两版差在哪"。
视图只做**只读投影**：不解析点云、不改地图、不参与运行时查询，供人看、供验证比对。

约定：
* 面积用 footprint 的矩形面积（带 `cells` 的图另给格数），不宣称精确几何面积；
* 边界与转移只汇总已声明字段，不推断未声明的东西；
* 输出可直接 `json.dumps`，键序固定，便于逐版 diff。
"""
import json
import sys

VIEW_SCHEMA = 'map_view/v1'


def _area(surface):
    box = surface.get('footprint') or {}
    try:
        return round((box['max_x'] - box['min_x']) * (box['max_y'] - box['min_y']), 4)
    except (KeyError, TypeError):
        return None


def _cells(surface):
    cells = surface.get('cells')
    if isinstance(cells, dict):
        return sum(len(v) for v in cells.values() if isinstance(v, list))
    if isinstance(cells, list):
        return len(cells)
    return 0


def summarize(map_value):
    surfaces = list(map_value.get('surfaces') or ())
    supported = [s for s in surfaces if s.get('traversability') == 'supported']
    edges = []
    for surface in surfaces:
        for edge in surface.get('edges') or ():
            edges.append({'from': surface['surface_id'], 'to': edge.get('to'),
                          'kind': edge.get('kind'),
                          'height_m': round(abs(
                              (next((s for s in surfaces if s['surface_id'] == edge.get('to')), {})
                               .get('z_reference', surface['z_reference']))
                              - surface['z_reference']), 4),
                          'bidirectional': bool(edge.get('bidirectional'))})
    bounds = None
    boxes = [s.get('footprint') for s in surfaces if s.get('footprint')]
    if boxes:
        bounds = {'min_x': round(min(b['min_x'] for b in boxes), 4),
                  'max_x': round(max(b['max_x'] for b in boxes), 4),
                  'min_y': round(min(b['min_y'] for b in boxes), 4),
                  'max_y': round(max(b['max_y'] for b in boxes), 4)}
    heights = [round(s['z_reference'], 4) for s in supported]
    return {
        'schema': VIEW_SCHEMA,
        'map_id': map_value.get('map_id'),
        'map_version': map_value.get('map_version'),
        'resolution': map_value.get('resolution'),
        'surfaces_total': len(surfaces),
        'surfaces_supported': len(supported),
        'z_levels': sorted(set(heights)),
        'bounds': bounds,
        'edges_total': len(edges),
        'edges': sorted(edges, key=lambda e: (e['from'], e['to'])),
        'surfaces': [{'surface_id': s['surface_id'],
                      'z_reference': round(s['z_reference'], 4),
                      'traversability': s.get('traversability'),
                      'area_m2': _area(s),
                      'cells': _cells(s),
                      'edges': len(s.get('edges') or ())}
                     for s in sorted(surfaces, key=lambda s: s['surface_id'])],
        'obstacles': len(map_value.get('obstacles') or ()),
    }


def compare(left, right):
    """两版视图的差异（只看会变的量）：新增/删除的面、高度变化、边变化。"""
    def index(view):
        return {row['surface_id']: row for row in view['surfaces']}
    a, b = index(left), index(right)
    added = sorted(set(b) - set(a))
    removed = sorted(set(a) - set(b))
    changed = []
    for sid in sorted(set(a) & set(b)):
        if (a[sid]['z_reference'] != b[sid]['z_reference']
                or a[sid]['area_m2'] != b[sid]['area_m2']):
            changed.append({'surface_id': sid,
                            'z': [a[sid]['z_reference'], b[sid]['z_reference']],
                            'area_m2': [a[sid]['area_m2'], b[sid]['area_m2']]})
    return {'map_id': [left['map_id'], right['map_id']],
            'version': [left['map_version'], right['map_version']],
            'added': added, 'removed': removed, 'changed': changed,
            'edges': [left['edges_total'], right['edges_total']]}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ('-h', '--help'):
        print('usage: python3 -m nav_maps.views MAP_JSON [SECOND_JSON]')
        return 2
    with open(argv[0], encoding='utf-8') as stream:
        left = summarize(json.load(stream))
    if len(argv) == 1:
        print(json.dumps(left, ensure_ascii=False, indent=1))
        return 0
    with open(argv[1], encoding='utf-8') as stream:
        right = summarize(json.load(stream))
    print(json.dumps(compare(left, right), ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
