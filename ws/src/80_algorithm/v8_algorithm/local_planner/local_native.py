"""Rolling space-time search on explicitly supported layers (R655 native fallback).

This module creates new local motion from current state and predicted obstacle
volumes; it does not time-stamp a global route. Coordinates are support/contact
coordinates, not base_link height. Limits without a robot profile describe an
experimental kinematic carrier and do not establish Lite3 capability.
"""
import heapq
import itertools
import math
import sys
from dataclasses import asdict, dataclass, replace
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'representation'))

try:
    import navigation_interfaces.validator as contract
except ModuleNotFoundError:  # 源码树未安装时回退（仅独立包）
    for _p in Path(__file__).resolve().parents:
        _cand = _p / 'navigation'/ 'navigation'/ 'interfaces'
        if _cand.is_dir():
            sys.path.insert(0, str(_cand))
            break
    import navigation_interfaces.validator as contract

try:
    import robots_capability as capability
    import trajectory_validation as checker
except ModuleNotFoundError:  # 源码树未安装时回退（仅独立包）
    _NAV = next((_p / 'navigation' for _p in Path(__file__).resolve().parents
                 if (_p / 'navigation' / 'algorithms').is_dir()), None)
    sys.path.insert(0, str(_NAV / 'robots' / 'capability'))
    sys.path.insert(0, str(_NAV / 'algorithms' / 'common' / 'trajectory_validation'))
    import robots_capability as capability
    import trajectory_validation as checker

import support_map as rep
import contact_egress as contact_geometry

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
    # ★受控转移上下文（R3-02 L2 2026-12-04 裁决第 2/3/5 条）★
    # 默认关闭：关闭时 plan() 不收任何转移上下文，行为与今天逐字一致。
    # 开启后，只允许「已提交轨迹里**声明的跨面转移段**」把转移中的起点关联成受控转移，
    # 仍不接受任意悬空位姿：位姿必须落在那条已提交线段的传输界内，z 必须严格落在
    # 源/目标两面支撑高度之间，且地图身份与执行代次必须一致。
    # 只在实验运动学载体域（robot_profile is None）生效；真机/受验证 profile 一律不收。
    transfer_context_enabled: bool = False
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

    # 受控接触投影与受控转移上下文：开关是布尔、上限 0 表示"用 max_step_m"，
    # 二者都不适用"必须为正"的通则。
    _FLAG_FIELDS = ('contact_projection_enabled', 'transfer_context_enabled')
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


def declared_transfer_edge(surfaces, source_id, target_id):
    """source→target 若是**已声明**的跨面转移边（step/slope），返回该边，否则 None。

    为什么抽出来：R3-02 D 项实测出三套语义——plan 拒中间高度、track_segment 放行、
    evaluate 又按直线放行。三处必须认同一份"合法跨面转移"的定义，否则同一条腿在
    计划、执行、评价里各说各话。本函数只判"边上有没有声明"，高差上限在
    transfer_state() 里按 max_step_m 判——执行侧的历史语义不含高差判据，不在此收紧。
    """
    source = surfaces.get(source_id)
    if source is None or target_id not in surfaces or source_id == target_id:
        return None
    edge = next((item for item in source.get('edges', ())
                 if item.get('to') == target_id), None)
    if edge is None:
        # ★双向边两侧都要认★（2026-12-04 实测）：转移边只挂在低面一侧，
        # 下行时 source 的 edges 是空的；plan 的 allowed 表本来就把 bidirectional
        # 反向也展开，判定必须用同一份口径，否则下楼永远判不出"已声明转移"。
        reverse = next((item for item in surfaces[target_id].get('edges', ())
                        if item.get('to') == source_id and item.get('bidirectional')), None)
        edge = reverse
    if edge is None or edge.get('kind') not in ('step', 'slope'):
        return None
    return edge


def _segment_parameter(a, b, point):
    """点到线段 a→b 的未裁剪参数 t 与三维垂距；退化线段按端点处理。"""
    delta = tuple(b[i] - a[i] for i in range(3))
    length2 = sum(value * value for value in delta)
    if length2 <= 1e-18:
        return 0., _distance(a, point)
    t = sum((point[i] - a[i]) * delta[i] for i in range(3)) / length2
    clamped = min(1., max(0., t))
    closest = tuple(a[i] + clamped * delta[i] for i in range(3))
    return t, _distance(closest, point)


def transfer_state(map_value, source_id, target_id, point, config,
                   segment=None, cell_sets=None, surfaces=None):
    """point 是否处在 source→target 的**受控转移**过程中（既非静态支撑也未到目标支撑）。

    三个必要条件缺一不可：
      1. source→target 是已声明 step/slope 边，高差不超过 max_step_m；
      2. point.z 严格落在两面支撑高度之间（中间高度只是过渡态，不冒充任何支撑面）；
      3. 位姿与已提交线段一致：给了 segment 就按**线段**判（垂距不超过既有传输界
         command_latency_bound_s * max_speed_mps），否则按两面格集覆盖判。
    basis 说明用了哪一支，供 status 与评价独立复核；不成立返回 None。
    """
    if surfaces is None:
        surfaces = {s['surface_id']: s for s in map_value.get('surfaces', ())
                    if s.get('traversability') == 'supported'}
    edge = declared_transfer_edge(surfaces, source_id, target_id)
    if edge is None:
        return None
    source_z = surfaces[source_id]['z_reference']
    target_z = surfaces[target_id]['z_reference']
    height = abs(target_z - source_z)
    if not math.isfinite(height) or height > config.max_step_m + 1e-9:
        # 高差超过已治理台阶能力：不是"已声明可转移"，不给受控转移。
        return None
    low, high = sorted((source_z, target_z))
    if not low - 1e-9 <= point[2] <= high + 1e-9:
        return None
    if abs(point[2] - source_z) <= config.support_tol_m or abs(point[2] - target_z) <= config.support_tol_m:
        # 已经在某一面的接触高度上，不算转移态：交给常规关联判据。
        return None
    if segment is not None:
        t, lateral = _segment_parameter(segment[0], segment[1], point)
        bound = config.command_latency_bound_s * config.max_speed_mps
        if not -1e-9 <= t <= 1. + 1e-9 or lateral > bound + 1e-12:
            return None
        return {'source': source_id, 'target': target_id, 'edge_kind': edge['kind'],
                't': min(1., max(0., t)), 'lateral_m': lateral, 'basis': 'committed_segment'}
    if cell_sets is None:
        cell_sets = {sid: rep.surface_cells(s) for sid, s in surfaces.items()}
    covered = [sid for sid in (source_id, target_id)
               if rep.contains_xy(surfaces[sid], map_value['resolution'],
                                  point[0], point[1], cells=cell_sets.get(sid))]
    if not covered:
        return None
    return {'source': source_id, 'target': target_id, 'edge_kind': edge['kind'],
            't': None, 'lateral_m': None, 'basis': 'surface_coverage'}


