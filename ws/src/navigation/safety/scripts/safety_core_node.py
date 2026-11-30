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
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import rospy  # noqa: E402
from geometry_msgs.msg import Twist  # noqa: E402
from std_msgs.msg import Float32, String  # noqa: E402

from safety_core import arbiter as arbiter_mod  # noqa: E402
from safety_core import contracts  # noqa: E402
from safety_core.authorization import AuthorizationCore, PreflightFacts, SafetyState  # noqa: E402
from safety_core.guards import require_healthy  # noqa: E402
from safety_core.limits import apply as apply_limits  # noqa: E402
from safety_core.stop import StopController  # noqa: E402
from safety_core.watchdog import HealthRegistry, Watchdog  # noqa: E402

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


class SafetyCoreNode:
    def __init__(self):
        self.frame = rospy.get_param('~frame', 'base_link')
        self.robot_id = rospy.get_param('~robot_id', 'lite3-01')
        self.capability_version = rospy.get_param('~capability_version', 'cap-1')
        self.calibrated = bool(rospy.get_param('~calibration_ok', True))
        self.profile_ok = bool(rospy.get_param('~profile_ok', True))
        self.cap_configured = bool(rospy.get_param('~cap_configured', False))
        self.require_health = tuple(rospy.get_param('~require_health', []))
        self.max_linear = float(rospy.get_param('~max_linear_mps', 0.5))
        self.max_angular = float(rospy.get_param('~max_angular_rps', 1.0))

        self.core = AuthorizationCore(float(rospy.get_param('~permit_ttl_s', 1.0)))
        self.core.preflight(PreflightFacts(self.robot_id, self.capability_version,
                                           self.profile_ok, self.calibrated))
        if bool(rospy.get_param('~enable', False)):
            ok, code = self.core.enable()
            if not ok:
                rospy.logwarn('[safety] enable refused: %s' % code)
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
        self.auth_pub = rospy.Publisher(rospy.get_param('~authorized_topic', '/v8/safety/authorized_motion'),
                                        String, queue_size=5)
        # latch：后接入的监督者也能看到"当前为何不动"，避免启动期状态丢失后无从归因
        self.status_pub = rospy.Publisher(rospy.get_param('~status_topic', '/v8/safety/status'),
                                         String, queue_size=5, latch=True)
        rospy.Subscriber(rospy.get_param('~candidate_topic', '/v8/safety/candidate'),
                         String, self.on_candidate, queue_size=20)
        rospy.Subscriber(rospy.get_param('~permit_topic', '/v8/safety/permit_request'),
                         String, self.on_permit_request, queue_size=5)
        rospy.Subscriber(rospy.get_param('~stop_topic', '/v8/safety/stop'), String,
                         self.on_stop, queue_size=5)
        rospy.Subscriber(rospy.get_param('~health_topic', '/v8/safety/health'), String,
                         self.on_health, queue_size=20)
        rospy.Subscriber(rospy.get_param('~cap_topic', '/v8/safety/speed_cap'), Float32,
                         self.on_cap, queue_size=5)

        # permit 时效由 AuthorizationCore.tick 单独负责，看门狗只盯"该有数据却没有"的链路。
        self.watchdog = Watchdog({'source': 0.5, 'output': 0.2}, tick_s=0.05)
        self.watchdog.start(self.on_watchdog)
        self.timer = rospy.Timer(rospy.Duration(0.05), self.tick)
        rospy.on_shutdown(self.shutdown)
        rospy.loginfo('[safety] up: state=%s gen=%s frame=%s require_health=%s'
                      % (self.core.state.value, self.core.generation, self.frame,
                         list(self.require_health)))

    # ---- 回调 -------------------------------------------------------
    def on_candidate(self, msg):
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
        if self.core.state is not SafetyState.ACTIVE:
            # 未在执行态时收下的候选，会在授权后被直接选中执行；一律不入库。
            self.status('reject:E_SAFETY_NOT_ACTIVE')
            return
        try:
            self.arbiter.submit(request, time.monotonic())
        except contracts.ContractViolation as error:
            rospy.logwarn('[safety] candidate submit reject: %s (%s)'
                          % (error.code, error.detail))
            self.status('reject:%s' % error.code)
            return
        self.watchdog.beat('source')

    def on_permit_request(self, msg):
        try:
            payload = json.loads(msg.data)
            sources = payload['sources']
            capabilities = payload['capabilities']
        except (ValueError, KeyError, TypeError) as error:
            self.status('permit_reject:E_SAFETY_JSON:%s' % error)
            return
        try:
            self.core.grant(time.monotonic(), sources, capabilities,
                            max_linear_mps=self.max_linear, max_angular_rps=self.max_angular)
        except contracts.ContractViolation as error:
            rospy.logwarn('[safety] permit rejected: %s (%s) state=%s'
                          % (error.code, error.detail, self.core.state.value))
            self.status('permit_reject:%s' % error.code)
            return
        self.status('permit_granted')

    def on_stop(self, msg):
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
            # 与输出回路同一把锁：抑制阶段置位后，不可能再插进一拍非零。
            try:
                status = self.stops.request(request)
                self.stops.revoke(status.stop_seq)
                self.stops.suppress(status.stop_seq)
            except contracts.ContractViolation as error:
                self.status('stop_reject:%s' % error.code)
                return
            self.publish(Twist(), 'stop_suppressed:%s' % status.stop_seq)

    def on_health(self, msg):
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
        except Exception as error:  # 任何异常都必须回到零速，不能让上一拍非零留在总线上
            rospy.logerr('[safety] tick failed: %s' % error)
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
                self.core.revoke('E_SAFETY_HEALTH_UNKNOWN')
                valid, code = False, health_code
            else:
                valid, code = self.core.tick(now)
            if getattr(self, '_prev_state', None) not in (None, self.core.state):
                rospy.logwarn('[safety] state %s -> %s (%s)'
                              % (self._prev_state.value, self.core.state.value, self.core.reason))
            self._prev_state = self.core.state
            selection = self.arbiter.select(
                now, [] if self.core.permit is None else self.core.permit.sources,
                self.core.generation) if valid else None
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
            if not self.publish_authorized(cmd, outcome, selection, now):
                self.output_seq -= 1
                self.publish(Twist(), 'hold:E_SAFETY_MOTION_WINDOW')
                return
            self.publish(cmd, 'track:%s' % selection.source_id)

    def publish_authorized(self, cmd, outcome, selection, now):
        """发 AuthorizedMotion；返回是否成功。失败时调用方必须改发零速（不得只发 Twist）。"""
        permit = self.core.permit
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
