#!/usr/bin/env python3
"""FAR 全局后端适配器：语义地形云、两点/带前视的步态路径、取消写者。

分层理由：本模块的参考流逻辑独立于 ROS，ROS 依赖留在 `main()` 里。
这样七条判据（路径帧数、z 不被压平、h 归类、缺输入只出状态、取消后仍 halted、
前视补点、远航点不补点）能在宿主上离线跑——不需要 roscore，也不需要 overlay 已经编译过。

接口契约（现读上游 `far_planner.cpp:15-30` 与 `config/default.yaml`）：

| 方向 | 话题 | 类型 | 本模块的角色 |
|---|---|---|---|
| 订 | `/scan_cloud` | `PointCloud2` | 直通转发（碰撞检查用原始扫描） |
| 订 | `/goal_point` | `PointStamped` | 由 `/nav/global/goal` 降维产生 |
| 订 | `/way_point` | `PointStamped` | FAR 的 3D 航点，本模块把它变成 Path |
| 订 | `/far_reach_goal_status` | `Bool` | FAR 自报到达（只作旁证读数，不转给 BT） |
| 发 | `/terrain_cloud` | `PointCloud2` | `intensity` ＝ 离地高 h |
| 发 | `/global_path` | `Path` | **两点** `[当前位姿, 航点]`，给 `path_goal` 与 BT |
| 发 | `/nav/gait_guard/path` | `Path` | 两点或**三点**（近距补前视点），只给 `gait_guard` |
| 发 | `/nav/bt/arrived` | `Bool` | 到达判据（`latched`）：`\|pose−goal\|_3d ≤ hypot(0.25, 0.30)` |

★ 两条路径话题必须分开 ★ `path_goal_node.py` 取 `poses[-1]` 当局部目标。
步态用的延长点若混进 `/global_path`，局部目标会被推到航点之外——车会越过 FAR 给的
安全落点继续走。延长点只属于步态规划器，不属于目标语义。

★ 不要复用上游 `far_planner.launch`：它连带起 `rviz` 与 `graph_decoder`，两者都不在最小包集里。
"""
import copy
import json
import math
import os
import sys
import time

try:
    import route_contract
except ModuleNotFoundError:
    # FAR 已独立成包：Route/WaypointStream 契约仍由 Support 组件提供。
    _HERE = os.path.dirname(os.path.abspath(__file__))
    _CANDS = [os.path.join(os.path.dirname(_HERE), 'support'),
              os.path.join(_HERE, os.pardir, 'global_planning')]
    try:
        import rospkg
        _PKG = rospkg.RosPack().get_path('global_planning')
        _CANDS += [_PKG, os.path.join(_PKG, os.pardir, os.pardir, 'lib',
                                      'global_planning')]
    except Exception:
        pass
    for _cand in _CANDS:
        _cand = os.path.abspath(_cand)
        if os.path.isdir(_cand) and _cand not in sys.path:
            sys.path.append(_cand)
    import route_contract

FREE_Z_M = 0.2          # 与上游 `Util/terrain_free_Z: 0.2` 同值；h < 此值算地面
GROUND_CELL_M = 0.2     # 地面栅格边长（米）
LOOKAHEAD_M = 1.5       # 步态路径最小前视距离（米）
LOOKAHEAD_MARGIN_M = 0.3   # 延长段在 lookahead 之外多留的余量（米）：总长 = lookahead + 此值
CANCEL_SEQ_BASE = 900000000   # 取消序号起点：避开 BT 的 cancel_seq（从 1 起递增）
# ★航点"同一个"的量化步长★：FAR 每次事件都会吐一条新 `/way_point`，点位在厘米级抖动。
# 小于这个步长的位移不算"有效航点变化"，不得推进 path_revision（否则等于每帧新任务）。
WAYPOINT_QUANTUM_M = 0.05
# ★mission 切换后的保护窗★：窗口内到达的航点视为"上一目标在途残留"，不打上新 mission 标号。
STALE_WAYPOINT_GUARD_S = 0.30
# 换目标后"按几何判是不是上一轮航点"的保护期（秒）：FAR 重新收敛需要几秒，
# 这期间只接受"明确朝新目标去"的航点。
STALE_GOAL_GUARD_S = 5.0
# "几乎落在上一目标上"的半径（米）：几何判据只在这个范围内生效，避免误杀绕行
STALE_GOAL_NEAR_M = 0.75
# 结果与请求的时间比较容差（秒）：同一帧内 FAR 可能先发 path 再被我们读到
PATH_ASSOC_SLACK_S = 0.05
# 结果生产时间与适配器接收时钟的容差（秒）：FAR(C++) 与适配器(Python)各自缓存
# /clock，同一结果可能带几十毫秒的正偏差；只容忍小幅偏差，不改变时钟回滚判据。
RESULT_CLOCK_SKEW_S = 0.05
# 结果从生产到被处理的最大允许时延（秒）：超过即视为过期（由生产时间算，不看接收时间）
RESULT_MAX_AGE_S = 1.0
ARRIVAL_R_XY_M = 0.25      # 到达判据的水平半径（米）：与 BT 树 WaitArrival 的 distance 同值
ARRIVAL_Z_TOL_M = 0.30     # 到达判据的竖向容差（米）：与 support_map 的 z_tol 同量级

ACK_OUTCOMES = ('cancelled', 'ack_fail', 'unacked')


def _xyz(value):
    """从 PoseStamped 样对象或 `(x, y, z)` 取三元组。

    鸭子类型：只读 `.pose.position` 的 x/y/z，不 import 任何 ROS 消息包，
    所以离线测试可以喂字段形状相同的替身，生产侧喂真消息也照样成立。
    """
    pos = getattr(getattr(value, 'pose', value), 'position', value)
    if hasattr(pos, 'x'):
        return float(pos.x), float(pos.y), float(pos.z)
    seq = tuple(float(v) for v in pos)
    if len(seq) != 3:
        raise ValueError('point must have 3 components')
    return seq


def apply_transform(points, translation, rotation):
    """把点从源 frame 转到目标 frame：先按四元数旋转，再平移。

    `translation` 是 `(tx, ty, tz)`，`rotation` 是 `(qx, qy, qz, qw)`（未归一化也接受）。

    为什么自己算而不用 `tf2_sensor_msgs.do_transform_cloud`：
    那个包（`ros-noetic-tf2-sensor-msgs`）在本镜像里没装，而它做的也只是这件事。
    自己算顺带把「转帧」变成可离线测的纯函数——纯平移近似在 1 m 外就会带来 >0.2 m 的
    h 误差，这条判据值得有测试盯着。
    """
    qx, qy, qz, qw = (float(v) for v in rotation)
    norm = math.sqrt(qx * qx + qy * qy + qz * qz + qw * qw)
    if norm <= 1e-12:
        qx = qy = qz = 0.0
        qw = 1.0
    else:
        qx, qy, qz, qw = qx / norm, qy / norm, qz / norm, qw / norm
    tx, ty, tz = (float(v) for v in translation)
    # 常用项展开，避免每个点算一次矩阵
    xx, yy, zz = qx * qx, qy * qy, qz * qz
    xy, xz, yz = qx * qy, qx * qz, qy * qz
    wx, wy, wz = qw * qx, qw * qy, qw * qz
    out = []
    for x, y, z in points:
        out.append((
            (1. - 2. * (yy + zz)) * x + 2. * (xy - wz) * y + 2. * (xz + wy) * z + tx,
            2. * (xy + wz) * x + (1. - 2. * (xx + zz)) * y + 2. * (yz - wx) * z + ty,
            2. * (xz - wy) * x + 2. * (yz + wx) * y + (1. - 2. * (xx + yy)) * z + tz,
        ))
    return out


def ground_z_by_cell(points, cell_m=GROUND_CELL_M):
    """每 `cell_m` 栅格取最小 z 当地面，返回 `{(ix, iy): z}`。

    取最小值的理由：同一格里最高的点是障碍物，最低的才是地面。
    """
    cells = {}
    for point in points:
        x, y, z = _xyz(point)
        key = (int(math.floor(x / cell_m)), int(math.floor(y / cell_m)))
        if key not in cells or z < cells[key]:
            cells[key] = z
    return cells


def terrain_cloud(points, h=None, cell_m=GROUND_CELL_M, flatten=True):
    """把 `map` 系点做成 FAR 要的语义地形，每点返回 `(x, y, z_out, height)`。

    `h=None`：按每格最小 z 估地面（真实路径——地面有起伏，逐格抬升）。
    `h` 给定：地面高度已知（单平面输入，如仿真平地或已平整好的一层），直接减。

    `flatten=True`：`z_out` 取该格地面高度，点被压到地面上（CMU terrain_map 的形态）。
    `flatten=False`：`z_out` 保留点的真实高度，障碍物保留自身高程。

    两种形态的 `height` 完全相同，差别只在 FAR 的地图栅格把点记在哪个高度层。
    """
    items = [_xyz(p) for p in points]
    if h is None:
        cells = ground_z_by_cell(items, cell_m)
        out = []
        for x, y, z in items:
            key = (int(math.floor(x / cell_m)), int(math.floor(y / cell_m)))
            ground = cells[key]
            out.append((x, y, ground if flatten else z, z - ground))
        return out
    ground = float(h)
    return [(x, y, ground if flatten else z, z - ground) for x, y, z in items]


def classify(height):
    """离地高归 `free` / `obs`：判据是 `height < FREE_Z_M`（严格小于）。

    与上游对 `terrain_free_Z` 的用法一致——正好 0.2 m 的台阶算障碍，不算地面。
    """
    return 'free' if float(height) < FREE_Z_M else 'obs'


def two_point_path(pose, waypoint):
    """两点 Path：首点取当前位姿、末点取 FAR 航点，**z 原样带过，绝不压平**。

    压平 z 的后果不是「不好看」：局部规划器会拿到一个和真实目标差几米的落点，
    多层场景里直接变成撞楼板或撞层间平台。
    """
    return [_xyz(pose), _xyz(waypoint)]


