#!/usr/bin/env python3
"""Localization source adapter and the R2-03 public pose contract.

Sources:
  sim_gt    - /sim/odom_gt (Gazebo WorldPose). **Only for explicit fixtures**:
              `resolve_source` refuses it unless `~allow_gt_source` is set, so a
              production graph can never fall back to ground truth.
  faster_lio- /Odometry (faster-lio)
  mcl_3dl   - /mcl_3dl/amcl_pose (PoseWithCovarianceStamped, map frame)
  ndt       - /ndt_pose (monitor-only by default; not a navigation source)

Responsibilities (v9.1 R2-03):
  1. normalise each localiser's native frame difference into the common `map`
     frame (T1 anchor + T2 body->base_link). T2 has **one** numeric source: the
     extrinsics file, derived through `pose_contract.body_to_base_from_pair`.
     The same derived value is broadcast as the production `body->base_link`
     static TF, so TF consumers and the navigation pose cannot drift apart.
  2. publish `/nav/local/pose`, `/nav/local/pose_plan` and the boolean gate, plus a
     structured `v9.localization_status/1` (source / frame / stamp / age /
     quality / invalidation semantics).
  3. publish `v9.health/1` (source_id=localization) on the Safety health channel,
     so a localisation anomaly revokes the motion permit on its own, without
     waiting for BT to receive a cancel.

GT never enters the production pose: `~eval_gt_topic` is empty by default and is
only used for error statistics when an evaluation run asks for it explicitly.
"""
import os as _os
import sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
import json
import math
import re
import threading
import time

import rospy
from geometry_msgs.msg import PoseStamped, PoseWithCovarianceStamped, TransformStamped
from nav_msgs.msg import Odometry
from std_msgs.msg import Bool, String
import tf2_ros

import localization_contract as lc
from navigation_localization import extrinsics as ex
from navigation_localization import pose_contract as pc


def parse_vector(value, size=3):
    if isinstance(value, str):
        value = value.strip().strip('[]').replace('(', '').replace(')', '')
        parts = [part for part in re.split(r'[,\s]+', value) if part]
    else:
        parts = list(value)
    if len(parts) != size:
        raise ValueError('expected %d numbers, got %r' % (size, value))
    return tuple(float(part) for part in parts)


def yaw_of(q):
    # q 有两种来源：rospy 的四元数消息（有 .x/.y/.z/.w 属性），
    # 以及 pose_from_odom 产出的 (x, y, z, qx, qy, qz, qw) 元组 —— error_between 传的是
    # estimate[3:]，即 (qx, qy, qz, qw) 四元组。原实现只认属性形式，
    # 于是 /sim/odom_gt 一到，on_gt -> select -> error_between 就抛
    # AttributeError: 'tuple' object has no attribute 'w'，loc 节点直接被打死。
    if hasattr(q, 'w'):
        x, y, z, w = q.x, q.y, q.z, q.w
    else:
        x, y, z, w = q[0], q[1], q[2], q[3]
    return math.atan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z))


def pose_from_odom(message):
    p, q = message.pose.pose.position, message.pose.pose.orientation
    return (p.x, p.y, p.z, q.x, q.y, q.z, q.w)


def error_between(gt, estimate):
    dx, dy, dz = (estimate[i] - gt[i] for i in range(3))
    dyaw = math.atan2(math.sin(yaw_of(estimate[3:]) - yaw_of(gt[3:])),
                      math.cos(yaw_of(estimate[3:]) - yaw_of(gt[3:])))
    return {'xy_m': math.hypot(dx, dy), 'z_m': abs(dz),
            'yaw_rad': abs(dyaw), 'distance_m': math.sqrt(dx * dx + dy * dy + dz * dz)}


def rotate_to_map(pose, origin_x, origin_y, origin_z, origin_yaw,
                  origin_roll=0.0, origin_pitch=0.0):
    """T1: LIO camera_init -> map, including the full initial attitude.

    Faster-LIO fixes camera_init to the first body frame. In this URDF the body
    is the rslidar frame, which is pitched 15 deg relative to a level base, so a
    yaw-only or translation-only anchor is wrong. T2 is applied separately.
    """
    return pc.compose(pc.rigid((origin_x, origin_y, origin_z),
                               (origin_roll, origin_pitch, origin_yaw)), pose)


