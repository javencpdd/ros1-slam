"""Safety 的换选闸门实现（R2-05 B）：撤旧许可 → 停稳确认 → 新代次 → 重新申请。

`swapsequence` 只定义顺序，这里给出**对真实 Safety 的实现**。三条边界必须说清：

1. **撤许可 ≠ 停稳**。停止请求只声明"我要停"，Safety 收到后撤权、把候选打成 zero；
   真正"停稳"要看 Safety 状态面进 `HOLD` 且许可不再有效。`wait_stopped` 因此看状态面，
   不看自己刚发出去的那条请求（否则等于自己给自己盖章）。
2. **代次由 Safety 增**，不由本模块编。`bump_generation` 只读回 Safety 报的 gen：
   撤权时 Safety 会换代，重启一族旧许可；本模块若自己 +1，就会和 Safety 对不上。
3. **重新申请不续跑任务**。`request_permit` 只申请许可；旧任务一律作废，
   由操作者重新下达（`resumed_tasks` 恒空）。

ROS 依赖只在 `RosSafetyGate` 里，规则本身仍可单测。
"""
import json
import time

from pathlib import Path
import sys
_PKG_SRC = Path(__file__).resolve().parents[1] / 'src'  # 源码树直跑；安装态由 dist-packages 提供
if _PKG_SRC.is_dir() and str(_PKG_SRC) not in sys.path:
    sys.path.insert(0, str(_PKG_SRC))
from nav_platform.assembly.config import FrameworkError