def gait_path(pose, waypoint, lookahead_m=LOOKAHEAD_M, margin_m=LOOKAHEAD_MARGIN_M):
    """两点，必要时补第三点，让步态前瞻扫得到 `lookahead_m` 以外的一小段。

    `_xyz(waypoint) - _xyz(pose)` 的水平距 `d >= lookahead_m + margin_m`：两点就够
    （扫描本来就到不了航点，补了也是浪费）。
    `d < lookahead_m + margin_m`：沿同方向补一点，使折线总长恰为 `lookahead_m + margin_m`。
    只补一次、不外推递归；补点只在原方向上延长——不改变航向，不引入横向偏移。

    ★ 为什么总长是固定值而不是 `d + lookahead_m` ★ `stair_ahead` 按
    `travelled > lookahead_m` 截断扫描，缺的从来不是「航点那 0.3 m」，而是
    「航点之外还要再走一段才能凑够 lookahead」。总长固定成 `lookahead_m + margin_m`，
    扫描距离就与航点远近无关；写成 `d + lookahead_m` 会让近航点白补一大截、
    远航点又白补一截，两头都不省。

    ★ 这个点只许发给步态规划器 ★ 送进 `/global_path` 时 `pos_goal` 取 `poses[-1]`，
    局部目标会被推到航点之外。
    """
    start, goal = _xyz(pose), _xyz(waypoint)
    dx, dy, dz = goal[0] - start[0], goal[1] - start[1], goal[2] - start[2]
    dist = math.sqrt(dx * dx + dy * dy + dz * dz)
    reach = float(lookahead_m) + float(margin_m)
    if dist <= 1e-9 or dist >= reach:
        return [start, goal]
    scale = reach / dist
    return [start, goal,
            (start[0] + dx * scale, start[1] + dy * scale, start[2] + dz * scale)]


def arrival_radius(r_xy=ARRIVAL_R_XY_M, z_tol=ARRIVAL_Z_TOL_M):
    """到达判据的半径：`hypot(r_xy, z_tol)`（水平 0.25、竖向 0.30 时约 0.3905 m）。

    ★ 计划 §4.5 把判据写成两段「`|pose-goal|_3d ≤ r3` 或（水平 ≤ r_xy 且 |Δz| ≤ z_tol）」，
    这两段**判得完全一样**：水平 ≤ r_xy 且 |Δz| ≤ z_tol ⇒ 三点范数 ≤ hypot(r_xy, z_tol) = r3。
    第二段永远不接纳第一段拒绝的点，写两个门限只会多出一处「两套门限互相矛盾」的机会。
    所以实现只留**一个半径**；两个参数仍分开配——r_xy 要对齐 BT 树里的 0.25，
    z_tol 要能单独调（它才是跟楼层语义挂钩的那个）。
    """
    return math.hypot(float(r_xy), float(z_tol))


def is_arrived(pose, goal, r_xy=ARRIVAL_R_XY_M, z_tol=ARRIVAL_Z_TOL_M):
    """3D 到达判据：**水平与竖向分别判**（`dxy ≤ r_xy` 且 `|Δz| ≤ z_tol`）。

    ★为什么改（2026-11-26 裁决④）★：旧的球形写法 `|pose-goal|_3d ≤ hypot(r_xy, z_tol)`
    把两个容差合成一个 0.39 m 的半径，于是 **水平 0.38 m 的点也判"到了"**——水平容差被竖向
    容差吃掉了（旧测试 T15 里还把这个行为当正常）。到达语义必须逐轴可比，否则
    "水平到没到"根本无法从判据里读出来。

    ★ 这是**近似式**，不等于「到对了楼层」★ 两楼层间距若小于 `2 × z_tol` 它分不开。
    真正稳的判据是「pose 所在支撑面 id ＝ goal 指定面 id」，属押后项 D1；
    D1 完成前任何交付说明不得写「支持跨楼层到达」。
    """
    if pose is None or goal is None:
        raise ValueError('pose and goal are both required')
    a, b = _xyz(pose), _xyz(goal)
    dxy = math.hypot(b[0] - a[0], b[1] - a[1])
    dz = abs(b[2] - a[2])
    return dxy <= float(r_xy) and dz <= float(z_tol)


def status_json(ok, points, reason, **extra):
    """状态帧。字段名与 support 版 `topic_node` 的 status 同名（`ok`/`points`/`reason`），
    这样 BT 侧与日志侧可以用同一套 grep，不用按后端分支。
    """
    value = {'ok': bool(ok), 'points': int(points), 'reason': reason}
    value.update(extra)
    return json.dumps(value, ensure_ascii=False)


# ★ 暖机占位帧的 reason 必须落在 BT 的白名单里 ★
# `bt_console.cpp:161-165` 的 `transient_plan_reason` 是一张**硬编码白名单**：
# 空串 / `E_PLAN_RUNNING` / `E_PLAN_NOT_READY` / `E_PLAN_CANCELLED_REQUESTED`。
# 不在这四个里面的 reason，`WaitForPath` 会直接 `return FAILURE`
# （`bt_console.cpp:324-332`，日志 `[bt] global path refused: <reason>`），任务当场结束、
# 不会等下一帧。B2 的计划曾假定 `E_FAR_WARMUP` 属于「瞬态那一家」，实测证明不在——
# 开了 BT 之后每条目标都在暖机帧上被拒（见 `note/进度/v8/M5/26-11-22/evidence/b5_arrival2/budget/launch.log`
# 的两条 `global path refused: E_FAR_WARMUP`）。所以占位帧对外报 BT 认识的名字，
# 适配器自己的诊断名放 `detail` 字段带走。
BT_TRANSIENT_REASONS = ('E_PLAN_RUNNING', 'E_PLAN_NOT_READY', 'E_PLAN_CANCELLED_REQUESTED')


def complete_task_identity(payload, frame, now, defaults=None):
    """Ensure a BT goal_task carries a valid WaypointStream reference identity.

    The BT adds ``reference_identity`` when it admits a route-bound request; older
    or standalone callers may send only mission/generation/frame. FAR's native
    output is a rolling WaypointStream, so synthesize the same envelope locally
    instead of silently dropping the stream. Input is never mutated; an explicit
    reference_identity is preserved as-is for normal contract validation.
    """
    if not isinstance(payload, dict) or isinstance(payload.get('reference_identity'), dict):
        return payload
    try:
        mission = int(payload['mission_id'])
        generation = int(payload.get('execution_generation', 0))
    except (KeyError, TypeError, ValueError):
        return payload
    defaults = defaults or {}
    now = 0.0 if now is None else float(now)

    def pick(key, fallback):
        value = payload.get(key)
        if value is None or (isinstance(value, str) and not value.strip()):
            value = defaults.get(key, fallback)
        return value

    try:
        request_id = str(pick('request_id', 'm%d-g%d' % (mission, generation)))
        identity = {
            'request_id': request_id,
            'mission_id': str(mission),
            'task_id': str(pick('task_id', request_id)),
            'session_id': str(pick('session_id', 'far')),
            'sender': str(pick('sender', '/global_far')),
            'goal_seq': int(pick('goal_seq', mission)),
            'execution_generation': generation,
            'robot_id': str(pick('robot_id', 'generic_sim')),
            'capability_version': str(pick('capability_version', 'unspecified')),
            'map_id': str(pick('map_id', 'unspecified')),
            'map_version': int(pick('map_version', 0)),
            'created_at': now,
            'reference_type': 'waypoint_stream',
        }
        route_contract.reference_identity(identity, 'waypoint_stream')
    except (TypeError, ValueError, route_contract.RouteError):
        return payload
    out = dict(payload)
    out['reference_identity'] = identity
    out['frame'] = frame or payload.get('frame') or 'map'
    return out
WARMUP_PLAN_REASON = 'E_PLAN_RUNNING'


def cancel_text(seq, scope='current', reason='far'):
    """组取消帧 `<seq>:<scope>:<reason>`。

    与 `local_planner/cancel_policy.parse_cancel` 同一契约（scope ∈ current/all，
    reason 不得含 `;` 与换行）；不直接 import 它，是为了让本模块顶层保持零 ROS/零跨包依赖。
    契约一致性由 `test_far_node.py` 的互检用例守住。
    """
    if scope not in ('current', 'all'):
        raise ValueError('scope must be current or all')
    text = '%d:%s:%s' % (int(seq), scope, reason)
    if ';' in text or '\n' in text:
        raise ValueError('reason must not contain ; or newline')
    return text


def parse_ack(text):
    """解 `<seq>:<outcome>`，返回 `(seq, outcome)` 或 `None`。

    outcome 只认终态三种，其余（含超时前的空帧）一律当「还没 ack」。
    """
    if not isinstance(text, str):
        return None
    parts = text.strip().split(':', 1)
    if len(parts) != 2 or not parts[0].isdigit():
        return None
    if parts[1] not in ACK_OUTCOMES:
        return None
    return int(parts[0]), parts[1]


