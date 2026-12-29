#!/usr/bin/env python3
"""ROS1 adapter for the native space-time planner; explicit map-frame 3D IO.

Separate wall-clock controller and planning loops ensure a slow/failed planner
cannot keep an old nonzero command alive. The optional plain-Twist output is a
validated yaw-plane body adapter; the stamped 3D stream remains in map coordinates.
"""
import json
import math
import multiprocessing as mp
import queue
from contextlib import contextmanager
from pathlib import Path
import sys
import threading
import time

# 2026-11-18（M9）：实现已拆到 ros_node_{signals,inputs,control}，本文件是 façade。
# 下面这些 re-export 让 9 处外部导入（import ros_node / from ros_node import X）零改动。
import local_native as native
import cancel_policy
try:
    import gait_switch
except ModuleNotFoundError:  # 跟踪模块已迁至 tracking：复用 façade 的解析
    native._tracking_module()
    import gait_switch
import route_execution
from contact_egress import ContactEgress, simulation_contact_egress

try:
    import pose_safety  # noqa: F401  已安装或已在 PYTHONPATH 上
except ModuleNotFoundError:  # 源码树直跑：按标记找仓根，不数层数
    for _p in Path(__file__).resolve().parents:
        _c = _p / 'navigation/algorithms/common/pose_safety'
        if _c.is_dir():
            sys.path.insert(0, str(_c))
            break
from pose_safety import (PoseError, PoseFreshness, finite_number, finite_vector,
                                map_to_body_planar, normalized_quaternion)



# ── re-export（façade 契约：外部按旧名取用，导入路径与符号名都不变）──────────────
from ros_node_signals import (  # noqa: F401
    NON_LATCHING, freshness, feedback_at, feedback_uncertainty, stop_reason,
    map_from_message, _local_pose_reason, task_arrival)
from ros_node_inputs import (  # noqa: F401
    PlannerWorker, LocalPoseInput, ClockWaiter, simulation_pose_clock_wait,
    simulation_thread_switch, accept_pose_with_clock_wait, _planner_worker)
from ros_node_control import (  # noqa: F401
    LocalControl, finalize_output, publish_output)

# ★任务参考类型★：与 docs/contracts/task_lifecycle.md §2 的 reference_type 同枚举。
# 只有 `none`（无路径参考的原子任务）启用任务级到达终态；缺省按 `path` 保守处理。
REFERENCE_TYPES = ('path', 'waypoint_stream', 'trajectory', 'none')


def accept_goal(shared, message, meta=None):
    """接收目标。**任务身份看 meta（mission/revision/waypoint/generation），不看 header.seq**。

    为什么不用 header.seq：ROS1 的 publisher 会把它改写成"该 publisher 的消息计数"
    （实测 rospy 发 seq=100/101/102，订阅端收到 1/2/3），因此每次**重发**都会变成新 seq，
    把"同一任务的滚动重发"误判成新任务、不断重置规划。

    meta 规则（四元组 (mission_id, path_revision, waypoint_index, execution_generation)）：
      · mission_id <= revoked_mission          → 撤销过的任务，拒绝（与时间戳无关）
      · mission_id < 当前                       → 旧任务，拒绝
      · 同一任务：generation/revision 回退      → 拒绝；四元组与当前完全相同 → **重复消息，忽略且不重置**
      · 同一任务：waypoint 前进或 revision 前进 → 接受（这是正常的推进/滚动重规划）
      · mission_id > 当前                       → 新任务，接受
    无 meta 时退回旧的 seq 语义（兼容历史单测与未接 meta 的调用）。
    """
    shared.setdefault('mission_id', 0)
    shared.setdefault('path_revision', 0)
    shared.setdefault('waypoint_index', 0)
    shared.setdefault('exec_gen', 0)
    shared.setdefault('revoked_mission', -1)

    if meta is not None:
        m = int(meta.get('mission_id', 0))
        r = int(meta.get('path_revision', 0))
        w = int(meta.get('waypoint_index', 0))
        g = int(meta.get('execution_generation', 0))
        if m <= int(shared.get('revoked_mission', -1)):
            shared.update(last_error='E_LOCAL_TASK_REVOKED')
            return False
        cur_m = int(shared.get('mission_id', 0))
        if m < cur_m:
            shared.update(last_error='E_LOCAL_STALE_MISSION')
            return False
        if m == cur_m:
            if g < int(shared.get('exec_gen', 0)) or r < int(shared.get('path_revision', 0)):
                shared.update(last_error='E_LOCAL_STALE_TASK_VERSION')
                return False
            if (r, w, g) == (int(shared.get('path_revision', 0)),
                             int(shared.get('waypoint_index', 0)),
                             int(shared.get('exec_gen', 0))) and shared.get('goal') is not None:
                # ★重复消息：什么都不做★（不能重置 generation、不能清 stop 锁存）
                return False
        reference_type = meta.get('reference_type', 'path')
        if reference_type not in REFERENCE_TYPES:
            shared.update(last_error='E_LOCAL_TASK_MALFORMED')
            return False
        if message.header.frame_id != 'map':
            shared.update(goal=None, last_error='E_LOCAL_FRAME')
            return False
        p = message.pose.position
        shared.update(goal=(p.x, p.y, p.z), generation=shared['generation'] + 1, result=None,
                      stop_latched=False, stop_reason=None, last_error='ok',
                      cancel_requested=False, cancel_seq=0, cancel_reason=None,
                      mission_id=m, path_revision=r, waypoint_index=w, exec_gen=g,
                      reference_type=reference_type, task_complete=False, task_complete_at=0.0,
                  last_underlying_reason=None)
        return True

    """legacy（无 meta）：沿用 header.seq 语义"""
    if message.header.frame_id != 'map':
        shared.update(goal=None, last_error='E_LOCAL_FRAME')
        return False
    # 任务身份：goal 的 header.seq 由上游写成"任务代次"。开启 require_goal_seq 后，
    # 代次必须严格大于已接受的代次 —— 这样即便旧任务带着更新的时间戳回来，也进不来。
    if shared.get('require_goal_seq'):
        seq = int(getattr(message.header, 'seq', 0) or 0)
        last = int(shared.get('last_goal_seq') or 0)
        if seq != 0 and seq <= last:
            shared.update(last_error='E_LOCAL_STALE_GOAL')
            import rospy as _r
            _r.logwarn('[local] goal REJECTED stale: seq=%d last=%d stop_latched=%s',
                       seq, last, shared.get('stop_latched'))
            return False
        if seq > last:
            shared['last_goal_seq'] = seq
    p = message.pose.position
    try:
        import rospy as _r
        _r.loginfo('[local] goal ACCEPTED seq=%d (last=%d)', int(getattr(message.header, 'seq', 0) or 0),
                   int(shared.get('last_goal_seq') or 0))
    except Exception:
        pass
    shared.update(goal=(p.x, p.y, p.z), generation=shared['generation'] + 1, result=None,
                  stop_latched=False, stop_reason=None, last_error='ok',
                  cancel_requested=False, cancel_seq=0, cancel_reason=None,
                  reference_type='path', task_complete=False, task_complete_at=0.0,
                  last_underlying_reason=None)
    return True

