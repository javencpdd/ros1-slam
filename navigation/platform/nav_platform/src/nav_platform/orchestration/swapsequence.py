"""换选的有序交接：撤旧许可 → ACK/停稳 → 退净 → 新代次 → 重新申请。

为什么单独一份而不是塞进 `hotswap.apply*`：热替换有三件事必须按顺序发生，而它们的
**证据来源不同**——

  1. 撤掉旧许可与"真的停稳"只有 Safety 知道（许可、速度、代次在它手里）；
  2. "旧进程退净"只有 Runtime 知道（进程是否还活着）；
  3. "新组件就绪"只有 Assembly 知道（ready 标记）。

旧实现 `apply` 只做第 2、3 件：直接 `assembly.stop()` 再起新的，中间没有任何撤许可
动作。后果是换选窗口里旧许可仍然热——**旧任务在新组件起来后仍可能被放行**，也就是
"旧任务复活"。本模块把五步固定成一条链，任何一步失败都有明确的回退去向。

判据留在纯 Python，不依赖 ROS：`gate` 由调用方注入（生产里是 Safety 的 ROS 桥，测试里
是记录器）。这样"停止顺序"可以被单测钉住，而不是靠现场的日志顺序去猜。
"""
from pathlib import Path
import sys
from nav_platform.assembly.config import FrameworkError


class SwapGate(object):
    """调用方注入的许可闸门接口（生产实现见 `framework/safety_bridge.py`）。

    约定：
      - `revoke(generation)` 撤掉该代次的全部许可，返回一个可核对的 ack 标识；
      - `wait_stopped(ack)` 阻塞到"确已停稳"，超时返回 False（**不许拿 ack 当停稳**）；
      - `bump_generation()` 只增；返回新一代次；
      - `request_permit(generation)` 重新申请许可；**不自动续跑任何旧任务**。
    """

    def revoke(self, generation):
        raise NotImplementedError

    def wait_stopped(self, ack, timeout_s):
        raise NotImplementedError

    def bump_generation(self):
        raise NotImplementedError

    def request_permit(self, generation):
        raise NotImplementedError


def _alive(assembly):
    return [iid for iid, runner in assembly.runners.items() if runner.is_alive()]


