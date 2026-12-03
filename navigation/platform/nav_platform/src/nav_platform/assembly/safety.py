"""F7 safety wiring: one /cmd_vel owner, advice into the arbiter, validator path."""
from pathlib import Path
import sys
from nav_platform.assembly.config import FrameworkError


def _component(catalog, instance):
    return catalog['components'][instance['component']]


def _reaches_owner(edges, endpoint, owner):
    """从某个输出端点出发，沿连线（跨实例）能否走到 owner。

    连线是 output→input，所以要按"实例"推进：到达某个实例的输入后，可以继续从该
    实例的任意输出往下走（数据在同实例内部是通的）。
    """
    frontier = [endpoint]
    seen = set()
    while frontier:
        node = frontier.pop()
        if node in seen:
            continue
        seen.add(node)
        instance = node.split('.', 1)[0]
        for edge in edges:
            if edge['from'] != node and not edge['from'].startswith(instance + '.'):
                continue
            target = edge['to']
            target_instance = target.split('.', 1)[0]
            if target_instance == owner:
                return True
            if target not in seen:
                frontier.append(target)
    return False


def _effective_command(instance, port):
    """实例真正写到哪个话题：`output_topic` 参数覆盖清单里的静态声明。

    为什么必须看实例参数：同一个复用器组件，在旧图里直接写 `/cmd_vel`，在 EST 图里
    只写安全前的候选流。按清单静态声明算，就会同时数出"两个写者"——而那个冲突
    在计划里并不存在。判据要落在**计划实际接的线**上，而不是组件可能怎么写。
    """
    declared = port.get('command_topic')
    if not declared:
        return None
    override = (instance.get('params') or {}).get('output_topic')
    if isinstance(override, str) and override.startswith('/'):
        return override
    return declared


def check_plan(plan, catalog):
    instances = {item['id']: item for item in plan['instances']}
    owners = []
    for iid, instance in instances.items():
        for port in _component(catalog, instance)['outputs']:
            if _effective_command(instance, port) == '/cmd_vel':
                owners.append(iid)
    if len(owners) > 1:
        raise FrameworkError('E_SAFETY_ARBITER',
                             'expected at most one /cmd_vel writer, got %s' % owners)
    owner = owners[0] if owners else None
    if owner is not None and 'safety_arbiter' not in _component(
            catalog, instances[owner])['roles']:
        raise FrameworkError('E_SAFETY_ARBITER', '%s is not safety_arbiter' % owner)
    advice = []
    for iid, instance in instances.items():
        for port in _component(catalog, instance)['outputs']:
            topic = _effective_command(instance, port)
            if not topic or topic == '/cmd_vel':
                continue
            endpoint = '%s.%s' % (iid, port['name'])
            # 建议必须**到达**仲裁器：直连，或经由声明的中继（例如把 Twist 打包成
            # v9.motion_request 的适配器）。判据仍是"够得着"，不是"必须直连"——
            # 直连在 R2-06 的 EST 链里被复用器+适配器隔开，但建议并没有绕过仲裁。
            # `safety_external: true`：Safety 常驻在可换选装配之外，建议经
            # 公共话题到达外部仲裁器；装配内没有 owner 是预期形态，不是绕过。
            if owner is None and plan.get('safety_external'):
                advice.append({'endpoint': endpoint, 'topic': topic,
                               'consumer': 'external_safety'})
                continue
            if owner is None or not _reaches_owner(plan['edges'], endpoint, owner):
                raise FrameworkError('E_SAFETY_ADVICE',
                                     '%s not consumed by %s' % (endpoint, owner))
            advice.append({'endpoint': endpoint, 'topic': topic})
    validators = [iid for iid, instance in instances.items()
                  if 'trajectory_validator' in _component(catalog, instance)['roles']]
    validator_state = 'absent'
    if len(validators) > 1:
        raise FrameworkError('E_SAFETY_VALIDATOR', 'multiple validators %s' % validators)
    if validators:
        vid = validators[0]
        comp = _component(catalog, instances[vid])
        names = {port['name'] for port in comp['inputs']}
        if 'path' not in names or not any(port['name'] == 'path' for port in comp['outputs']):
            raise FrameworkError('E_SAFETY_VALIDATOR', '%s needs path in/out' % vid)
        has_in = any(edge['to'].startswith(vid + '.') for edge in plan['edges'])
        has_out = any(edge['from'].startswith(vid + '.') for edge in plan['edges'])
        if not (has_in and has_out):
            raise FrameworkError('E_SAFETY_VALIDATOR', '%s is not on the path' % vid)
        validator_state = 'present'
    return {'ok': True, 'command_owner': owner,
            'advice': sorted(advice, key=lambda item: item['endpoint']),
            'validator': validator_state}


def enforce(assembly, verdict):
    """Validator verdict gate: anything but explicit approval stops the assembly."""
    if not isinstance(verdict, dict) or 'approved' not in verdict:
        raise FrameworkError('E_SAFETY_VERDICT', 'verdict requires approved')
    if verdict['approved'] is True:
        return {'ok': True, 'stopped': False}
    assembly.stop()
    return {'ok': False, 'stopped': True,
            'reason': verdict.get('reason', 'validator_reject')}