class RosSafetyGate(object):
    """把 Safety 的公共话题/契约包成 `swapsequence.SwapGate`。

    参数（都可从 launch 覆盖）：
      stop_topic    `/nav/safety/stop`         —— v9.stop_request/1，scope=all
      status_topic  `/nav/safety/status`       —— "STATE|gen=N|detail"
      permit_topic  `/nav/safety/permit_request` —— v9.permit_request/1
    """

    def __init__(self, stop_topic='/nav/safety/stop', status_topic='/nav/safety/status',
                 permit_topic='/nav/safety/permit_request', sources=('navigation',),
                 capabilities=('planar_twist',), stop_seq_start=900000, permit_seq_start=1,
                 timeout_s=5.0, enable_service='/safety_core/enable',
                 stop_status_topic='/nav/safety/stop_status'):
        import rospy
        from std_msgs.msg import String

        self._rospy = rospy
        self._pub_stop = rospy.Publisher(stop_topic, String, queue_size=5)
        self._pub_permit = rospy.Publisher(permit_topic, String, queue_size=5)
        self._status = None
        self._stop_status = None
        self.sources = list(sources)
        self.capabilities = list(capabilities)
        self.stop_seq = int(stop_seq_start)
        self.permit_seq = int(permit_seq_start)
        self.timeout_s = float(timeout_s)
        self.enable_service = enable_service
        self.history = []
        # ★订阅必须在全部属性就绪之后★：回调走独立线程，先订阅后赋值会让
        # `_on_status` 在 `history` 存在前触发（实测 AttributeError，状态面全丢）。
        rospy.Subscriber(status_topic, String, self._on_status, queue_size=20)
        rospy.Subscriber(stop_status_topic, String, self._on_stop_status, queue_size=20)

    # ---- 状态面 ----
    def _on_status(self, msg):
        self._status = msg.data
        self.history.append((time.monotonic(), msg.data))
        if len(self.history) > 200:
            del self.history[:100]

    def _on_stop_status(self, msg):
        try:
            payload = json.loads(msg.data)
        except ValueError:
            return
        if isinstance(payload, dict):
            self._stop_status = payload

    def state(self):
        text = self._status or ''
        parts = text.split('|')
        state = parts[0] if parts else ''
        generation = None
        for part in parts:
            if part.startswith('gen='):
                try:
                    generation = int(part.split('=', 1)[1])
                except ValueError:
                    generation = None
        return state, generation, text

    def wait_for(self, predicate, timeout_s=None):
        deadline = time.monotonic() + (self.timeout_s if timeout_s is None else timeout_s)
        while time.monotonic() < deadline:
            if predicate(*self.state()):
                return True
            self._rospy.sleep(0.05)
        return False

    # ---- SwapGate 接口 ----
    def revoke(self, generation):
        # ★stop_seq 不能每次实例都从同一个基数重来★：两次换选都发 900001，
        # 会读到上一次 latch 的 stopped 帧（实测被 L1 抓到）。
        # 用 epoch 毫秒保证跨实例/跨次单调且不重复。
        self.stop_seq = max(self.stop_seq + 1, int(time.time() * 1000))
        self._pub_stop.publish(self._rospy_message('v9.stop_request/1', {
            'stop_seq': self.stop_seq, 'scope': 'all', 'reason': 'bt_swap',
            'origin': 'bt', 'execution_generation': int(generation)}))
        return {'stop_seq': self.stop_seq, 'old_generation': int(generation),
                'revoked_at': time.monotonic()}

    def wait_stopped(self, ack, timeout_s):
        """只认 Safety 的 `stop_status.stage=stopped` 且带独立证据。

        ★HOLD/READY/DISARMED 都不算停稳★：那只是“撤了许可”，车可能还在滑行。
        必须等同一 `stop_seq` 的 stopped 帧，且 `evidence_kind` 是
        device_reported / measured_velocity_window 之一（Safety 侧
        `StopController.confirm_stopped` 的合法证据类型）。
        """
        seq = (ack or {}).get('stop_seq')
        not_before = (ack or {}).get('revoked_at')

        def confirmed():
            payload = self._stop_status or {}
            if payload.get('stage') != 'stopped':
                return False
            if seq is not None and payload.get('stop_seq') != seq:
                return False
            # 契约里证据是嵌套对象 `{"evidence":{"kind","at"}}`，不是平铺字段。
            evidence = payload.get('evidence') or {}
            kind = evidence.get('kind') or payload.get('evidence_kind')
            if kind not in ('device_reported', 'measured_velocity_window'):
                return False
            at = evidence.get('at')
            # 同一主机 monotonic 可比；证据必须晚于本次撤权，不能拿旧帧充数。
            return at is not None and (not_before is None or at >= not_before)

        return self.wait_for(lambda *_: confirmed(), timeout_s)

    def bump_generation(self):
        state, generation, text = self.state()
        if generation is None:
            raise FrameworkError('E_SWAP_GENERATION', 'safety status has no gen: %s' % text)
        return generation

    def enable(self):
        """调用 Safety 的运行期 enable 服务（HOLD 只能被显式使能解除）。

        这不是"申请许可"：使能只把状态从 HOLD 推到 READY，是否给许可仍由 Safety 判。
        """
        from std_srvs.srv import Trigger

        try:
            self._rospy.wait_for_service(self.enable_service, timeout=self.timeout_s)
            proxy = self._rospy.ServiceProxy(self.enable_service, Trigger)
            response = proxy()
            return {'ok': bool(response.success), 'message': response.message}
        except Exception as error:                       # noqa: BLE001 - 服务缺失属可记录状态
            return {'ok': False, 'message': 'enable_unavailable: %s' % error}

    def request_permit_async(self):
        """只发许可申请、不等待：给采样探针用，避免阻塞观测循环。

        授权结果由 status 面（ACTIVE|gen=N）判定；本方法不返回 granted。
        """
        self.permit_seq += 1
        self._pub_permit.publish(self._rospy_message('v9.permit_request/1', {
            'seq': self.permit_seq, 'sources': self.sources,
            'capabilities': self.capabilities}))
        return self.permit_seq

    def request_permit(self, generation, retry_after_enable=True):
        outcome = self._request_permit_once(generation)
        if (not outcome.get('granted') and retry_after_enable
                and str(outcome.get('code')) == 'E_SAFETY_NO_PERMIT'):
            enabled = self.enable()
            outcome['enable'] = enabled
            if enabled.get('ok'):
                outcome = self._request_permit_once(generation)
                outcome['enable'] = enabled
        return outcome

    def _request_permit_once(self, generation):
        self.permit_seq += 1
        self._pub_permit.publish(self._rospy_message('v9.permit_request/1', {
            'seq': self.permit_seq, 'sources': self.sources,
            'capabilities': self.capabilities}))
        # ★授权必须属于请求的这一代★：只看 ACTIVE 会把旧代次残留当新授权。
        granted = self.wait_for(
            lambda state, gen, text: gen == generation
            and (state == 'ACTIVE' or 'permit_granted' in text),
            self.timeout_s)
        if granted:
            state_now, gen_now, _text = self.state()
            return {'permit_seq': self.permit_seq, 'generation': gen_now,
                    'granted': True}
        # 没授权时区分两件事：
        #   - Safety **有状态面应答**但没给许可（明确拒绝，安全态，可接受）；
        #   - 压根没有状态面（链路断了/节点不在），那是流程失败。
        state, gen, text = self.state()
        if not state:
            raise FrameworkError('E_SWAP_PERMIT',
                                 'safety has no status after the permit request (gen=%s)'
                                 % generation)
        reject = next((part for part in text.split('|') if part.startswith('permit_reject:')), '')
        # 换选后 Safety 处于 HOLD：它只能被显式 enable 出来，运行期没有 enable 入口，
        # 因此"重新申请被拒 E_SAFETY_NO_PERMIT"是当前架构下的预期安全终态。
        code = reject.split(':', 1)[1] if reject else ('E_SAFETY_NO_PERMIT'
                                                       if state == 'HOLD' else 'state:' + state)
        return {'permit_seq': self.permit_seq, 'generation': generation,
                'granted': False, 'safe_refusal': True, 'code': code,
                'state': state, 'status': text}

    def _rospy_message(self, type_id, payload):
        from std_msgs.msg import String
        body = {'type_id': type_id, 'schema_version': 1}
        body.update(payload)
        return String(data=json.dumps(body, sort_keys=True))
