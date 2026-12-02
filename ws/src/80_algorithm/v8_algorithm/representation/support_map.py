"""V8-08 首切片：support_map 生产者设计层（R649）。

A3 三判据的设计层落点（23 号 V8-08 行）：
  同 XY 双层不丢层 → HeightColumn 保留全部高度（与旧「同 XY 取最高点」相对）；
  未知不变自由     → EvidenceGrid 只在正向证据时标 free，缺证＝unknown（禁 treat_unknown_as_free）；
  断桥不误连       → edges 只显式声明、绝不从几何邻近推断（suggest_edges 仅咨询性输出）。

extent 语义定界（R631 挂账闭合）：support_map 的 extent＝支撑面足迹并集外包框按
resolution 换算的格数（width/height 整数，≥1），即「证据与面已声明的 XY 区域」；
无支撑面时拒绝出图（extent 无从定义）。

语义解释（本件登记的设计裁定）：map.v1 要求全部面从首面可达（单连通）——
不连通的支撑域（如两栋无桥塔楼）须**按连通分量拆分为多个 map 实例**，
一个 map_id＝一个可通行区域；builder 对不连通输入照契约拒（E_MAP_DISCONNECTED）。

分层：消费契约层（../contracts/validate.py 的 map.v1），不 import ROS、不读写运行目录。
"""
import math
import copy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / '80_algorithm/v8_grid'))
try:
    import navigation_interfaces.validator as contract  # R1-02 独立契约包
except ModuleNotFoundError:  # 构建期安装前的源码树回退（仅独立包，不 import 平台源码）
    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'navigation' / 'interfaces'))
    import navigation_interfaces.validator as contract

from v8_grid import indexing as _grid  # noqa: E402


class RepresentationError(Exception):
    def __init__(self, code, detail):
        super().__init__(code + ': ' + detail)
        self.code = code
        self.detail = detail


class HeightColumn:
    """同一 XY 的多高度列：保留全部层，永不折叠（A3-1）。

    旧做法（同 XY 取最高点当三维地图，22 号差异表）在构造上不可表达——本类没有
    「取最高」的入口；查询永远返回全部条目。
    """

    def __init__(self, x, y):
        self.x = x
        self.y = y
        self._layers = {}  # z -> surface_id

    def add(self, z, surface_id):
        if z in self._layers and self._layers[z] != surface_id:
            raise RepresentationError('E_REP_Z_CONFLICT',
                                      '列 (%s,%s) z=%s 已属 %s，另指 %s' % (self.x, self.y, z,
                                                                             self._layers[z], surface_id))
        self._layers[z] = surface_id
        return self

    def heights(self):
        """全部高度（升序）——不丢层的查询面。"""
        return sorted(self._layers)

    def surface_at(self, z):
        return self._layers.get(z)

    def clearance(self, z):
        """z 到其上方最近支撑面的净距；上方无面＝None（开顶，不冒充无限净空）。"""
        above = [h for h in self._layers if h > z + 1e-9]
        return (min(above) - z) if above else None


class EvidenceGrid:
    """空闲证据：free 只来自正向证据，缺证＝unknown（A3-2，禁未知当自由）。"""

    def __init__(self, free_threshold=1):
        self.free_threshold = free_threshold
        self._hits = {}  # (x, y, z) -> free 正向证据计数

    def add_free_evidence(self, x, y, z, count=1):
        self._hits[(x, y, z)] = self._hits.get((x, y, z), 0) + count
        return self

    def state(self, x, y, z):
        """'free'（证据达阈值）或 'unknown'——没有『默认 free』这条路径。"""
        if self._hits.get((x, y, z), 0) >= self.free_threshold:
            return 'free'
        return 'unknown'


