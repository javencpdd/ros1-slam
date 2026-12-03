"""V8-X3 v0.1 hot-swap contract: prepare a compatible replacement, then apply
with a stop-before-start handoff. This is 'stop then change composition', not a
live in-process state transfer; the opaque state record is carried for the next
component to consume explicitly.
"""
import copy
import hashlib
import json
import tempfile
import time
from pathlib import Path

from nav_platform.assembly import safety
from nav_platform.assembly import execution
import sys
from nav_platform.assembly.config import FrameworkError, load_yaml


def _digest(plan):
    payload = {key: value for key, value in plan.items() if key != 'digest'}
    text = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(',', ':'))
    return hashlib.sha256(text.encode()).hexdigest()


def _ports(component):
    rows = []
    for direction, key in (('input', 'inputs'), ('output', 'outputs')):
        for port in component.get(key, []):
            rows.append((direction, port['name'], port.get('type'), port.get('schema'),
                         port.get('command_topic')))
    return tuple(sorted(rows, key=lambda row: (row[0], row[1])))


def validate_record(record):
    required = ('schema_version', 'task_id', 'instance_id', 'old_component',
                'new_component', 'state', 'epoch', 'preconditions', 'postconditions')
    if not isinstance(record, dict) or any(key not in record for key in required):
        raise FrameworkError('E_SWAP_RECORD', 'missing hot_swap fields')
    if record['schema_version'] != 1 or not isinstance(record['epoch'], int) or record['epoch'] < 0:
        raise FrameworkError('E_SWAP_RECORD', 'bad schema_version/epoch')
    if not isinstance(record['state'], dict):
        raise FrameworkError('E_SWAP_RECORD', 'state must be an object')
    try:
        json.dumps(record['state'])
    except (TypeError, ValueError):
        raise FrameworkError('E_SWAP_RECORD', 'state is not JSON serializable')
    for group in ('preconditions', 'postconditions'):
        if not isinstance(record[group], dict):
            raise FrameworkError('E_SWAP_RECORD', '%s must be an object' % group)
    return record


def prepare(plan, catalog, instance_id, new_component_id, state=None,
            task_id=None, epoch=0, params=None):
    """Check role/port/ownership compatibility; return (record, new_plan)."""
    instance = next((item for item in plan['instances'] if item['id'] == instance_id), None)
    if instance is None:
        raise FrameworkError('E_SWAP_INSTANCE', instance_id)
    old_id = instance['component']
    old = catalog['components'].get(old_id)
    new = catalog['components'].get(new_component_id)
    if old is None or new is None:
        raise FrameworkError('E_SWAP_COMPONENT', new_component_id)
    if sorted(old['roles']) != sorted(new['roles']):
        raise FrameworkError('E_SWAP_ROLES', '%s vs %s' % (old['roles'], new['roles']))
    if _ports(old) != _ports(new):
        raise FrameworkError('E_SWAP_PORTS', '%s -> %s' % (old_id, new_component_id))
    new_plan = copy.deepcopy(plan)
    for item in new_plan['instances']:
        if item['id'] == instance_id:
            item['component'] = new_component_id
            item['launch'] = copy.deepcopy(new['launch'])
            item['component_sha256'] = execution.component_digest(new)
            if params is not None:
                item['params'] = dict(params)
            break
    new_plan['execution_sha256'] = execution.plan_binding(new_plan)
    new_plan['digest'] = _digest(new_plan)
    execution.check_transition(plan, new_plan, catalog, load_yaml)
    checked = safety.check_plan(new_plan, catalog)
    record = validate_record({
        'schema_version': 1,
        'task_id': task_id or plan['name'],
        'instance_id': instance_id,
        'old_component': old_id,
        'new_component': new_component_id,
        'state': dict(state or {}),
        'epoch': epoch,
        'preconditions': {'assembly_stopped': False,
                          'no_command_overlap': True,
                          'tf_edges_preserved': True},
        'postconditions': {'new_ready': False, 'single_command_writer': bool(checked['ok'])}})
    return record, new_plan