def transfer_candidate(result, generation):
    """执行代次绑定：结果自带的 generation 必须与当前代次一致，否则不给上下文。

    为什么单独一步：转移段是"同一次执行"里的东西，位姿撤销/新任务会推进 generation；
    拿旧代次的转移段给新代次用，等于把上一次执行的几何当成这一次的许可。
    """
    if not isinstance(result, dict):
        return None
    bound = result.get('generation')
    if bound is not None and generation is not None and bound != generation:
        return None
    return result


def transfer_context(map_value, result, pose, now, config=None):
    """从**已提交结果**里取受控转移上下文，并核验 pose 是否仍在该转移段上。

    返回 None 表示"没有可用上下文"，调用方必须照旧拒绝；返回 dict 也只是描述，
    不构成运动许可。绑定项：地图身份与版本、源面、目标面、方向、转移段端点、
    该段到点时刻、有效期与执行代次。**不延长旧轨迹有效期**：expired 只表示旧轨迹
    已到期（必须已停车），此时能否恢复由 plan() 重新验证剩余转移后再定。
    """
    config = config or Config()
    if not config.transfer_context_enabled:
        return None
    if not isinstance(result, dict) or not result.get('ok'):
        return None
    if (result.get('map_id') != map_value.get('map_id')
            or result.get('map_version') != map_value.get('map_version')):
        return None
    points = result.get('trajectory') or ()
    names = result.get('surfaces') or ()
    if len(points) < 2 or len(names) != len(points):
        return None
    if isinstance(now, bool) or not isinstance(now, (int, float)) or not math.isfinite(now):
        return None
    surfaces = {s['surface_id']: s for s in map_value.get('surfaces', ())
                if s.get('traversability') == 'supported'}
    cell_sets = {sid: rep.surface_cells(s) for sid, s in surfaces.items()}
    for index in range(len(points) - 1):
        source_id, target_id = names[index], names[index + 1]
        if source_id == target_id:
            continue
        segment = (tuple(points[index][:3]), tuple(points[index + 1][:3]))
        state = transfer_state(map_value, source_id, target_id, pose, config,
                               segment=segment, cell_sets=cell_sets, surfaces=surfaces)
        if state is None:
            continue
        source_z = surfaces[source_id]['z_reference']
        target_z = surfaces[target_id]['z_reference']
        remaining = max(0., float(points[index + 1][3]) - max(now, float(points[index][3])))
        return dict(state,
                    index=index, segment=segment,
                    direction='up' if target_z > source_z else 'down',
                    source_z=source_z, target_z=target_z,
                    z=float(pose[2]),
                    created_at=result.get('created_at'), valid_until=result.get('valid_until'),
                    expired=(now >= float(result['valid_until'])),
                    remaining_s=remaining,
                    map_id=result.get('map_id'), map_version=result.get('map_version'),
                    generation=result.get('generation'))
    return None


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


def _profile_limits(robot_profile, config):
    """Do not turn declared/prohibited Lite3 numbers into usable capability."""
    if robot_profile is None:
        return config.max_step_m, config.max_slope_deg
    capability.validated_robot(robot_profile)
    # Envelope/clearance must also be usable; checking only step/slope could
    # otherwise promote an incomplete profile while using a smaller test body.
    clearance = capability.usable(robot_profile['capability']['min_clearance_m'], 'min_clearance_m')
    capability.usable(robot_profile['brake'], 'brake.max_decel_mps2')
    footprint = robot_profile['footprint']
    radius = (footprint['radius_m'] if footprint['type'] == 'circle' else
              max(math.hypot(*p) for p in footprint['points']))
    if config.radius_m + 1e-9 < radius or config.height_m + 1e-9 < footprint['height_m']:
        raise LocalError('E_LOCAL_ENVELOPE', 'experimental envelope does not contain robot profile')
    if config.clearance_m + 1e-9 < clearance:
        raise LocalError('E_LOCAL_ENVELOPE', 'experimental clearance is below robot profile')
    return (capability.usable(robot_profile['capability']['max_step_height_m'], 'max_step_height_m'),
            capability.usable(robot_profile['capability']['max_slope_deg'], 'max_slope_deg'))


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