def suggest_edges(surfaces, max_xy_gap, max_z_step):
    """咨询性邻接建议：几何邻近＋高差在界内**只产生候选**，绝不自动成边（A3-3）。

    候选必须经上游（建图/人工）确认后才可作为显式 edges 传入 build_support_map。
    """
    candidates = []
    for i, a in enumerate(surfaces):
        for b in surfaces[i + 1:]:
            gap = _footprint_gap(a['footprint'], b['footprint'])
            drop = abs(b['z_reference'] - a['z_reference'])
            if gap <= max_xy_gap and drop <= max_z_step:
                candidates.append({'from': a['surface_id'], 'to': b['surface_id'],
                                   'xy_gap': round(gap, 4), 'z_drop': round(drop, 4),
                                   'advisory_only': True})
    return candidates


def encode_cells(cells):
    """Occupied (i, j) cells -> row-major run-length runs [[j, i0, count], ...].

    Indices are absolute grid indices: cell (i, j) spans
    [i*resolution, (i+1)*resolution) in map coordinates.
    """
    rows = {}
    for i, j in cells:
        rows.setdefault(int(j), []).append(int(i))
    runs = []
    for j in sorted(rows):
        xs = sorted(set(rows[j]))
        start = previous = xs[0]
        for x in xs[1:]:
            if x == previous + 1:
                previous = x
                continue
            runs.append([j, start, previous - start + 1])
            start = previous = x
        runs.append([j, start, previous - start + 1])
    return runs


def decode_cells(payload):
    """Runs payload -> set of (i, j). Empty/None -> None (bbox fallback)."""
    if not payload or not payload.get('runs'):
        return None
    cells = set()
    for j, start, count in payload['runs']:
        for i in range(start, start + count):
            cells.add((int(i), int(j)))
    return cells


def surface_cells(surface):
    """Decoded cell set attached to a surface, or None when it carries none."""
    return decode_cells(surface.get('cells'))


def contains_xy(surface, resolution, x, y, margin=0.0, cells=None):
    """Is (x, y) inside the surface, shrunk by ``margin`` metres?

    With a real cell set (map v3) the answer is the pose's own cell: the set
    already excludes floor that was never observed (under furniture), so the
    body-radius margin is not applied again -- collision margins belong to the
    obstacle layer, not to support membership.
    Negative margins (expanded footprints) and cell-less maps fall back to the
    box: conservative for ceilings, identical to the legacy behaviour.
    """
    box = surface['footprint']
    if cells is None:
        return (box['min_x'] + margin - 1e-9 <= x <= box['max_x'] - margin + 1e-9
                and box['min_y'] + margin - 1e-9 <= y <= box['max_y'] - margin + 1e-9)
    if margin >= 0:
        # 2026-11-18（M3）：cell_snap 口径（商 +1e-9 再 floor），ε 逐字来自本处历史实现；
        # 调用面横跨 planner/validator/local_planner 三子系统，行为必须零变化。
        return (_grid.cell_snap(x, resolution),
                _grid.cell_snap(y, resolution)) in cells
    padding = -margin
    i0 = _grid.cell_snap(x - padding, resolution)
    i1 = _grid.cell_snap(x + padding, resolution)
    j0 = _grid.cell_snap(y - padding, resolution)
    j1 = _grid.cell_snap(y + padding, resolution)
    for i in range(i0, i1 + 1):
        for j in range(j0, j1 + 1):
            if (i, j) not in cells:
                continue
            dx = max(i * resolution - x, 0.0, x - (i + 1) * resolution)
            dy = max(j * resolution - y, 0.0, y - (j + 1) * resolution)
            if math.hypot(dx, dy) <= padding:
                return True
    return False


def select_support(choices, point_z, tolerance=None):
    """Pick the support of a point from several z candidates.

    Support is at or below the body: among candidates near the point, the
    highest surface not above ``point_z`` wins (a low mat under the feet beats
    a table top 4 cm higher). ``tolerance`` restricts "near" to that z window
    (default: every candidate); when nothing is below, the nearest wins, which
    keeps step-up goals and slightly perturbed maps working.
    """
    if not choices:
        return None
    if tolerance is None:
        pool = list(choices)
    else:
        near = [surface for surface in choices
                if abs(point_z - surface['z_reference']) <= tolerance + 1e-9]
        pool = near or list(choices)
    below = [surface for surface in pool if surface['z_reference'] <= point_z + 1e-6]
    if below:
        return max(below, key=lambda surface: surface['z_reference'])
    return min(pool, key=lambda surface: abs(point_z - surface['z_reference']))