def renew_permission(prev_stamp, stamp, prev_wall, wall_now, tol=1e-9):
    """源戳是否**真的推进**——决定要不要续期运动许可。

    重复帧（同戳重发）不得续期：否则一个卡住的源靠重发就能一直"活着"。
    返回 (advanced, stamp, wall)。advanced=False 时后两者原样返回。
    """
    if prev_stamp is not None and abs(stamp - prev_stamp) <= tol:
        return False, prev_stamp, prev_wall
    return True, stamp, wall_now


def freshness(selected, accepted_stamp, now, max_age, wall_now=None, wall_at_accept=None):
    """新鲜度判定：**回调与健康循环必须共用这一处**。

    2026-11-27：原实现两处各写一遍，回调那份因为"先赋值再比较"恒真，
    循环那份却引用了已被改名的 `state['selected_at']`，首个样本到达后直接 KeyError
    把节点打死（loc 一死，p4_nav_hdl 的 gate_fail 清掉整个进程组，于是 local/BT
    "没有状态"看起来像自己崩了，其实是连带清理）。

    返回 (fresh, age)：无样本时 fresh=False、age=None。
    """
    if selected is None or accepted_stamp is None:
        return False, None
    age = max(0.0, now - accepted_stamp)
    fresh = age <= max_age
    # ★墙钟旁路：ROS 时钟冻结时 age 不会涨，判 fresh 会一直放行★（2026-11-27 真人指出）。
    # 所以再要一条墙钟条件：源戳在**墙钟**上停滞超过 max_age 即判不新鲜。
    # wall_at_accept 语义 = **源戳最后一次推进**的墙钟时刻，不是"最近一次收到"：
    # 重复帧（同戳重发）不得续期运动许可，否则一个卡住的源可以靠重发一直"活着"。
    if fresh and wall_now is not None and wall_at_accept is not None:
        if (wall_now - wall_at_accept) > max_age:
            fresh = False
    return fresh, age


def stamp_verdict(stamp, now, prev_accepted, future_tol):
    """源戳体检：返回 'ok' | 'bad' | 'future' | 'back'。

    这是把"新鲜度恒真"那类缺陷挡在门外的唯一入口：
    · 非正/非有限 ⇒ 'bad'；· 超前 now+future_tol ⇒ 'future'；
    · 早于上一次被接受的戳 ⇒ 'back'。
    """
    if not isinstance(stamp, float) and not isinstance(stamp, int):
        return 'bad'
    if not math.isfinite(stamp) or stamp <= 0.0:
        return 'bad'
    if stamp > now + future_tol:
        return 'future'
    if prev_accepted is not None and stamp < prev_accepted - 1e-9:
        return 'back'
    return 'ok'


def _flag(name, default):
    """roslaunch 里 `<param value="false"/>` 可能落成字符串 "false"——`bool("false")` 是 True。

    安全相关的布尔开关一律走这里，避免"写 false 却生效成 true"。
    """
    value = rospy.get_param('~' + name, default)
    if isinstance(value, str):
        return value.strip().lower() in ('1', 'true', 'yes', 'on')
    return bool(value)


def _required(name):
    if not rospy.has_param('~' + name):
        raise SystemExit('E_EXTRINSIC_SELECTION: ~%s is required' % name)
    return rospy.get_param('~' + name)


def load_extrinsics(path, required):
    """按 Assembly 注入的身份解析 Profile；不接受"按文件取默认 Profile"。"""
    if not path:
        if required:
            raise SystemExit('E_EXTRINSIC_REQUIRED: ~extrinsics_file is empty')
        return None
    selection = {
        'calibration_id': _required('calibration_id'),
        'calibration_digest': _required('calibration_digest'),
        'execution_mode': _required('execution_mode'),
        'robot_model': _required('robot_model'),
        'sensor_set': _required('sensor_set'),
        'estimator_mode': _required('estimator_mode'),
        'robot_id': _required('robot_id'),
    }
    if not isinstance(_required('extrinsic_est_en'), bool):
        raise SystemExit('E_EXTRINSIC_SELECTION: ~extrinsic_est_en must be boolean')
    selection['extrinsic_est_en'] = rospy.get_param('~extrinsic_est_en')
    try:
        document = ex.load(path)
        resolved = ex.resolve(document, selection['calibration_id'],
                             selection['execution_mode'], selection['robot_model'],
                             selection['sensor_set'], selection['estimator_mode'],
                             selection['extrinsic_est_en'], robot_id=selection['robot_id'])
    except ex.ExtrinsicError as error:
        raise SystemExit('%s: %s' % (error.code, error.detail))
    if ex.digest(resolved) != selection['calibration_digest']:
        raise SystemExit('E_EXTRINSIC_DIGEST: selected profile digest != Assembly-provided '
                         'calibration_digest')
    declared_status = rospy.get_param('~calibration_t2_status', None)
    if declared_status is not None and declared_status != resolved.t2_status:
        raise SystemExit('E_EXTRINSIC_T2_STATUS: ~calibration_t2_status %r != profile %r'
                         % (declared_status, resolved.t2_status))
    return resolved