def track_segment(map_value, result, pose, now, obstacles, config=None, control_period_s=.05,
                  feedback_pose=None, uncertainty_m=0., previous_velocity=None, contact_egress=None):
    """Execute one accepted local segment using actual position feedback.

    The node must finish/reject this segment before searching from a new pose.
    A late command never inherits collision safety from an earlier plan clock:
    the complete remaining movement is checked again at *now*.
    """
    config = config or Config()
    pose = _xyz(pose, 'feedback pose')
    zero = {'velocity': [0., 0., 0.], 'stop': True, 'complete': False}
    if not result or not result.get('ok'):
        return dict(zero, reason='E_LOCAL_NO_TRAJECTORY')
    if result['map_id'] != map_value['map_id'] or result['map_version'] != map_value['map_version']:
        return dict(zero, reason='E_LOCAL_MAP_STALE')
    if not math.isfinite(now) or now < result['created_at'] or now >= result['valid_until']:
        return dict(zero, reason='E_LOCAL_EXPIRED')
    points = result['trajectory']
    index = 0
    if contact_egress is not None:
        if (type(contact_egress) is not contact_geometry.ContactEgress
                or not contact_egress.valid_for(map_value, result, config)):
            return dict(zero, reason='E_LOCAL_INPUT')
        index = contact_egress.index
    a, target = points[index], points[index + 1]
    duration = target[3] - a[3]
    distance = _distance(pose, target)
    planned_distance = _distance(a, target)
    contacts = tuple(result['surfaces'][index:index + 2])
    observed = pose if feedback_pose is None else _xyz(feedback_pose, 'actual feedback pose')
    previous = _xyz(previous_velocity, 'previous velocity') if previous_velocity is not None else (0., 0., 0.)
    tail = config.command_latency_bound_s * math.sqrt(sum(v * v for v in previous))
    if isinstance(uncertainty_m, bool) or not isinstance(uncertainty_m, (int, float)):
        return dict(zero, reason='E_LOCAL_INPUT')
    try:
        uncertainty_m = float(uncertainty_m)
    except OverflowError:
        return dict(zero, reason='hold')
    if not math.isfinite(uncertainty_m) or uncertainty_m < 0.:
        return dict(zero, reason='E_LOCAL_INPUT')
    travel_bound = distance + tail
    motion_bound = travel_bound + config.radius_m + config.height_m + config.clearance_m
    if not math.isfinite(travel_bound) or uncertainty_m > motion_bound:
        return dict(zero, reason='hold')
    contact_window = None
    if contact_egress is not None:
        contact_window = contact_egress.window(observed, pose, previous, uncertainty_m,
                                               _support_contains_segment)
        if contact_window is None:
            return dict(zero, reason='hold')
    # observed / predicted 都是**估计量**，用关联容差；后续碰撞/净空/制动仍走几何判据
    # R3-02 L2-A1：严格关联失败时，只允许投影到**本段已声明的支撑**（contacts）。
    # 这样"跨层过渡中机体高度位于两层之间"可继续跟踪，但不能把漂移投影到任意面。
    surfaces = {s['surface_id']: s for s in map_value.get('surfaces', ())
                if s.get('traversability') == 'supported'}
    cell_sets = {sid: rep.surface_cells(surface) for sid, surface in surfaces.items()}
    association = associate(map_value, observed, config, surfaces=surfaces, cell_sets=cell_sets)
    support = surfaces[association['surface_id']] if association['valid'] else None
    observed_projection = None
    if support is None and not association['ambiguous'] and config.contact_projection_enabled:
        declared = {sid for sid in contacts if isinstance(sid, str)}
        observed_projection = _planned_contact(map_value, observed, config, surfaces, cell_sets,
                                               restrict_to=declared)
        if observed_projection is not None:
            support = surfaces[observed_projection['surface_id']]
    # 原始反馈已落在既有 5e-6 微修正带内时，先不要用严格支撑关联把它拒掉：
    # 该带本来就是唯一允许“用原始反馈决定微速修正方向”的窗口，且下方仍会
    # 重做预测/实际碰撞检查。target_supported 保持 False，所以这只允许继续
    # 跟踪，不允许认证到段/到达，支撑阈值一字未改。
    observed_distance = _distance(observed, target)
    micro_band = observed_distance <= 5e-6 and distance <= 5e-6
    # 显式 step/slope 过渡中，反馈高度天然位于两张支撑之间，严格 z 关联必然
    # 失败；只有同时满足「本段声明的源/目标面、真实边存在、观测 XY 同时在两面、
    # z 位于两面之间」才允许继续跟踪。它不把 support 置为任一单面，
    # target_supported 仍为 False，因此绝不认证到段/到达。
    declared_transfer = False
    transfer_overshoot = False
    if support is None and contacts[0] != contacts[1]:
        source_surface = surfaces.get(contacts[0])
        target_surface = surfaces.get(contacts[1])
        if source_surface is not None and target_surface is not None:
            # 与 plan() 共用同一份"已声明转移"定义：含双向边的反向一侧。
            edge = declared_transfer_edge(surfaces, contacts[0], contacts[1])
            low, high = sorted((source_surface['z_reference'],
                                target_surface['z_reference']))
            declared_transfer = bool(
                edge is not None
                and low - 1e-9 <= observed[2] <= high + 1e-9
                and all(rep.contains_xy(item, map_value['resolution'],
                                        observed[0], observed[1],
                                        cells=cell_sets.get(item['surface_id']))
                        for item in (source_surface, target_surface)))
            # 过渡已越到目标面上方/下方、但只差一个既有传输窗内的量：允许继续
            # 跟踪并纠正回目标，不把 support 置为目标面、也不认证完成。
            # 窗口用既有 command_latency_bound_s * max_speed_mps，不新增常量。
            overshoot_band = config.max_speed_mps * config.command_latency_bound_s
            on_target = rep.contains_xy(target_surface, map_value['resolution'],
                                        observed[0], observed[1],
                                        cells=cell_sets.get(target_surface['surface_id']))
            target_z = target_surface['z_reference']
            source_z = source_surface['z_reference']
            if edge is not None and on_target and target_z > source_z:
                transfer_overshoot = target_z - 1e-9 <= observed[2] <= target_z + overshoot_band
            elif edge is not None and on_target and target_z < source_z:
                transfer_overshoot = target_z - overshoot_band <= observed[2] <= target_z + 1e-9
    # ★受控转移线（R3-02 L2 2026-12-04 裁决第 2 条）★：启用后，转移态的判定与
    # plan() 用**同一份**判据——位姿必须落在本段已提交的那条直线上（垂距不超过既有
    # 传输界），不是"在两面附近就算"。默认关闭 ⇒ 与今天逐字一致。
    transfer_line = None
    if support is None and contacts[0] != contacts[1] and config.transfer_context_enabled:
        transfer_line = transfer_state(map_value, contacts[0], contacts[1], observed, config,
                                       segment=(a, target), cell_sets=cell_sets,
                                       surfaces=surfaces)
    # ★运动中失去支撑关联必须立即停车★（2026-11-27 实测出来的洞）：
    # 原来 support 只在"段末判定是否到段"处用到，跟踪过程中它可以是 None 而车照走。
    # 实测：把反馈位姿抬 0.5 m（完全脱离支撑面）后 track_segment 仍返回 stop=False。
    # 这里在**跟踪入口**就拒绝：关联不上就没有合法的接触语义，继续发速度等于盲走。
    if support is None and not (micro_band or declared_transfer or transfer_overshoot
                                or transfer_line is not None):
        return dict(zero, reason='E_LOCAL_SUPPORT')
    # ★投影只允许用于"继续运动中"，绝不允许用来**认证到达/到段**★：
    # 过冲或错高度的位姿若靠投影被判 target_supported，等于把真实偏差说成已到支撑面。
    target_supported = (support is not None and support['surface_id'] == contacts[1]
                        and observed_projection is None)
    # 预测位姿一律严格关联：投影只处理"当前反馈"的过渡态，不外推到下一秒。
    predicted_support = _support_at(map_value, pose, config, surfaces, cell_sets,
                                    tol=config.support_assoc_tol_m)
    predicted_target_supported = predicted_support is not None and predicted_support['surface_id'] == contacts[1]
    tail_end = tuple(pose[i] + previous[i] * config.command_latency_bound_s for i in range(3))
    target_cells = rep.surface_cells(support) if target_supported else None
    tail_supported = (target_supported and predicted_target_supported
                      # observed/pose 都是估计量 ⇒ 段判定用关联容差（几何判据不动）
                      and _support_contains_segment(support, map_value['resolution'], observed, pose,
                                                    config, cells=target_cells,
                                                    tol=config.support_assoc_tol_m)
                      and _support_contains_segment(support, map_value['resolution'], pose, tail_end,
                                                    config, cells=target_cells,
                                                    tol=config.support_assoc_tol_m))
    if planned_distance <= 1e-12:
        if now >= target[3]:
            if not target_supported:
                return dict(zero, reason='E_LOCAL_SUPPORT')
            return dict(zero, reason='segment_complete' if tail_supported else 'hold',
                        hold_branch='segment_not_reached', complete=bool(tail_supported))
        collision = body_collision(map_value, (*pose, now), (*pose, target[3]), obstacles, config, contacts, contact_window)
        return dict(zero, reason='E_LOCAL_COLLISION' if collision else 'hold',
                    hold_branch='waiting_target_time')
    # A low-speed legged carrier can overshoot a short committed step.  Chasing
    # that fixed waypoint backwards causes forward/backward oscillation; once
    # the observed pose is past the waypoint along the segment, advance. A
    # declared transfer instead keeps tracking until its target support holds.
    dx, dy = target[0] - a[0], target[1] - a[1]
    horizontal = math.hypot(dx, dy)
    overshot = (horizontal > 1e-9 and
                (observed[0] - target[0]) * dx + (observed[1] - target[1]) * dy > 1e-3 * horizontal)
    if overshot and not target_supported and contacts[0] == contacts[1]:
        return dict(zero, reason='E_LOCAL_SUPPORT')
    # A zero command still has the previous command's transport tail. Keep the
    # committed segment until that entire tail stays on its target support.
    if target_supported and not tail_supported:
        # 目标面已支撑但**旧指令的在途尾段**还没落到目标面：等尾段过去再走
        return dict(zero, reason='hold', hold_branch='tail_pending')
    if target_supported and (overshot or observed_distance + tail <= 1e-6):
        return dict(zero, reason='segment_complete', complete=True)
    # The geometric segment is committed; its actual-time collision check below
    # permits feedback tracking up to the existing experimental speed cap. This
    # leaves terminal settling time inside the original trajectory validity.
    speed = config.max_speed_mps
    remaining_time = max(control_period_s, distance / speed)
    collision_config = replace(config, radius_m=config.radius_m + uncertainty_m)
    collision = body_collision(map_value, (*pose, now), (*target[:3], now + remaining_time),
                               obstacles, collision_config, contacts, contact_window)
    if collision:
        return dict(zero, reason='E_LOCAL_COLLISION', collision=collision)
    # Prediction can already be across a cell boundary while raw feedback is
    # still outside the target support. Only inside the EXISTING creep band,
    # use raw feedback for the correction direction; retain the prediction's
    # collision check above and also check the actual correction sweep.
    if not target_supported and observed_distance <= 5e-6 and distance <= 5e-6:
        collision = body_collision(map_value, (*observed, now), (*target[:3], now + remaining_time),
                                   obstacles, collision_config, contacts, contact_window)
        if collision:
            return dict(zero, reason='E_LOCAL_COLLISION', collision=collision)
        pose, distance = observed, observed_distance
    # Reserve the old command's in-flight tail and this command's own travel
    # over one control period plus the transport bound. The final creep band
    # caps the terminal speed so the tail itself stays inside the 1e-6 band.
    if distance <= 1e-15:
        return dict(zero, reason='hold' if target_supported else 'E_LOCAL_SUPPORT',
                    hold_branch='zero_distance')
    if distance <= 5e-6:
        scale = min(speed / distance, 5e-5 / distance)
        if tail_supported:
            horizon = control_period_s + config.command_latency_bound_s
            end = tuple(pose[i] + (target[i] - pose[i]) * scale * horizon for i in range(3))
            # pose/end 都是估计量 ⇒ 与上面的 observed/pose 判定同口径，用关联容差；
            # 漏传 tol 会退回 1e-6 几何容差，LIO 的毫米级 z 噪声就把每段都判成
            # creep_support hold（R2-06 实测）。碰撞/净空判据不动。
            if not _support_contains_segment(support, map_value['resolution'], pose, end,
                                             config, cells=target_cells,
                                             tol=config.support_assoc_tol_m):
                # Reuse the existing travel/tail reserve only when the normal
                # creep would leave an already acquired support. Applying it
                # outside that support would strand correction short of a cell.
                scale = min(scale, max(0., distance - tail - 5e-8) / (horizon * distance))
                end = tuple(pose[i] + (target[i] - pose[i]) * scale * horizon for i in range(3))
                if not _support_contains_segment(support, map_value['resolution'], pose, end,
                                                 config, cells=target_cells,
                                                 tol=config.support_assoc_tol_m):
                    return dict(zero, reason='hold', hold_branch='creep_support')
    else:
        horizon = control_period_s + config.command_latency_bound_s
        scale = min(speed / distance, max(0., distance - tail - 5e-8) / (horizon * distance))
    if target_supported and uncertainty_m > 0.:
        direction = tuple((target[i] - pose[i]) / distance for i in range(3))
        uncertain_end = tuple(pose[i] + previous[i] * config.command_latency_bound_s +
                              (target[i] - pose[i]) * scale * horizon +
                              direction[i] * uncertainty_m for i in range(3))
        if not _support_contains_segment(support, map_value['resolution'], pose, uncertain_end,
                                         config, cells=target_cells,
                                         tol=config.support_assoc_tol_m):
            return dict(zero, reason='hold', hold_branch='uncertainty_band')
    velocity = [(target[i] - pose[i]) * scale for i in range(3)]
    if contact_window is not None and contact_window.allow_old:
        end = tuple(pose[i] + velocity[i] * (control_period_s + config.command_latency_bound_s)
                    for i in range(3))
        if not contact_egress.outward(pose, end, uncertainty_m):
            return dict(zero, reason='hold')
    output = {'velocity': velocity, 'stop': False, 'complete': False, 'reason': 'track',
              'segment_target': list(target[:3]), 'execution_checked_at': now}
    if observed_projection is not None:
        output.update(contact_projection=observed_projection,
                      assoc_delta_m=observed_projection['assoc_delta_m'])
    if transfer_line is not None:
        # 转移态随 status 透出（basis/lateral/t），供独立评价与事后复核。
        output.update(transfer=dict(transfer_line, index=index,
                                    source=contacts[0], target=contacts[1]))
    return output