def support_diagnosis(choices, point_z, tolerance=None, ambiguity_eps=1e-6):
    """支撑关联的**只读诊断**：不猜、不静默回退，供 R3-02/R3-05 引用。

    与 select_support 的区别：显式容差下没有近邻时返回 out_of_window（而不是
    回退到任意面）；同一最高层出现多个候选时返回 ambiguous（而不是任取一个）。
    返回值只描述关联，不覆盖原始定位，也不当作新的传感器测量。
    """
    if not choices:
        return {'state': 'none', 'candidates': []}
    near = [surface for surface in choices
            if tolerance is None
            or abs(point_z - surface['z_reference']) <= tolerance + 1e-9]
    if tolerance is not None and not near:
        return {'state': 'out_of_window', 'candidates': []}
    below = [surface for surface in near if surface['z_reference'] <= point_z + 1e-6]
    if not below:
        return {'state': 'above_only',
                'candidates': [surface['surface_id'] for surface in near]}
    top = max(below, key=lambda surface: surface['z_reference'])
    peers = [surface for surface in below
             if abs(surface['z_reference'] - top['z_reference']) <= ambiguity_eps]
    if len(peers) > 1:
        return {'state': 'ambiguous',
                'candidates': [surface['surface_id'] for surface in peers],
                'z': [surface['z_reference'] for surface in peers]}
    return {'state': 'selected', 'surface_id': top['surface_id'],
            'z': top['z_reference']}


def _footprint_gap(fa, fb):
    """两足迹的最小 XY 间距（相交＝0）。"""
    dx = max(fa['min_x'] - fb['max_x'], fb['min_x'] - fa['max_x'], 0.0)
    dy = max(fa['min_y'] - fb['max_y'], fb['min_y'] - fa['max_y'], 0.0)
    return math.hypot(dx, dy)


def build_support_map(map_id, resolution, origin, surfaces, edges, source,
                      map_version=1, unknown_policy='unknown_not_traversable', obstacles=None):
    """由显式面＋显式边构造 map.v1 合法的 support_map（经契约层校验 fail-closed）。

    extent 定界：支撑面足迹并集外包框按 resolution 换算格数（见模块 docstring）。
    surfaces: [{surface_id, z_reference, footprint{min_x,min_y,max_x,max_y},
                traversability, edges[{to,kind,...}] ...}]（edges 挂在源面上）。
    """
    if not surfaces:
        raise RepresentationError('E_REP_NO_SURFACES', '无支撑面，extent 无从定义')
    min_x = min(s['footprint']['min_x'] for s in surfaces)
    max_x = max(s['footprint']['max_x'] for s in surfaces)
    min_y = min(s['footprint']['min_y'] for s in surfaces)
    max_y = max(s['footprint']['max_y'] for s in surfaces)
    extent = {'width': max(1, math.ceil((max_x - min_x) / resolution)),
              'height': max(1, math.ceil((max_y - min_y) / resolution))}
    value = {
        'schema_version': 1,
        'map_id': map_id,
        'map_version': map_version,
        'frame': 'map',
        'kind': 'support_map',
        'resolution': resolution,
        'origin': list(origin),
        'extent': extent,
        'cell_states': ['free', 'occupied', 'unknown'],
        'unknown_policy': unknown_policy,
        'multiple_surfaces_per_xy': len(surfaces) > 1,
        'source': source,
        'surfaces': [
            dict({'surface_id': s['surface_id'], 'z_reference': s['z_reference'],
                  'thickness_m': s.get('thickness_m', 0.05),
                  'representation': s.get('representation', 'elevation_grid'),
                  'data_uri': s['data_uri'],
                  'traversability': s.get('traversability', 'supported'),
                  'clearance_min_m': s.get('clearance_min_m', 0.4),
                  'footprint': dict(s['footprint']),
                  'edges': list(s.get('edges', []))},
                 **({'cells': {'encoding': 'rle',
                               'runs': encode_cells(s['cells'])}}
                    if s.get('cells') else {}))
            for s in surfaces],
    }
    if any(s.get('cells') for s in surfaces):
        value['schema_version'] = 3
    if obstacles is not None:
        value['schema_version'] = max(value['schema_version'], 2)
        value['multiple_surfaces_per_xy'] = len(surfaces) > 1
        value['obstacles'] = copy.deepcopy(obstacles)
    try:
        contract.validate('map', value, allow_obstacles=obstacles is not None)
    except contract.ContractError as error:
        raise RepresentationError('E_REP_CONTRACT', '%s: %s' % (error.code, error.detail))
    return value


