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
        self.status_pub = rospy.Publisher(rospy.get_param('~status_topic', '/v8/safety/status'),
                                         String, queue_size=5)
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
        rospy.loginfo('[safety] up: state=%s gen=%s frame=%s'
                      % (self.core.state.value, self.core.generation, self.frame))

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
            self.status('permit_reject:%s' % error.code)
            return
        self.status('permit_granted')

    def on_stop(self, msg):
        try:
            request = contracts.parse(msg.data)
            if not isinstance(request, contracts.StopRequest):
                raise contracts.ContractViolation('E_SAFETY_TYPE', 'not a stop request')
            status = self.stops.request(request)
        except contracts.ContractViolation as error:
            self.status('stop_reject:%s' % error.code)
            return
        try:
            self.stops.revoke(status.stop_seq)
            self.stops.suppress(status.stop_seq)
        except contracts.ContractViolation as error:
            self.status('stop_partial:%s' % error.code)
            return
        self.status('stop_suppressed:%s' % status.stop_seq)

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
        codes = ','.join('%s:%s' % (item.channel, item.reason) for item in violations)
        with self.lock:
            if self.core.state is SafetyState.ACTIVE:
                self.core.revoke('E_SAFETY_WATCHDOG')
        self.status('hold:E_SAFETY_WATCHDOG:%s' % codes)

    # ---- 输出 -------------------------------------------------------
    def tick(self, _event=None):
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
            self.publish(cmd, 'track:%s' % selection.source_id)

    def publish(self, cmd, reason):
        self.pub.publish(cmd)
        self.watchdog.beat('output')
        if reason != self.last_status:
            self.last_status = reason
            self.status(reason)

    def status(self, text):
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