def guarded_swap(assembly, catalog, record, new_plan, gate, ready_timeout=10.0,
                 stop_timeout=5.0, new_assembly_factory=None):
    """按五步交接替换整个装配。

    失败语义（每一步都写进 `record['postconditions']['steps']`，便于事后归因）：

      | 失败点 | 旧装配 | 代次 | 旧任务 |
      |---|---|---|---|
      | 撤许可/停稳 | 原样保留（未停） | 不变 | 不受影响 |
      | 退净后起新件失败 | 重启旧装配 | 不变 | 不自动续跑（由操作者重新下达） |
      | 新件就绪但申请许可失败 | 停新件、重启旧装配 | **已增**（代次只增不回退） | 不自动续跑 |

    代次在"旧装配退净"之后才增，且在回滚时**不回退**：代次是"发生过一次换选"的事实，
    回退会让旧代次的许可重新变得有效。这一点写在 `record['postconditions']['generation_policy']`。
    """
    from nav_platform.runtime.runtime import Assembly

    steps = []

    def note(step, **fields):
        entry = {'step': step, 'ok': True}
        entry.update(fields)
        steps.append(entry)
        return entry

    def fail(step, code, detail, **fields):
        entry = {'step': step, 'ok': False, 'code': code, 'detail': detail}
        entry.update(fields)
        steps.append(entry)
        record.setdefault('postconditions', {})
        record['postconditions'].update({'steps': steps, 'failed_step': step,
                                         'single_command_writer': False})
        raise FrameworkError(code, detail)

    old_generation = record.get('epoch', 0)
    # 0) 起点必须是"有许可可撤"的活跃态：否则后面"退净→换代次"只走了一半就失败，
    #    旧装配已经停了、代次却没动，回滚也没意义（二轮 L1 指出的 P2）。
    probe = getattr(gate, 'state', None)
    if callable(probe):
        snapshot = probe() or ('', None, '')
        state = snapshot[0]
        # ★代次以 Safety 现值为准★：外部 JSON 的 epoch 可能是旧的或手填的，
        # 直接拿它撤权会得到 E_SAFETY_GEN_MISMATCH（实测）。
        if len(snapshot) > 1 and isinstance(snapshot[1], int):
            old_generation = snapshot[1]
            record['epoch'] = old_generation
        # 只接受 ACTIVE：READY 表示"已使能但没许可"，此时撤权不会换代次，
        # 退净之后再 bump 必然失败且已无可回滚的旧装配（二轮 L1 实测）。
        if state and state != 'ACTIVE':
            fail('precheck', 'E_SWAP_NOT_ACTIVE',
                 'swap must start from an authorised state, got %s' % state)
        note('precheck', state=state, generation=old_generation)

    # 1) 撤旧许可
    try:
        ack = gate.revoke(old_generation)
    except Exception as error:                       # noqa: BLE001 - 闸门故障一律视为失败
        fail('revoke', 'E_SWAP_REVOKE', '%s: %s' % (type(error).__name__, error))
    note('revoke', generation=old_generation, ack=ack)

    # 2) 等停稳：ack 不等于停稳，必须另有确认
    if not gate.wait_stopped(ack, stop_timeout):
        fail('wait_stopped', 'E_SWAP_NOT_STOPPED',
             'safety did not confirm the stop within %.1fs' % stop_timeout)
    note('wait_stopped', ack=ack)

    # 3) 旧装配退净：Safety 说停了还不够，进程必须真的退出
    old_runners = list(assembly.runners.values())
    assembly.stop()
    still = _alive(assembly)
    if still or any(runner.is_alive() for runner in old_runners):
        fail('drain', 'E_SWAP_DRAIN', 'old instances still alive: %s' % (still or 'unknown'))
    record['preconditions']['assembly_stopped'] = True
    note('drain', instances=len(old_runners))

    # 4) 新代次（回滚也不回退）
    try:
        new_generation = gate.bump_generation()
    except Exception as error:                       # noqa: BLE001
        fail('bump', 'E_SWAP_GENERATION', '%s: %s' % (type(error).__name__, error))
    if not isinstance(new_generation, int) or new_generation <= old_generation:
        fail('bump', 'E_SWAP_GENERATION',
             'generation must move forward: %s -> %s' % (old_generation, new_generation))
    note('bump', generation=new_generation)

    factory = new_assembly_factory or (
        lambda: Assembly(new_plan, catalog, command_factory=assembly.command_factory,
                         ready_timeout=ready_timeout))
    new_assembly = None
    try:
        new_assembly = factory()
        new_assembly.start()
    except Exception as error:                       # noqa: BLE001
        # 回滚：代次已增不回退；旧装配按原计划重启，旧任务由操作者重新下达
        rolled = _restart(assembly)
        fail('start', 'E_SWAP_START', '%s: %s' % (type(error).__name__, error),
             rolled_back=rolled, generation=new_generation)
    note('start', instances=len(new_assembly.runners))

    # 5) 重新申请许可（只对新代次申请；不续跑旧任务）
    try:
        permit = gate.request_permit(new_generation)
    except Exception as error:                       # noqa: BLE001
        new_assembly.stop()
        rolled = _restart(assembly)
        fail('permit', 'E_SWAP_PERMIT', '%s: %s' % (type(error).__name__, error),
             rolled_back=rolled, generation=new_generation)
    # ★非法 permit 返回值必须拒绝★：不是 dict 或缺 bool granted 都不能被当成
    # “已授权”——旧实现用 `is False` 判断，字符串/None 都会落到 granted 分支。
    if not isinstance(permit, dict) or not isinstance(permit.get('granted'), bool):
        new_assembly.stop()
        rolled = _restart(assembly)
        fail('permit', 'E_SWAP_PERMIT',
             'permit must be a dict with bool granted, got %r' % (permit,),
             rolled_back=rolled, generation=new_generation)
    # "Safety 明确拒绝重新授权"不等于换选失败：拒绝后装配处于无许可的安全态
    # （不输出运动），这是可接受的终态；流程本身失败（异常/无响应）才是失败。
    refused = permit['granted'] is False
    note('permit', generation=new_generation, permit=permit,
         granted=not refused)

    record['postconditions'] = {
        'steps': steps,
        'new_ready': bool(new_assembly.ready()),
        'single_command_writer': True,
        'old_stopped': True,
        'generation': new_generation,
        'generation_policy': 'monotonic_no_rollback',
        # 只声明"申请被受理并给出结论"：拒绝时是安全终态，但**不**等于已重新授权。
        'permit_outcome': ('refused:' + str(permit.get('code') or 'unknown'))
                          if refused else 'granted',
        'permit_regranted': not refused,
        'resumed_tasks': [],          # 设计上恒为空：换选不恢复任何旧任务
    }
    record['epoch'] = new_generation
    return record, new_assembly


def _restart(assembly):
    """回滚：把旧装配按原计划重新起来。失败只记录，不再抛（已经处在失败路径上）。"""
    try:
        assembly.started = False
        assembly.start()
        return True
    except Exception:                                # noqa: BLE001 - 回滚失败由上层报警
        return False