def main():
    rospy.init_node('nav_localization_source')
    # 旧的 T2 参数已废止：任一处还在传就等于又出现一条并行外参口径。
    for legacy in ('sensor_to_base_xyz', 'sensor_to_base_rpy'):
        if rospy.has_param('~' + legacy):
            raise SystemExit('E_EXTRINSIC_LEGACY_PARAM: ~%s is retired; '
                             'T2 is derived from ~extrinsics_file' % legacy)
    try:
        source = lc.resolve_source(rospy.get_param('~source', 'faster_lio'),
                                   _flag('allow_gt_source', False))
    except lc.StatusError as error:
        raise SystemExit('%s: %s' % (error.code, error.detail))
    frame = rospy.get_param('~frame', 'map')
    max_age = float(rospy.get_param('~max_age_s', 1.0))
    navigation_allowed = _flag('navigation_allowed', source != 'ndt')
    eval_gt_topic = rospy.get_param('~eval_gt_topic', '')
    lio_topic = rospy.get_param('~lio_topic', '/Odometry')
    ndt_topic = rospy.get_param('~ndt_topic', '/ndt_pose')
    mcl_topic = rospy.get_param('~mcl_pose_topic', '/mcl_3dl/amcl_pose')
    pose_topic = rospy.get_param('~pose_topic', '/nav/local/pose')
    ok_topic = rospy.get_param('~localization_topic', '/nav/local/localization_ok')
    status_topic = rospy.get_param('~status_topic', '/nav/local/localization_status')
    error_topic = rospy.get_param('~error_topic', '/nav/local/localization_error')
    health_topic = rospy.get_param('~health_topic', '/nav/safety/health')
    health_ttl = float(rospy.get_param('~health_ttl_s', 0.3))
    # 定位质量由算法侧上报（NDT/HDL 的重定位状态），本节点不自造：
    # 初值取参数，运行期由 `~quality_topic`（std_msgs/String）覆盖。
    # ★默认 unknown，不默认 converged★：源没有声明收敛就不能当健康源；
    # 生产图必须显式写 `quality: converged` 并说明依据（当前 LIO 无重定位状态上报，
    # 收敛由 health 门 + 跳变门守）。默认值放 converged 等于替算法签了字。
    quality_hint = rospy.get_param('~quality', 'unknown')
    quality_topic = rospy.get_param('~quality_topic', '')
    # 状态面里的 source_id 默认等于适配器源；HDL 图沿用 faster_lio 适配路径，
    # 但对外应如实报 `hdl`，由该参数区分（否则状态面会把 HDL 说成 Faster-LIO）。
    source_label = rospy.get_param('~source_id', '') or source
    # ★LIO→map 的真实刚体变换（真人裁决 2026-11-26 第 2 条）★
    lio_frame = rospy.get_param('~lio_frame', 'odom')
    origin_x = float(rospy.get_param('~lio_origin_x', 0.0))
    origin_y = float(rospy.get_param('~lio_origin_y', 0.0))
    origin_z = float(rospy.get_param('~lio_origin_z', 0.0))
    origin_roll = float(rospy.get_param('~lio_origin_roll', 0.0))
    origin_pitch = float(rospy.get_param('~lio_origin_pitch', 0.0))
    origin_yaw = float(rospy.get_param('~lio_origin_yaw', 0.0))
    need_transform = _flag('lio_to_map', source not in ('sim_gt', 'mcl_3dl'))
    # T1 maps camera_init -> map (full initial attitude). T2 maps LIO body ->
    # base_link (derived from the single extrinsics file). T3 is a world-z
    # offset to the planning contact reference. Three separate contracts,
    # one module.
    plan_ref_topic = rospy.get_param('~pose_plan_topic', '')
    plan_ref_z = float(rospy.get_param('~plan_ref_z', 0.0))
    future_tol = float(rospy.get_param('~stamp_future_tol_s', 0.5))
    jump_m = float(rospy.get_param('~jump_m', 0.5))
    publish_tf = _flag('publish_tf', False)
    verify_model = _flag('verify_model', True)

    # ★原生坐标系差异只在这里处理★（R2-03 第 3 条）：Faster-LIO 的 body 是 IMU 系，
    # 必须过 T2 才是 base_link；HDL 的 `odom_child_frame_id=base_link`，/hdl_odom 本身就是
    # base 位姿，再套一次 T2 等于平移两次。两种语义只能显式声明，不允许"默认恒等"。
    t2_source = rospy.get_param('~t2_source', 'extrinsics')
    if source in ('sim_gt', 'mcl_3dl'):
        # sim_gt/mcl_3dl 输出已是 map 系 base 位姿；不套 T1/T2。
        t2_source = 'identity_base'
    if t2_source not in ('extrinsics', 'identity_base'):
        raise SystemExit('E_EXTRINSIC_T2_SOURCE: ~t2_source %r not in '
                         '(extrinsics, identity_base)' % (t2_source,))
    if source_label == 'faster_lio' and t2_source == 'identity_base':
        # 判据用**对外声明的源身份**（`~source_id`）而不是适配路径：HDL 图走同一条
        # faster_lio 适配器，但它对外是 hdl，且 /hdl_odom 本来就是 base 位姿。
        # 只有自称 faster_lio 的源用 identity_base 才是静默丢掉 0.284 m 的 T2
        #（位姿与 TF 差 5 cm 量级且无报错 —— R0-03 D1 那一型）。
        raise SystemExit('E_EXTRINSIC_T2_SOURCE: source_id=faster_lio is body/IMU frame; '
                         't2_source must be extrinsics (set ~source_id for native-base sources)')
    calibration = load_extrinsics(rospy.get_param('~extrinsics_file', ''),
                                  required=(t2_source == 'extrinsics'))
    if t2_source == 'identity_base':
        if calibration is not None:
            rospy.logwarn('[loc] t2_source=identity_base：忽略 extrinsics_file（该源原生输出 base 位姿）')
        calibration, calibration_snapshot, need_t2 = None, None, False
        t2_xyz, t2_rpy = (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)
    else:
        t2_xyz, t2_rpy = ex.body_to_base_rpy(calibration)
        calibration_snapshot = ex.describe(calibration)
        need_t2 = True

    pose_pub = rospy.Publisher(pose_topic, PoseStamped, queue_size=20)
    plan_pub = rospy.Publisher(plan_ref_topic, PoseStamped, queue_size=20) if plan_ref_topic else None
    ok_pub = rospy.Publisher(ok_topic, Bool, queue_size=1)
    status_pub = rospy.Publisher(status_topic, String, queue_size=10)
    error_pub = rospy.Publisher(error_topic, String, queue_size=20)
    health_pub = rospy.Publisher(health_topic, String, queue_size=5)
    state = {'gt': None, 'gt_at': -1e100, 'selected': None, 'accepted_stamp': None,
             'stamp_wall': None, 'last_good': None, 'jump_gap': None,
             'stamp_ok': True, 'model_check': 'skipped' if not verify_model else 'pending',
             'quality': quality_hint, 'tf_broadcaster': None,
             'errors': [], 'count': 0, 'published': 0, 'last_error': None}

    if calibration is not None and publish_tf:
        # 必须把 broadcaster 留住：它是 latched publisher 的持有者，
        # 函数返回后若被 GC，晚加入的 TF 订阅者可能永远收不到这条静态边。
        state['tf_broadcaster'] = _publish_static_tf(calibration, t2_xyz, t2_rpy)
    if calibration is not None and verify_model:
        threading.Thread(target=_check_model,
                         args=(calibration, state), name='loc_model_check',
                         daemon=True).start()

    def to_map(pose):
        mapped = rotate_to_map(pose, origin_x, origin_y, origin_z, origin_yaw,
                               origin_roll, origin_pitch)
        if need_t2:
            mapped = pc.compose(mapped, pc.rigid(t2_xyz, t2_rpy))
        return mapped

    def current_status(label):
        """把当前事实折成公共状态面；`label` 只用于 source_id 展示。"""
        now = rospy.get_time()
        fresh, age = freshness(state['selected'], state['accepted_stamp'], now, max_age,
                               time.monotonic(), state['stamp_wall'])
        sample_present = state['selected'] is not None and state['accepted_stamp'] is not None
        reported = state['quality']
        ok_state, quality, reasons = lc.classify(
            sample_present, fresh, state['stamp_ok'], state['jump_gap'] is not None,
            reported)
        if state['model_check'] == 'mismatch':
            ok_state, quality = 'unhealthy', 'lost'
            reasons = tuple(reasons) + (ex.MODEL_DRIFT,)
        if not navigation_allowed and ok_state == 'healthy':
            # NDT 之类"只能当监视源"的定位：位姿本身可能很好，但不构成运动依据。
            ok_state, quality = 'degraded', 'converged'
            reasons = reasons + (lc.REASON_NOT_NAV,)
        return lc.status_payload(
            source_id=label, state=ok_state, quality=quality, frame=frame,
            src_stamp=state['accepted_stamp'],
            observed_wall=time.monotonic(), age_s=age, fresh=fresh, reasons=reasons,
            extrinsics=calibration_snapshot, samples=state['published'],
            rejected={k: state.get(k, 0) for k in ('rej_bad', 'rej_future', 'rej_back', 'rej_jump')},
            jump_gap_m=state['jump_gap'], duplicate=state.get('dup', 0),
            navigation_allowed=navigation_allowed,
            model_check=state['model_check'])

    def publish_state(label):
        try:
            status = current_status(label)
        except lc.StatusError as error:
            rospy.logwarn('[loc] status not publishable: %s (%s)', error.code, error.detail)
            return None
        status_pub.publish(String(data=json.dumps(status, ensure_ascii=False)))
        # 布尔门与本节点状态同源：navigation_allowed 是"这类源允不允许动"，
        # state 是"此刻能不能用"，两者取合取，不留给下游各自再判一次。
        ok_pub.publish(Bool(data=bool(status['ok'] and navigation_allowed)))
        try:
            health_pub.publish(String(data=json.dumps(lc.health_payload(status, health_ttl),
                                                      ensure_ascii=False)))
        except lc.StatusError as error:
            rospy.logwarn_throttle(10, '[loc] health not publishable: %s', error.code)
        return status

    def select(pose, stamp, label):
        """发布位姿并维护时效。**stamp 是源戳**（输入消息的 header.stamp），不是本地时间。

        2026-11-27 真人指出的两处缺陷在这里一并收口：
        ① 原实现 `message.header.stamp = rospy.Time.now()` —— 输出戳是现造的，
           下游无法按源戳配对 GT/EST，也没法判断数据新旧；
        ② 原实现先 `state['selected_at'] = now` 再算 `now - selected_at <= max_age`，
           差值恒为 0 ⇒ fresh 恒真，localization_ok 永远不会因过期而落。

        现在：拒绝 非正/未来/回退 三类戳；新鲜度用"最近一次被接受样本的源戳"算。
        R2-03 新增：位置跳变先判后发 —— 跳变样本不更新 `selected`、不出位姿，
        状态面转 unhealthy。**恢复语义要看清**：瞬时野值之后的下一个样本相对
        `last_good` 仍在门内即可恢复；真实重定位（位姿整体搬到别处）会让后续每个
        样本都超门，节点保持 unhealthy，必须重启定位源或由 R3-02 提供显式重入入口。
        """
        now = rospy.get_time()
        verdict = stamp_verdict(stamp, now, state['accepted_stamp'], future_tol)
        if verdict != 'ok':
            state['rej_' + verdict] = state.get('rej_' + verdict, 0) + 1
            state['stamp_ok'] = False
            rospy.logwarn_throttle(10, '[loc] 丢弃%s戳 %.3f（now=%.3f 上次=%.3f 源=%s）',
                                   {'bad': '非法', 'future': '未来', 'back': '回退'}[verdict],
                                   stamp, now, state['accepted_stamp'] or -1.0, label)
            publish_state(label)
            return
        state['stamp_ok'] = True
        if need_transform and label != 'sim_gt':
            pose = to_map(pose)
        last_good = state['last_good']
        if last_good is not None:
            gap = math.sqrt(sum((pose[i] - last_good[i]) ** 2 for i in range(3)))
            if gap > jump_m:
                state['rej_jump'] = state.get('rej_jump', 0) + 1
                state['jump_gap'] = round(gap, 6)
                rospy.logwarn_throttle(5, '[loc] 位置跳变 %.3f m > %.3f m，样本拒收（源=%s）',
                                       gap, jump_m, label)
                publish_state(label)
                return
        state['jump_gap'] = None
        advanced, new_stamp, new_wall = renew_permission(
            state['accepted_stamp'], stamp, state['stamp_wall'], time.monotonic())
        state['selected'] = pose
        state['last_good'] = pose
        if advanced:
            state['accepted_stamp'], state['stamp_wall'] = new_stamp, new_wall
        else:
            state['dup'] = state.get('dup', 0) + 1
        message = PoseStamped()
        message.header.frame_id, message.header.stamp = frame, rospy.Time.from_sec(stamp)
        message.pose.position.x, message.pose.position.y, message.pose.position.z = pose[:3]
        message.pose.orientation.x, message.pose.orientation.y = pose[3], pose[4]
        message.pose.orientation.z, message.pose.orientation.w = pose[5], pose[6]
        pose_pub.publish(message)
        state['published'] += 1
        # T3: emit the planning contact reference from the base pose without
        # mutating the base message (Pose objects would otherwise alias).
        if plan_pub is not None:
            plan_pose = pc.contact_pose(pose, plan_ref_z)
            plan_msg = PoseStamped()
            plan_msg.header.frame_id, plan_msg.header.stamp = frame, rospy.Time.from_sec(stamp)
            plan_msg.pose.position.x, plan_msg.pose.position.y, plan_msg.pose.position.z = plan_pose[:3]
            plan_msg.pose.orientation.x, plan_msg.pose.orientation.y = plan_pose[3], plan_pose[4]
            plan_msg.pose.orientation.z, plan_msg.pose.orientation.w = plan_pose[5], plan_pose[6]
            plan_pub.publish(plan_msg)
        if state['gt'] is not None:
            error = error_between(state['gt'], pose)
            state['last_error'] = error
            state['errors'].append(error)
            state['count'] += 1
            error_pub.publish(String(data=json.dumps(dict(error, source=label),
                                                     ensure_ascii=False)))
        publish_state(label)

    def on_quality(message):
        value = (message.data or '').strip()
        if value in lc.QUALITIES:
            state['quality'] = value
        else:
            rospy.logwarn_throttle(30, '[loc] 未知质量值 %r（忽略）', value)

    def on_gt(message):
        # GT 只做评估统计；**任何情况下都不写进位姿出口**（EST/GT 隔离）。
        clock = message.header.stamp.to_sec()
        state['gt'], state['gt_at'] = pose_from_odom(message), clock

    def on_lio(message):
        if source == 'faster_lio':
            select(pose_from_odom(message), message.header.stamp.to_sec(), source_label)

    def on_ndt(message):
        if source != 'ndt':
            return
        p, q = message.pose.position, message.pose.orientation
        # 源戳无效就让 select 去拒，不要用 monotonic 顶替——那等于凭空造一个"未来戳"。
        select((p.x, p.y, p.z, q.x, q.y, q.z, q.w), message.header.stamp.to_sec(), source_label)

    def on_mcl(message):
        if source != 'mcl_3dl':
            return
        p, q = message.pose.pose.position, message.pose.pose.orientation
        select((p.x, p.y, p.z, q.x, q.y, q.z, q.w), message.header.stamp.to_sec(), source_label)

    if quality_topic:
        rospy.Subscriber(quality_topic, String, on_quality, queue_size=10)
    if eval_gt_topic:
        rospy.Subscriber(eval_gt_topic, Odometry, on_gt, queue_size=20)
    if source == 'faster_lio':
        rospy.Subscriber(lio_topic, Odometry, on_lio, queue_size=20)
    if source == 'ndt':
        rospy.Subscriber(ndt_topic, PoseStamped, on_ndt, queue_size=10)
    if source == 'mcl_3dl':
        rospy.Subscriber(mcl_topic, PoseWithCovarianceStamped, on_mcl, queue_size=10)
    rospy.loginfo('localization source=%s label=%s navigation_allowed=%s t2=%s calib=%s',
                  source, source_label, navigation_allowed, [round(v, 6) for v in t2_xyz],
                  None if calibration is None else calibration.calibration_id)
    print('READY', flush=True)
    # 20 Hz 而非 5 Hz：本循环同时承担"定位失效宣告"的职责 —— 失效一旦成立，
    # 下游要等到下一次心跳才会停。20 Hz 把这段压到 0.05 s。
    # ★看门狗必须由**独立墙钟**驱动★（2026-11-27 真人指出）：原来的
    # `rospy.Rate(20).sleep()` 走 ROS 时钟，仿真时钟一冻结它就不返回，
    # 于是"停钟 → 判不新鲜"这条路径根本没机会执行——墙钟判断写了也白写。
    def _watchdog():
        while not rospy.is_shutdown():
            time.sleep(0.05)
            try:
                publish_state(source_label)
            except rospy.ROSException:
                break

    threading.Thread(target=_watchdog, name='loc_watchdog', daemon=True).start()
    rospy.spin()


