"""Shared local-motion geometry, support association and collision checks.

This module is the common base of the local planning and tracking packages; it
holds no ROS and no search loop. Coordinates are support/contact coordinates,
not base_link height. Limits without a robot profile describe an experimental
kinematic carrier and do not establish Lite3 capability.

support_map still lives in the v8_algorithm representation tree until R3-03
relocates the map representation; callers must make it importable (installed
run shim or source-tree fallback below).
"""
import math
import sys
from dataclasses import asdict, dataclass, replace
from pathlib import Path

try:
    import support_map as rep
except ModuleNotFoundError:  # 源码树直跑回退；安装态由入口 shim 提供路径
    for _p in Path(__file__).resolve().parents:
        _candidate = _p / 'ws' / 'src' / '80_algorithm' / 'v8_algorithm' / 'representation'
        if _candidate.is_dir():
            sys.path.insert(0, str(_candidate))
            break
    import support_map as rep

from . import contact_egress as contact_geometry

SUPPORT_TOL_S = 1e-6


class LocalError(Exception):
    def __init__(self, code, detail):
        self.code, self.detail = code, detail
        super().__init__(code + ': ' + detail)


@dataclass(frozen=True)
class Config:
    resolution: float = 0.2
    tick_s: float = 0.5
    horizon_s: float = 6.0
    validity_s: float = 0.75
    max_speed_mps: float = 0.6
    max_step_m: float = 0.2
    max_slope_deg: float = 35.0
    radius_m: float = 0.15
    height_m: float = 0.35
    clearance_m: float = 0.2
    goal_tolerance_m: float = 0.08
    max_expansions: int = 20000
    command_latency_bound_s: float = 0.01
    # ★受控接触投影（R3-02 L2 A1）★：默认关闭 => 行为与今天完全一致。
    # 开启后，仅在"估计位姿位于已观测支撑面上方、且高度差不超过已治理的台阶能力"时，
    # 才允许把**规划接触点**从估计位姿投到该支撑面；原始估计位姿/TF/反馈一律不被覆盖。
    # 窗口不引入新阈值：取 min(contact_projection_max_m or max_step_m, max_step_m)。
    # 多层歧义、未知区域、无支撑、超过窗口一律拒绝（见 _planned_contact）。
    contact_projection_enabled: bool = False
    contact_projection_max_m: float = 0.0
    support_tol_m: float = 1e-6
    # ★估计位姿的支撑面关联容差（2026-11-27 裁决批准）★
    # 与 support_tol_m 分离：support_tol_m 仍是**几何/接触**判据（目标点、轨迹点、碰撞、净空
    # 全部继续用它），本字段只用于"把估计位姿关联到某个支撑面"这一步。
    # 默认 1e-6 保持历史兼容；正式取值必须先有误差依据与多层可分辨性证据，另行裁决。
    # 绝不允许用关联后的 z 覆盖原始定位输出——关联结果只用于选面与记录。
    support_assoc_tol_m: float = 1e-6
    # 速度相关安全距离（只在 base 之上做加法，永不减少既有 clearance）。
    # reaction_s       感知周期 + 决策延迟；obstacles 实测 10 Hz，取 0.10 覆盖一个周期
    # brake_decel_mps2 保守制动减速度；Lite3 实际能力高于此值，取小值属安全侧
    # dynamic_margin_cap_m 额外量的上限，避免高速时把通道算成不可通行
    # 定位误差不单独计入：clearance_m=0.10 已大于 hdl 实测 XY 误差（mean 0.0265 / max 0.0452 m）
    reaction_s: float = 0.10
    brake_decel_mps2: float = 1.0
    dynamic_margin_cap_m: float = 0.30
    # ★任务到达判据，不是段规划容差★：独立任务进入 0.25 m 必须收口；
    # goal_tolerance_m 仍只管单段轨迹能否终止，两者不得互相替代。
    task_arrival_tolerance_m: float = 0.25

    def migration_notes(self):
        """历史配置迁移提示（只提示，不自动改值）。

        2026-11-27：起点关联改用 support_assoc_tol_m。若某份历史配置显式写了较大的
        support_tol_m（例如 0.25/0.05）而没写 assoc，起点关联会**比过去更严**——
        这不是放宽，而是不能静默"继承大容差"。这里返回提示供节点打日志，
        让人显式决定要不要给 assoc 单独取值占位，而不是代码替他们继承。
        """
        notes = []
        if self.support_tol_m != 1e-6 and self.support_assoc_tol_m == 1e-6:
            notes.append('support_tol_m=%.6g 为显式非默认值，但 support_assoc_tol_m 仍是 1e-6：'
                         '起点支撑关联会比旧版本更严（不会自动继承大容差）。'
                         '如该场景依赖旧行为，请显式给出 support_assoc_tol_m 并通过验收裁决。'
                         % self.support_tol_m)
        return notes

    # 受控接触投影：开关是布尔、上限 0 表示"用 max_step_m"，二者都不适用"必须为正"的通则。
    _FLAG_FIELDS = ('contact_projection_enabled',)
    _NON_NEGATIVE_FIELDS = ('contact_projection_max_m',)

    def validate(self):
        for name, value in asdict(self).items():
            if name in self._FLAG_FIELDS:
                if not isinstance(value, bool):
                    raise LocalError('E_LOCAL_INPUT', name + ' must be boolean')
                continue
            if name in self._NON_NEGATIVE_FIELDS:
                if (isinstance(value, bool) or not isinstance(value, (int, float))
                        or not math.isfinite(value) or value < 0):
                    raise LocalError('E_LOCAL_INPUT',
                                     name + ' must be finite non-negative numeric')
                continue
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise LocalError('E_LOCAL_INPUT', name + ' must be finite numeric')
            if value <= 0:
                raise LocalError('E_LOCAL_INPUT', name + ' must be positive')
        if self.horizon_s < 2 * self.tick_s:
            raise LocalError('E_LOCAL_INPUT', 'horizon must leave time for a terminal hold')
        if not isinstance(self.max_expansions, int):
            raise LocalError('E_LOCAL_INPUT', 'max_expansions must be an integer')