def _check_apply(assembly, catalog, record, new_plan):
    validate_record(record)
    execution.check_transition(assembly.plan, new_plan, catalog, load_yaml)
    iid = record['instance_id']
    old = next((i for i in assembly.plan['instances'] if i['id'] == iid), None)
    new = next((i for i in new_plan['instances'] if i['id'] == iid), None)
    if (old is None or new is None or old['component'] != record['old_component']
            or new['component'] != record['new_component']):
        raise FrameworkError('E_SWAP_RECORD', 'record/plan component mismatch')


def _owns_command(catalog, component_id):
    component = catalog['components'].get(component_id) or {}
    return any(port.get('command_topic') for port in component.get('outputs', []))


def apply(assembly, catalog, record, new_plan, ready_timeout=10.0, allow_unguarded=False,
          gate=None):
    """停旧起新（**不做撤许可、不换代次**）。

    ★这不是换选路径★：本函数只保证"先停后起"，中间没有任何 Safety 参与。
    带命令输出（`command_topic`）的组件一旦这样换，旧许可在窗口里仍热、旧代次也没变，
    旧任务可能在新组件上复活。此类替换必须走 `swapsequence.guarded_swap`
    （撤许可 → 停稳 → 退净 → 新代次 → 重新申请）。默认对命令所有者直接拒绝。
    """
    from nav_platform.runtime.runtime import Assembly

    # ★先验记录再读字段★：残缺 record 必须得到 E_SWAP_RECORD，不能是 KeyError。
    record = validate_record(record)
    # 守卫放在最前：命令所有者连"试一下"都不许——先拒绝，再谈计划是否一致。
    if not allow_unguarded and (_owns_command(catalog, record['old_component'])
                               or _owns_command(catalog, record['new_component'])):
        if gate is None:
            raise FrameworkError('E_SWAP_NEEDS_GATE',
                                 'command owner must be swapped through guarded_swap')
        # 生产调用方给了 gate：先做与热替换同一套计划/身份校验，再交给
        # Assembly 的 guarded_swap（撤许可→停稳→退净→新代次→重新申请）。
        _check_apply(assembly, catalog, record, new_plan)
        return assembly.swap(catalog, record, new_plan, gate, ready_timeout=ready_timeout)
    _check_apply(assembly, catalog, record, new_plan)
    old_runners = list(assembly.runners.values())
    assembly.stop()
    if any(runner.is_alive() for runner in old_runners):
        raise FrameworkError('E_SWAP_STOP', 'old assembly still alive')
    record['preconditions']['assembly_stopped'] = True
    new_assembly = Assembly(new_plan, catalog, command_factory=assembly.command_factory,
                            ready_timeout=ready_timeout)
    try:
        new_assembly.start()
    except Exception as error:
        record['postconditions'] = {'new_ready': False, 'single_command_writer': False}
        raise FrameworkError('E_SWAP_START', '%s: %s' % (type(error).__name__, error))
    record['postconditions'] = {'new_ready': new_assembly.ready(),
                                'single_command_writer': True}
    record['epoch'] += 1
    return record, new_assembly


def _overlap_safe(component):
    return (not component.get('tf_edges')
            and not any(port.get('command_topic')
                        for port in component.get('outputs', [])))