class AdapterState:
    """适配器的可测内核：谁在写航点、被谁停、停到什么时候解除。

    `halted` **只被新 goal 解除**。取消之后 FAR 内部可能还在吐残留航点（它的图还在收敛），
    那些航点一律不接纳——否则取消等于没取消，机器人会立刻沿旧航点继续走。
    """

    def __init__(self, lookahead_m=LOOKAHEAD_M, seq_base=CANCEL_SEQ_BASE,
                 r_xy=ARRIVAL_R_XY_M, z_tol=ARRIVAL_Z_TOL_M):
        self.halted = False
        self.lookahead_m = float(lookahead_m)
        self.seq_base = int(seq_base)
        self.cancel_seq = None
        self.last_waypoint = None
        self.last_waypoint_at = None
        self.waypoint_count = 0
        self.pending = None          # 自己发起、还没等到 ack 的那一次取消
        # 到达判据自己算，不转发上游 `/far_reach_goal_status`：上游只比 `converge_dist`
        # （3D 范数，仓外 config/default.yaml 为 0.5），既没有 `z_tol` 也没有可调的 r_xy，
        # 验收 3 的「偏置标定写回 z_tol」在那边无处落账。
        self.r_xy = float(r_xy)
        self.z_tol = float(z_tol)
        # ★路径点 z 的适配口径★：FAR 的航点 z 是地形高度（本走廊实测 0.1176），
        # 而局部规划器只接受支撑面上的接触点（z=0）。None＝原样透传（多层/坡地）；
        # 给数值＝把主路径两点 z 统一到该值，仅在单层平地装配里使用。
        self.path_z = None
        # ★R3-01：平面化必须是显式模式★。none＝保留真实 z（默认），fixed＝旧临时适配。
        self.path_z_mode = 'none'
        # ★目标层判据★：FAR 原生按点云连通性给航点，不保证落在请求的目标层。
        # 适配器只如实报告"航点是否在目标层附近"，不伪造能力、不改判据。
        self.goal_layer_tol_m = 0.10
        self.target = None           # 操作员目标（3D 元组），新 goal 才换
        self.arrived = False         # 上一次的判定结果，用于「只在变化时发」
        # 上游自报到达的旁证读数。**只作附加字段带走，不参与 ok/reason**：
        # `/global_path/status` 是 BT `WaitForPath` 的判据（`bt_console.cpp:315-332`），
        # 拿「还没到」去写 `ok=false`，等于拿到达语义改写路径语义。
        self.far_reach = None
        # ★原子任务身份（2026-11-26 真人裁决③）★
        # 本适配器**不造 mission**：身份只来自 BT 的 `goal_task`（原子消息）。
        # 它只负责把 FAR 的航点"挂到当前 mission 上"，并决定要不要推进 path_revision。
        self.mission = None              # {mission_id, path_revision, waypoint_index, execution_generation}
        self.mission_switched_at = None  # 墙钟：用于"晚到旧航点"保护窗
        self.waypoint_key = None         # 量化后的有效航点（日志/读数用）
        self.waypoint_point = None       # 上一次"有效"航点的原始坐标（判距离用）
        self.path_revision = 0
        self.waypoint_index = 0
        # 读数：任务帧发布数 / 有效航点变化次数 / 丢弃的晚到航点数 / 失效广播次数
        self.task_publishes = 0
        self.effective_changes = 0
        self.stale_waypoints = 0
        self.invalidations = 0
        self.identity_source = None      # 'goal_task'（权威）| 'goal_meta'（兜底）
        self.legacy_identity_ignored = 0
        self.legacy_goal_ignored = 0
        # ★换目标后"旧航点晚到"的几何判据★：`/way_point` 本身无身份，光靠时间窗挡不住。
        # 记下上一目标：新目标生效后的保护期内，凡是"离旧目标更近"的航点一律按残留丢弃。
        self.prev_target = None
        self.prev_target_at = None
        self.stale_goal_waypoints = 0
        # ★撤销线★：取消/安全停止之后，该 mission 及其之前**永不重新武装**
        # （身份、目标、halted 三件事都不得因它再变）。同 mission 的重复 goal_task 也必须幂等。
        self.revoked_mission = -1
        # ★请求/结果关联（2026-11-27 裁决①）★：FAR 的 `/way_point` 本身没有身份，
        # 但它**同时**发布 `/global_path`（终点＝它这次真正规划的目标）。用生产者自己的
        # 时间戳与终点做关联，才是"从上游建立请求与结果的关系"：
        #   · `goal_request_stamp`：我们最后一次把目标交给 FAR 的时刻
        #   · `path_stamp` / `path_goal`：FAR 最近一次回报的规划结果（时间、终点）
        # 结果早于请求 ⇒ 是上一轮的在途产物；终点更靠近上一目标 ⇒ 是旧目标的结果。
        self.request_seq = 0                 # 历史字段：仅用于读数对比，不再参与判据
        # ★请求编号（字符串）★：FAR 原样回传。**不能用 header.seq** —— 实测 rospy/roscpp
        # 会按发布次数重写 seq（发 1/4242/0/999999 收到的是 1/2/3/4/5），详见
        # scripts/verify/ros_seq_transport_test.py 的 SEQ_UNRELIABLE 证据。
        self.request_id = ''
        self.request_counter = 0
        self.session_nonce = '%d-%d' % (os.getpid(), int(time.time() * 1000 % 1000000))
        # 缓存只在结果**通过校验**后刷新，且记录这条结果的原始身份与生产时间
        self.cache_request_id = ''
        self.cache_result_gen = 0
        self.cache_produced_at = None      # FAR 侧生产时刻（来自结果里的 stamp）
        self.cache_received_at = None      # 本地接收时刻（只作读数，不参与有效期）
        self.stale_gen_results = 0
        self.expired_results = 0
        self.bad_results = 0
        self.unnamed_results = 0
        self.invalid_results = 0
        self.assoc_diagnostic_fail = 0
        self.rejected_results = 0            # 因身份不对被丢弃的结果数
        self.goal_request_stamp = None
        self.path_stamp = None
        self.path_goal = None
        self.unassociated_waypoints = 0
        self.reference_identity = None
        self.reference_frame = None
        self.reference_last = None
        self.reference_result_gen = None
        self.reference_pending_end = None
        self.reference_observed_at = None
        self.reference_clock_invalid = False

    # ---- 生命周期 ----
    def next_cancel_seq(self):
        """单调递增，起点 `seq_base`。"""
        self.cancel_seq = self.seq_base if self.cancel_seq is None else self.cancel_seq + 1
        return self.cancel_seq

    def on_goal(self, goal=None):
        """新 goal：解除 halted 并清掉残留航点记录。返回 True 表示这次是从 halted 恢复。

        同时清掉待确认的取消记录：新 goal 意味着操作员重新下达任务、人已接管，
        此时再报「上一轮取消没被 ack」只会在正常行驶里插一条误导性故障。

        `goal` 给定时记为到达判据的目标并**把 arrived 归零**——上一任务留下的 true
        若不清，BT 的 `arrival_signal` 会在新任务一开始就成立（`bt_console.cpp:1065-1070`
        的 `arrivalCallback` 是直接赋值，不是置位），`WaitArrival` 立刻判到达。
        """
        was_halted = self.halted
        self.halted = False
        self.last_waypoint = None
        self.last_waypoint_at = None
        self.pending = None
        self.target = None if goal is None else _xyz(goal)
        self.arrived = False
        return was_halted

    def poll_arrival(self, pose):
        """按当前位姿判到达，返回 `(frame, changed)`。

        `frame` 为 `True`/`False`，`None` 表示「还没目标或没有位姿，这一轮不该发信号」——
        发 `False` 会把 BT 可能已经收到的 `true` 清掉，没有目标时不该有这种副作用。
        `changed` 为真才发布：5 Hz 刷同一个值会把 BT 的事件日志淹掉。
        """
        if self.target is None or pose is None or self.halted:
            return None, False
        arrived = is_arrived(pose, self.target, self.r_xy, self.z_tol)
        changed = arrived != self.arrived
        self.arrived = arrived
        return arrived, changed

    def on_cancel(self, seq=None):
        """登记取消：置 halted、记住 seq。不传 seq 就自己取下一个。"""
        seq = self.next_cancel_seq() if seq is None else int(seq)
        self.cancel_seq = seq
        self.halted = True
        self.last_waypoint = None
        self.last_waypoint_at = None
        self.arrived = False
        return seq

    def on_ack(self, text):
        """读 cancel_ack。只认与本次取消同 seq 的终态，其余（含别的 seq）返回 None。"""
        parsed = parse_ack(text)
        if parsed is None or self.cancel_seq is None:
            return None
        seq, outcome = parsed
        if seq != self.cancel_seq:
            return None
        return seq, outcome

    def request_cancel(self, now=None, reason='far_fault'):
        """适配器**自己**发起取消（R6② 的故障停止手段）。返回 `(seq, 帧文本)`。

        ★ 只在自身判出故障时用（航点超时），不回声外部取消 ★
        `/nav/local/cancel` 已经有 BT 这个写者；回声会造成同一 seq 两次发布，
        而且会把「谁停的」这件事搅浑，事后查日志分不出是 BT 停的还是适配器停的。
        """
        seq = self.on_cancel()
        self.pending = {'seq': seq, 'at': now, 'acked': False, 'reported': False}
        return seq, cancel_text(seq, 'all', reason)

    def note_ack(self, text):
        """记 ack：先按本实例的待确认 seq 记账，再走 on_ack 的语义。"""
        parsed = parse_ack(text)
        if parsed is not None and self.pending is not None:
            if parsed[0] == self.pending['seq']:
                self.pending['acked'] = True
        return self.on_ack(text)

    def ack_timeout(self, now, timeout_s):
        """自己发的取消迟迟没有 ack ⇒ 报 `E_FAR_CANCEL_UNACKED`，只报一次。

        ★ 不写任何速度话题 ★ 车能不能停取决于 cancel 有没有被局部规划器接受；
        适配器若自己往 /cmd_vel_raw 或 /cmd_vel 补零，就越过了安全 mux 的单写者约束。
        所以 ack 不来时只能高声上报，不能自造运动指令。
        """
        pending = self.pending
        if pending is None or pending['acked'] or pending['reported']:
            return None
        if now is None or now - pending['at'] < float(timeout_s):
            return None
        pending['reported'] = True
        return status_json(False, 0, 'E_FAR_CANCEL_UNACKED', seq=pending['seq'])

    # ---- 任务身份（原子契约） ----
    @staticmethod
    def _key(waypoint, quantum=WAYPOINT_QUANTUM_M):
        """航点的"有效身份"：按 `quantum` 量化。厘米级抖动不该被当成新航点。"""
        q = max(float(quantum), 1e-6)
        x, y, z = _xyz(waypoint)
        return (round(x / q), round(y / q), round(z / q))

    def set_target(self, goal):
        """记下本 mission 的操作员目标（3D 元组），并把上一目标留作"晚到航点"判据。"""
        if goal is None:
            return
        point = _xyz(goal)
        if self.target is not None and point != self.target:
            self.prev_target, self.prev_target_at = self.target, self.mission_switched_at
        self.target = point

    def on_task_identity(self, payload, now=None):
        """接 BT 的原子任务身份，返回 `'new' | 'same' | 'stale' | 'ignored'`。

        * `new`  —— 换 mission：清掉上一目标的航点缓存与版本号，开保护窗。
        * `same` —— 同一 mission：只更新执行代次（≥ 才收），**不重建任务**。
        * `stale`—— 旧 mission 晚到（编号更小）：直接忽略，绝不把旧航点标成新任务。
        """
        if not isinstance(payload, dict) or 'mission_id' not in payload:
            return 'ignored'
        try:
            mission = int(payload['mission_id'])
            generation = int(payload.get('execution_generation', 0))
        except (TypeError, ValueError):
            return 'ignored'
        reference = payload.get('reference_identity')
        reference_frame = payload.get('frame')
        if reference is not None:
            try:
                reference = route_contract.reference_identity(reference, 'waypoint_stream')
            except route_contract.RouteError:
                return 'ignored'
            if (reference['mission_id'] != str(mission)
                    or reference['execution_generation'] != generation
                    or not isinstance(reference_frame, str) or not reference_frame.strip()):
                return 'ignored'
        now = 0.0 if now is None else float(now)
        if mission <= int(getattr(self, 'revoked_mission', -1)):
            # 已撤销的 mission（或更早的）再出现 ⇒ 只可能是残留/重放，绝不重新武装
            return 'stale'
        current = self.mission
        transition = 'new'
        if current is not None:
            if mission < int(current['mission_id']):
                return 'stale'
            if mission == int(current['mission_id']):
                active_generation = current['execution_generation']
                if reference is not None and generation < active_generation:
                    return 'stale'
                if reference is None:
                    current['execution_generation'] = max(active_generation, generation)
                    return 'same'
                if (self.reference_identity is not None
                        and self.reference_identity['execution_generation'] == generation):
                    return 'same' if reference == self.reference_identity else 'ignored'
                # A native execution rebind must invalidate the old backend request.
                transition = 'new_reference'
        if (reference is not None and self.reference_identity is not None
                and reference['request_id'] == self.reference_identity['request_id']):
            return 'ignored'
        previous = self.reference_last
        if (previous is not None and previous['end_state'] == 'running'
                and self._observe_reference_clock(now)):
            self.reference_pending_end = self._reference_sample(
                'aborted', 'E_FAR_REFERENCE_REPLACED', [], now, now + RESULT_MAX_AGE_S)
        self.mission = {'mission_id': mission,
                        'path_revision': 0,
                        'waypoint_index': 0,
                        'execution_generation': generation}
        self.path_revision = 0
        self.waypoint_index = 0
        self.waypoint_key = None
        self.waypoint_point = None
        self.reference_identity = reference
        self.reference_frame = reference_frame
        self.reference_last = None
        self.reference_result_gen = None
        self.reference_observed_at = None
        self.reference_clock_invalid = False
        # ★换任务必须清空上一任务的结果缓存与代次★：新任务的 gen 从 1 开始，
        # 若沿用上一任务的大 gen，"代次不递增"会把新任务的第一条合法结果整段拒掉。
        self.cache_request_id = ''
        self.cache_result_gen = 0
        self.cache_produced_at = None
        self.cache_received_at = None
        self.last_waypoint = None
        self.last_waypoint_at = None
        self.request_id = ''
        self.mission_switched_at = now
        return transition

    def revoke(self, mission=None, reason='cancel'):
        """把 mission 写进撤销线：之后同一编号**永不重新武装**（同 mission 幂等、旧 mission 拒收）。"""
        target = int(mission) if mission is not None else \
            int((self.mission or {}).get('mission_id', -1))
        if target > int(getattr(self, 'revoked_mission', -1)):
            self.revoked_mission = target
        self.halted = True
        self.last_waypoint = None
        self.last_waypoint_at = None
        self.revoke_reason = reason
        return self.revoked_mission

    def next_request_seq(self):
        """历史接口：仍维护一个自增整数（仅读数用）。"""
        self.request_seq = int(self.request_seq) + 1
        return self.request_seq

    def next_request_id(self):
        """分配**唯一请求编号**（字符串）：mission + 自增，天然唯一且与 ROS seq 无关。"""
        self.request_counter += 1
        mission = (self.mission or {}).get('mission_id', 0)
        # ★跨进程/跨重启不复用★：加一个启动时生成的 nonce（pid + 启动单调时刻），
        # 只靠 mission+counter 在节点重启后会撞号，重启前的旧结果就会被当成新请求。
        self.request_id = 'm%s-r%d@%s' % (mission, self.request_counter, self.session_nonce)
        return self.request_id

    def on_goal_request(self, now):
        """目标已交给 FAR：此后到达的规划结果才算本轮。清掉上一轮的结果缓存。"""
        self.goal_request_stamp = float(now)
        self.path_stamp = None
        self.path_goal = None

    def on_far_path(self, stamp, goal):
        """FAR 回报了一次规划结果：记下它的**生产者时间戳**与终点。"""
        self.path_stamp = float(stamp)
        self.path_goal = _xyz(goal) if goal is not None else None

    def result_associated(self):
        """这次规划结果是否属于**当前这次请求**（不清状态，只回答）。"""
        if self.goal_request_stamp is None or self.path_stamp is None:
            return False
        # ① 生产者时钟：结果必须不早于请求（留 PATH_ASSOC_SLACK_S 容忍同帧延迟）
        if self.path_stamp + PATH_ASSOC_SLACK_S < self.goal_request_stamp:
            return False
        # ② 内容：终点若明显更靠近**上一目标**，说明 FAR 还在按旧目标规划
        #    （FAR 会把目标吸附进可见性图，所以不能要求终点等于目标，只能比较"偏向谁"）
        if (self.prev_target is not None and self.target is not None
                and self.path_goal is not None):
            d_prev = math.dist(self.path_goal, self.prev_target)
            d_now = math.dist(self.path_goal, self.target)
            if d_prev + 0.25 < d_now:
                return False
        return True

    def _gate(self, waypoint, request_id, now, result_gen=None, produced_at=None):
        """★唯一身份闸门★：任何出口（Path / gait_path / path_task / status / 缓存）都必须先过它。

        判据顺序固定：身份（request_id）→ 同请求内代次单调 → 时效窗 → 几何辅助。
        第一条是"这条结果属于哪一次请求"的**事实**；第二条保证同请求内不倒退；
        后两条只是兜底辅助。另一条无身份 Path 的时间/终点**不再参与判定**（仅诊断）。
        """
        if self.mission is None:
            return False, 'E_FAR_NO_MISSION'
        if self.halted:
            return False, 'E_FAR_HALTED'
        if not request_id:
            self.rejected_results += 1
            return False, 'E_FAR_NO_IDENTITY'
        if str(request_id) != str(self.request_id):
            # 旧请求（或别的请求/节点重启前的编号）的结果：**不得**用当前 mission 补身份
            self.rejected_results += 1
            return False, 'E_FAR_STALE_RESULT'
        # 同请求内**代次必须严格递增**：重复 gen / 乱序旧 gen / 重放一律拒。
        # （旧实现只把 gen 存起来，不参与仲裁，旧结果会覆盖新结果。）
        # ★生产时间参与有效性★：结果从 FAR 产出到被我们处理之间隔太久 ⇒ 已过期。
        # 用生产时刻而不是接收时刻，避免"排队晚到"被当成新鲜结果。
        if produced_at is not None:
            age = float(now) - float(produced_at)
            if age > RESULT_MAX_AGE_S:
                self.rejected_results += 1
                self.expired_results += 1
                return False, 'E_FAR_RESULT_EXPIRED'
        if result_gen is not None:
            if int(result_gen) <= int(self.cache_result_gen or 0):
                self.rejected_results += 1
                self.stale_gen_results += 1
                return False, 'E_FAR_STALE_GEN'
        if (self.mission_switched_at is not None
                and now - self.mission_switched_at < STALE_WAYPOINT_GUARD_S):
            self.stale_waypoints += 1
            return False, 'E_FAR_STALE_WAYPOINT'
        if (self.prev_target is not None and self.target is not None
                and self.prev_target_at is not None
                and now - self.prev_target_at <= STALE_GOAL_GUARD_S):
            p = _xyz(waypoint)
            d_prev = math.dist(p, self.prev_target)
            d_now = math.dist(p, self.target)
            if d_prev <= STALE_GOAL_NEAR_M and d_now >= d_prev + 0.5:
                self.stale_goal_waypoints += 1
                return False, 'E_FAR_STALE_GOAL'
        if not self.result_associated():
            self.assoc_diagnostic_fail += 1     # 只计数，不阻断
        return True, 'ok'

    def task_message(self, pose, waypoint, request_id=None, now=None, result_gen=None):
        """把一次航点事件变成**原子任务帧**（dict）；不该发时返回 `None`。

        语义（真人裁决③）：位姿变化**不算**新任务；只有"有效航点"变化才推进 `path_revision`。
        同一 revision 的重复发布是**几何刷新**，下游据此更新首点而**不得重置**执行状态。

        返回 `None` 的三种情况都会计数，便于事后区分"没发"和"发了被丢"：
          · `E_FAR_HALTED`（取消后残留航点）——不计；
          · 没有身份（BT 还没下发 mission）——不计；
          · mission 切换保护窗内的航点（上一目标在途残留）——计入 `stale_waypoints`。
        """
        if pose is None or waypoint is None:
            return None
        now = 0.0 if now is None else float(now)
        ok, _reason = self._gate(waypoint, request_id, now, result_gen=result_gen)
        if not ok:
            return None
        return self._frame(pose, waypoint)

    def _goal_layer_matched(self, waypoint):
        """航点 z 是否落在请求目标层附近；无目标时返回 None（不冒充）。"""
        goal = self.path_goal if self.path_goal is not None else self.target
        if goal is None:
            return None
        try:
            return abs(float(_xyz(waypoint)[2]) - float(goal[2])) <= self.goal_layer_tol_m
        except (TypeError, ValueError):
            return None

    def _frame(self, pose, waypoint):
        """只在**已通过身份闸门**之后调用：推进版本并组装原子任务帧。"""
        # ★按**距离**判"是不是同一个航点"，不要用量化分桶★：
        # 分桶在桶边界上会把 ±1 cm 的抖动判成"换了航点"（4.03 与 4.00 分属两桶），
        # 于是位姿稍动就推进一个版本，等于把抖动变成新任务。
        point = _xyz(waypoint)
        key = self._key(point)
        fresh = (self.waypoint_point is None
                 or math.dist(self.waypoint_point, point) > WAYPOINT_QUANTUM_M)
        if fresh:
            self.waypoint_point = point
            self.waypoint_key = key
            self.path_revision += 1
            self.waypoint_index += 1
            self.effective_changes += 1
        start, goal = list(_xyz(pose)), list(_xyz(waypoint))
        if self.path_z is not None:
            # 原子任务帧与主路径必须同一口径；只改主路径会造成
            # “Path 的 z=0，但 local goal 仍带地形高” 的半适配。
            start[2] = goal[2] = self.path_z
        payload = {'mission_id': int(self.mission['mission_id']),
                   'path_revision': int(self.path_revision),
                   'waypoint_index': int(self.waypoint_index),
                   'execution_generation': int(self.mission['execution_generation']),
                   'poses': [start, goal],
                   'source': 'far'}
        self.task_publishes += 1
        return payload

    def invalidate(self, reason, now=None):
        """★失效广播★：路径不可用时发一条**必定不被去重**的任务帧。

        为什么要单列：`path_revision` 只在航点变化时动，若失效也走同一个门，
        下游会把"路径失效"当成重复帧丢掉——安全信号绝不能靠"内容有无变化"来决定是否传达。
        所以失效帧推进 revision 并带 `invalidated` 字段，还带 `poses: []`（清空活动路径）。
        """
        if self.mission is None:
            return None
        self.path_revision += 1
        self.invalidations += 1
        return {'mission_id': int(self.mission['mission_id']),
                'path_revision': int(self.path_revision),
                'waypoint_index': int(self.waypoint_index),
                'execution_generation': int(self.mission['execution_generation']),
                'poses': [],
                'invalidated': str(reason)[:80],
                'source': 'far'}

    # ---- 航点 ----
    def refresh_frame(self, pose, now=None):
        """几何刷新用的任务帧：**只**基于已通过校验的缓存，不补填当前身份、不推进代次。

        身份取自 `cache_request_id`（结果自身携带的那个），并要求它仍等于当前有效请求；
        否则返回 None —— 换任务之后、旧缓存还没被新结果替换时，刷新不得继续发旧任务。
        """
        if self.last_waypoint is None or not self.cache_request_id:
            return None
        if str(self.cache_request_id) != str(self.request_id):
            return None
        if self.mission is None or self.halted:
            return None
        if (self.reference_identity is not None
                and self.reference_identity['execution_generation'] != self.mission['execution_generation']):
            return None
        return self._frame(pose, self.last_waypoint)

    def on_waypoint(self, pose, waypoint, request_id=None, now=None, result_gen=None,
                    produced_at=None):
        """返回 `(path_points, gait_points, status_text)`。

        两条路径**在意料分歧时给出不同点数**，这是本方法返回两个列表的原因：

        * `path_points` —— 恒为 `[位姿, 航点]` 两点，发 `/global_path`。目标语义只认那两个。
        * `gait_points` —— 航点近于 `lookahead_m` 时多补一个延长点，发 `/nav/gait_guard/path`。

        缺输入或处于 halted 时**只出状态、两条都不出**。
        """
        if pose is None:
            return [], [], status_json(False, 0, 'E_FAR_NO_POSE'), None
        if waypoint is None:
            return [], [], status_json(False, 0, 'E_FAR_NO_WAYPOINT'), None
        now = 0.0 if now is None else float(now)
        identity = self.reference_identity
        if identity is not None:
            rejection = self._reference_rejection(identity, now, result_gen, produced_at)
            if rejection is not None:
                self.rejected_results += 1
                extra = {'detail': rejection}
                if produced_at is not None and math.isfinite(produced_at):
                    extra['produced_at'] = round(float(produced_at), 6)
                extra['created_at'] = round(float(identity['created_at']), 6)
                if math.isfinite(now):
                    extra['received_at'] = round(float(now), 6)
                return [], [], status_json(False, 0, 'E_FAR_REFERENCE_RESULT', **extra), None
        # All outputs and the cached reference share the same admission check.
        ok, reason = self._gate(waypoint, request_id, now, result_gen, produced_at)
        if not ok:
            return [], [], status_json(False, 0, reason, seq=self.cancel_seq), None
        path_points = two_point_path(pose, waypoint)
        if self.path_z is not None:
            path_points = [(p[0], p[1], self.path_z) for p in path_points]
        gait_points = gait_path(pose, waypoint, self.lookahead_m)
        # ★缓存记录"这条结果自身"的身份与生产时间★，不是拿当前 request 再补一遍
        self.last_waypoint = _xyz(waypoint)
        self.last_waypoint_at = now
        self.cache_request_id = str(request_id)      # 结果**自身**的身份，不补填当前请求
        self.cache_result_gen = int(result_gen or 0)
        self.cache_produced_at = produced_at          # 生产时刻（FAR 给的），不是本地接收时刻
        self.cache_received_at = now
        self.waypoint_count += 1
        payload = self._frame(pose, waypoint)
        # status 的 `points` 报主路径（`/global_path`）帧数，步态侧单独记一个字段：
        # 两个数混用一个字段，事后查日志就分不清「谁少了一点」。
        return path_points, gait_points, status_json(True, len(path_points), 'ok',
                                                     gait_points=len(gait_points),
                                                     far_reach=self.far_reach,
                                                     path_z_mode=self.path_z_mode,
                                                     goal_layer_matched=self._goal_layer_matched(waypoint),
                                                     goal_z=(None if (self.path_goal or self.target) is None
                                                             else round(float((self.path_goal or self.target)[2]), 6)),
                                                     waypoint_z=round(float(_xyz(waypoint)[2]), 6)), payload

    def _reference_rejection(self, identity, now, result_gen, produced_at):
        if not self._observe_reference_clock(now):
            return 'clock_invalid'
        if identity['execution_generation'] != self.mission['execution_generation']:
            return 'generation_mismatch'
        if type(result_gen) is not int or result_gen <= 0:
            return 'bad_result_generation'
        if produced_at is None or not math.isfinite(produced_at):
            return 'missing_produced_at'
        if produced_at < identity['created_at'] - RESULT_CLOCK_SKEW_S:
            return 'produced_before_created'
        if produced_at > now + RESULT_CLOCK_SKEW_S:
            return 'produced_after_receive'
        return None

    def _observe_reference_clock(self, now):
        if (self.reference_clock_invalid or not math.isfinite(now)
                or (self.reference_observed_at is not None and now < self.reference_observed_at)):
            self.reference_clock_invalid = True
            return False
        self.reference_observed_at = now
        return True

    def _reference_sample(self, state, reason, points, start, stop):
        previous = self.reference_last
        base = previous['revision'] if previous else 0
        change = state == 'running' and (previous is None or points != previous['waypoints'])
        return {
            'type_id': route_contract.WAYPOINT_STREAM_TYPE_ID, 'schema_version': 1,
            'identity': copy.deepcopy(self.reference_identity), 'stream_id': self.request_id,
            'frame': self.reference_frame, 'source': 'far',
            'seq': previous['seq'] + 1 if previous else 1,
            'base_revision': base, 'revision': base + int(change),
            'validity': {'valid_from': start, 'valid_until': stop},
            'waypoints': points, 'end_state': state, 'reason': reason,
        }

    def waypoint_reference(self, frame, now):
        """Emit a rolling planning reference from the existing gated FAR result cache."""
        pending = self.reference_pending_end
        if pending is not None and pending['frame'] == frame:
            validity = pending['validity']
            if validity['valid_from'] <= now < validity['valid_until']:
                self.reference_pending_end = None
                return pending
            if now >= validity['valid_until']:
                self.reference_pending_end = None
        identity = self.reference_identity
        previous = self.reference_last
        if (identity is None or self.path_z is not None or not self.request_id
                or self.reference_frame != frame or not self._observe_reference_clock(now)
                or now < identity['created_at']
                or (previous is not None and previous['end_state'] != 'running')):
            return None
        waypoint, reason = None, None
        state = 'running'
        start, stop = now, now + RESULT_MAX_AGE_S
        deadline = identity['created_at'] + identity['deadline_s'] if 'deadline_s' in identity else None
        if self.halted:
            state, reason = 'aborted', getattr(self, 'revoke_reason', None) or 'E_FAR_HALTED'
        elif identity['execution_generation'] != self.mission['execution_generation']:
            state, reason = 'aborted', 'E_FAR_REFERENCE_GENERATION'
        elif deadline is not None and now >= deadline:
            state, reason = 'unknown', 'E_FAR_DEADLINE'
        elif self.arrived:
            state, reason = 'completed', 'ARRIVED'
        elif self.last_waypoint is not None and self.cache_request_id == self.request_id:
            produced = self.cache_produced_at
            if (produced is None or not math.isfinite(produced)
                    or produced < identity['created_at'] - RESULT_CLOCK_SKEW_S
                    or produced > now + RESULT_CLOCK_SKEW_S
                    or not all(math.isfinite(v) for v in self.last_waypoint)):
                return None
            if now >= produced + RESULT_MAX_AGE_S:
                state, reason = 'unknown', 'E_FAR_RESULT_EXPIRED'
            elif self.cache_result_gen != self.reference_result_gen:
                waypoint = list(self.last_waypoint)
                start, stop = produced, produced + RESULT_MAX_AGE_S
                if deadline is not None:
                    stop = min(stop, deadline)
                # 消费者 StreamCursor 要求 created_at <= valid_from <= now；
                # 生产时钟略超前时把起始时刻钳到接收时刻，不倒退。
                start = min(max(start, identity['created_at']), now)
            else:
                return None
        else:
            return None
        if previous is not None and start < previous['validity']['valid_from']:
            return None
        points = [{'xyz': waypoint}] if waypoint is not None else []
        value = self._reference_sample(state, reason, points, start, stop)
        self.reference_last = copy.deepcopy(value)
        self.reference_result_gen = self.cache_result_gen
        return value

    def stale(self, now, timeout_s):
        """航点超时。正常返回 None，超时返回 `E_FAR_WAYPOINT_STALE` 状态帧。

        FAR 是事件驱动的：图上没有新事件就不发 `/way_point`，所以这个超时门不能设太紧，
        阈值取「实测最长间隔的 2 倍」（B2 会记读数）。
        """
        if self.last_waypoint_at is None or self.halted:
            return None
        if (now - self.last_waypoint_at) < float(timeout_s):
            return None
        return status_json(False, 0, 'E_FAR_WAYPOINT_STALE',
                           since_s=round(float(now - self.last_waypoint_at), 3))