def _xyz(value, name):
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise LocalError('E_LOCAL_INPUT', name + ' must be xyz')
    if any(isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) for x in value):
        raise LocalError('E_LOCAL_INPUT', name + ' must have finite numeric coordinates')
    return tuple(float(x) for x in value)


def _distance(a, b):
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a[:3], b[:3])))


def _support_at(map_value, point, config, surfaces=None, cell_sets=None, tol=None):
    """Resolve a contact with the same cells, radius and z rule as planning.

    tol 显式给出时用该容差（估计位姿关联用 support_assoc_tol_m）；
    不给则沿用 support_tol_m（几何/接触判据）。
    """
    z_tol = config.support_tol_m if tol is None else tol
    # ★唯一实现★：plan 与 track 都经这里 → 都经 associate() 的 valid/ambiguous 判定，
    # 不再各自调 rep.select_support（那会把"歧义"吞掉，诊断与控制两套语义）。
    info = associate(map_value, point, config, tol=z_tol,
                     surfaces=surfaces, cell_sets=cell_sets)
    if not info['valid']:
        return None
    if surfaces is None:
        surfaces = {s['surface_id']: s for s in map_value['surfaces']
                    if s['traversability'] == 'supported'}
    return surfaces.get(info['surface_id'])


def associate(map_value, point, config, tol=None, map_version=None,
              surfaces=None, cell_sets=None):
    """把（估计）位姿关联到支撑面，并给出**可判读的关联结果**。

    返回 dict：valid / surface_id / residual_z / candidates / ambiguous / map_version。
    无匹配、多层歧义（同 XY 有多个候选且 z 不可区分）都返回 valid=False —— 调用方据此拒绝运动，
    而不是把最近的面对面硬套上去。绝不修改 point 本身（关联后的 z 不得覆盖原始定位输出）。
    """
    z_tol = config.support_assoc_tol_m if tol is None else tol
    if surfaces is None:
        surfaces = {s['surface_id']: s for s in map_value.get('surfaces', ())
                    if s.get('traversability') == 'supported'}
    if cell_sets is None:
        cell_sets = {sid: rep.surface_cells(s) for sid, s in surfaces.items()}
    cands = []
    for sid, s in surfaces.items():
        # 格集地图按点所在格判定。无格集的历史地图沿用原有内缩范围。
        if not rep.contains_xy(s, map_value['resolution'], point[0], point[1],
                               config.radius_m, cells=cell_sets[sid]):
            continue
        residual = point[2] - s['z_reference']
        if abs(residual) <= z_tol:
            cands.append({'surface_id': sid, 'residual_z': residual,
                          'z_reference': s['z_reference']})
    result = {'valid': False, 'surface_id': None, 'residual_z': None,
              'candidates': cands, 'ambiguous': False,
              'map_version': map_version if map_version is not None else map_value.get('map_version')}
    if not cands:
        return result
    chosen = rep.select_support([surfaces[c['surface_id']] for c in cands], point[2])
    if chosen is None:
        return result
    # 多层歧义：候选里存在与所选面高度**不同**的另一面，且同样在容差内
    others = [c for c in cands if c['surface_id'] != chosen['surface_id']
              and abs(c['z_reference'] - chosen['z_reference']) > 1e-9]
    ambiguous = bool(others)
    # ★歧义即拒绝★（2026-11-27 真人指出）：上一版在这里仍写 valid=True，
    # 与"多层歧义必须拒绝运动"的契约自相矛盾，而且诊断说歧义、控制照走，
    # 等于两套安全语义。surface_id 仍回填，仅供日志判读，valid 必须为 False。
    residual = point[2] - chosen['z_reference']
    result.update(valid=not ambiguous, ambiguous=ambiguous,
                  surface_id=chosen['surface_id'],
                  z_reference=chosen['z_reference'],
                  residual_z=residual,
                  # 契约字段：估计位姿与该支撑面的高度差（未投影、未被覆盖）
                  assoc_delta_m=residual,
                  projected=False)
    return result