def _publish_static_tf(calibration, xyz, rpy):
    """把派生出的 T2 作为**唯一**的 body→base_link 生产 TF 发出。

    这条边以前由 `m2_mapping.launch` 用雷达口径硬编码，与定位位姿的 IMU 口径
    并存（R0-03 D1）。现在两边都取同一个派生结果，静态边由定位适配器持有，
    `manifest_localization_source.json` 的 ownership.tf_edges 也如实声明。
    """
    broadcaster = tf2_ros.StaticTransformBroadcaster()
    message = TransformStamped()
    message.header.stamp = rospy.Time.now()
    message.header.frame_id = calibration.body_frame
    message.child_frame_id = calibration.base_frame
    message.transform.translation.x, message.transform.translation.y = xyz[0], xyz[1]
    message.transform.translation.z = xyz[2]
    quaternion = pc.quat_from_rpy(*rpy)
    message.transform.rotation.x, message.transform.rotation.y = quaternion[0], quaternion[1]
    message.transform.rotation.z, message.transform.rotation.w = quaternion[2], quaternion[3]
    broadcaster.sendTransform(message)
    rospy.loginfo('[loc] static TF %s->%s xyz=%s rpy=%s (calib=%s)',
                  calibration.body_frame, calibration.base_frame,
                  [round(v, 6) for v in xyz], [round(v, 6) for v in rpy],
                  calibration.calibration_id)
    return broadcaster