def main():
    import rospy
    import tf2_ros
    from geometry_msgs.msg import PointStamped, PoseStamped
    from nav_msgs.msg import Odometry, Path
    from sensor_msgs.msg import PointCloud2, PointField
    from std_msgs.msg import Bool, String
    import sensor_msgs.point_cloud2 as pc2

    rospy.init_node('global_far')
    frame = rospy.get_param('~world_frame', 'map')
    cloud_topic = rospy.get_param('~cloud_topic', '/rslidar_points')
    scan_in = rospy.get_param('~scan_in_topic', '/rslidar_points')
    scan_out = rospy.get_param('~scan_topic', '/scan_cloud')
    pose_topic = rospy.get_param('~start_topic', '/nav/local/pose')
    goal_topic = rospy.get_param('~goal_topic', '/nav/global/goal')
    terrain_topic = rospy.get_param('~terrain_topic', '/terrain_cloud')
    odom_topic = rospy.get_param('~odom_topic', '/odom_world')
    far_goal_topic = rospy.get_param('~far_goal_topic', '/goal_point')
    waypoint_topic = rospy.get_param('~waypoint_topic', '/way_point')
    reach_topic = rospy.get_param('~reach_topic', '/far_reach_goal_status')
    # ★原子任务通道（裁决③/⑥）★：身份只从 BT 的 goal_task 来；路径以原子帧下发。
    task_topic = rospy.get_param('~task_topic', '/nav/bt/goal_task')
    legacy_task_topic = rospy.get_param('~legacy_task_topic', '/nav/bt/goal_meta')
    path_task_topic = rospy.get_param('~path_task_topic', '/nav/3d/global/path_task')
    refresh_hz = float(rospy.get_param('~path_task_refresh_hz', 2.5))
    atomic_only = bool(rospy.get_param('~atomic_only', True))
    far_path_topic = rospy.get_param('~far_result_topic', '/global_path')
    far_task_topic = rospy.get_param('~far_task_topic', '/far/goal_task')
    far_tagged_topic = rospy.get_param('~far_tagged_topic', '/far/waypoint_tagged')
    path_topic = rospy.get_param('~path_topic', '/global_path')
    gait_path_topic = rospy.get_param('~gait_path_topic', '/nav/gait_guard/path')
    status_topic = rospy.get_param('~status_topic', '/global_path/status')
    cancel_topic = rospy.get_param('~cancel_topic', '/nav/local/cancel')
    ack_topic = rospy.get_param('~cancel_ack_topic', '/nav/local/cancel_ack')
    timeout_s = float(rospy.get_param('~waypoint_timeout_s', 10.0))
    cancel_ack_timeout_s = float(rospy.get_param('~cancel_ack_timeout', 2.0))
    lookahead_m = float(rospy.get_param('~lookahead_m', LOOKAHEAD_M))
    terrain_range_m = float(rospy.get_param('~terrain_range_m', 15.0))
    terrain_rate_hz = float(rospy.get_param('~terrain_rate_hz', 2.5))
    terrain_flatten = bool(rospy.get_param('~terrain_flatten', True))
    # ★已知地面高度（可选）★：默认 None = 沿用"逐格最小 z 估地面"。
    # 为什么需要它：逐格最低点会把**只有墙面、没有地面回波**的格子判成"地面=墙面"，
    # 于是该格所有点高度 h≈0 ⇒ 被上游判成 free（`utility.cpp` 用 intensity<terrain_free_Z 判可通行）。
    # 平地世界（地面高度已知=0）应直接给 h，而不是让每格自己猜。实测 m1 平地：
    # 不给该参数时 /terrain_cloud 的 z 中位数 1.55 m（墙面低点），free 占 91%，FAR 建不出可见性图。
    _ground_z = rospy.get_param('~terrain_ground_z', None)
    terrain_ground_z = None if _ground_z is None else float(_ground_z)
    tf_timeout_s = float(rospy.get_param('~tf_timeout_s', 1.0))
    # 到达信号：给 BT 的 arrival_topic 用（std_msgs/Bool）。空则不发，BT 保持自己的 xy 判据。
    arrival_topic = rospy.get_param('~arrival_topic', '')
    arrival_r_xy = float(rospy.get_param('~arrival_r_xy', ARRIVAL_R_XY_M))
    arrival_z_tol = float(rospy.get_param('~arrival_z_tol', ARRIVAL_Z_TOL_M))

    state = AdapterState(lookahead_m=lookahead_m, r_xy=arrival_r_xy, z_tol=arrival_z_tol)
    state.reference_frame = frame
    _path_z = rospy.get_param('~path_z', None)
    state.path_z = None if _path_z is None else float(_path_z)
    # 显式模式优先于"有没有 path_z"：none 表示即使配了 path_z 也不许平面化。
    # ★默认必须是 none★：只有在装配显式写 fixed 时才允许平面化，
    # 否则他处一配 path_z 数值就会静默回到平面化（R3-01 L1 指出的风险）。
    state.path_z_mode = str(rospy.get_param('~path_z_mode', 'none')).strip() or 'none'
    state.goal_layer_tol_m = float(rospy.get_param('~goal_layer_tol_m', 0.10))
    if state.path_z_mode == 'none':
        state.path_z = None
    elif state.path_z_mode != 'fixed':
        raise SystemExit('E_FAR_PATH_Z_MODE: ~path_z_mode 只接受 none|fixed，收到 %r'
                         % state.path_z_mode)
    identity_defaults = {
        'session_id': rospy.get_param('~session_id', 'far'),
        'sender': '/global_far',
        'robot_id': rospy.get_param('~robot_id', 'generic_sim'),
        'capability_version': rospy.get_param('~capability_version', 'unspecified'),
        'map_id': rospy.get_param('~map_id', 'unspecified'),
        'map_version': int(rospy.get_param('~map_version', 0)),
    }
    pose = {'value': None}
    gate = {'next_terrain': 0.0}

    terrain_pub = rospy.Publisher(terrain_topic, PointCloud2, queue_size=1)
    scan_pub = rospy.Publisher(scan_out, PointCloud2, queue_size=1)
    odom_pub = rospy.Publisher(odom_topic, Odometry, queue_size=2)
    far_goal_pub = rospy.Publisher(far_goal_topic, PointStamped, queue_size=1)
    # ★原子 goal 任务★：一条 String 同时带"请求编号 + 目标几何"，FAR 在受理时绑定编号，
    # 结果原样带回。`header.seq` 不可用（实测被 ROS 重写），`/goal_point` 只留给旧调用方。
    far_task_pub = rospy.Publisher(far_task_topic, String, queue_size=5)
    # 两条路径话题都**不 latch**：路径是「这一刻的位姿 + 这一刻的航点」，
    # 一旦 latched，后加入的订阅者会先吃一条过期路径，把车往已经走过的地方带。
    path_pub = rospy.Publisher(path_topic, Path, queue_size=1, latch=False)
    # ★原生 WaypointStream（R3-02）★：FAR 的滚动航点以契约形态单独发一条，
    # 不再让下游从 Path 里反推"这是流还是完整路线"。不 latch：滚动参考过期即失效。
    waypoint_stream_topic = rospy.get_param('~waypoint_stream_topic',
                                            '/nav/local/waypoint_stream')
    waypoint_stream_pub = rospy.Publisher(waypoint_stream_topic, String,
                                          queue_size=5, latch=False)
    gait_path_pub = rospy.Publisher(gait_path_topic, Path, queue_size=1, latch=False)
    # 原子路径帧也**不 latch**：它是"这一刻的位姿 + 这一刻的航点"，latch 会把过期首点喂给后来者。
    path_task_pub = rospy.Publisher(path_task_topic, String, queue_size=5, latch=False)
    status_pub = rospy.Publisher(status_topic, String, queue_size=10, latch=True)
    cancel_pub = rospy.Publisher(cancel_topic, String, queue_size=1)
    # 到达信号**要 latch**：BT 可能比本节点晚启动（`bt_console` 在树加载后才订阅），
    # 一次性发布不 latch 就等于没发。与 `scan_bt_bridge.py` 的 `/robot/scan/arrived` 同做法。
    arrival_pub = (rospy.Publisher(arrival_topic, Bool, queue_size=1, latch=True)
                   if arrival_topic else None)

    tf_buffer = tf2_ros.Buffer()
    tf2_ros.TransformListener(tf_buffer)
    fields = [PointField(name=n, offset=i * 4, datatype=PointField.FLOAT32, count=1)
              for i, n in enumerate(('x', 'y', 'z', 'intensity'))]

    def task_readings():
        """原子任务侧读数（裁决③要求的六项里属于本层的那几项）。"""
        mission = state.mission or {}
        return {'mission_id': mission.get('mission_id'),
                'path_revision': state.path_revision,
                'waypoint_index': state.waypoint_index,
                'execution_generation': mission.get('execution_generation'),
                'task_publishes': state.task_publishes,
                'effective_changes': state.effective_changes,
                'stale_waypoints': state.stale_waypoints,
                'stale_goal_waypoints': state.stale_goal_waypoints,
                'invalidations': state.invalidations,
                'identity_source': state.identity_source,
                'legacy_identity_ignored': state.legacy_identity_ignored,
                'legacy_goal_ignored': state.legacy_goal_ignored,
                'unassociated_waypoints': state.unassociated_waypoints,
                'result_associated': state.result_associated(),   # 仅诊断
                'request_id': state.request_id,
                'cache_request_id': state.cache_request_id,
                'cache_result_gen': state.cache_result_gen,
                'cache_produced_at': state.cache_produced_at,
                'cache_received_at': state.cache_received_at,
                'rejected_results': state.rejected_results,
                'stale_gen_results': state.stale_gen_results,
                'bad_results': state.bad_results,
                'unnamed_results': state.unnamed_results,
                'assoc_diagnostic_fail': state.assoc_diagnostic_fail}

    def publish_status(text):
        """★每一帧状态都带 task 读数★（2026-11-27 裁决）：身份、代次、拒绝计数、缓存与时间
        是排查"结果被谁拒的"唯一线索；只在个别分支里带，等于关键帧没有证据。"""
        try:
            value = json.loads(text)
        except Exception:
            value = None
        if isinstance(value, dict):
            value.setdefault('task', task_readings())
            text = json.dumps(value, ensure_ascii=False)
        status_pub.publish(String(data=text))

    def to_path(points, stamp):
        """把三元组列表封成 `Path`。两条话题共用这个封装，保证同帧、同戳、首点逐字相同。

        首点必须与当前位姿完全一致：`gait_guard` 与 `path_goal` 都拿 `poses[0]` 当起点，
        起点和位姿差一点，就等于凭空给车加了一个跳变。
        """
        path = Path()
        path.header.frame_id, path.header.stamp = frame, stamp
        for x, y, z in points:
            stamped = PoseStamped()
            stamped.header = path.header
            stamped.pose.position.x, stamped.pose.position.y = x, y
            stamped.pose.position.z = z
            stamped.pose.orientation.w = 1.
            path.poses.append(stamped)
        return path

    def to_map(points, source_frame, stamp):
        """把点转到 `frame`。只做纯平移近似会在 1 m 外带进 >0.2 m 的 h 误差，必须走真 tf。

        先按点云戳查，查不到就退到「最新可用变换」：仿真里点云戳常比 tf 缓存起点早几十毫秒
        （Lookup would require extrapolation into the past），而 20 Hz 的 tf 与 0.34 m 安装偏移
        在车体接近静止时用最新变换带来的误差远小于 0.2 m 的 h 判据。
        """
        if source_frame == frame:
            return points
        try:
            transform = tf_buffer.lookup_transform(frame, source_frame, stamp,
                                                   rospy.Duration(tf_timeout_s))
        except Exception:
            transform = tf_buffer.lookup_transform(frame, source_frame, rospy.Time(0),
                                                   rospy.Duration(tf_timeout_s))
        t, q = transform.transform.translation, transform.transform.rotation
        return apply_transform(points, (t.x, t.y, t.z), (q.x, q.y, q.z, q.w))

    def on_cloud(message):
        # 节流：FAR 主循环 2.5 Hz，点云 10 Hz。不节流的话 Python 侧转换会把回调堵死，
        # 表现是 /terrain_cloud 频率掉到 1 Hz 以下、FAR 的图迟迟不收敛。
        now = rospy.get_time()
        if now < gate['next_terrain']:
            return
        gate['next_terrain'] = now + (1.0 / terrain_rate_hz if terrain_rate_hz > 0 else 0.0)
        try:
            points = [(p[0], p[1], p[2]) for p in pc2.read_points(
                message, field_names=('x', 'y', 'z'), skip_nans=True)]
            points = to_map(points, message.header.frame_id, message.header.stamp)  # ★ 先转 map 系再算 h ★
            # 裁剪以车为心，不以地图原点为心：上游 terrain_range 是「看多远」，
            # 拿地图原点当心会在远离原点时把近处全裁掉，FAR 收到一张空地形。
            origin = pose['value']
            if origin is not None and terrain_range_m > 0:
                ox, oy = origin[0], origin[1]
                points = [p for p in points
                          if math.hypot(p[0] - ox, p[1] - oy) <= terrain_range_m]
            levelled = terrain_cloud(points, h=terrain_ground_z, flatten=terrain_flatten)
        except Exception as error:                     # tf 未就绪、点云字段缺失都走这里
            publish_status(status_json(False, 0, 'E_FAR_TERRAIN', detail=str(error)[:120]))
            return
        header = message.header
        header.frame_id = frame
        terrain_pub.publish(pc2.create_cloud(header, fields, levelled))

    def on_scan(message):
        # 直通，不转帧：上游 ScanCallBack 在 is_static_env=true 时第一句就 return
        # （far_planner.cpp:605），这条链路在当前配置下根本不消费 /scan_cloud。
        scan_pub.publish(message)

    def on_pose(message):
        p = message.pose.position
        pose['value'] = (p.x, p.y, p.z)
        odom = Odometry()
        odom.header = message.header
        odom.pose.pose = message.pose
        odom_pub.publish(odom)

    def on_goal(message):
        """操作员目标：降维成 PointStamped 给 FAR，解除 halted，并重置到达判据。

        z 原样带过——上游 `is_multi_layer=true` 时才不会把它压回地面高度。

        新目标当场发一帧 `arrived=false`：上一任务若已判到达，latch 上留着 true，
        BT 再来一次 `WaitArrival` 会在第一拍就成立。`bt_console.cpp:1065-1070` 的
        `arrivalCallback` 是直接赋值（`arrival_signal = msg->data`），回 false 是安全的。
        """
        if atomic_only:
            # ★正式原子模式：legacy `/nav/global/goal` 不得改任何控制状态★（裁决④）——
            # 目标、身份、重新武装（解除 halted）三件事必须由**同一条 goal_task** 决定。
            state.legacy_goal_ignored += 1
            return
        p = message.pose.position
        apply_goal((p.x, p.y, p.z), message.header)

    def apply_goal(xyz, header=None):
        """目标生效的唯一实现：清 halted + 重置到达判据 + 记 target + 下发给 FAR。

        atomic 模式下只有 `goal_task` 能走到这里；legacy goal 被挡在 `on_goal` 入口。
        """
        state.on_goal(xyz)
        state.set_target(xyz)             # 留作"旧航点晚到"的几何判据
        # ★身份必须先于发布★（裁决①）：先分配编号、先记录请求时刻并清掉上一轮结果缓存，
        # 再往 FAR 发目标。反过来的话，一条足够快的结果可能在我们登记之前就带着新 seq 到达，
        # 而 `request_seq` 还是旧值 —— 那就是"结果先到、身份后补"的时序洞。
        # ★编号先于发布★：先拿到 request_id、先登记请求（清上一轮结果缓存），再发出去。
        rid = state.next_request_id()
        state.on_goal_request(rospy.get_time())
        if arrival_pub is not None:
            arrival_pub.publish(Bool(data=False))
        far_task_pub.publish(String(data=json.dumps(
            {'request_id': rid, 'x': float(xyz[0]), 'y': float(xyz[1]), 'z': float(xyz[2]),
             'frame': (header.frame_id if header is not None else 'map') or 'map'},
            ensure_ascii=False)))
        # 占位帧用 BT 认的瞬态名（见 `BT_TRANSIENT_REASONS` 上方的注释），
        # 否则 `WaitForPath` 会在暖机这一拍判 FAILURE。
        publish_status(status_json(False, 0, WARMUP_PLAN_REASON, detail='E_FAR_WARMUP'))

    def publish_task(pose_value, waypoint, now=None, payload=None):
        """发一帧原子任务。返回是否真的发了（便于测试与读数）。"""
        payload = payload if payload is not None else \
            state.refresh_frame(pose_value, now)
        if payload is None:
            return False
        path_task_pub.publish(String(data=json.dumps(payload, ensure_ascii=False)))
        return True

    def on_task_identity(message, source='goal_task'):
        """BT 的任务身份。★单一权威输入★：`goal_task`（身份+目标同一条消息）。

        `goal_meta` 是 legacy 旁路：只在**还没见过任何 goal_task** 时用来兜底，
        一旦原子通道建立就永久让位（计数 `legacy_identity_ignored`）——
        否则"目标来自 legacy goal、身份来自 goal_meta"这种两条消息拼出来的任务，
        正是跨话题不保序时会把 A 的身份配到 B 的目标上的那类错误。
        """
        try:
            payload = json.loads(message.data)
        except Exception:
            return
        # ★正式原子模式禁止任何 legacy 回退★（2026-11-26 裁决②）：`atomic_only=true`（默认）时
        # `goal_meta`/legacy goal 一律不参与身份，从**启动第一帧**起就只认 `goal_task`。
        # 只有在显式 `~atomic_only:=false`（legacy 后端联调）时才允许"没见过原子消息就先兜底"。
        if source != 'goal_task' and (atomic_only or state.identity_source == 'goal_task'):
            state.legacy_identity_ignored += 1
            return
        now = rospy.get_time()
        if source == 'goal_task':
            payload = complete_task_identity(payload, frame, now, identity_defaults)
        result = state.on_task_identity(payload, now=now)
        if result in ('new', 'new_reference', 'same'):
            state.identity_source = source
        if result == 'stale':
            state.stale_waypoints += 1
        # ★同一条 goal_task 同时决定身份与目标★（裁决④）：带 x/y/z 就地生效，
        # 不再依赖另一条 legacy PoseStamped 去解除 halted / 下发 FAR 目标点。
        # ★只有 `new` 才生效★（裁决⑤）：同 mission 的重复 goal_task 必须幂等——
        # 不能因为又收到一条就 apply_goal 一遍（那会把 halted 解开、把已撤销的任务重新武装）。
        if source == 'goal_task' and result in ('new', 'new_reference'):
            try:
                xyz = (float(payload['x']), float(payload['y']), float(payload.get('z', 0.0)))
            except (KeyError, TypeError, ValueError):
                xyz = None
            if xyz is not None:
                apply_goal(xyz)

    def on_task_goal_meta(message):
        on_task_identity(message, source='goal_meta')

    def on_reach(message):
        """上游自报到达：**只记旁证，不写路径状态、不转发到达信号**。

        上游的判据是 `(odom - goal).norm() < converge_dist`（3D 范数，仓外
        `config/default.yaml` 为 0.5，`matterport.yaml` 为 0.25）。它比本适配器的
        `hypot(0.25, 0.30)=0.39` 更松，且没有可调的 `z_tol`——两套门限同时接到
        `/nav/bt/arrived` 上，谁松谁生效，等于没有 z_tol。所以到达由
        `state.poll_arrival` 一处判定，上游这条只留作旁证读数。

        ★ 也不要把它写到 `/global_path/status` ★ 那条话题是 BT `WaitForPath` 的判据：
        `ok=false` 配上不在白名单的 reason 会让它当场判失败（`bt_console.cpp:324-332`）。
        上游「还没到」是常态，与「这条路能不能用」无关。实测 BT 起来 2.56 s 就吃过一条
        `[bt] global path refused: E_FAR_NOT_REACHED`
        （`note/进度/v8/M5/26-11-22/evidence/b5_arrival2/budget3/launch.log`）。
        现在它只进 `far_reach` 字段，随下一帧路径状态带走。
        """
        state.far_reach = bool(message.data)

    def on_cancel(message):
        """外部取消（BT 是既有写者）：只让自己停，不回声。

        回声会让同一个 seq 出现两次发布，事后查日志分不出「谁停的」。
        """
        parts = message.data.split(':', 2)
        if len(parts) < 2 or not parts[0].isdigit() or parts[1] not in ('current', 'all'):
            return
        seq = state.on_cancel(int(parts[0]))
        # 取消即撤销：当前 mission 进撤销线，之后同编号的 goal_task 一律拒收（不重新武装）
        revoked = state.revoke(None, reason='cancel')
        publish_status(status_json(False, 0, 'E_FAR_CANCEL_RECEIVED', seq=seq,
                                   revoked_mission=revoked))

    def on_ack(message):
        confirmed = state.note_ack(message.data)
        if confirmed is None:
            return
        seq, outcome = confirmed
        publish_status(status_json(outcome == 'cancelled', 0,
                                   'ok' if outcome == 'cancelled' else 'E_FAR_CANCEL_' + outcome.upper(),
                                   seq=seq))

    rospy.Subscriber(cloud_topic, PointCloud2, on_cloud, queue_size=1)
    rospy.Subscriber(scan_in, PointCloud2, on_scan, queue_size=1)
    rospy.Subscriber(pose_topic, PoseStamped, on_pose, queue_size=2)
    rospy.Subscriber(goal_topic, PoseStamped, on_goal, queue_size=1)
    def on_far_goal_path(message):
        """FAR 的规划结果：`/global_path` 的终点就是它这次真正去规划的目标。

        只用它的**时间戳与终点**做请求/结果关联，不用它当路径来源（路径来源是 `/way_point`）。
        """
        if not message.poses:
            return
        end = message.poses[-1].pose.position
        state.on_far_path(message.header.stamp.to_sec(), (end.x, end.y, end.z))

    # ★防自环★：`path_topic`（本模块的输出）若与结果话题同名，订阅到的就是自己发的路径，
    # 关联判据会永远成立——那不是校验，是自证。发现同名直接拒绝订阅并报错。
    if far_path_topic.strip() == str(path_topic).strip():
        rospy.logerr('far_result_topic(%s) 与 path_topic 同名：结果关联不可用，已停止订阅',
                     far_path_topic)
    else:
        rospy.Subscriber(far_path_topic, Path, on_far_goal_path, queue_size=2)
    rospy.Subscriber(task_topic, String, on_task_identity, queue_size=5)
    rospy.Subscriber(legacy_task_topic, String, on_task_goal_meta, queue_size=5)
    def on_waypoint_tagged(message):
        """★唯一结果入口★：JSON 里带 request_id（FAR 受理请求时绑定、随结果原样返回）。

        闸门在 `state.on_waypoint` 内部：编号不匹配就一条出口都不发、缓存不刷新，
        并把 `rejected_results` 加一（可独立观测，不依赖地形状态）。
        """
        try:
            payload = json.loads(message.data)
            pt = (float(payload['x']), float(payload['y']), float(payload.get('z', 0.0)))
            gen = int(payload.get('gen', 0))
            produced = float(payload['stamp']) if 'stamp' in payload else None
            res_frame = str(payload.get('frame', '') or '')
        except Exception:
            state.bad_results += 1
            state.rejected_results += 1
            publish_status(status_json(False, 0, 'E_FAR_BAD_RESULT'))
            return
        # 坐标系必须与工作系一致（不一致的结果不能当成本系的航点）
        if res_frame and res_frame != frame:
            state.bad_results += 1
            state.rejected_results += 1
            publish_status(status_json(False, 0, 'E_FAR_BAD_FRAME', detail=res_frame[:32]))
            return
        now = rospy.get_time()
        path_points, gait_points, text, task = state.on_waypoint(
            pose['value'], pt, request_id=payload.get('request_id'),
            now=now, result_gen=gen, produced_at=produced)
        publish_status(text)
        if not path_points:
            return
        stamp = rospy.Time.now()
        path_pub.publish(to_path(path_points, stamp))
        reference = state.waypoint_reference(state.reference_frame, now)
        if reference is not None:
            waypoint_stream_pub.publish(
                String(data=json.dumps(reference, ensure_ascii=False)))
        publish_task(pose['value'], pt, now=now, payload=task)
        gait_path_pub.publish(to_path(gait_points, stamp))

    def on_waypoint_unnamed(message):
        """无身份入口（`/way_point` 原样）：只计数 + 报状态，**不产生任何出口**。
        保留订阅是为了让"有人还在发无身份结果"这件事可见，而不是静默丢弃。"""
        # 只计数，**不发 status**：`/global_path/status` 是 BT `WaitForPath` 的判据，
        # 兼容话题上的无身份消息不该把正式任务判成失败。
        # ★无名/兼容消息不计入 rejected_results★（2026-11-27 真人指出）：
        # 之前两者都加，于是"总拒绝数"里混进了兼容话题的流量，身份验收的
        # "本次注入被拒了几条"根本无法归因——注入一条、兼容来一条，总数照样够。
        # 现在分开记账：unnamed 单独一栏，rejected 只统计**带身份的拒绝**。
        state.unnamed_results += 1

    rospy.Subscriber(far_tagged_topic, String, on_waypoint_tagged, queue_size=5)
    rospy.Subscriber(waypoint_topic, PointStamped, on_waypoint_unnamed, queue_size=1)
    rospy.Subscriber(reach_topic, Bool, on_reach, queue_size=1)
    rospy.Subscriber(cancel_topic, String, on_cancel, queue_size=1)
    rospy.Subscriber(ack_topic, String, on_ack, queue_size=1)

    publish_status(status_json(True, 0, 'ok', waiting=True))
    rate = rospy.Rate(5.0)
    refresh = {'at': -1e9}
    while not rospy.is_shutdown():
        now = rospy.get_time()
        # ★同版本几何刷新★：两点路径的首点必须跟着位姿走（FAR 的输入是实时位姿），
        # 但**不许**推进 path_revision —— 位姿变化不是新任务。下游据此只换首点、不重置执行。
        if (refresh_hz > 0 and state.mission is not None and state.last_waypoint is not None
                and pose['value'] is not None and now - refresh['at'] >= 1.0 / refresh_hz):
            refresh['at'] = now
            publish_task(pose['value'], state.last_waypoint, now=now)
        stale_status = state.stale(now, timeout_s)
        if stale_status is not None:
            publish_status(stale_status)
            # 航点断了就自己发一次取消（故障停止手段），并记住 seq 等 ack
            # 独立变量：frame 是 main 闭包里的世界坐标系名，绝不能被取消报文覆盖
            _cancel_seq, cancel_payload = state.request_cancel(now, 'far_waypoint_stale')
            cancel_pub.publish(String(data=cancel_payload))
            # ★失效广播：单独一帧、revision 前进、poses 清空★（安全信号不参与去重/限频）
            invalidation = state.invalidate('far_waypoint_stale')
            if invalidation is not None:
                path_task_pub.publish(String(data=json.dumps(invalidation, ensure_ascii=False)))
            state.last_waypoint_at = now            # 同一轮故障只触发一次
        unacked = state.ack_timeout(now, cancel_ack_timeout_s)
        if unacked is not None:
            publish_status(unacked)
        # 到达判定放在本节点：5 Hz 比上游 2.5 Hz 更密，且只在结果翻转时发一帧
        arrived, changed = state.poll_arrival(pose['value'])
        if changed and arrived is not None and arrival_pub is not None:
            arrival_pub.publish(Bool(data=arrived))
            # ★ `ok` 不能因为「还没到达」变假 ★ `/global_path/status` 是 BT `WaitForPath`
            #   的判据（`bt_console.cpp:315-332`），status=false 配一个不在白名单的 reason
            #   会被读成路径失败。「未到达」在行驶中本来就是常态，与路径质量无关；
            #   到达语义只走 `/nav/bt/arrived`，状态帧里留 `arrived` 作读数。
            #   还没出过路径时给瞬态名，避免 `ok=true, points=0` 把 BT 拖到 30 s 超时。
            publish_status(status_json(True, state.waypoint_count,
                                       'ok' if state.waypoint_count > 0 else WARMUP_PLAN_REASON,
                                       arrived=arrived, task=task_readings()))
        rate.sleep()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