def _projection_window(config):
    """接触投影允许的最大高度差：复用已治理的 max_step_m，不引入新数值阈值。"""
    cap = config.contact_projection_max_m
    if cap is None or cap <= 0.:
        cap = config.max_step_m
    return min(float(cap), float(config.max_step_m))


def _planned_contact(map_value, point, config, surfaces=None, cell_sets=None,
                     restrict_to=None):
    """把**估计位姿**关联成**规划接触点**（仅在显式开启时使用）。

    判据（全部必须成立，否则返回 None 由调用方拒绝）：
      1. 支撑面在 xy 上有实际格集覆盖；
      2. 支撑面在估计位姿**下方**：0 <= z_est - z_ref <= 窗口（不向上投影）；
      3. 唯一的合法候选：窗口内出现两个不同高度的面即视为多层歧义，拒绝；
      4. restrict_to 提供时，只有本段声明的面可用。先判全图歧义，再检查面是否声明。
    绝不修改 point；返回值只描述"允许的接触高度与依据"。
    """
    if not config.contact_projection_enabled:
        return None
    window = _projection_window(config)
    if window <= 0.:
        return None
    if surfaces is None:
        surfaces = {s['surface_id']: s for s in map_value.get('surfaces', ())
                    if s.get('traversability') == 'supported'}
    if cell_sets is None:
        cell_sets = {sid: rep.surface_cells(s) for sid, s in surfaces.items()}
    cands = []
    for sid, s in surfaces.items():
        cells = cell_sets[sid]
        if cells is None or not rep.contains_xy(s, map_value['resolution'], point[0], point[1],
                                                cells=cells):
            continue
        residual = point[2] - s['z_reference']
        if not 0. <= residual <= window:
            continue
        cands.append({'surface_id': sid, 'residual_z': residual,
                      'z_reference': s['z_reference']})
    if not cands:
        return None
    heights = {round(c['z_reference'], 9) for c in cands}
    if len(heights) > 1:
        # 多层歧义：拒绝，不做"挑最近的"。
        return None
    if restrict_to is not None:
        cands = [candidate for candidate in cands if candidate['surface_id'] in restrict_to]
        if not cands:
            return None
    chosen = cands[0]
    return {'surface_id': chosen['surface_id'],
            'assoc_delta_m': chosen['residual_z'],
            'z_reference': chosen['z_reference'],
            'window_m': window,
            'basis': 'point_in_cells+below_only+unique_height',
            'map_version': map_value.get('map_version')}