def accept_task_json(shared, payload, require_task_meta=True):
    """★原子任务消息★：`{mission_id, path_revision, waypoint_index, execution_generation, x, y, z, yaw}`。

    为什么要它：ROS 的**不同 topic 之间没有保序保证**，`meta` + `payload` 两条消息配对在
    拥塞/重连时会错配（把 A 的身份配到 B 的位姿上，或丢 meta 后回退到 header.seq——而 header.seq
    会被 publisher 覆写成消息计数，根本不是任务身份）。所以把身份与位姿放进**同一条消息**，
    要么一起到、要么都不到。
    """
    if not isinstance(payload, dict) or 'mission_id' not in payload:
        shared.update(last_error='E_LOCAL_NO_TASK_IDENTITY')
        return False
    try:
        pose = (float(payload['x']), float(payload['y']), float(payload.get('z', 0.0)))
        meta = {k: int(payload.get(k, 0)) for k in
                ('mission_id', 'path_revision', 'waypoint_index', 'execution_generation')}
    except (KeyError, TypeError, ValueError):
        shared.update(last_error='E_LOCAL_TASK_MALFORMED')
        return False
    # ★显式任务语义★：不猜 path_revision，也不看支撑关联容差；缺省按 path 保守处理。
    reference_type = payload.get('reference_type', 'path')
    if reference_type not in REFERENCE_TYPES:
        shared.update(last_error='E_LOCAL_TASK_MALFORMED')
        return False
    return accept_goal_meta(shared, pose, meta, reference_type=reference_type)


def accept_goal_meta(shared, pose, meta, reference_type='path'):
    """按四元组接受一个目标（位姿已是 (x,y,z) 形式，不再从消息里取）。"""
    m = int(meta.get('mission_id', 0))
    r = int(meta.get('path_revision', 0))
    w = int(meta.get('waypoint_index', 0))
    g = int(meta.get('execution_generation', 0))
    if m <= int(shared.get('revoked_mission', -1)):
        shared.update(last_error='E_LOCAL_TASK_REVOKED')
        return False
    cur_m = int(shared.get('mission_id', 0))
    if m < cur_m:
        shared.update(last_error='E_LOCAL_STALE_MISSION')
        return False
    if m == cur_m:
        if g < int(shared.get('exec_gen', 0)) or r < int(shared.get('path_revision', 0)):
            shared.update(last_error='E_LOCAL_STALE_TASK_VERSION')
            return False
        if (r, w, g) == (int(shared.get('path_revision', 0)),
                         int(shared.get('waypoint_index', 0)),
                         int(shared.get('exec_gen', 0))) and shared.get('goal') is not None:
            return False                      # 重复消息：忽略且不重置
    shared.update(goal=pose, generation=shared['generation'] + 1, result=None,
                  stop_latched=False, stop_reason=None, last_error='ok',
                  cancel_requested=False, cancel_seq=0, cancel_reason=None,
                  mission_id=m, path_revision=r, waypoint_index=w, exec_gen=g,
                  reference_type=reference_type, task_complete=False, task_complete_at=0.0,
                  last_underlying_reason=None)
    return True


# ★原生参考类型（R3-02 分型接线）★：TypeId 是权威，通道只是传输方式。
# 唯一权威在公共注册表（navigation/interfaces/type_registry.json + validator.REFERENCE_TYPES）。
# 这里不复用 import 而是留常量，是因为**未换版的安装空间里公共包还是旧版**：
# 节点 import 新符号会直接起不来，等于用"契约收敛"打停了正在跑的链。
# 真值一致性由 navigation/interfaces/tests/test_reference_type_ids.py 扫描本文件守住，
# 任何一侧漂移即红——门禁在，但运行时不依赖安装版本。
REFERENCE_SCHEMAS = {
    'v9.route/1': 'path',
    'v9.waypoint_stream/1': 'waypoint_stream',
    'v9.trajectory/1': 'trajectory',
}


def _reference_pose(raw):
    """参考里的位姿可以是 [x,y,z] 或 {x,y,z}；其它形式一律视为非法。"""
    if isinstance(raw, (list, tuple)) and len(raw) >= 3:
        values = raw[:3]
    elif isinstance(raw, dict):
        values = [raw.get('x'), raw.get('y'), raw.get('z')]
    else:
        return None
    try:
        point = tuple(float(v) for v in values)
    except (TypeError, ValueError):
        return None
    return point if all(math.isfinite(v) for v in point) else None