def _check_model(calibration, state, timeout_s=5.0):
    """用现场 `base_link→rslidar` 反查外参文件，防"模型改了、文件没改"。

    只读核对：拿 TF 里机器人模型给出的安装值，与文件里的 base_from_sensor 比。
    查不到 TF 不算失败（可能还没起来），照实标 unavailable；查到且不一致就标 mismatch，
    状态面因此转 unhealthy —— 位姿本身就已经错了，不该继续允许运动。
    """
    buffer = tf2_ros.Buffer()
    tf2_ros.TransformListener(buffer)
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline and not rospy.is_shutdown():
        try:
            transform = buffer.lookup_transform(calibration.base_frame, calibration.sensor_frame,
                                                rospy.Time(0), rospy.Duration(0.2))
        except Exception:
            time.sleep(0.2)
            continue
        tr, rot = transform.transform.translation, transform.transform.rotation
        observed_rpy = pc.rpy_from_quat((rot.x, rot.y, rot.z, rot.w))
        ok, detail = ex.check_observed(calibration, (tr.x, tr.y, tr.z), observed_rpy)
        state['model_check'] = 'ok' if ok else 'mismatch'
        if ok:
            rospy.loginfo('[loc] 模型外参核对通过（%s↔%s）', calibration.base_frame,
                          calibration.sensor_frame)
        else:
            rospy.logerr('[loc] 模型外参不一致 %s：TF=%s/%s 文件=%s/%s', detail,
                         [round(v, 6) for v in (tr.x, tr.y, tr.z)],
                         [round(v, 6) for v in observed_rpy],
                         [round(v, 6) for v in calibration.base_from_sensor_xyz],
                         [round(v, 6) for v in calibration.base_from_sensor_rpy])
        return
    state['model_check'] = 'unavailable'
    rospy.logwarn('[loc] 模型外参核对跳过：%s→%s 在 %.1f s 内查不到 TF',
                  calibration.base_frame, calibration.sensor_frame, timeout_s)


if __name__ == '__main__':
    main()