def apply_overlap(assembly, catalog, record, new_plan, ready_timeout=10.0,
                  ready_check=None):
    """Start the replacement first, wait until ready, then stop the old one.

    Restricted to instances without command topics and TF edges: during the
    overlap both may publish ordinary data, which is acceptable only for
    read-only/latched providers. `ready_check()` is polled when given; otherwise
    the runner's ready marker is used.
    """
    from nav_platform.orchestration import internal_task as orch
    from nav_platform.runtime.process_runner import ProcessRunner

    # 重叠换选自己已有更具体的拒绝（`E_SWAP_OVERLAP`），这里不抢先报通用码。
    _check_apply(assembly, catalog, record, new_plan)
    instance_id = record['instance_id']
    old_runner = assembly.runners.get(instance_id)
    old_spec = next((spec for spec in assembly.task.specs if spec.id == instance_id), None)
    if old_runner is None or old_spec is None:
        raise FrameworkError('E_SWAP_INSTANCE', instance_id)
    old_component = catalog['components'][record['old_component']]
    new_component = catalog['components'][record['new_component']]
    if not _overlap_safe(old_component) or not _overlap_safe(new_component):
        raise FrameworkError('E_SWAP_OVERLAP', 'command or TF ownership')
    new_instance = next(item for item in new_plan['instances']
                        if item['id'] == instance_id)
    new_instance['runtime_name'] = '%s_swap%d' % (instance_id, record['epoch'] + 1)
    new_spec = orch.ComponentSpec(instance_id, new_component['roles'],
                                  stop_method=new_component['stop'],
                                  resources=new_component.get('resources', []))
    new_argv, new_marker = assembly.command_for(new_instance, new_component, plan=new_plan)
    state_file = None
    env = None
    if record['state']:
        handle = tempfile.NamedTemporaryFile('w', prefix='v8_swap_', suffix='.json',
                                             delete=False, encoding='utf-8')
        json.dump(record['state'], handle, ensure_ascii=False, sort_keys=True)
        handle.close()
        state_file = handle.name
        env = {'V8_HOT_SWAP_STATE': state_file,
               'V8_HOT_SWAP_INSTANCE': instance_id,
               'V8_HOT_SWAP_EPOCH': str(record['epoch'] + 1)}
    new_runner = ProcessRunner(new_spec, new_argv, ready_marker=new_marker, env=env)
    try:
        new_runner.start()
        if ready_check is not None:
            deadline = time.monotonic() + ready_timeout
            while True:
                try:
                    if ready_check():
                        break
                except Exception:
                # 宽泛静默（2026-11-18 标注）：此处吞掉任何异常且不留痕。
                # 排查「静默失败」时优先看这一行——日志缺失往往从这里开始。
                    pass
                if time.monotonic() >= deadline:
                    raise TimeoutError('replacement not ready')
                time.sleep(.1)
        else:
            from nav_platform.runtime.process_control import wait_ready
            wait_ready([new_runner], timeout=ready_timeout)
    except Exception as error:
        new_runner.stop(new_component['stop'])
        new_runner.reap()
        if state_file:
            Path(state_file).unlink(missing_ok=True)
        record['postconditions'] = {'new_ready': False, 'single_command_writer': True,
                                    'rolled_back': True, 'overlap': False}
        raise FrameworkError('E_SWAP_START', '%s; old kept running' % error)
    record['preconditions']['new_ready_before_stop'] = True
    record['preconditions']['old_alive_before_stop'] = old_runner.is_alive()
    old_runner.stop(old_spec.stop_method)
    old_runner.reap()
    if old_runner.is_alive():
        new_runner.stop(new_component['stop'])
        new_runner.reap()
        if state_file:
            Path(state_file).unlink(missing_ok=True)
        raise FrameworkError('E_SWAP_STOP', 'old instance still alive')
    assembly.runners[instance_id] = new_runner
    for index, spec in enumerate(assembly.task.specs):
        if spec.id == instance_id:
            assembly.task.specs[index] = new_spec
            break
    assembly.plan = new_plan
    new_runner.state_file = state_file
    record['postconditions'] = {'new_ready': True, 'single_command_writer': True,
                                'rolled_back': False, 'overlap': True,
                                'old_stopped': True}
    record['epoch'] += 1
    return record, new_runner