def _support_contains_segment(surface, resolution, a, b, config, cells=None, tol=None):
    """Check the complete stop tail against its declared target support.

    Cell maps may have holes even when both endpoints are supported. Split at
    every exact cell boundary (including contains_xy's existing offset), then
    check each boundary and open interval. Cell-less shrunk boxes are convex.
    """
    if (not math.isfinite(resolution) or resolution <= 0.
            or any(not math.isfinite(v) for p in (a, b) for v in p[:3])
            # tol=None 走几何容差；估计位姿相关的判定显式传 support_assoc_tol_m。
            or any(abs(p[2] - surface['z_reference']) >
                   (config.support_tol_m if tol is None else tol) for p in (a, b))):
        return False
    times = {0., 1.}
    if cells is not None:
        normalized = [tuple(p[axis] / resolution + 1e-9 for axis in (0, 1)) for p in (a, b)]
        if any(not math.isfinite(v) for p in normalized for v in p):
            return False
        indices = [tuple(math.floor(v) for v in p) for p in normalized]
        if any(index not in cells for index in indices):
            return False
        # Every crossed column/row needs at least one support cell. This
        # necessary coverage bound also caps enumeration by the actual map,
        # even for finite but enormous velocities or sparse distant endpoints.
        if any(abs(indices[1][axis] - indices[0][axis]) + 1 > len(cells) for axis in (0, 1)):
            return False
        for axis in (0, 1):
            start, end = normalized[0][axis], normalized[1][axis]
            if start == end:
                continue
            for boundary in range(min(indices[0][axis], indices[1][axis]) + 1,
                                  max(indices[0][axis], indices[1][axis]) + 1):
                fraction = (boundary - start) / (end - start)
                if 0. < fraction < 1.:
                    times.add(fraction)
    ordered = sorted(times)
    probes = ordered + [(lo + hi) / 2 for lo, hi in zip(ordered, ordered[1:])]
    return all(rep.contains_xy(surface, resolution,
                               a[0] * (1. - t) + b[0] * t,
                               a[1] * (1. - t) + b[1] * t,
                               config.radius_m, cells=cells) for t in probes)


def _obstacles(values):
    if not isinstance(values, (list, tuple)):
        raise LocalError('E_LOCAL_INPUT', 'obstacles must be a list of box predictions')
    out = []
    for value in values:
        if not isinstance(value, dict):
            raise LocalError('E_LOCAL_INPUT', 'each obstacle must be an object')
        try:
            lo, hi = _xyz(value['min'], 'obstacle.min'), _xyz(value['max'], 'obstacle.max')
            velocity = _xyz(value.get('velocity', (0, 0, 0)), 'obstacle.velocity')
            epoch = float(value.get('stamp', 0.0))
            start = float(value.get('active_from', -1e100))
            end = float(value.get('active_until', 1e100))
        except (KeyError, TypeError, ValueError) as error:
            raise LocalError('E_LOCAL_INPUT', 'invalid obstacle: ' + str(error))
        if any(lo[i] >= hi[i] for i in range(3)) or not all(map(math.isfinite, (epoch, start, end))) or start > end:
            raise LocalError('E_LOCAL_INPUT', 'invalid obstacle bounds/time window')
        out.append((lo, hi, velocity, epoch, start, end))
    return out


class _ObstacleIndex:
    """Uniform XY bucket index for static map boxes.

    Static boxes are the thousands-of-boxes case (refined real map); dynamic
    predictions stay in a short list and are always tested. Only boxes that can
    reach the query segment's inflated XY envelope are returned.
    """

    def __init__(self, obstacles, cell_m=1.0):
        self.boxes = list(obstacles)
        self.cell = float(cell_m)
        self.buckets = {}
        for index, (lo, hi, _velocity, _epoch, _start, _end) in enumerate(self.boxes):
            i0 = int(math.floor(lo[0] / self.cell))
            i1 = int(math.floor(hi[0] / self.cell))
            j0 = int(math.floor(lo[1] / self.cell))
            j1 = int(math.floor(hi[1] / self.cell))
            for i in range(i0, i1 + 1):
                for j in range(j0, j1 + 1):
                    self.buckets.setdefault((i, j), []).append(index)

    def query(self, a, b, margin=0.0):
        pad = margin + 1e-9
        x0 = int(math.floor((min(a[0], b[0]) - pad) / self.cell))
        x1 = int(math.floor((max(a[0], b[0]) + pad) / self.cell))
        y0 = int(math.floor((min(a[1], b[1]) - pad) / self.cell))
        y1 = int(math.floor((max(a[1], b[1]) + pad) / self.cell))
        seen = set()
        found = []
        for i in range(x0, x1 + 1):
            for j in range(y0, y1 + 1):
                for index in self.buckets.get((i, j), ()):
                    if index in seen:
                        continue
                    seen.add(index)
                    found.append(self.boxes[index])
        return found