def accept_reference(shared, payload, channel_type, now, config=None):
    """按原生参考契约消费一条 Route / WaypointStream / Trajectory。

    ★不做"兼容位姿"简化★：身份、地图、修订、代次、序号、时效、支撑都要对得上，
    任何一项不成立就拒绝并写明确错误码（调用方可据此诊断，而不是看到一条能跑的点）。
    真正下发仍是**一个下一个航点**——局部执行只走一段，但语义来自原生参考本身。

    ★参考错误单独留痕★（R3-02）：控制循环每帧会覆写 `last_error`（无任务时写
    `E_LOCAL_NOT_READY`），只靠它会让"某条参考被拒"这件事在 status 上闪一帧就消失，
    现场与负控都抓不到。因此拒绝时同时写 `reference_error` / `reference_error_at`，
    该字段只由本函数维护，规划循环不覆盖；接受成功时清空。
    """
    def reject(code, detail=None):
        route_execution.clear_pending(shared, revoke=True)
        shared.update(last_error=code, reference_error=code, reference_error_at=now,
                      reference_error_detail=detail or code)
        return False

    if not isinstance(payload, dict):
        return reject('E_LOCAL_REFERENCE_MALFORMED')
    type_id = payload.get('type_id')
    expected = REFERENCE_SCHEMAS.get(type_id)
    if expected is None:
        return reject('E_LOCAL_REFERENCE_TYPE')
    if expected != channel_type:
        # 同一份内容从错误通道进来：拒绝，不按通道降级解释。
        return reject('E_LOCAL_REFERENCE_CHANNEL')
    if channel_type == 'path':
        return route_execution.accept_route(shared, payload, now, accept_goal_meta, config)
    route_execution.clear_pending(shared, revoke=True)
    if shared.get('route_execution'):
        return reject('E_LOCAL_REFERENCE_CHANNEL')
    identity = payload.get('identity') if isinstance(payload.get('identity'), dict) else {}
    mission = int(identity.get('mission_id') or payload.get('mission_id') or 0)
    revision = int(identity.get('path_revision') or payload.get('path_revision') or 0)
    generation = int(identity.get('execution_generation')
                     or payload.get('execution_generation') or 0)
    if mission <= 0:
        return reject('E_LOCAL_REFERENCE_IDENTITY')
    current_map = shared.get('map') or {}
    wanted_map = payload.get('map_id') or identity.get('map_id')
    if wanted_map and current_map.get('map_id') and wanted_map != current_map.get('map_id'):
        return reject('E_LOCAL_REFERENCE_MAP')
    wanted_version = payload.get('map_version') or identity.get('map_version')
    if wanted_version and shared.get('map_version'):
        if int(wanted_version) != int(shared['map_version']):
            return reject('E_LOCAL_REFERENCE_MAP_VERSION')
    validity = payload.get('validity') if isinstance(payload.get('validity'), dict) else {}
    valid_until = payload.get('valid_until', validity.get('valid_until'))
    if valid_until is not None:
        try:
            if float(valid_until) <= float(now):
                return reject('E_LOCAL_REFERENCE_EXPIRED')
        except (TypeError, ValueError):
            return reject('E_LOCAL_REFERENCE_MALFORMED')
    if channel_type == 'waypoint_stream':
        seq = int(payload.get('seq') or 0)
        previous = int((shared.get('reference') or {}).get('seq') or -1)
        if seq and seq <= previous:
            # 乱序/重复的滚动航点：丢弃旧帧，绝不倒退执行。
            return reject('E_LOCAL_REFERENCE_SEQ')
    waypoints = payload.get('waypoints')
    if not isinstance(waypoints, list) or not waypoints:
        return reject('E_LOCAL_REFERENCE_EMPTY')
    index = int(payload.get('waypoint_index')
                or identity.get('waypoint_index') or 0)
    if index < 0 or index >= len(waypoints):
        return reject('E_LOCAL_REFERENCE_INDEX')
    item = waypoints[index]
    if isinstance(item, dict):
        point = _reference_pose(item.get('pose') or item.get('xyz') or item)
        surface = item.get('surface_id')
    else:
        point = _reference_pose(item)
        # 兼容滚动参考的逐点支撑面是可选的第 4 个元素。
        surface = (item[3] if isinstance(item, (list, tuple)) and len(item) > 3
                   and isinstance(item[3], str) else None)
    if point is None:
        return reject('E_LOCAL_REFERENCE_MALFORMED')
    meta = {'mission_id': mission, 'path_revision': revision,
            'waypoint_index': index, 'execution_generation': generation}
    accepted = accept_goal_meta(shared, point, meta, reference_type=expected)
    if not accepted:
        return False
    shared['reference'] = {
        'type_id': type_id, 'reference_type': expected, 'source': channel_type,
        'mission_id': mission, 'path_revision': revision,
        'execution_generation': generation, 'waypoint_index': index,
        'waypoints': len(waypoints), 'seq': int(payload.get('seq') or 0),
        'valid_until': valid_until, 'map_id': wanted_map,
        'map_version': wanted_version, 'surface_id': surface}
    shared.update(reference_error=None, reference_error_at=now)
    return True


def accept_legacy_goal(shared, message, meta, require_task_meta):
    """legacy 目标通道：原子身份模式下静默忽略，不写 reason、不污染状态。

    为什么不再写 `E_LOCAL_NO_TASK_IDENTITY`：开启 `require_task_meta` 后，控制目标的
    唯一入口是 `/nav/local/goal_task`（身份与位姿同一条消息）。legacy `/nav/local/goal`
    没有身份，路径节点在 atomic_mode 下本就不该发；历史上偶发的 legacy 帧会把
    已由原子任务确立的 `ok` 状态刷成"无任务身份"，现场看起来像车自己停了。
    ★这不放宽身份校验★：真正下发目标仍只认 goal_task 的 mission_id，
    无身份消息一律不接受，只是不再伪造一条失败原因。
    """
    if require_task_meta:
        return False
    return accept_goal(shared, message, meta)


def drop_task_on_pose_invalid(shared, now_wall, threshold_s, now_ros=None):
    """★定位持续失效 ⇒ 当前任务作废★（真人裁决 2026-11-26）。

    语义：定位失效后当前任务作废，**定位恢复不等于运动授权恢复**——恢复后必须收到
    合法的新任务（`header.seq` 代次更高的 goal）才能重新武装。

    只由"**持续**失效"触发（`threshold_s` 内一直有 pose_error）：
    单帧抖动就清任务会破坏正常连续步进，所以这里用超时而不是即时。
    """
    if not shared.get('pose_error'):
        return False
    # 已完成任务的终态已锁存，不因后续定位丢失改写成功结论（故障仍在 status/新鲜度上可见）。
    if shared.get('task_complete') and shared.get('stop_latched'):
        return False
    since = shared.get('pose_invalid_since')
    if since is None or (now_wall - since) < threshold_s:
        return False
    if shared.get('goal') is None and shared.get('stop_latched'):
        return False                      # 已经作废过，别反复推代次
    # ★把当前任务记为已撤销★：之后任何 <= 它的 mission 都不许复活（与 seq/时间戳无关）
    had_pending = shared.get('pending_route') is not None
    route_execution.clear_pending(shared, revoke=True)
    shared['revoked_mission'] = max(int(shared.get('revoked_mission', -1)),
                                    int(shared.get('mission_id', 0)))
    shared.update(goal=None, result=None, result_generation=-1,
                  stop_latched=True, stop_reason='E_LOCAL_LOCALIZATION_LOST',
                  generation=shared['generation'] + 1,
                  cancel_requested=True, last_error='E_LOCAL_LOCALIZATION_LOST')
    if had_pending:
        shared.update(
            reference_error='E_LOCAL_LOCALIZATION_LOST',
            reference_error_at=now_ros,
            reference_error_detail='localization_lost_while_pending')
    return True


def accept_worker_result(shared, payload, wall_now):
    """Old in-flight results cannot resurrect an invalidated pose/clock epoch.

    ★任务有效性在**所有出口**都校验★（真人 2026-11-26 第 3 条）：除了代次，
    还要求该结果所属 mission 未被撤销 —— 否则"取消/定位失效之后"的晚到结果仍可能发出路径。
    """
    if (payload['generation'] != shared['generation'] or shared.get('pose_error')
            or shared['stop_latched']):
        return False
    if int(shared.get('mission_id', 0)) <= int(shared.get('revoked_mission', -1)):
        return False
    if payload['ok']:
        result = payload.get('result')
        if not isinstance(result, dict) or not finite_number(result.get('valid_until')):
            shared.update(result=None, last_error='E_LOCAL_INPUT')
            return False
        plan_ms = payload.get('plan_ms')
        shared.update(result=payload['result'], result_at=wall_now,
                      result_generation=payload['generation'], last_error='ok',
                      plan_ms=plan_ms,
                      plan_ms_max=max(shared.get('plan_ms_max', 0.), plan_ms or 0.))
        return True
    shared.update(result=None, last_error=payload['error'], last_error_detail=payload.get('message'))
    return False

