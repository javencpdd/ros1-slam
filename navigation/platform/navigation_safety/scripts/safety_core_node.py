#!/usr/bin/env python3
"""Safety 唯一运动出口（v9.1 R2-02 最小仿真安全链）。

职责边界：
- 启动即 DISARMED，`~enable` 为 false 时任何候选都不输出非零（默认 HOLD）；
- 许可只由本节点授予：`~permit_request` 收 JSON（sources/capabilities），校验前置后开窗；
- 候选走 `~candidate`，仲裁 + 限幅后由 `/cmd_vel` 唯一出口发布；
- `~stop` 走四段分证；看门狗独立线程，违规即撤权并锁 HOLD；
- 不订阅任何设备直连入口，不起 ros2qnx，不发 goal。
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import rospy  # noqa: E402
from std_srvs.srv import Trigger, TriggerResponse  # noqa: E402
from geometry_msgs.msg import Twist  # noqa: E402
from nav_msgs.msg import Odometry  # noqa: E402
from std_msgs.msg import Float32, String  # noqa: E402

# B5：入站必须先过公共 schema 校验再 parse；容器里该包不装进 site-packages，
# 因此按仓库布局把它加到 sys.path（同仓源码，不是另装副本）。
_INTERFACES = next((_p / 'navigation' / 'interfaces' for _p in Path(__file__).resolve().parents
                      if (_p / 'navigation' / 'interfaces').is_dir()), None)
# 安装态没有源码树，navigation_interfaces 已由公共包安装到 dist-packages；
# 此时 _INTERFACES 为 None，不能对 None 调 is_dir()。
if _INTERFACES is not None and str(_INTERFACES) not in sys.path:
    sys.path.insert(0, str(_INTERFACES))
try:
    import navigation_interfaces as nav_contracts
except ImportError:  # pragma: no cover - 装配缺包时由启动自检报出，不静默降级
    nav_contracts = None

from safety_core import arbiter as arbiter_mod  # noqa: E402
from safety_core import contracts  # noqa: E402
from safety_core.authorization import AuthorizationCore, PreflightFacts, SafetyState  # noqa: E402
from safety_core.guards import require_healthy  # noqa: E402
from safety_core.limits import apply as apply_limits  # noqa: E402
from safety_core.stop import StopController  # noqa: E402
from safety_core.watchdog import HealthRegistry, Watchdog  # noqa: E402

TYPE_TO_KIND = {
    contracts.TYPE_MOTION_REQUEST: 'motion_request',
    contracts.TYPE_HEALTH: 'health',
    contracts.TYPE_MOTION_PERMIT: 'motion_permit',
    contracts.TYPE_PERMIT_REQUEST: 'permit_request',
    contracts.TYPE_STOP_REQUEST: 'stop_request',
    contracts.TYPE_STOP_STATUS: 'stop_status',
    contracts.TYPE_AUTHORIZED_MOTION: 'authorized_motion',
}

DEFAULT_SOURCES = 'estop:1,teleop:2,navigation:5'


def parse_sources(text):
    specs = []
    for chunk in str(text).split(','):
        chunk = chunk.strip()
        if not chunk:
            continue
        name, _, priority = chunk.partition(':')
        specs.append(arbiter_mod.SourceSpec(name.strip(), int(priority or 10)))
    return specs


def parse_names(value):
    """把 `~require_health` 这类列表参数折成 tuple。

    roslaunch 的 `<param value="[localization]"/>` 落盘是**字符串**，
    而 `tuple('[localization]')` 会变成逐字符的元组 ⇒ 健康门永远查不到来源、
    表现为"链路明明健康却一直 hold"。这里同时接受列表与这三种字符串写法。
    """
    if isinstance(value, str):
        text = value.strip()
        if text.startswith('[') and text.endswith(']'):
            text = text[1:-1]
        return tuple(item.strip().strip('\'"') for item in text.split(',') if item.strip())
    if value is None:
        return ()
    return tuple(str(item) for item in value)


class SafetyCoreNode:
    def __init__(self):
        self.frame = rospy.get_param('~frame', 'base_link')
        self.robot_id = rospy.get_param('~robot_id', 'lite3-01')
        self.capability_version = rospy.get_param('~capability_version', 'cap-1')
        self.calibrated = bool(rospy.get_param('~calibration_ok', True))
        self.profile_ok = bool(rospy.get_param('~profile_ok', True))
        self.cap_configured = bool(rospy.get_param('~cap_configured', False))
        self.require_health = parse_names(rospy.get_param('~require_health', []))
        self.max_linear = float(rospy.get_param('~max_linear_mps', 0.5))
        self.max_angular = float(rospy.get_param('~max_angular_rps', 1.0))
        self.max_payload_bytes = int(rospy.get_param('~max_payload_bytes', 4096))
        # B2：许可范围由本节点配置决定，请求只能申请其子集，不能自行扩大。
        self.permit_sources = parse_names(rospy.get_param(
            '~permit_sources', [s.source_id for s in parse_sources(
                rospy.get_param('~sources', DEFAULT_SOURCES))]))
        # ★必须走 parse_names★：`<param value="[planar_twist]"/>` 落盘是字符串，
        # `tuple(str)` 会变成逐字符元组 ⇒ 任何许可请求都判 E_SAFETY_CAPABILITY。
        # 实测：EST 链里 permit 一直被拒，状态面只留一行 permit_reject:E_SAFETY_CAPABILITY。
        self.permit_capabilities = parse_names(
            rospy.get_param('~permit_capabilities', ['planar_twist']))
        if nav_contracts is None:
            rospy.logfatal('[safety] navigation_interfaces unavailable; inbound validation disabled')
            raise RuntimeError('navigation_interfaces unavailable')

        self.core = AuthorizationCore(float(rospy.get_param('~permit_ttl_s', 1.0)))
        self.core.preflight(PreflightFacts(self.robot_id, self.capability_version,
                                           self.profile_ok, self.calibrated))
        if bool(rospy.get_param('~enable', False)):
            ok, code = self.core.enable()
            if not ok:
                rospy.logwarn('[safety] enable refused: %s' % code)
        # ★运行期使能服务（R2-06）★：HOLD 只能被显式 enable 解除，而换选/故障恢复
        # 不可能每次都重启安全链。没有这个入口，"换选后重新授权"就是死路
        # （实测：换选后 permit 恒被拒 E_SAFETY_NO_PERMIT）。
        # 只做使能，不授予许可、不产生运动；故障/急停锁存由 core.enable() 自己拒。
        self._enable_srv = rospy.Service('~enable', Trigger, self.on_enable)
        self.stops = StopController(self.core)
        self.arbiter = arbiter_mod.Arbiter(parse_sources(rospy.get_param('~sources', DEFAULT_SOURCES)),
                                           expected_frame=self.frame,
                                           robot_id=self.robot_id,
                                           capability_version=self.capability_version)
        self.health = HealthRegistry()
        self.lock = threading.Lock()
        self.output_seq = 0
        self.cap_value = None
        self.cap_at = None
        self.last_status = ''

        self.pub = rospy.Publisher(rospy.get_param('~output_topic', '/cmd_vel'), Twist, queue_size=1)
        # 契约 §7/§10 的 AuthorizedMotion（带身份与时效）与设备适配投影 /cmd_vel 同拍发出。
        self.auth_pub = rospy.Publisher(rospy.get_param('~authorized_topic', '/nav/safety/authorized_motion'),
                                        String, queue_size=5)
        # B6：停止阶段必须以 v9.stop_status/1 结构化发出，诊断 String 不是契约出口。
        self.stop_status_pub = rospy.Publisher(rospy.get_param('~stop_status_topic',
                                                              '/nav/safety/stop_status'),
                                               String, queue_size=10, latch=True)
        # latch：后接入的监督者也能看到"当前为何不动"，避免启动期状态丢失后无从归因
        self.status_pub = rospy.Publisher(rospy.get_param('~status_topic', '/nav/safety/status'),
                                         String, queue_size=5, latch=True)
        rospy.Subscriber(rospy.get_param('~candidate_topic', '/nav/safety/candidate'),
                         String, self.on_candidate, queue_size=20)
        rospy.Subscriber(rospy.get_param('~permit_topic', '/nav/safety/permit_request'),
                         String, self.on_permit_request, queue_size=5)
        rospy.Subscriber(rospy.get_param('~stop_topic', '/nav/safety/stop'), String,
                         self.on_stop, queue_size=5)
        rospy.Subscriber(rospy.get_param('~health_topic', '/nav/safety/health'), String,
                         self.on_health, queue_size=20)
        rospy.Subscriber(rospy.get_param('~cap_topic', '/nav/safety/speed_cap'), Float32,
                         self.on_cap, queue_size=5)
        # ★独立停稳证据★：stop_status 的 stopped 段必须由实测速度窗口确认，
        # 不能由 HOLD/撤许可推出。这里只读里程计，不参与控制。
        self.odom_topic = rospy.get_param('~odom_topic', '/Odometry_gated')
        self.stop_confirm_mps = float(rospy.get_param('~stop_confirm_mps', 0.05))
        self.stop_confirm_window_s = float(rospy.get_param('~stop_confirm_window_s', 0.5))
        self.motion = []
        self.pending_stop = None
        rospy.Subscriber(self.odom_topic, Odometry, self.on_odom, queue_size=50)

        # permit 时效由 AuthorizationCore.tick 单独负责，看门狗只盯"该有数据却没有"的链路。
        self.watchdog = Watchdog({'source': 0.5, 'output': 0.2}, tick_s=0.05)
        self.watchdog.start(self.on_watchdog)
        self.timer = rospy.Timer(rospy.Duration(0.05), self.tick)
        rospy.on_shutdown(self.shutdown)
        rospy.loginfo('[safety] up: state=%s gen=%s frame=%s require_health=%s'
                      % (self.core.state.value, self.core.generation, self.frame,
                         list(self.require_health)))

    # ---- 入站校验（B5）---------------------------------------------
    def _validated(self, text):
        """返回 (payload_dict, error_code)；长度与 schema 都在这里拦。"""
        if not isinstance(text, str) or len(text.encode('utf-8')) > self.max_payload_bytes:
            return None, 'E_SAFETY_PAYLOAD_TOO_LARGE'
        try:
            payload = json.loads(text)
        except ValueError:
            return None, 'E_SAFETY_JSON'
        if not isinstance(payload, dict):
            return None, 'E_SAFETY_JSON'
        kind = TYPE_TO_KIND.get(payload.get('type_id'))
        if kind is None:
            return None, 'E_SAFETY_TYPE'
        try:
            nav_contracts.validate(kind, payload)
        except nav_contracts.ContractError as error:
            return None, error.code
        return payload, 'ok'

    # ---- 回调 -------------------------------------------------------
    def on_candidate(self, msg):
        payload, error = self._validated(msg.data)
        if payload is None:
            rospy.logwarn('[safety] candidate schema reject: %s' % error)
            self.status('reject:%s' % error)
            return
        try:
            request = contracts.parse(msg.data)
        except contracts.ContractViolation as error:
            rospy.logwarn('[safety] candidate parse reject: %s' % error.code)
            self.status('reject:%s' % error.code)
            return
        if not isinstance(request, contracts.MotionRequest):
            rospy.logwarn('[safety] candidate type reject')
            self.status('reject:E_SAFETY_TYPE')
            return
        with self.lock:
            if self.core.state is not SafetyState.ACTIVE:
                # 未在执行态时收下的候选，会在授权后被直接选中执行；一律不入库。
                self.status('reject:E_SAFETY_NOT_ACTIVE')
                return
            try:
                # 复审 B3：候选必须属于当前执行代次。未来代次候选若被暂存，
                # stop 换代后会被同代重新授权"复活"，越过停止边界。
                self.arbiter.submit(request, time.monotonic(),
                                    expected_generation=self.core.generation)
            except contracts.ContractViolation as error:
                rospy.logwarn('[safety] candidate submit reject: %s (%s)'
                              % (error.code, error.detail))
                self.status('reject:%s' % error.code)
                return
            self.watchdog.beat('source')

    def on_permit_request(self, msg):
        # 复审 B5：permit_request 与其他入站口一样，先过公共 schema 再取字段。
        payload, error = self._validated(msg.data)
        if payload is None:
            self.status('permit_reject:%s' % error)
            return
        sources = list(payload['sources'])
        capabilities = list(payload['capabilities'])
        request_seq = payload['seq']
        if not set(sources) <= set(self.permit_sources):
            self.status('permit_reject:E_SAFETY_SOURCE_UNKNOWN')
            return
        if not set(capabilities) <= set(self.permit_capabilities):
            self.status('permit_reject:E_SAFETY_CAPABILITY')
            return
        with self.lock:
            # 许可门也看健康事实：否则会先 grant 再在同一拍 revoke，
            # 出现"刚授权就撤权"的空窗，且状态面会留下一条看不出原因的 ACTIVE。
            healthy, health_code, _ = require_healthy(self.health, self.require_health,
                                                      time.monotonic())
            if not healthy:
                self.status('permit_reject:%s' % health_code)
                return
            try:
                self.core.grant(time.monotonic(), sources, capabilities,
                                max_linear_mps=self.max_linear,
                                max_angular_rps=self.max_angular,
                                request_seq=request_seq)
            except contracts.ContractViolation as error:
                rospy.logwarn('[safety] permit rejected: %s (%s) state=%s'
                              % (error.code, error.detail, self.core.state.value))
                self.status('permit_reject:%s' % error.code)
                return
            self.status('permit_granted')

    def on_stop(self, msg):
        payload, error = self._validated(msg.data)
        if payload is None:
            self.status('stop_reject:%s' % error)
            return
        try:
            request = contracts.parse(msg.data)
            if not isinstance(request, contracts.StopRequest):
                raise contracts.ContractViolation('E_SAFETY_TYPE', 'not a stop request')
        except contracts.ContractViolation as error:
            self.status('stop_reject:%s' % error.code)
            return
        with self.lock:
            # 没有在执行就没有"可停止的运动"：此时回 stop_suppressed 会被读成"停止链路生效"。
            if self.core.state is not SafetyState.ACTIVE:
                self.status('stop_ignored:not_active')
                return
            # 与输出回路同一把锁；顺序＝受理→撤权→发零速→抑制→结构化回执。
            try:
                status = self.stops.request(request, now=time.monotonic())
                self.publish_stop(status.stop_seq, 'accepted', status.reason)
                status = self.stops.revoke(status.stop_seq)
                self.publish_stop(status.stop_seq, 'revoked', status.reason)
                self.publish(Twist(), 'stop_revoked:%s' % status.stop_seq)
                status = self.stops.suppress(status.stop_seq)
            except contracts.ContractViolation as error:
                self.status('stop_reject:%s' % error.code)
                return
            self.publish_stop(status.stop_seq, 'suppressed', status.reason)
            self.publish(Twist(), 'stop_suppressed:%s' % status.stop_seq)
            # 只把"从此刻起"的速度样本算作停稳证据，之前的巡航样本不算。
            self.motion = []
            self.pending_stop = status.stop_seq
            rospy.logwarn('[safety] stop pending seq=%s (waiting measured stop)'
                          % status.stop_seq)

    def on_odom(self, msg):
        """实测速度窗口：只回答“撤销许可后车是否真的停了”。"""
        if self.pending_stop is None:
            return
        now = time.monotonic()
        linear = msg.twist.twist.linear
        self.motion.append((now, (linear.x * linear.x + linear.y * linear.y) ** 0.5))
        self.motion = [item for item in self.motion if now - item[0] <= 3.0]
        window = [speed for at, speed in self.motion
                  if now - at <= self.stop_confirm_window_s]
        span = (self.motion[-1][0] - self.motion[0][0]) if self.motion else 0.0
        if span < self.stop_confirm_window_s or len(window) < 3:
            return
        if max(window) > self.stop_confirm_mps:
            rospy.logwarn_throttle(2.0, '[safety] stop waiting: max=%.3f span=%.2f'
                                   % (max(window), span))
            return
        seq = self.pending_stop
        try:
            status = self.stops.confirm_stopped(
                seq, 'measured_velocity_window', now, now=now,
                reason='measured_velocity<=%.3f' % self.stop_confirm_mps)
        except contracts.ContractViolation as error:
            self.status('stop_confirm_reject:%s' % error.code)
            return
        self.pending_stop = None
        self.publish_stop(status.stop_seq, 'stopped', status.reason,
                          status.evidence_kind, status.evidence_at)
        rospy.logwarn('[safety] stop confirmed seq=%s evidence=%s'
                      % (status.stop_seq, status.evidence_kind))
        self.status('stop_stopped:%s' % status.stop_seq)

    def on_health(self, msg):
        payload, error = self._validated(msg.data)
        if payload is None:
            self.status('health_reject:%s' % error)
            return
        try:
            health = contracts.parse(msg.data)
            if isinstance(health, contracts.Health):
                self.health.update(health)
        except contracts.ContractViolation as error:
            self.status('health_reject:%s' % error.code)

    def on_cap(self, msg):
        self.cap_value = float(msg.data)
        self.cap_at = time.monotonic()

    def on_watchdog(self, violations):
        if not violations:
            # 违规集合回到空是恢复；不要用空 reason 覆盖当前真正的 hold 原因。
            return
        codes = ','.join('%s:%s' % (item.channel, item.reason) for item in violations)
        rospy.logwarn('[safety] watchdog: %s state=%s' % (codes, self.core.state.value))
        with self.lock:
            if self.core.state is not SafetyState.ACTIVE:
                # 非执行态没有可撤的许可；此时发 watchdog 状态只会盖掉真正的 hold 原因。
                return
            self.core.revoke('E_SAFETY_WATCHDOG')
        self.status('hold:E_SAFETY_WATCHDOG:%s' % codes)

    # ---- 输出 -------------------------------------------------------
    def tick(self, _event=None):
        try:
            self._tick_once()
        except Exception as error:  # 任何异常都必须回到零速并锁存故障，不允许下一拍沿用旧许可
            rospy.logerr('[safety] tick failed: %s' % error)
            with self.lock:
                self.core.fault('E_SAFETY_TICK_FAULT')
            try:
                self.pub.publish(Twist())
            except Exception:
                pass

    def _tick_once(self):
        now = time.monotonic()
        with self.lock:
            # source 链只在 ACTIVE 期间生效：非执行态没有"该来却没来"的候选，
            # 否则启动后还没接到候选就被看门狗撤权（会误伤首次授权）。
            if self.core.state is not SafetyState.ACTIVE:
                self.watchdog.beat('source')
            healthy, health_code, _problems = require_healthy(self.health, self.require_health, now)
            if not healthy:
                # R2-03：只在**有运动可撤**时才因健康事实撤权。
                # 启动期定位尚未发首包是常态；无条件 revoke 会把 READY 打成 HOLD，
                # 而 HOLD 只能靠显式 enable 出来 ⇒ 整条链在缺首包的瞬间被永久锁死。
                if self.core.state is SafetyState.ACTIVE:
                    self.core.revoke('E_SAFETY_HEALTH_UNKNOWN')
                valid, code = False, health_code
            else:
                valid, code = self.core.tick(now)
            if getattr(self, '_prev_state', None) not in (None, self.core.state):
                rospy.logwarn('[safety] state %s -> %s (%s)'
                              % (self._prev_state.value, self.core.state.value, self.core.reason))
            self._prev_state = self.core.state
            permit = self.core.permit
            selection = self.arbiter.select(
                now, [] if permit is None else permit.sources,
                self.core.generation) if valid else None
            if selection is not None and selection.allowed:
                # B3：选出的源/能力必须由**本拍快照许可**允许，否则不得投影到 /cmd_vel。
                if permit is None or not permit.allows(selection.source_id, 'planar_twist'):
                    selection = arbiter_mod.Selection(False, 'E_SAFETY_SOURCE_UNKNOWN',
                                                      arbiter_mod.ZERO)
            if selection is None or not selection.allowed:
                self.publish(Twist(), 'hold:%s' % (code if selection is None else selection.code))
                return
            outcome = apply_limits(selection.twist, now,
                                   max_linear_mps=self.max_linear,
                                   max_angular_rps=self.max_angular,
                                   cap=self.cap_value, cap_at=self.cap_at,
                                   cap_configured=self.cap_configured)
            cmd = Twist()
            cmd.linear.x, cmd.linear.y, cmd.linear.z = outcome.twist.x, outcome.twist.y, outcome.twist.z
            cmd.angular.z = outcome.twist.wz
            self.output_seq += 1
            if not self.publish_authorized(cmd, outcome, selection, now, permit):
                self.output_seq -= 1
                self.publish(Twist(), 'hold:E_SAFETY_MOTION_WINDOW')
                return
            self.publish(cmd, 'track:%s' % selection.source_id)

    def publish_stop(self, stop_seq, stage, reason, evidence_kind=None, evidence_at=None):
        try:
            # ★stopped 帧必须带独立证据字段★：只发 stage 会被 schema 判
            # E_SAFETY_STOP_EVIDENCE，换选侧永远等不到 stopped（实测）。
            extra = {}
            if evidence_kind is not None:
                extra['evidence_kind'] = evidence_kind
            if evidence_at is not None:
                extra['evidence_at'] = evidence_at
            payload = contracts.StopStatus(stop_seq=int(stop_seq), stage=stage,
                                           reason=reason or stage, **extra)
            self.stop_status_pub.publish(String(data=contracts.dumps(payload)))
        except contracts.ContractViolation as error:
            rospy.logwarn('[safety] stop status not published: %s' % error.code)

    def publish_authorized(self, cmd, outcome, selection, now, permit):
        """发 AuthorizedMotion；返回是否成功。失败时调用方必须改发零速（不得只发 Twist）。"""
        if permit is None:
            return False
        try:
            authorized = contracts.AuthorizedMotion(
                permit_id=permit.permit_id, execution_generation=permit.execution_generation,
                seq=self.output_seq, frame=self.frame,
                twist=contracts.Twist(cmd.linear.x, cmd.linear.y, cmd.linear.z, cmd.angular.z),
                issued_wall=now, expires_wall=min(now + 0.2, permit.expires_wall),
                max_linear_mps=outcome.max_linear_mps, max_angular_rps=outcome.max_angular_rps,
                cap_source=outcome.cap_source, source_id=selection.source_id)
            self.auth_pub.publish(String(data=contracts.dumps(authorized)))
            return True
        except contracts.ContractViolation as error:
            rospy.logwarn('[safety] authorized motion not published: %s' % error.code)
            return False

    def publish(self, cmd, reason):
        self.pub.publish(cmd)
        self.watchdog.beat('output')
        if reason != self.last_status:
            self.status(reason)
            self.last_status = reason

    def on_enable(self, _request):
        with self.lock:
            ok, code = self.core.enable()
            self.status('enable_ok' if ok else 'enable_refused:%s' % code)
        if ok:
            rospy.loginfo('[safety] enabled by service; state=%s', self.core.state.value)
        else:
            rospy.logwarn('[safety] enable refused by service: %s', code)
        return TriggerResponse(success=ok, message=code)

    def status(self, text):
        # 诊断性状态也会走这里：清空记账，让下一拍把权威 hold 原因写回去。
        self.last_status = ''
        self.status_pub.publish(String(data='%s|gen=%s|%s'
                                      % (self.core.state.value, self.core.generation, text)))

    def shutdown(self):
        self.watchdog.stop()
        try:
            self.pub.publish(Twist())
        except Exception:
            pass


if __name__ == '__main__':
    rospy.init_node('safety_core_node')
    SafetyCoreNode()
    rospy.spin()