def _near_boundary(surface, point, band):
    box = surface['footprint']
    distance = min(abs(point[0] - box['min_x']), abs(point[0] - box['max_x']),
                   abs(point[1] - box['min_y']), abs(point[1] - box['max_y']))
    return distance <= band + 1e-9


def _steppable_surfaces(surfaces, start_id, max_step, max_slope, radius):
    """Direct step/slope targets that the current robot limits can traverse."""
    if start_id not in surfaces:
        return set()
    result = set()
    for edge in surfaces[start_id].get('edges', []):
        kind, target = edge.get('kind'), edge.get('to')
        if target not in surfaces:
            continue
        box = surfaces[target]['footprint']
        if min(box['max_x'] - box['min_x'], box['max_y'] - box['min_y']) <= 2 * radius + 1e-9:
            continue
        if kind == 'step' and edge.get('max_step_height_m', 0.) <= max_step + 1e-9:
            result.add(target)
        elif kind == 'slope' and edge.get('max_slope_deg', 0.) <= max_slope + 1e-9:
            result.add(target)
    return result


def dynamic_margin_extra(config, speed_mps):
    """速度相关的额外安全距离（米）。**只增不减**，且 fail-closed。

    物理含义：以 speed 行驶时，从"感知到障碍"到"停下来"会多走
        v * reaction_s + v^2 / (2 * brake_decel_mps2)
    这段距离必须在碰撞判定里提前预留，否则低速阈值在高速度下不够用。

    速度无法确定（None / 非有限 / 负数）时按 config.max_speed_mps 取值 ——
    宁可多留，不能因为拿不到速度就把余量降回固定值。
    """
    limit = max(float(getattr(config, 'max_speed_mps', 0.6)), 1e-6)
    speed = limit if speed_mps is None else float(speed_mps)
    if not math.isfinite(speed) or speed < 0.0:
        speed = limit
    reaction = float(getattr(config, 'reaction_s', 0.0))
    decel = float(getattr(config, 'brake_decel_mps2', 0.0))
    extra = speed * reaction
    if decel > 1e-6:
        extra += speed * speed / (2.0 * decel)
    cap = float(getattr(config, 'dynamic_margin_cap_m', extra))
    return min(max(extra, 0.0), cap)


def _segment_speed(a, b):
    """计划段的平均速度；段时长无效时返回 None（交给 fail-closed 分支）。"""
    duration = b[3] - a[3]
    if not math.isfinite(duration) or duration <= 1e-9:
        return None
    return _distance(a, b) / duration


def _swept_hit(a, b, obstacle, config, margin_extra=0.0):
    """Exact segment/linearly moving inflated AABB intersection, including time.

    Horizontal expansion contains radius and requested clearance. Vertical
    expansion represents the body above support z; no endpoint-only sampling.
    """
    lo, hi, velocity, epoch, active_from, active_until = obstacle
    duration = b[3] - a[3]
    if duration <= 0:
        raise LocalError('E_LOCAL_INPUT', 'segment duration must be positive')
    enter = max(0.0, (active_from - a[3]) / duration)
    leave = min(1.0, (active_until - a[3]) / duration)
    if enter > leave:
        return False
    lower = (lo[0] - config.radius_m - config.clearance_m - margin_extra,
             lo[1] - config.radius_m - config.clearance_m - margin_extra,
             lo[2] - config.height_m)
    upper = (hi[0] + config.radius_m + config.clearance_m + margin_extra,
             hi[1] + config.radius_m + config.clearance_m + margin_extra, hi[2])
    for axis in range(3):
        origin = a[axis] - velocity[axis] * (a[3] - epoch)
        delta = b[axis] - a[axis] - velocity[axis] * duration
        if abs(delta) < 1e-12:
            if origin < lower[axis] or origin > upper[axis]:
                return False
        else:
            u, v = (lower[axis] - origin) / delta, (upper[axis] - origin) / delta
            enter, leave = max(enter, min(u, v)), min(leave, max(u, v))
            if enter > leave:
                return False
    return True