def publish_worker_result(shared, payload, pose_input, lock, ros_clock, wall_clock,
                          path_pub, string_type):
    """Serialize outside the lock, then accept/publish atomically with revocation."""
    encoded = None
    try:
        if payload['ok']:
            encoded = json.dumps(payload['result'], allow_nan=False)
    except (KeyError, TypeError, ValueError, OverflowError):
        payload = dict(payload, ok=False, error='E_LOCAL_INPUT', message='invalid planner serialization')
    with lock:
        pose_input.check(ros_clock(), wall_clock())
        if accept_worker_result(shared, payload, wall_clock()):
            path_pub.publish(string_type(data=encoded))
            return True
    return False

def initialize_local_node(rospy):
    """Request low-latency simulated time before its first TCPROS connection.

    rospy shares one subscriber implementation per resolved topic. Its later
    default-False subscribers do not clear an already enabled TCP_NODELAY.
    Keep the returned handle alive until the node stops, including reconnects.
    """
    clock_transport = None
    if rospy.get_param('/use_sim_time', False) is True:
        if rospy.core.is_initialized():
            raise ValueError('simulation clock transport requires a fresh node process')
        from rosgraph_msgs.msg import Clock
        clock_transport = rospy.Subscriber('/clock', Clock, None,
                                           queue_size=1, tcp_nodelay=True)
    try:
        rospy.init_node('nav_native_local_planner')
        if (clock_transport is not None and
                clock_transport.resolved_name != rospy.resolve_name('/clock')):
            raise ValueError('clock remapping changed during node initialization')
    except BaseException:
        if clock_transport is not None:
            clock_transport.unregister()
        raise
    return clock_transport

