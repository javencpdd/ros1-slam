"""Runtime：组件运行面与停止链。

从 v8 orchestrator 拆出，只保留「进程/运行面」：就绪轮询、逆序停止、运行器抽象。
任务状态机在 nav_platform.runtime.session；两者不共享状态对象。
"""
import enum
import math
import time
from collections import defaultdict

READY_TIMEOUT = 1.0
READY_INTERVAL = 0.005
STOP_GRACE = 0.05
STOP_FORCE_GRACE = 1.0

# 停止序：消费方先停、生产方后停；safety_arbiter 永远最后（拆除期间 /cmd_vel 仍被闸住）
ROLE_STOP_ORDER = ['controller', 'trajectory_validator', 'local_planner', 'global_planner',
                   'representation', 'map_server', 'mapping', 'global_localization',
                   'odometry', 'simulator', 'evaluator']
SAFETY_ROLE = 'safety_arbiter'


class OrchestratorError(Exception):
    def __init__(self, code, detail):
        super().__init__(code + ': ' + detail)
        self.code = code
        self.detail = detail


def _finite_seconds(value, code, positive=False):
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value) or value < 0 or (positive and value == 0)):
        raise OrchestratorError(code, '预算必须为有限%s秒数' % ('正' if positive else '非负'))
    return value


def wait_ready(runners, timeout=READY_TIMEOUT, interval=READY_INTERVAL):
    """就绪＝可观测条件（runner.ready()），条件轮询＋超时拒绝。

    A2 判据「无固定等待冒充就绪」：永不因睡满一段时间而宣布就绪，只认条件成立；
    条件在超时内不成立＝E_ORCH_READY_TIMEOUT（进入停止链，不冒充 RUNNING）。
    """
    _finite_seconds(timeout, 'E_ORCH_READY_BUDGET_INVALID')
    _finite_seconds(interval, 'E_ORCH_READY_BUDGET_INVALID', positive=True)
    deadline = time.monotonic() + timeout
    while True:
        pending = [r.id for r in runners if not r.ready()]
        if not pending:
            return
        if time.monotonic() >= deadline:
            detail = []
            for runner in runners:
                if runner.id in pending and hasattr(runner, 'tail'):
                    line = runner.tail()
                    if line:
                        detail.append('%s: %s' % (runner.id, line))
            raise OrchestratorError(
                'E_ORCH_READY_TIMEOUT',
                '未就绪: %s%s' % (','.join(sorted(pending)),
                                 ('\n' + '\n'.join(detail)) if detail else ''))
        time.sleep(interval)


def stop_order(specs):
    def rank(spec):
        if SAFETY_ROLE in spec.roles:
            return len(ROLE_STOP_ORDER) + 1  # 仲裁器最后
        for index, role in enumerate(ROLE_STOP_ORDER):
            if role in spec.roles:
                return index
        return len(ROLE_STOP_ORDER)  # 未知角色：仲裁器之前、其余之后

    return sorted(specs, key=rank)


def stop_chain(runners, specs, grace=STOP_GRACE):
    """按序停止＋挂起升级：declared stop_method（none→kill 兜底）；grace 内未死→force。

    返回逐件停止记录（id, method, outcome）；终态仍有活件＝E_ORCH_STOP_FAILED。
    """
    _finite_seconds(grace, 'E_ORCH_STOP_BUDGET_INVALID')
    record = []
    for spec in stop_order(specs):
        runner = runners.get(spec.id)
        if runner is None:
            raise OrchestratorError('E_ORCH_NO_RUNNER', '组件 %s 无运行件' % spec.id)
        method = spec.stop_method if spec.stop_method != 'none' else 'kill'
        runner.stop(method)
        deadline = time.monotonic() + grace
        while not runner.is_stopped() and time.monotonic() < deadline:
            time.sleep(0.002)
        if not runner.is_stopped():
            runner.force()
            deadline = time.monotonic() + STOP_FORCE_GRACE
            while not runner.is_stopped() and time.monotonic() < deadline:
                time.sleep(0.002)
            outcome = 'forced'
        else:
            outcome = 'stopped'
        if runner.is_stopped() and hasattr(runner, 'reap'):
            runner.reap()
        record.append({'id': spec.id, 'method': method, 'outcome': outcome})
    alive = [r.id for r in runners.values() if not r.is_stopped()]
    if alive:
        raise OrchestratorError('E_ORCH_STOP_FAILED', '无法退净: %s' % ','.join(sorted(alive)))
    return record


class ComponentRunner:
    """运行面抽象：真实进程/ROS 适配器与 SimulatedRunner 实现同一接口。"""

    def start(self):
        raise NotImplementedError

    def stop(self, method):
        raise NotImplementedError

    def force(self):
        raise NotImplementedError

    def ready(self):
        raise NotImplementedError

    def is_alive(self):
        raise NotImplementedError

    def is_stopped(self):
        """停止判定允许运行件计入子进程/资源，健康判定仍检查主进程。"""
        return not self.is_alive()


class SimulatedRunner(ComponentRunner):
    """故障注入载体：ready_polls（就绪前轮询次数）、hang_stop（停止挂起）、手动 die()。"""

    def __init__(self, spec, ready_polls=0, hang_stop=False):
        self.id = spec.id
        self.spec = spec
        self.ready_polls = ready_polls
        self.hang_stop = hang_stop
        self.alive = False
        self.poll_count = 0
        self.stops = []

    def start(self):
        self.alive = True
        self.poll_count = 0

    def ready(self):
        self.poll_count += 1
        return self.alive and self.poll_count > self.ready_polls

    def is_alive(self):
        return self.alive

    def die(self):
        self.alive = False  # 注入：进程死亡

    def stop(self, method):
        self.stops.append(method)
        if not self.hang_stop:
            self.alive = False

    def force(self):
        self.stops.append('force')
        self.alive = False