def _surface_blocks(map_value, surface, a, b, config, height_m, cells=None):
    """Does the swept body [z, z+height] hit this surface slab?

    Real cell sets replace the enclosing box; the XY line is sampled at half a
    map cell so a thin tread cannot slip between two samples.
    """
    top = surface['z_reference']
    thickness = surface.get('thickness_m', 0.)
    if cells is None:
        cells = rep.surface_cells(surface)
    if cells is None:
        fp = surface['footprint']
        volume = ((fp['min_x'], fp['min_y'], top - thickness),
                  (fp['max_x'], fp['max_y'], top), (0., 0., 0.), 0., -1e100, 1e100)
        return _swept_hit(a, b, volume, replace(config, height_m=height_m))
    if max(a[2], b[2]) + height_m <= top - thickness + 1e-9:
        return False
    if min(a[2], b[2]) > top - 1e-9:
        return False
    resolution = map_value['resolution']
    length = math.hypot(b[0] - a[0], b[1] - a[1])
    steps = max(1, int(math.ceil(length / (resolution * 0.5))))
    padding = config.radius_m + config.clearance_m
    for k in range(steps + 1):
        x = a[0] + (b[0] - a[0]) * k / steps
        y = a[1] + (b[1] - a[1]) * k / steps
        if rep.contains_xy(surface, resolution, x, y, margin=-padding, cells=cells):
            return True
    return False


def body_collision(map_value, a, b, obstacles, config, contacts=(None, None), contact_egress=None):
    """Recheck a whole executed segment at its actual activation timestamps."""
    source, target = contacts
    allowed = set()
    for surface in map_value['surfaces']:
        for edge in surface['edges']:
            allowed.add((surface['surface_id'], edge['to']))
            if edge['bidirectional']:
                allowed.add((edge['to'], surface['surface_id']))
    transfer = source != target and (source, target) in allowed
    by_id = {surface['surface_id']: surface for surface in map_value['surfaces']}
    steppable = _steppable_surfaces(by_id, source, config.max_step_m,
                                    config.max_slope_deg, config.radius_m)
    cell_sets = {surface['surface_id']: rep.surface_cells(surface)
                 for surface in map_value['surfaces']}
    for surface in map_value['surfaces']:
        if (type(contact_egress) is contact_geometry.ContactWindow
                and contact_egress.permits(map_value, surface, a, b, config)):
            continue
        if transfer and surface['surface_id'] in (source, target):
            continue
        if (surface['surface_id'] in steppable and surface['surface_id'] != source
                and _near_boundary(surface, b, config.radius_m + config.clearance_m)):
            continue
        if source == target == surface['surface_id']:
            # 同 static_collision：面归属由关联结果决定，不再用 1e-6 重判脚下支撑面。
            # 其它 surface_id 的板仍照常做扫掠碰撞，净空判据未放宽。
            continue
        top = surface['z_reference']
        if top <= min(a[2], b[2]) + SUPPORT_TOL_S:
            continue
        if _surface_blocks(map_value, surface, a, b, config,
                           max(config.height_m, config.clearance_m),
                           cells=cell_sets.get(surface['surface_id'])):
            return 'static:' + surface['surface_id']
    # 速度相关的额外安全距离：按本段计划速度预留反应+制动距离（只增不减）。
    # 段时长无效时 _segment_speed 返回 None，dynamic_margin_extra 会退到 max_speed（fail-closed）。
    speed = _segment_speed(a, b)
    margin_extra = dynamic_margin_extra(config, speed)
    for index, obstacle in enumerate(_obstacles(obstacles)):
        if _swept_hit(a, b, obstacle, config, margin_extra):
            return 'dynamic:%d' % index
    return None
