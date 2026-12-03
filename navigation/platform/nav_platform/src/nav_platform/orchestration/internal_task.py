"""Orchestration：内部 Task 状态机与组件规格。

边界：Task 是「一次内部装配运行」，不是公共 Mission；进程启停、健康与停止链归 runtime。
"""
import enum
import math
import time
from collections import defaultdict

from nav_platform.runtime.process_control import (ComponentRunner, SimulatedRunner, OrchestratorError,
                                                  wait_ready, stop_chain, _finite_seconds,
                                                  ROLE_STOP_ORDER, SAFETY_ROLE,
                                                  READY_TIMEOUT, STOP_GRACE)

READY_TIMEOUT = 1.0
READY_INTERVAL = 0.005
STOP_GRACE = 0.05
STOP_FORCE_GRACE = 1.0

# 停止序：消费方先停、生产方后停；safety_arbiter 永远最后（拆除期间 /cmd_vel 仍被闸住）
ROLE_STOP_ORDER = ['controller', 'trajectory_validator', 'local_planner', 'global_planner',
                   'representation', 'map_server', 'mapping', 'global_localization',
                   'odometry', 'simulator', 'evaluator']
SAFETY_ROLE = 'safety_arbiter'


class TaskState(enum.Enum):
    PENDING = 'pending'
    STARTING = 'starting'
    RUNNING = 'running'
    CANCELLING = 'cancelling'
    COMPLETED = 'completed'
    CANCELLED = 'cancelled'
    FAILED = 'failed'


TRANSITIONS = {
    TaskState.PENDING: {TaskState.STARTING, TaskState.CANCELLED},
    TaskState.STARTING: {TaskState.RUNNING, TaskState.CANCELLING, TaskState.FAILED},
    TaskState.RUNNING: {TaskState.CANCELLING, TaskState.COMPLETED, TaskState.FAILED},
    TaskState.CANCELLING: {TaskState.CANCELLED, TaskState.FAILED},
}


class ComponentSpec:
    """从 manifest／锁文件派生的组件规格（编排只消费声明面，不 import ROS）。"""

    def __init__(self, component_id, roles, stop_method='none', resources=None):
        self.id = component_id
        self.roles = list(roles)
        self.stop_method = stop_method
        self.resources = list(resources or [])


class Task:
    def __init__(self, task_id, goal, specs):
        self.id = task_id
        self.goal = goal
        self.specs = specs
        self.state = TaskState.PENDING
        self.events = []  # (timestamp, from, to, cause) —— 事件留痕（P8 面）
        self.run_deadline = None  # monotonic；None 表示调用方未设运行超时
        self.stop_record = []

    def transition(self, new_state, cause):
        if new_state not in TRANSITIONS.get(self.state, set()):
            raise OrchestratorError('E_ORCH_TRANSITION',
                                    '%s→%s 非法（当前 %s，因 %s）' % (self.state.value, new_state.value,
                                                                      self.state.value, cause))
        old = self.state
        self.state = new_state
        self.events.append((time.time(), old.value, new_state.value, cause))


def check_budget(specs, budget):
    """V8-05 留白闭合：requires.resources 对预算的冲突检测（fail-closed）。

    预算键＝resources 枚举名（cpu／gpu_optional／gpu_required）逐件计数；
    gpu_required 逐件占 1 个独占 GPU。预算不足报 E_ORCH_RESOURCE，组合层不得静默超卖。
    """
    demand = defaultdict(int)
    for spec in specs:
        for resource in spec.resources:
            demand[resource] += 1
    for resource, quota in budget.items():
        if demand.get(resource, 0) > quota:
            raise OrchestratorError('E_ORCH_RESOURCE',
                                    '%s 需求 %d 超预算 %d' % (resource, demand[resource], quota))
    return dict(demand)


class Orchestrator:
    """任务 API：submit（预算 fail-closed）→ start（就绪门）→ 健康检查 → 取消/完成。"""

    def __init__(self, budget=None):
        self.budget = dict(budget or {})
        self.tasks = {}
        self._next = 0

    def submit(self, goal, specs):
        check_budget(specs, self.budget)
        self._next += 1
        task = Task('T%d' % self._next, goal, list(specs))
        self.tasks[task.id] = task
        return task

    def start(self, task, runners, ready_timeout=READY_TIMEOUT, run_timeout=None):
        _finite_seconds(ready_timeout, 'E_ORCH_READY_BUDGET_INVALID')
        if run_timeout is not None:
            _finite_seconds(run_timeout, 'E_ORCH_RUN_TIMEOUT_INVALID')
        task.transition(TaskState.STARTING, 'start')
        try:
            expected = {spec.id for spec in task.specs}
            if set(runners) != expected:
                raise OrchestratorError('E_ORCH_NO_RUNNER', '运行件与任务组件不一致')
            for runner in runners.values():
                runner.start()
            wait_ready(list(runners.values()), timeout=ready_timeout)
        except Exception as error:
            # Popen/OSError 也必须收回之前成功启动的组件；不得留下半启动任务。
            cleanup_specs = [s for s in task.specs if s.id in runners]
            try:
                task.stop_record = stop_chain(runners, cleanup_specs)
            finally:
                code = error.code if isinstance(error, OrchestratorError) else 'E_ORCH_START_FAILED'
                task.transition(TaskState.FAILED, code)
            if isinstance(error, OrchestratorError):
                raise
            raise OrchestratorError(code, str(error)) from error
        task.transition(TaskState.RUNNING, 'ready')
        if run_timeout is not None:
            task.run_deadline = time.monotonic() + float(run_timeout)
        return task

    def health_check(self, task, runners):
        if task.state != TaskState.RUNNING:
            return []
        dead = sorted(r.id for r in runners.values() if not r.is_alive())
        if dead:
            try:
                task.stop_record = stop_chain(runners, task.specs)
            finally:
                task.transition(TaskState.FAILED, 'died:%s' % ','.join(dead))
        elif task.run_deadline is not None and time.monotonic() >= task.run_deadline:
            try:
                task.stop_record = stop_chain(runners, task.specs)
            finally:
                task.transition(TaskState.FAILED, 'E_ORCH_RUN_TIMEOUT')
        return dead

    def cancel(self, task, runners):
        task.transition(TaskState.CANCELLING, 'cancel')
        record = stop_chain(runners, task.specs)
        task.stop_record = record
        task.transition(TaskState.CANCELLED, 'stopped')
        return record

    def complete(self, task, runners):
        if TaskState.COMPLETED not in TRANSITIONS.get(task.state, set()):
            raise OrchestratorError('E_ORCH_TRANSITION',
                                    '%s 状态不得完成（当前 %s）' % (task.id, task.state.value))
        record = stop_chain(runners, task.specs)
        task.stop_record = record
        task.transition(TaskState.COMPLETED, 'done')
        return record