def columns_of(value):
    """从 support_map 反查多高度列（A3-1 的可验证查询面）。"""
    columns = {}
    for surface in value['surfaces']:
        fp = surface['footprint']
        for x in range(int(math.floor(fp['min_x'])), int(math.ceil(fp['max_x'])) + 1):
            for y in range(int(math.floor(fp['min_y'])), int(math.ceil(fp['max_y'])) + 1):
                columns.setdefault((x, y), HeightColumn(x, y)).add(
                    surface['z_reference'], surface['surface_id'])
    return columns


def column_at(value, x, y):
    """精确世界坐标查询；不把小数坐标截断为整数，也不向足迹外扩张。"""
    column = HeightColumn(x, y)
    for surface in value['surfaces']:
        fp = surface['footprint']
        if (fp['min_x'] <= x <= fp['max_x']
                and fp['min_y'] <= y <= fp['max_y']):
            column.add(surface['z_reference'], surface['surface_id'])
    return column


def edge_slope_deg(lower, upper):
    """两支撑面之间的几何坡度 atan2(高差, 足迹间距)。

    只表达几何，不判断机器人是否可通过；通行评估归 R3-05。
    """
    gap = _footprint_gap(lower['footprint'], upper['footprint'])
    drop = abs(float(upper['z_reference']) - float(lower['z_reference']))
    if gap <= 1e-9:
        return 0.0 if drop <= 1e-12 else 90.0
    return round(math.degrees(math.atan2(drop, gap)), 6)


def edge_within_declared_slope(edge, lower, upper):
    """几何坡度是否在边声明的 max_slope_deg 内；缺声明即拒绝，不猜。"""
    limit = edge.get('max_slope_deg')
    if limit is None:
        raise RepresentationError('E_REP_EDGE_SLOPE', 'edge missing max_slope_deg')
    return edge_slope_deg(lower, upper) <= float(limit) + 1e-9


def active_obstacles(observations, now_s, source_digest=None, map_identity=None):
    """动态障碍时效过滤：过期剔除、错地图身份拒绝、未来戳拒绝。

    观测必须绑定其来源地图身份（`source_digest` 或 `map_identity`）——
    换图后旧障碍不得继续生效。两种身份可单独使用，也可同时给。
    """
    active = []
    for observation in observations or []:
        if source_digest is not None and observation.get('source_digest') != source_digest:
            raise RepresentationError(
                'E_REP_OBS_SOURCE', 'observation source %r != map %r'
                % (observation.get('source_digest'), source_digest))
        if map_identity is not None:
            observed = observation.get('map') or {}
            for key in ('map_id', 'map_version', 'source_sha256'):
                if observed.get(key) != map_identity.get(key):
                    raise RepresentationError(
                        'E_REP_OBS_SOURCE', 'observation map %s=%r != %r'
                        % (key, observed.get(key), map_identity.get(key)))
        stamp = observation.get('stamp')
        ttl = observation.get('ttl_s')
        if not isinstance(stamp, (int, float)) or not isinstance(ttl, (int, float)):
            raise RepresentationError('E_REP_OBS_TIME', 'stamp/ttl_s must be numbers')
        age = float(now_s) - float(stamp)
        if age < 0:
            raise RepresentationError('E_REP_OBS_FUTURE',
                                      'stamp %.3f > now %.3f' % (stamp, now_s))
        if age <= float(ttl):
            item = dict(observation)
            item['age_s'] = round(age, 3)
            active.append(item)
    return active