def _bool_param(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in ('1', 'true', 'yes', 'on')
    return bool(value)



def main():
    import rospy
    from geometry_msgs.msg import PoseStamped, Twist, TwistStamped
    from std_msgs.msg import Bool, String

    clock_transport = initialize_local_node(rospy)
    sim_clock_value = rospy.get_param('/use_sim_time', False)
    sim_clock = bool(sim_clock_value)
    lockstep_command = bool(rospy.get_param('~lockstep_command', False))
    clock_event = threading.Event()
    clock_sec = [None]
    plan_sim_tick_s = float(rospy.get_param('~plan_sim_tick_s', 0.))
    if plan_sim_tick_s < 0:
        raise ValueError('plan_sim_tick_s must be non-negative')
    config = native.Config(**rospy.get_param('~experimental_config', {}))
    config.validate()
    for _note in config.migration_notes():
        rospy.logwarn('[local] 配置迁移提示：%s', _note)
    max_age = float(rospy.get_param('~input_max_age_s', 1.0))
    require_goal_seq = bool(rospy.get_param('~require_goal_seq', False))
    # ★安全模式：任务身份必须是原子消息★（默认开）；关掉才会退回 legacy 的 PoseStamped+seq
    require_task_meta = bool(rospy.get_param('~require_task_meta', True))
    # 定位持续失效多久才作废任务（秒）。必须 > 正常帧间隔（~0.1 s），又与"位姿最大龄期"同一量级。
    task_drop_after_s = float(rospy.get_param('~task_drop_after_s', 0.8))
    if not math.isfinite(max_age) or max_age <= 0:
        raise ValueError('input_max_age_s must be positive')
    wall_watchdog_s = float(rospy.get_param('~wall_watchdog_s', max(5., 4. * config.validity_s)))
    if not math.isfinite(wall_watchdog_s) or wall_watchdog_s <= 0:
        raise ValueError('wall_watchdog_s must be positive')
    cancel_topic = rospy.get_param('~cancel_topic', '/nav/local/cancel')
    cancel_ack_topic = rospy.get_param('~cancel_ack_topic', '/nav/local/cancel_ack')
    gait_hold = None
    gait_desired_topic = chassis_status_topic = None
    if bool(rospy.get_param('~gait_hold_enable', False)):
        # Stop-before-switch: the planner owns velocity, the chassis bridge owns
        # the gait. Hold zero until the bridge reports the requested gait active.
        gait_hold = gait_switch.GaitSwitchHold(
            settle_s=rospy.get_param('~gait_hold_settle_s', 0.5),
            timeout_s=rospy.get_param('~gait_hold_timeout_s', 5.0),
            status_stale_s=rospy.get_param('~chassis_status_stale_s', 1.5))
        gait_desired_topic = rospy.get_param('~gait_desired_topic', '/nav/chassis/gait')
        chassis_status_topic = rospy.get_param('~chassis_status_topic', '/nav/chassis/status')
    map_path = rospy.get_param('~map_json', '')
    map_topic = rospy.get_param('~map_topic', '')
    if not map_path and not map_topic:
        raise ValueError('map_json or map_topic is required')
    profile_path = rospy.get_param('~robot_profile_json', '')
    profile = None
    if profile_path:
        with open(profile_path, encoding='utf-8') as stream:
            profile = json.load(stream)
    traversability_view = None
    traversability_view_path = rospy.get_param('~traversability_view_json', '')
    require_traversability_view = _bool_param(rospy.get_param('~require_traversability_view', False))
    if traversability_view_path:
        try:
            from navigation_traversability.map_v1 import load_preflight_view
        except ModuleNotFoundError:
            for _p in Path(__file__).resolve().parents:
                _c = _p / 'navigation/algorithms/common/traversability'
                if _c.is_dir():
                    sys.path.insert(0, str(_c))
                    break
            from navigation_traversability.map_v1 import load_preflight_view
        execution_domain = str(rospy.get_param('~execution_domain', 'simulation'))
        if execution_domain != 'simulation':
            raise ValueError('traversability view is simulation-only; real robot is prohibited')
        traversability_view = load_preflight_view(
            traversability_view_path,
            profile_path=str(rospy.get_param('~traversability_profile_json', '') or profile_path or '') or None,
            policy_path=str(rospy.get_param('~traversability_policy_json', '') or '') or None,
            scenario=str(rospy.get_param('~traversability_scenario', '') or '') or None,
            execution_domain=execution_domain,
            target=str(rospy.get_param('~traversability_target', 'x86_sim')))
    elif require_traversability_view:
        raise ValueError('require_traversability_view requires traversability_view_json')
    # Missing localization or obstacle heartbeat is unsafe, including at startup.
    shared = {'pose': None, 'goal': None, 'pose_at': -1e100, 'obstacles': [],
              'pose_plan': None, 'pose_plan_at': -1e100, 'plan_ref_source': None,
              'reference_type': None, 'reference': None,
              'task_complete': False, 'task_complete_at': 0.0,
              'require_goal_seq': require_goal_seq, 'last_goal_seq': 0,
              'obstacles_at': -1e100, 'localization_at': -1e100, 'localization_ok': False,
              'result': None, 'result_at': -1e100, 'map': None, 'generation': 0,
              'result_generation': -1, 'last_error': 'E_LOCAL_NOT_READY', 'last_error_detail': None,
              'obstacle_key': None,
              'cancel_requested': False, 'cancel_seq': 0, 'cancel_reason': None,
              'pose_ros_stamp': 0., 'stop_latched': False, 'stop_reason': None,
              'plan_ms': None, 'plan_ms_max': 0., 'map_version': None,
              'gait_desired': None, 'chassis_gait': None, 'chassis_status_at': -1e100,
              'chassis_speed': None, 'chassis_refusal': None}
    lock = threading.Lock()
    plan_wake = threading.Event()
    execute_route = rospy.get_param('~route_execution', False)
    route_capability = {'robot_id': rospy.get_param('~robot_id', ''),
                        'capability_version': rospy.get_param('~capability_version', '')}
    if type(execute_route) is not bool or (execute_route and not all(
            isinstance(value, str) and value.strip() for value in route_capability.values())):
        raise ValueError('Route execution requires an explicit robot_id and capability_version')
    require_live_terrain = _bool_param(rospy.get_param('~require_live_terrain', False))
    if traversability_view is not None and not require_live_terrain:
        raise ValueError('traversability_view requires require_live_terrain=true')
    route_min_goal_m = float(rospy.get_param('~route_min_goal_m', 0.0))
    if not math.isfinite(route_min_goal_m) or route_min_goal_m < 0.0:
        raise ValueError('route_min_goal_m must be finite non-negative')
    live_pending_max_s = float(rospy.get_param('~live_pending_max_s', 5.0))
    if not math.isfinite(live_pending_max_s) or live_pending_max_s <= 0.0:
        raise ValueError('live_pending_max_s must be finite positive')
    if require_live_terrain and traversability_view is None:
        raise ValueError('require_live_terrain requires traversability_view_json')
    shared.update(route_execution=execute_route, route_capability=route_capability,
                  traversability_view=traversability_view,
                  require_traversability_view=require_traversability_view,
                  require_live_terrain=require_live_terrain,
                  live_wall_at=-1e100, live_wall_lease=0.0,
                  live_runtime=None,
                  route_min_goal_m=route_min_goal_m,
                  live_pending_max_s=live_pending_max_s)
    if require_traversability_view and not execute_route:
        raise ValueError('require_traversability_view requires route_execution=true')
    command_pub = rospy.Publisher(rospy.get_param('~command_topic', '/nav/local/cmd_vel_3d'),
                                  TwistStamped, queue_size=1)
    # Optional plain-Twist mirror for the real-robot safety mux, whose sources are
    # geometry_msgs/Twist. Empty (default) keeps the sim behaviour unchanged.
    twist_topic = rospy.get_param('~twist_topic', '')
    twist_pub = (rospy.Publisher(twist_topic, Twist, queue_size=1)
                 if twist_topic else None)
    pose_clock_wait_s = simulation_pose_clock_wait(
        rospy.get_param('~sim_pose_clock_wait_s', 0.), config, sim_clock_value,
        profile=profile, body_enabled=twist_pub is not None, lockstep_command=lockstep_command,
        max_age_s=max_age)
    contact_egress_enabled = simulation_contact_egress(
        rospy.get_param('~sim_contact_egress', False), sim_clock_value,
        profile=profile, body_enabled=twist_pub is not None)
    shared['sim_contact_egress'] = contact_egress_enabled
    pose_input = LocalPoseInput(shared, max_age, require_orientation=twist_pub is not None)
    path_pub = rospy.Publisher(rospy.get_param('~trajectory_topic', '/nav/local/trajectory'),
                               String, queue_size=1, latch=True)
    status_pub = rospy.Publisher(rospy.get_param('~status_topic', '/nav/local/status'),
                                 String, queue_size=1, latch=True)
    cancel_ack_pub = rospy.Publisher(cancel_ack_topic, String, queue_size=1)

    def on_clock(msg):
        with lock:
            clock_sec[0] = msg.clock.to_sec()
        clock_event.set()

    if lockstep_command:
        from rosgraph_msgs.msg import Clock
        rospy.Subscriber('/clock', Clock, on_clock, queue_size=1)

    pose_clock_waiter = ClockWaiter()

    def on_pose_clock(msg):
        pose_clock_waiter.publish()

    if pose_clock_wait_s > 0.:
        from rosgraph_msgs.msg import Clock
        rospy.Subscriber('/clock', Clock, on_pose_clock, queue_size=1)

    def on_pose(msg):
        with lock:
            error = accept_pose_with_clock_wait(
                pose_input, msg, lambda: rospy.Time.now().to_sec(), time.monotonic,
                wait_s=pose_clock_wait_s,
                sleep=pose_clock_waiter if pose_clock_wait_s > 0. else time.sleep,
                is_shutdown=rospy.is_shutdown)
            if error:
                plan_wake.set()

    def on_pose_plan(msg):
        """★规划参考点★：定位适配层已投影到支撑面的位姿，与连续 `pose` 语义分开。

        只作为**规划起点**的优先输入：缺失/过期时回落到 `pose`（不伪造高度），
        连续反馈、新鲜度与时钟仍只认 `pose`——因此不会靠它掩盖定位断流。
        """
        with lock:
            shared.update(pose_plan=(msg.pose.position.x, msg.pose.position.y, msg.pose.position.z),
                          pose_plan_at=time.monotonic())

    pending_meta = {'value': None}

    def on_goal_meta(msg):
        try:
            pending_meta['value'] = json.loads(msg.data)
        except Exception:
            pending_meta['value'] = None

    def on_goal(msg):
        if execute_route:
            return
        with lock:
            # ★原子身份模式：legacy goal 无身份，静默忽略且不刷失败原因★
            # （header.seq 会被 publisher 覆写，不可当身份；目标只认 goal_task 的 mission_id）
            if not accept_legacy_goal(shared, msg, pending_meta['value'], require_task_meta):
                return
            pending_meta['value'] = None
            plan_wake.set()

    def on_goal_task(msg):
        """原子任务：身份与位姿同一条消息（跨话题无保序，配对不可靠）。"""
        if execute_route:
            return
        try:
            payload = json.loads(msg.data)
        except Exception:
            with lock:
                shared.update(last_error='E_LOCAL_TASK_MALFORMED')
            return
        with lock:
            if accept_task_json(shared, payload):
                plan_wake.set()

    def _obstacle_map_state(values):
        """障碍必须与 local 当前地图同身份；缺身份不冒充已绑定。"""
        current = shared.get('map') or {}
        expected = {'map_id': current.get('map_id'),
                    'map_version': current.get('map_version'),
                    'source_sha256': (current.get('source') or {}).get('sha256')}
        if not expected['map_id']:
            return False, 'no_local_map'
        observed_any = False
        for item in values or []:
            if not isinstance(item, dict):
                continue
            observed = item.get('map')
            if observed is None:
                continue
            observed_any = True
            for key in ('map_id', 'map_version', 'source_sha256'):
                if observed.get(key) != expected[key]:
                    raise native.LocalError(
                        'E_LOCAL_OBSTACLES_MAP',
                        '%s %r != %r' % (key, observed.get(key), expected[key]))
        return observed_any, None

    def on_obstacles(msg):
        try:
            payload = json.loads(msg.data)
            values = payload['obstacles'] if isinstance(payload, dict) else payload
            verified, reason = _obstacle_map_state(values)
            native._obstacles(values)
            # Repeated heartbeat with identical prediction does not discard valid motion.
            key = json.dumps(payload, sort_keys=True, separators=(',', ':'))
            with lock:
                if key != shared['obstacle_key']:
                    shared.update(generation=shared['generation'] + 1, result=None)
                    plan_wake.set()
                shared['obstacles_cb'] = shared.get('obstacles_cb', 0) + 1
                shared.update(obstacles=values, obstacles_at=time.monotonic(), obstacle_key=key,
                              obstacles_map_verified=verified, obstacles_map_reason=reason)
            rospy.loginfo_throttle(5.0, '[local] obstacles ok: %d',
                                   len(values) if isinstance(values, (list, tuple)) else -1)
        except (ValueError, TypeError, KeyError, native.LocalError) as error:
            # 诊断：区分「回调没进」与「进了但解析失败」——两者都表现为
            # E_LOCAL_OBSTACLES_STALE，只靠 status 分不出来。
            rospy.logwarn_throttle(5.0, '[local] obstacles rejected: %s: %s',
                                   type(error).__name__, error)
            with lock:
                shared.update(obstacles_at=-1e100, result=None,
                              last_error='E_LOCAL_OBSTACLES_INVALID',
                              obstacles_map_verified=False, obstacles_map_reason='rejected')

    def on_localization(msg):
        with lock:
            shared.update(localization_ok=msg.data, localization_at=time.monotonic())
            if not msg.data:
                had_pending = shared.get('pending_route') is not None
                route_execution.clear_pending(shared, revoke=True)
                shared.update(result=None, generation=shared['generation'] + 1)
                if had_pending:
                    shared.update(
                        last_error='E_LOCAL_LOCALIZATION_LOST',
                        reference_error='E_LOCAL_LOCALIZATION_LOST',
                        reference_error_at=rospy.get_time(),
                        reference_error_detail='localization_lost_while_pending')
                plan_wake.set()

    def on_cancel(msg):
        parsed = cancel_policy.parse_cancel(msg.data)
        if parsed is None:
            rospy.logwarn_throttle(5.0, '[local] malformed cancel ignored: %s', msg.data[:80])
            return
        seq, scope, reason = parsed
        with lock:
            # ★取消＝任务撤销★：把当前 mission 记入撤销线，之后任何 revision 都不许复活
            shared['revoked_mission'] = max(int(shared.get('revoked_mission', -1)),
                                            int(shared.get('mission_id', 0)))
            route_execution.cancel_pending(shared, rospy.get_time())
            shared.update(cancel_requested=True, cancel_seq=seq, cancel_reason=reason,
                          goal=None, result=None,
                          generation=shared['generation'] + 1,
                          stop_latched=True, stop_reason='E_LOCAL_CANCELLED')
            plan_wake.set()
        cancel_ack_pub.publish(String(data=cancel_policy.ack_text(seq, 'cancelled')))
        rospy.logwarn('[local] cancel accepted seq=%d scope=%s', seq, scope)

    def on_map(msg):
        try:
            value = map_from_message(msg.data)
        except ValueError:
            with lock:
                shared.update(last_error='E_LOCAL_MAP_INVALID', result=None)
                plan_wake.set()
            return
        with lock:
            had_pending = shared.get('pending_route') is not None
            shared.update(map=value, map_version=value.get('map_version'),
                          generation=shared['generation'] + 1, result=None,
                          last_error='ok')
            if had_pending:
                route_execution.clear_pending(shared, revoke=True)
                shared.update(
                    last_error='E_LOCAL_REFERENCE_MAP',
                    reference_error='E_LOCAL_REFERENCE_MAP',
                    reference_error_at=rospy.get_time(),
                    reference_error_detail='map_changed_while_pending')
            plan_wake.set()

    if map_topic:
        rospy.Subscriber(map_topic, String, on_map, queue_size=1)
    rospy.Subscriber(rospy.get_param('~pose_topic', '/nav/local/pose'), PoseStamped, on_pose, queue_size=1)
    # 规划参考点（可选，缺失不阻止运行；只在规划起点处优先于连续 pose）
    pose_plan_topic = rospy.get_param('~pose_plan_topic', '/nav/local/pose_plan')
    if pose_plan_topic:
        rospy.Subscriber(pose_plan_topic, PoseStamped, on_pose_plan, queue_size=1)
    rospy.Subscriber(rospy.get_param('~goal_topic', '/nav/local/goal'), PoseStamped, on_goal, queue_size=1)
    # ★任务身份通道★（独立于 header.seq / timestamp）：path_goal 紧邻 goal 之前发布
    rospy.Subscriber(rospy.get_param('~goal_meta_topic', '/nav/local/goal_meta'),
                     String, on_goal_meta, queue_size=10)
    # ★原子任务通道（首选）★
    # ★原生参考三路（R3-02）★：Route / WaypointStream / Trajectory 分型消费，
    # 不再把完整路线压成一个兼容位姿。类型由 TypeId 决定，通道只做传输。
    reference_topics = (
        ('path', rospy.get_param('~route_topic', '/nav/local/route')),
        ('waypoint_stream', rospy.get_param('~waypoint_stream_topic',
                                            '/nav/local/waypoint_stream')),
        ('trajectory', rospy.get_param('~trajectory_ref_topic',
                                       '/nav/local/trajectory_ref')),
    )

    def on_reference(msg, channel):
        now = rospy.get_time()
        try:
            payload = json.loads(msg.data)
        except (TypeError, ValueError):
            # 非 JSON 也走同一条留痕路径：这是最基础的负控，不能只有 last_error
            # （控制循环下一帧就会把它覆盖掉，等于没记）。
            with lock:
                route_execution.clear_pending(shared, revoke=True)
                shared.update(last_error='E_LOCAL_REFERENCE_MALFORMED',
                              reference_error='E_LOCAL_REFERENCE_MALFORMED',
                              reference_error_at=now,
                              reference_error_detail='reference_json_invalid')
            return
        with lock:
            previous_generation = shared['generation']
            accept_reference(shared, payload, channel, now, config)
            if shared['generation'] != previous_generation:
                plan_wake.set()

    for _channel, _topic in reference_topics:
        rospy.Subscriber(_topic, String,
                         lambda msg, channel=_channel: on_reference(msg, channel),
                         queue_size=1)
    rospy.Subscriber(rospy.get_param('~goal_task_topic', '/nav/local/goal_task'),
                     String, on_goal_task, queue_size=10)
    rospy.Subscriber(rospy.get_param('~obstacles_topic', '/nav/local/obstacles'), String, on_obstacles, queue_size=1)
    rospy.Subscriber(rospy.get_param('~localization_topic', '/nav/local/localization_ok'),
                     Bool, on_localization, queue_size=1)
    rospy.Subscriber(cancel_topic, String, on_cancel, queue_size=1)
    if require_live_terrain:
        from navigation_traversability import live as live_module
        live_feed = live_module.LiveObservationFeed(traversability_view)
        live_feed_lock = threading.RLock()

        def _live_lease(validity):
            lease = max_age
            if (isinstance(validity, dict)
                    and isinstance(validity.get('max_age_s'), (int, float))
                    and not isinstance(validity.get('max_age_s'), bool)
                    and math.isfinite(float(validity['max_age_s']))
                    and float(validity['max_age_s']) > 0):
                lease = max(max_age, float(validity['max_age_s']))
            return lease

        def _apply_live_result_locked(result, elapsed_ms=None):
            evaluation = result['evaluation']
            lease = _live_lease(result.get('validity'))
            received_wall = time.monotonic()
            runtime = live_module.make_live_runtime(
                evaluation, result.get('heartbeat'),
                received_wall, snapshot=result.get('snapshot'))
            runtime['received_wall'] = received_wall
            with lock:
                shared['live_evaluation'] = evaluation
                shared['live_runtime'] = runtime
                shared['live_wall_at'] = received_wall
                shared['live_wall_lease'] = lease
                shared['live_evaluation_ms'] = (
                    round(float(elapsed_ms), 3) if isinstance(elapsed_ms, (int, float)) else None)
                shared['live_evaluate_calls'] = result.get('evaluate_calls')
                shared['live_reused'] = result.get('reused')
                if evaluation.get('status') == 'ready':
                    shared['live_seen_ready'] = True
                    shared['live_last_error'] = None
                    shared['live_last_error_detail'] = None
                else:
                    reason = evaluation.get('reason') or 'not_ready'
                    shared['live_last_error'] = reason
                    shared['live_last_error_detail'] = evaluation.get('fault_reason') or reason

        def _apply_live_error_locked(error):
            code = getattr(error, 'code', 'E_TRAV_LIVE_INVALID')
            if getattr(error, 'stale_replay', False):
                return
            with lock:
                shared['live_evaluation'] = {'status': 'hold', 'reason': code}
                shared['live_runtime'] = None
                shared['live_last_error'] = code
                shared['live_last_error_detail'] = str(error)

        def _handle_heartbeat_locked(raw, now):
            started = time.monotonic()
            try:
                result = live_feed.on_heartbeat(raw, now)
            except Exception as error:  # noqa: BLE001
                _apply_live_error_locked(error)
                return
            _apply_live_result_locked(result, (time.monotonic() - started) * 1000.0)

        def on_live_snapshot(message):
            try:
                raw = json.loads(message.data)
            except Exception as error:  # noqa: BLE001
                with lock:
                    shared['live_evaluation'] = {
                        'status': 'hold', 'reason': 'E_TRAV_OBSERVATION_INVALID'}
                    shared['live_runtime'] = None
                    shared['live_last_error'] = 'E_TRAV_OBSERVATION_INVALID'
                    shared['live_last_error_detail'] = str(error)
                return
            with live_feed_lock:
                try:
                    info = live_feed.on_snapshot(raw)
                except Exception as error:  # noqa: BLE001
                    _apply_live_error_locked(error)
                    return
                pending = live_feed.pending_heartbeat
                result = None
                pending_error = None
                elapsed_ms = None
                if pending is not None:
                    started = time.monotonic()
                    try:
                        result = live_feed.on_heartbeat(pending, rospy.get_time())
                        elapsed_ms = (time.monotonic() - started) * 1000.0
                    except Exception as error:  # noqa: BLE001
                        pending_error = error
                if result is not None:
                    _apply_live_result_locked(result, elapsed_ms)
                elif pending_error is not None and not getattr(
                        pending_error, 'stale_replay', False):
                    _apply_live_error_locked(pending_error)
                elif info.get('changed'):
                    with lock:
                        shared['live_evaluation'] = {
                            'status': 'hold', 'reason': 'awaiting_heartbeat'}
                        shared['live_runtime'] = None
                        shared['live_wall_at'] = -1e100
                        shared['live_wall_lease'] = 0.0
                        shared['live_last_error'] = 'awaiting_heartbeat'
                        shared['live_last_error_detail'] = 'snapshot received; heartbeat pending'

        def _legacy_live_observation(raw, now):
            try:
                evaluation = live_module.evaluate_live(
                    traversability_view, raw, now=now, validated=True)
            except Exception as error:  # noqa: BLE001
                with lock:
                    code = getattr(error, 'code', 'E_TRAV_LIVE_INVALID')
                    shared['live_evaluation'] = {
                        'status': 'hold', 'reason': code}
                    shared['live_runtime'] = None
                    shared['live_last_error'] = code
                    shared['live_last_error_detail'] = str(error)
                return
            validity = raw.get('validity') if isinstance(raw, dict) else None
            lease = _live_lease(validity)
            received_wall = time.monotonic()
            runtime = live_module.make_live_runtime(
                evaluation, raw if isinstance(raw, dict) else {},
                received_wall)
            with lock:
                shared['live_evaluation'] = evaluation
                shared['live_runtime'] = runtime
                shared['live_wall_at'] = received_wall
                shared['live_wall_lease'] = lease
                shared['live_evaluate_calls'] = 1
                shared['live_reused'] = False
                if evaluation.get('status') == 'ready':
                    shared['live_seen_ready'] = True
                    shared['live_last_error'] = None
                    shared['live_last_error_detail'] = None
                else:
                    reason = evaluation.get('reason') or 'not_ready'
                    shared['live_last_error'] = reason
                    shared['live_last_error_detail'] = evaluation.get('fault_reason') or reason

        def on_live_observation(message):
            try:
                raw = json.loads(message.data)
            except Exception as error:  # noqa: BLE001
                with lock:
                    shared['live_evaluation'] = {
                        'status': 'hold', 'reason': 'E_TRAV_OBSERVATION_INVALID'}
                    shared['live_runtime'] = None
                    shared['live_last_error'] = 'E_TRAV_OBSERVATION_INVALID'
                    shared['live_last_error_detail'] = str(error)
                return
            if isinstance(raw, dict) and raw.get('schema') == live_module.HEARTBEAT_SCHEMA:
                with live_feed_lock:
                    _handle_heartbeat_locked(raw, rospy.get_time())
                return
            if isinstance(raw, dict) and raw.get('schema') == live_module.SNAPSHOT_SCHEMA:
                on_live_snapshot(message)
                return
            _legacy_live_observation(raw, rospy.get_time())

        observation_topic = rospy.get_param('~live_observation_topic',
                                            '/nav/local/terrain_observation')
        snapshot_topic = rospy.get_param(
            '~live_snapshot_topic', live_module.snapshot_topic_for(observation_topic))
        rospy.Subscriber(snapshot_topic, String, on_live_snapshot, queue_size=1)
        rospy.Subscriber(observation_topic, String, on_live_observation, queue_size=1)

    if gait_hold is not None:
        def on_gait_desired(msg):
            if isinstance(msg.data, str) and msg.data:
                with lock:
                    shared.update(gait_desired=msg.data)

        def on_chassis_status(msg):
            try:
                payload = json.loads(msg.data)
                gait = payload.get('gait')
                speed = payload.get('speed')
                if not isinstance(gait, str) or not gait:
                    raise ValueError('gait missing')
                if speed is not None and not finite_number(speed):
                    raise ValueError('speed invalid')
            except (ValueError, TypeError, AttributeError):
                with lock:
                    shared.update(chassis_status_at=-1e100, chassis_gait=None,
                                  chassis_speed=None, chassis_refusal=None)
                return
            refusal = payload.get('refusal')
            with lock:
                shared.update(chassis_gait=gait, chassis_speed=speed,
                              chassis_refusal=refusal if isinstance(refusal, str) else None,
                              chassis_status_at=time.monotonic())

        rospy.Subscriber(gait_desired_topic, String, on_gait_desired, queue_size=1)
        rospy.Subscriber(chassis_status_topic, String, on_chassis_status, queue_size=1)

    controller = LocalControl(shared, pose_input, lock, config, max_age, wall_watchdog_s,
                              command_pub, twist_pub, status_pub, (TwistStamped, Twist, String), profile,
                              sim_contact_egress=contact_egress_enabled, gait_hold=gait_hold)

    def control_loop():
        while not rospy.is_shutdown():
            clock_ready = not lockstep_command or clock_event.wait(1.0)
            if lockstep_command:
                clock_event.clear()
            if execute_route and clock_ready:
                with lock:
                    previous_generation = shared['generation']
                    route_execution.advance_route(shared, config, rospy.get_time(), time.monotonic(),
                                                  max_age, accept_goal_meta)
                    if shared['generation'] != previous_generation:
                        plan_wake.set()
            controller.tick(lambda: rospy.Time.now().to_sec(), time.monotonic, rospy.Time.from_sec,
                            clock_ready=clock_ready,
                            clock_stamp=clock_sec[0] if lockstep_command else None)
            # A missing /clock still reaches the zero-speed publish above.
            time.sleep(.02 if sim_clock else .05)

    with simulation_thread_switch(pose_clock_wait_s):
        if pose_clock_wait_s > 0.:
            rospy.loginfo('simulation callback thread switch target: %.6f s', sys.getswitchinterval())
        worker = PlannerWorker(config, profile, traversability_view)
        last_plan_tick = -1
        last_plan_epoch = pose_input.guard.epoch

        def pace(timeout):
            plan_wake.wait(timeout)
            plan_wake.clear()
        thread = threading.Thread(target=control_loop, daemon=True)
        thread.start()
        try:
            while not rospy.is_shutdown():
                started = time.monotonic()
                # Simulation fault injection: the independent control/watchdog loop
                # keeps running while planner refresh is deliberately suspended.
                if rospy.get_param('~pause_planning', False):
                    pace(.05)
                    continue
                with lock:
                    stop_latched = shared['stop_latched']
                if stop_latched:
                    pace(.05)
                    continue
                payload = worker.poll()
                if payload is not None:
                    publish_worker_result(shared, payload, pose_input, lock,
                                          lambda: rospy.Time.now().to_sec(), time.monotonic,
                                          path_pub, String)
                with lock:
                    pose_input.check(rospy.Time.now().to_sec(), time.monotonic())
                    # ★定位持续失效 ⇒ 作废当前任务并锁存停止★（恢复后不会自己续走）
                    if drop_task_on_pose_invalid(shared, time.monotonic(), task_drop_after_s,
                                                 rospy.get_time()):
                        rospy.logwarn('[local] localization lost > %.2fs: task dropped '
                                      '(goal cleared, stop latched)', task_drop_after_s)
                        plan_wake.set()
                    snapshot = dict(shared)
                    if pose_input.guard.epoch != last_plan_epoch:
                        last_plan_tick = -1
                        last_plan_epoch = pose_input.guard.epoch
                try:
                    if map_topic:
                        with lock:
                            value = shared['map']
                        if value is None:
                            pace(max(.01, .2 - (time.monotonic() - started)))
                            continue
                    else:
                        with open(map_path, encoding='utf-8') as stream:
                            value = json.load(stream)
                        with lock:
                            shared['map'] = value
                    # Replanning from a held contact pose while its command is
                    # still being executed changes direction mid-phase and loses
                    # the state/time relation used by collision prediction.
                    if snapshot['result'] is not None:
                        pace(max(.01, .2 - (time.monotonic() - started)))
                        continue
                    reason = snapshot.get('pose_error') or freshness(started, snapshot['pose_at'], snapshot['obstacles_at'],
                                       snapshot['localization_at'], snapshot['localization_ok'], max_age)
                    stamp = rospy.Time.now().to_sec()
                    if reason is None and snapshot['pose'] is not None and snapshot['goal'] is not None and stamp > 0:
                        if sim_clock and plan_sim_tick_s > 0:
                            tick = int(math.floor(stamp / plan_sim_tick_s + 1e-9))
                            if tick == last_plan_tick:
                                pace(max(.01, .2 - (time.monotonic() - started)))
                                continue
                            last_plan_tick = tick
                        if not worker.submit(value, snapshot['pose'], snapshot['goal'],
                                             snapshot['obstacles'], stamp, snapshot['generation'],
                                             descent=route_execution.descent_target(snapshot)):
                            if not worker.process.is_alive():
                                with lock:
                                    shared.update(result=None, last_error='E_LOCAL_PLANNER_DEAD')
                    else:
                        with lock:
                            shared.update(result=None, last_error=reason or 'E_LOCAL_NOT_READY')
                except (OSError, ValueError, KeyError) as error:
                    with lock:
                        shared.update(result=None, last_error=getattr(error, 'code', 'E_LOCAL_INPUT'))
                    rospy.logwarn_throttle(2., 'local planner input error: %s', error)
                pending = worker.pending is not None
                pace(.02 if pending else max(.01, .2 - (time.monotonic() - started)))
        finally:
            command_pub.publish(TwistStamped())
            if twist_pub is not None:
                twist_pub.publish(Twist())
            thread.join(timeout=1.)
            worker.close()
            if clock_transport is not None:
                clock_transport.unregister()