def apply_instance(assembly, catalog, record, new_plan, ready_timeout=10.0,
                   pre_stop=None, post_start=None):
    """Replace one instance while the rest of the assembly keeps running.

    The old process is stopped and reaped before the new one starts, so there is
    no command/TF overlap. On start failure the old component is restarted; the
    task object stays RUNNING and carries the opaque state record.
    """
    from nav_platform.orchestration import internal_task as orch
    from nav_platform.runtime.process_runner import ProcessRunner

    # 单实例/重叠换选同样不许绕过撤权：命令所有者必须走 guarded_swap。
    validate_record(record)
    if (_owns_command(catalog, record['old_component'])
            or _owns_command(catalog, record['new_component'])):
        raise FrameworkError('E_SWAP_NEEDS_GATE',
                             'command owner must be swapped through guarded_swap')
    _check_apply(assembly, catalog, record, new_plan)
    instance_id = record['instance_id']
    old_runner = assembly.runners.get(instance_id)
    if old_runner is None:
        raise FrameworkError('E_SWAP_INSTANCE', instance_id)
    old_spec = next((spec for spec in assembly.task.specs if spec.id == instance_id), None)
    if old_spec is None:
        raise FrameworkError('E_SWAP_INSTANCE', instance_id)
    old_instance = next(item for item in assembly.plan['instances']
                        if item['id'] == instance_id)
    old_component = catalog['components'][record['old_component']]
    old_argv, old_marker = assembly.command_for(old_instance, old_component)
    if pre_stop is not None:
        pre_stop()
    old_runner.stop(old_spec.stop_method)
    old_runner.reap()
    if old_runner.is_alive():
        raise FrameworkError('E_SWAP_STOP', 'old instance still alive')
    record['preconditions']['target_stopped'] = True

    new_component = catalog['components'][record['new_component']]
    new_instance = next(item for item in new_plan['instances']
                        if item['id'] == instance_id)
    new_spec = orch.ComponentSpec(instance_id, new_component['roles'],
                                  stop_method=new_component['stop'],
                                  resources=new_component.get('resources', []))
    new_argv, new_marker = assembly.command_for(new_instance, new_component, plan=new_plan)
    state_file = None
    env = None
    if record['state']:
        handle = tempfile.NamedTemporaryFile('w', prefix='v8_swap_', suffix='.json',
                                             delete=False, encoding='utf-8')
        json.dump(record['state'], handle, ensure_ascii=False, sort_keys=True)
        handle.close()
        state_file = handle.name
        env = {'V8_HOT_SWAP_STATE': state_file,
               'V8_HOT_SWAP_INSTANCE': instance_id,
               'V8_HOT_SWAP_EPOCH': str(record['epoch'] + 1)}
    new_runner = ProcessRunner(new_spec, new_argv, ready_marker=new_marker, env=env)
    try:
        new_runner.start()
        from nav_platform.runtime.process_control import wait_ready
        wait_ready([new_runner], timeout=ready_timeout)
    except Exception as error:
        new_runner.stop(new_component['stop'])
        new_runner.reap()
        rollback = ProcessRunner(old_spec, old_argv, ready_marker=old_marker)
        try:
            rollback.start()
            from nav_platform.runtime.process_control import wait_ready
            wait_ready([rollback], timeout=ready_timeout)
        except Exception as rollback_error:
            record['postconditions'] = {'new_ready': False,
                                        'single_command_writer': False,
                                        'rolled_back': False}
            raise FrameworkError('E_SWAP_ROLLBACK',
                                 '%s; rollback: %s' % (error, rollback_error))
        if state_file:
            Path(state_file).unlink(missing_ok=True)
        assembly.runners[instance_id] = rollback
        record['postconditions'] = {'new_ready': False,
                                    'single_command_writer': True,
                                    'rolled_back': True}
        raise FrameworkError('E_SWAP_START', '%s; rolled back' % error)
    assembly.runners[instance_id] = new_runner
    for index, spec in enumerate(assembly.task.specs):
        if spec.id == instance_id:
            assembly.task.specs[index] = new_spec
            break
    assembly.plan = new_plan
    new_runner.state_file = state_file
    record['postconditions'] = {'new_ready': True, 'single_command_writer': True,
                                'rolled_back': False}
    record['epoch'] += 1
    if post_start is not None:
        post_start()
    return record, new_runner


# ★Runtime 的换选入口★：需要撤许可与新代次的替换一律走这里（实现见 swapsequence）。
from nav_platform.orchestration.swapsequence import guarded_swap, SwapGate  # noqa: E402,F401