def plan(map_value, start, goal, obstacles=(), now=0.0, config=None,
         robot_profile=None, cancel=None, transfer=None):
    """Return a newly searched finite 3D trajectory or an explicit refusal.

    A trajectory has absolute timestamps, map id/version, valid_until, layer
    identities and a stationary terminal segment. A partial horizon must make
    geometric progress; a trapped robot is refused, not returned as success.

    `transfer` 是**已提交结果**（不是许可）：只有本函数能从它重新验证出受控转移
    上下文时才用，且只在实验运动学载体域生效。见 transfer_context()。
    """
    config = config or Config()
    config.validate()
    start, goal = _xyz(start, 'start'), _xyz(goal, 'goal')
    if isinstance(now, bool) or not isinstance(now, (int, float)) or not math.isfinite(now):
        raise LocalError('E_LOCAL_INPUT', 'now must be finite numeric')
    try:
        contract.validate('map', map_value, allow_obstacles=True)
        max_step, max_slope = _profile_limits(robot_profile, config)
    except (contract.ContractError, capability.CapabilityError) as error:
        raise LocalError(getattr(error, 'code', 'E_LOCAL_MAP'), str(error))
    if not isinstance(obstacles, (list, tuple)):
        raise LocalError('E_LOCAL_INPUT', 'obstacles must be a list of box predictions')
    static_boxes = list(map_value.get('obstacles') or [])
    static_moving = _obstacles(static_boxes)
    dynamic_moving = _obstacles(list(obstacles))
    moving = static_moving + dynamic_moving
    static_index = _ObstacleIndex(static_moving) if static_moving else None

    def hit(a, b):
        if static_index is not None and any(
                _swept_hit(a, b, obstacle, config)
                for obstacle in static_index.query(
                    a, b, config.radius_m + config.clearance_m)):
            return True
        return any(_swept_hit(a, b, obstacle, config) for obstacle in dynamic_moving)
    surfaces = {s['surface_id']: s for s in map_value['surfaces']
                if s['traversability'] == 'supported'}
    required_ceiling = max(config.height_m, config.clearance_m)

    # A goal inside an inflated static obstacle can only be approached by
    # partial progress and then refused at close range; refuse it first.
    # Moving obstacles are left to the time-aware search, since a goal covered
    # now may clear before arrival.
    for lo, hi, velocity, epoch, active_from, active_until in moving:
        if any(abs(v) > 0 for v in velocity) or not active_from <= now <= active_until:
            continue
        shift = [velocity[i] * (now - epoch) for i in range(3)]
        lower = [lo[0] + shift[0] - config.radius_m - config.clearance_m,
                 lo[1] + shift[1] - config.radius_m - config.clearance_m,
                 lo[2] + shift[2] - config.height_m]
        upper = [hi[0] + shift[0] + config.radius_m + config.clearance_m,
                 hi[1] + shift[1] + config.radius_m + config.clearance_m,
                 hi[2] + shift[2]]
        if all(lower[i] - 1e-9 <= goal[i] <= upper[i] + 1e-9 for i in range(3)):
            raise LocalError('E_LOCAL_NO_ROUTE', 'goal lies inside an inflated obstacle volume')

    map_resolution = map_value['resolution']
    cell_sets = {sid: rep.surface_cells(surface) for sid, surface in surfaces.items()}

    def inside(surface, point, margin=0.0):
        return rep.contains_xy(surface, map_resolution, point[0], point[1],
                               margin, cells=cell_sets.get(surface['surface_id']))

    def safe_ceiling(point, current_sid=None):
        padding = config.radius_m + config.clearance_m
        steppable = (_steppable_surfaces(surfaces, current_sid, max_step, max_slope, config.radius_m)
                     if current_sid is not None else set())
        tol = config.support_tol_m
        # ★"我站在哪张面上"由**关联结果**决定，不再用 support_tol_m 重判★（2026-11-29 实测）：
        # 原来这里要求 |point.z - z_ref| <= 1e-6 才算"当前面"，而实测起点 z=-0.00076，
        # 于是**地面自己被当成头顶的天花板**（z_ref - thickness - z < required_ceiling 成立），
        # 报 E_LOCAL_CLEARANCE: start is below a low ceiling。
        # 面归属已由 associate() 用 support_assoc_tol_m 判定过，这里再按几何容差重判属重复判定，
        # 且容差口径不一致。只认 surface_id 身份；其它面的净空判据**一字未改**。
        return not any(not (s['surface_id'] == current_sid)
                       and not (s['surface_id'] in steppable and _near_boundary(s, point, padding))
                       and inside(s, point, margin=-padding)
                       and point[2] + tol < s['z_reference']
                       and s['z_reference'] - s.get('thickness_m', 0.) - point[2] < required_ceiling
                       for s in map_value['surfaces'])

    # ★受控转移上下文（R3-02 L2 2026-12-04 裁决）★：只在实验运动学载体域、
    # 且配置显式开启时，才允许拿**已提交结果**重新验证"起点还在那条转移段上"。
    # 验证不过就是 None ⇒ resolve() 照旧按严格关联拒绝，不放宽任何容差。
    transfer_info = None
    if transfer is not None and config.transfer_context_enabled and robot_profile is None:
        transfer_info = transfer_context(map_value, transfer, start, now, config)

    def resolve(point, label):
        # ★起点是**估计位姿**，用 support_assoc_tol_m 关联；目标是标称路径点，仍用几何容差
        #   support_tol_m★（2026-11-27 裁决：两类容差分离，几何/碰撞/净空判据一律不动）。
        tol = config.support_assoc_tol_m if label == 'start' else config.support_tol_m
        info = associate(map_value, point, config, tol=tol, surfaces=surfaces, cell_sets=cell_sets)
        chosen = surfaces[info['surface_id']] if info['valid'] else None
        projection = None
        if chosen is None and label == 'start' and not info['ambiguous']:
            # R3-02 L2-A1：受控投影（默认关闭）。只把**规划接触点**投到合法支撑，
            # 估计位姿不覆盖；窗口=已治理 max_step_m；歧义/未知/超窗一律拒绝。
            projection = _planned_contact(map_value, point, config, surfaces, cell_sets)
            if projection is not None:
                chosen = surfaces[projection['surface_id']]
        if chosen is None and label == 'start' and transfer_info is not None:
            # 受控转移：起点在已提交转移段上。接触归属仍是**源面**（未到目标支撑），
            # 中间高度按转移态记录，不写成任何一面的支撑高度。
            chosen = surfaces[transfer_info['source']]
            info.update(valid=True, surface_id=transfer_info['source'],
                        z_reference=chosen['z_reference'],
                        residual_z=point[2] - chosen['z_reference'],
                        assoc_delta_m=point[2] - chosen['z_reference'],
                        transfer=True, transfer_context=transfer_info)
        if chosen is None:
            raise LocalError('E_LOCAL_SUPPORT',
                             '%s requires a matching z support | z=%s z_tol=%.6g 候选=%d 歧义=%s 地图=%s'
                             % (label, round(point[2], 4), tol,
                                len(info['candidates']), info['ambiguous'], info['map_version']))
        if not safe_ceiling(point, chosen['surface_id']):
            raise LocalError('E_LOCAL_CLEARANCE', label + ' is below a low ceiling')
        if projection is not None:
            info.update(valid=True, surface_id=projection['surface_id'],
                        z_reference=projection['z_reference'],
                        residual_z=projection['assoc_delta_m'],
                        assoc_delta_m=projection['assoc_delta_m'],
                        projected=True, contact_projection=projection)
        return chosen['surface_id'], info

    first_sid, start_assoc = resolve(start, 'start')
    goal_sid, goal_assoc = resolve(goal, 'goal')
    # ★轨迹从**规划接触点**起步，不是原始估计位姿★（2026-11-29 实测）：
    # 实测 start z=-0.00076 时会报 E_LOCAL_CHECKER —— checker 的 z_tol 是几何容差 1e-6，
    # 而轨迹首点直接沿用原始 start 的 z，差 0.76 mm 就判"不在支撑面上"。
    # 起点已由 associate() 关联到 first_sid，其 z_reference 就是允许的接触高度；
    # 只把 z 投影到该平面（xy 不动），原始估计位姿仍原样保存在 estimated_pose。
    # 投影量受 support_assoc_tol_m 约束（默认 1e-6，M2 验收 0.01），不是任意平移。
    estimated_pose = start
    # ★只把**轨迹首点**投到关联平面，不动 search start★（2026-11-29 实测两轮）：
    # 改 start 会把 dock 的垂直修正抹掉（11 项 execution 测试失败，已回退）；
    # 而 checker 的 z_tol 是几何容差 1e-6，首点沿用原始 z（实测 -0.00076）会判"不在支撑面"。
    # 折中：搜索仍从真实位姿出发（保留 z 修正能力），只是在输出轨迹时把首点 z 归到
    # first_sid 的 z_reference（xy 不动、投影量受 support_assoc_tol_m 约束）。

    allowed = {}
    for sid, surface in surfaces.items():
        for edge in surface['edges']:
            if edge['to'] in surfaces:
                allowed[sid, edge['to']] = edge
                if edge['bidirectional']:
                    allowed[edge['to'], sid] = edge
    # Explicit topological impossibility is distinguished from a blocked horizon.
    reachable = {first_sid}
    while True:
        expanded = reachable | {b for a, b in allowed if a in reachable}
        if expanded == reachable:
            break
        reachable = expanded
    if goal_sid not in reachable:
        raise LocalError('E_LOCAL_NO_ROUTE', 'goal support is unreachable by directed edges')

    first = (first_sid, 0, 0)
    last = (goal_sid, 'goal', 'goal')
    # Anchor the lattice to the map frame: a pose-anchored lattice can strand a
    # replan between two feasible transfer points of a narrow step.
    grid_x = map_value['origin'][0] + round(
        (start[0] - map_value['origin'][0]) / config.resolution) * config.resolution
    grid_y = map_value['origin'][1] + round(
        (start[1] - map_value['origin'][1]) / config.resolution) * config.resolution
    reach_cells = int(math.ceil(config.max_speed_mps * config.tick_s / config.resolution))
    offsets = [(dx, dy) for dx in range(-reach_cells, reach_cells + 1)
               for dy in range(-reach_cells, reach_cells + 1)]

    def static_collision(a, b, source, target):
        # Explicit support-edge transfers are authorized contact transitions,
        # not a permission to cross any unrelated slab. Same-surface motion
        # must clear every overlying slab along the complete swept body, except
        # the next tread of a declared step/slope edge (the stair approach).
        contact_transfer = source != target and (source, target) in allowed
        steppable = _steppable_surfaces(surfaces, source, max_step, max_slope,
                                        config.radius_m)
        for surface in map_value['surfaces']:
            if contact_transfer and surface['surface_id'] in (source, target):
                continue
            if surface['surface_id'] == source == target:
                # ★脚下支撑面不是障碍物★（2026-11-29 实测）：面归属由 associate() 用
                # support_assoc_tol_m 判定，这里再用 1e-6 几何容差重判"面是否在我脚下"，
                # 0.1 mm 估计噪声就会让 m0 被当成头顶板 ⇒ A* 全候选被拒 E_LOCAL_NO_ROUTE。
                # 与 safe_ceiling 的修复同构：只认 surface_id；其它面的净空/碰撞判据不动。
                continue
            if (surface['surface_id'] in steppable and surface['surface_id'] != source
                    and _near_boundary(surface, b, required_ceiling)):
                continue
            top = surface['z_reference']
            if top <= min(a[2], b[2]) + SUPPORT_TOL_S:
                continue
            if _surface_blocks(map_value, surface, a, b, config, required_ceiling,
                               cells=cell_sets.get(surface['surface_id'])):
                return True
        return False

    def xyz(node):
        if node == first:
            return start
        if node == last:
            return goal
        return (grid_x + node[1] * config.resolution,
                grid_y + node[2] * config.resolution, surfaces[node[0]]['z_reference'])

    def neighbors(node):
        if node == last:
            return [last]
        sid, ix, iy = node
        candidates = [(sid, ix + dx, iy + dy) for dx, dy in offsets]
        for source, target in sorted(allowed):
            if source == sid:
                candidates.extend((target, ix + dx, iy + dy) for dx, dy in offsets)
        if goal_sid == sid or (sid, goal_sid) in allowed:
            candidates.append(last)
        point = xyz(node)
        accepted = []
        for other in candidates:
            dest = xyz(other)
            dist = _distance(point, dest)
            if dist > config.max_speed_mps * config.tick_s + 1e-9:
                continue
            if not inside(surfaces[other[0]], dest, margin=config.radius_m) or not safe_ceiling(dest, other[0]):
                continue
            if other[0] != sid:
                edge = allowed[sid, other[0]]
                dz, dxy = abs(dest[2] - point[2]), math.hypot(dest[0] - point[0], dest[1] - point[1])
                if edge['kind'] == 'step' and dz > min(max_step, edge['max_step_height_m']) + 1e-9:
                    continue
                if edge['kind'] == 'slope' and (dxy <= 1e-9 or math.degrees(math.atan2(dz, dxy))
                                                > min(max_slope, edge['max_slope_deg']) + 1e-9):
                    continue
            accepted.append(other)
        return accepted

    ticks = int(math.floor(config.horizon_s / config.tick_s)) - 1
    serial = itertools.count()
    initial = (first, 0)
    frontier = [(_distance(start, goal) / config.max_speed_mps, next(serial), initial)]
    parents, costs = {}, {initial: 0.0}
    expansions, terminal, best = 0, None, None
    best_score = float('inf')
    start_distance = _distance(start, goal)
    while frontier:
        if cancel is not None and cancel():
            raise LocalError('E_LOCAL_CANCELLED', 'cancelled before candidate acceptance')
        _priority, _sequence, state = heapq.heappop(frontier)
        node, tick = state
        expansions += 1
        if expansions > config.max_expansions:
            raise LocalError('E_LOCAL_BUDGET', 'space-time expansion budget exhausted')
        point, stamp = xyz(node), now + tick * config.tick_s
        hold = (*point, stamp + config.tick_s)
        can_hold = not hit((*point, stamp), hold)
        remaining = _distance(point, goal)
        if can_hold and remaining <= config.goal_tolerance_m:
            terminal = state
            break
        if tick == ticks:
            # Progress must be real in xyz, not just a sequence of waits.
            score = remaining + 0.01 * costs[state]
            if can_hold and remaining < start_distance - 0.5 * config.resolution and score < best_score:
                best, best_score = state, score
            continue
        for other in neighbors(node):
            nxt = (other, tick + 1)
            dest = xyz(other)
            a, b = (*point, stamp), (*dest, stamp + config.tick_s)
            if static_collision(a, b, node[0], other[0]) or hit(a, b):
                continue
            ng = costs[state] + config.tick_s + 0.05 * _distance(point, dest)
            if ng >= costs.get(nxt, float('inf')) - 1e-12:
                continue
            costs[nxt], parents[nxt] = ng, state
            priority = ng + _distance(dest, goal) / config.max_speed_mps
            heapq.heappush(frontier, (priority, next(serial), nxt))
    terminal = terminal or best
    if terminal is None:
        raise LocalError('E_LOCAL_NO_ROUTE', 'no collision-free, supported progress within horizon')
    chain = []
    cursor = terminal
    while cursor is not None:
        chain.append(cursor)
        cursor = parents.get(cursor)
    chain.reverse()
    points = [(*xyz(node), now + tick * config.tick_s) for node, tick in chain]
    # If the local horizon cannot reach the goal and a static obstacle blocks
    # the direct goal line, stop now instead of driving up to the obstacle and
    # refusing at centimetre range.  A detour that actually reaches the goal is
    # unaffected; moving obstacles remain the time-aware search's job.
    if _distance(points[-1], goal) > config.goal_tolerance_m:
        last = points[-1]
        for lo, hi, velocity, epoch, active_from, active_until in moving:
            if any(abs(v) > 0 for v in velocity) or not active_from <= now <= active_until:
                continue
            if not _swept_hit((*start, now), (*goal, now + 1.),
                              (lo, hi, velocity, epoch, active_from, active_until), config):
                continue
            # Project the blocker onto the goal-line axis and its lateral
            # perpendicular; only a plan still inside the blocker's lateral
            # span and short of its front is a head-on refusal.
            dx, dy = goal[0] - start[0], goal[1] - start[1]
            if abs(dy) >= abs(dx):
                lateral, forward = 0, 1
            else:
                lateral, forward = 1, 0
            pad_x = config.radius_m + config.clearance_m
            inside_lateral = (lo[lateral] - pad_x - 1e-9 <= last[lateral]
                              <= hi[lateral] + pad_x + 1e-9)
            if goal[forward] >= start[forward]:
                before_front = last[forward] < hi[forward] + pad_x
            else:
                before_front = last[forward] > lo[forward] - pad_x
            if inside_lateral and before_front:
                raise LocalError('E_LOCAL_NO_ROUTE',
                                 'static obstacle blocks the direct goal line')
    # A terminal hold makes stale command cutoff explicit and permits decel
    # checking. Keep it just inside the horizon: a full tick can exceed the
    # checker's time budget through floating-point roundoff at some start times.
    hold_s = max(1e-6, min(config.tick_s, config.horizon_s - (points[-1][3] - now)) - 1e-6)
    points.append((*points[-1][:3], points[-1][3] + hold_s))
    # ★校验用首点 z 投影（R2-06 补齐；输出轨迹仍保留原始估计位姿）★
    # xyz(first) 返回原始估计位姿；严格几何容差 1e-6 下 0.15 mm 的 LIO z 噪声
    # 会让首点被判 E_TRAJ_UNSUPPORTED。resolve() 已用 support_assoc_tol_m 关联过面，
    # 这里只给 checker 的首点 z 投影到该面的 z_reference：xy 不动、搜索起点不动、
    # 输出轨迹/estimated_pose 仍保留原始值（终端 roundoff 测试钉住这一点）。
    # 不能用放宽 checker z_tol 的办法替代：那会把脚下地面当成 0 净空顶棚，
    # 且会让"低屋顶必须拒绝"的负控失去判据。
    first_z = surfaces[first_sid]['z_reference']
    # 首点容差：严格关联时用 support_assoc_tol_m；经**受控投影**成立时，
    # 只允许到实际投影量为止（不是把关联容差放宽到整条轨迹）。
    first_tol = config.support_assoc_tol_m
    if start_assoc.get('projected'):
        first_tol = max(first_tol, abs(float(start_assoc.get('assoc_delta_m') or 0.)))
    transfer_head = bool(start_assoc.get('transfer'))
    if transfer_head:
        # 受控转移：首点是**转移态**，其高度只允许落在该转移两面的高度带内
        # （transfer_context 已保证 low<=z<=high），不是把关联容差放宽成任意值。
        first_tol = max(first_tol, abs(float(transfer_info['target_z'])
                                       - float(transfer_info['source_z'])))
    if not transfer_head and abs(points[0][2] - first_z) > first_tol + 1e-12:
        raise LocalError('E_LOCAL_SUPPORT',
                         'first point z deviates beyond support association tolerance')
    check_points = list(points)
    dropped_s = 0.
    if transfer_head and len(check_points) >= 3:
        # ★转移态首点不能按"静态支撑点"校验★（2026-12-04 实测）：中途位姿的 XY
        # 可能已离开源面内缩边界，投到源面高度反而判悬空。它的合法性由受控转移
        # 上下文（地图身份/边/高度带/已提交线段）保证，checker 从第一段末端起核。
        # 时间预算按被丢弃的头部时长扣减，不因跳过首点而放松。
        dropped_s = float(check_points[1][3]) - float(check_points[0][3])
        check_points = check_points[1:]
    else:
        # 单点轨迹（目标在容忍内）会把起点复制成 hold 点；它们与首点同 xy，
        # 必须同口径投影，否则 index=1 的复制点仍带原始 z 被判无支撑。
        same_start = [(i, p) for i, p in enumerate(check_points)
                      if abs(p[0] - points[0][0]) <= 1e-9 and abs(p[1] - points[0][1]) <= 1e-9]
        for index, _ in same_start:
            check_points[index] = (points[index][0], points[index][1], first_z, points[index][3])
    layers = [state[0][0] for state in chain] + [chain[-1][0][0]]
    try:
        verdict = checker.check(map_value, check_points, z_tol=config.support_tol_m,
                                min_clearance=required_ceiling,
                                max_step=config.max_speed_mps * config.tick_s + 1e-9,
                                time_budget=config.horizon_s - dropped_s, expected_map_version=map_value['map_version'],
                                max_step_height=config.max_step_m,
                                robot_radius=config.radius_m, robot_height=config.height_m)
    except checker.CheckerError as error:
        raise LocalError('E_LOCAL_CHECKER', str(error))
    if not verdict['ok']:
        # ★首点是**估计位姿**，其 z 误差属估计噪声，不是轨迹几何错误★（2026-11-29 实测）：
        # 实测首点 z 比支撑面低 0.76mm，严格容差 1e-6 直接判整段不可用。
        # 但**不能**把首点归一到平面（会抹掉 dock 的垂直修正，execution 测试因此变红），
        # 也不能全局放宽 checker。折中：只有当**所有**违规都是首点的"不支持"时，
        # 才用 support_assoc_tol_m 复跑一次；其余任何违规一律照旧拒绝。
        violations = tuple(verdict.get('violations') or ())
        first_only = bool(violations) and all(
            (len(v) >= 2 and v[0] == 'E_TRAJ_UNSUPPORTED' and v[1] == 0) for v in violations)
        if first_only and config.support_assoc_tol_m > config.support_tol_m:
            relaxed = checker.check(map_value, check_points,
                                    z_tol=config.support_assoc_tol_m,
                                    min_clearance=required_ceiling,
                                    max_step=config.max_speed_mps * config.tick_s + 1e-9,
                                    time_budget=config.horizon_s - dropped_s,
                                    expected_map_version=map_value['map_version'],
                                    max_step_height=config.max_step_m,
                                    robot_radius=config.radius_m, robot_height=config.height_m)
            if relaxed['ok']:
                verdict = relaxed
                verdict['first_point_assoc_tol'] = config.support_assoc_tol_m
        if not verdict['ok']:
            raise LocalError('E_LOCAL_CHECKER', repr(verdict['violations']))
    if robot_profile is not None:
        try:
            violations = checker.check_kinematics(points, robot_profile)
        except capability.CapabilityError as error:
            raise LocalError(error.code, str(error))
        if violations:
            raise LocalError('E_LOCAL_KINEMATICS', repr(violations))
    # ★契约分层（2026-11-27）★：把"估计位姿 / 关联结果 / 规划接触点 / 不确定度 / 轨迹"
    # 分开表达。接触点只用于规划层与日志，**不覆盖** estimated_pose；
    # 轨迹、碰撞、净空、制动仍按原几何判据计算，未因关联而放宽。
    start_valid = bool(start_assoc.get('valid'))
    if start_assoc.get('transfer'):
        # ★转移态不伪造接触高度★（L2 裁决第 2 条）：中间高度就是实际高度，
        # 不投到源面；来源字段写 controlled_transfer，供 status 与评价独立复核。
        contact_z = start[2]
        contact_source = 'controlled_transfer'
    else:
        contact_z = start_assoc.get('z_reference', start[2]) if start_valid else start[2]
        contact_source = 'support_association' if start_valid else 'estimated_pose'
    contact_pose = (start[0], start[1], contact_z)
    first_pt = points[0][:3] if points else None
    return {'ok': True, 'reason': 'arrived' if _distance(points[-1], goal) <= config.goal_tolerance_m else 'horizon',
            'estimated_pose': estimated_pose,
            'support_association': {'start': start_assoc, 'goal': goal_assoc},
            'transfer_context': transfer_info,
            'contact_pose': {'xyz': contact_pose,
                             'z_reference': start_assoc.get('z_reference') if start_valid else None,
                             'surface_id': start_assoc.get('surface_id') if start_valid else None,
                             'source': contact_source},
            'pose_uncertainty': {'support_assoc_tol_m': config.support_assoc_tol_m,
                                 'support_tol_m': config.support_tol_m},
            'trajectory_first_matches_contact': bool(
                first_pt is not None
                and abs(first_pt[0] - contact_pose[0]) <= 1e-9
                and abs(first_pt[1] - contact_pose[1]) <= 1e-9
                and abs(first_pt[2] - contact_pose[2]) <= 1e-6),
            'trajectory': points, 'surfaces': layers, 'map_id': map_value['map_id'],
            'map_version': map_value['map_version'], 'created_at': float(now),
            'valid_until': float(now) + min(config.validity_s, points[-1][3] - now),
            'expansions': expansions, 'checker': verdict, 'config': asdict(config),
            'capability_domain': 'validated_robot_profile' if robot_profile else 'experimental_kinematic_carrier'}


def command(result, now, map_id, map_version, localization_ok=True):
    """Fail-closed 3D velocity; validity/map/localization are checked every tick."""
    zero = {'velocity': [0.0, 0.0, 0.0], 'stop': True}
    if not localization_ok:
        return dict(zero, reason='E_LOCAL_LOCALIZATION')
    if not result or not result.get('ok'):
        return dict(zero, reason='E_LOCAL_NO_TRAJECTORY')
    if result['map_id'] != map_id or result['map_version'] != map_version:
        return dict(zero, reason='E_LOCAL_MAP_STALE')
    if not math.isfinite(now) or now < result['created_at'] or now >= result['valid_until']:
        return dict(zero, reason='E_LOCAL_EXPIRED')
    points = result['trajectory']
    for a, b in zip(points, points[1:]):
        if a[3] <= now < b[3]:
            velocity = [(b[i] - a[i]) / (b[3] - a[3]) for i in range(3)]
            return {'velocity': velocity, 'stop': all(abs(v) < 1e-12 for v in velocity),
                    'reason': 'hold' if all(abs(v) < 1e-12 for v in velocity) else 'track'}
    return dict(zero, reason='E_LOCAL_EXPIRED')
