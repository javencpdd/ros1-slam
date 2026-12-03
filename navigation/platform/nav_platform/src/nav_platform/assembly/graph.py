"""Pipeline graph checks: named ports, explicit edges, startup DAG, command ownership.

The data graph may contain feedback edges only when explicitly marked; the
startup DAG is built from non-feedback edges so a cache/map update loop does
not deadlock process startup.
"""
import copy
import hashlib
import json
import re
from pathlib import Path

import sys
from nav_platform.assembly.config import FrameworkError, load_yaml
from nav_platform.assembly import safety   # noqa: E402  （同目录，判据共用）


def _endpoint(text, where):
    if not isinstance(text, str) or '.' not in text:
        raise FrameworkError('E_GRAPH_ENDPOINT', '%s must be instance.port' % where)
    instance, port = text.rsplit('.', 1)
    if not instance or not port:
        raise FrameworkError('E_GRAPH_ENDPOINT', '%s must be instance.port' % where)
    return instance, port


def _port(instances, catalog, endpoint, direction, where):
    instance, name = _endpoint(endpoint, where)
    if instance not in instances:
        raise FrameworkError('E_GRAPH_INSTANCE', '%s references unknown instance %s' % (where, instance))
    rec = instances[instance]
    comp = catalog['components'][rec['component']]
    matches = [p for p in comp['inputs' if direction == 'input' else 'outputs']
               if p['name'] == name]
    if not matches:
        raise FrameworkError('E_GRAPH_PORT', '%s references %s.%s as %s, not declared'
                             % (where, instance, name, direction))
    return instance, matches[0]


def resolve(graph, catalog):
    """Resolve component types and endpoint ports; structural only."""
    instances, names = {}, {}
    for iid, rec in graph['instances'].items():
        node_name = re.sub(r'[^A-Za-z0-9_]', '_', iid)
        if node_name in names:
            raise FrameworkError('E_GRAPH_NAME_COLLISION',
                                 '%s and %s both map to ROS node name %s'
                                 % (names[node_name], iid, node_name))
        names[node_name] = iid
        comp = catalog['components'].get(rec['component'])
        if comp is None:
            raise FrameworkError('E_GRAPH_COMPONENT',
                                 'instance %s references unknown component %s' % (iid, rec['component']))
        expected = {'occupancy_grid/v1': 2, 'support_map/v1': 3, 'support_map/v2': 3}
        for port in comp['inputs'] + comp['outputs']:
            want = expected.get(port.get('schema'))
            if want is not None and comp['dimensions'] != want:
                raise FrameworkError('E_GRAPH_MAP_DIMENSION',
                                     '%s.%s: %s with dimensions=%s'
                                     % (iid, port['name'], port['schema'], comp['dimensions']))
        if comp.get('launch', {}).get('kind') == 'include' and rec.get('namespace'):
            raise FrameworkError(
                'E_GRAPH_INCLUDE_NAMESPACE',
                '%s: include cannot take a namespace' % iid)
        instances[iid] = dict(rec)
    edges = []
    for edge in graph['edges']:
        src_i, src_p = _port(instances, catalog, edge['from'], 'output', 'edge.from')
        dst_i, dst_p = _port(instances, catalog, edge['to'], 'input', 'edge.to')
        if src_p['type'] != dst_p['type']:
            raise FrameworkError('E_GRAPH_TYPE',
                                 '%s -> %s: %s != %s' % (edge['from'], edge['to'],
                                                         src_p['type'], dst_p['type']))
        if src_p.get('schema') != dst_p.get('schema'):
            raise FrameworkError('E_GRAPH_SCHEMA',
                                 '%s -> %s: schema %r != %r' % (
                                     edge['from'], edge['to'],
                                     src_p.get('schema'), dst_p.get('schema')))
        src_comp = catalog['components'][instances[src_i]['component']]
        dst_comp = catalog['components'][instances[dst_i]['component']]
        if src_p['type'] == 'nav_msgs/Path' and src_comp['dimensions'] != dst_comp['dimensions']:
            raise FrameworkError('E_GRAPH_DIMENSION',
                                 '%s -> %s: dimensions %s -> %s'
                                 % (edge['from'], edge['to'],
                                    src_comp['dimensions'], dst_comp['dimensions']))
        if edge['feedback'] and not edge['policy']:
            raise FrameworkError('E_GRAPH_FEEDBACK_POLICY',
                                 '%s -> %s feedback edge needs a policy' % (edge['from'], edge['to']))
        edges.append({'from': edge['from'], 'to': edge['to'],
                      'from_instance': src_i, 'to_instance': dst_i,
                      'from_port': src_p, 'to_port': dst_p,
                      'feedback': edge['feedback'], 'policy': edge['policy']})
    external = []
    for item in graph['external']:
        inst, port = _port(instances, catalog, item['to'], 'input', 'external.to')
        if item['type'] != port['type']:
            raise FrameworkError('E_GRAPH_TYPE',
                                 'external %s: %s != %s' % (item['to'], item['type'], port['type']))
        external.append({'to': item['to'], 'instance': inst, 'port': port,
                         'type': item['type'], 'source': item['source']})
    return instances, edges, external


def _topological(instances, edges):
    deps = {iid: set() for iid in instances}
    for edge in edges:
        if not edge['feedback']:
            deps[edge['to_instance']].add(edge['from_instance'])
    order, remaining = [], dict(deps)
    while remaining:
        ready = sorted(iid for iid, dep in remaining.items() if not dep - set(order))
        if not ready:
            raise FrameworkError('E_GRAPH_STARTUP_CYCLE',
                                 'non-feedback startup cycle: ' + ','.join(sorted(remaining)))
        for iid in ready:
            order.append(iid)
            del remaining[iid]
    return order


def check(graph, catalog):
    from nav_platform.assembly import execution
    execution_context = execution.context(graph)
    instances, edges, external = resolve(graph, catalog)
    bindings = {iid: {} for iid in instances}
    for edge in edges:
        port = edge['to_port']
        if port['name'] in bindings[edge['to_instance']]:
            raise FrameworkError('E_GRAPH_INPUT_DUP',
                                 '%s.%s bound more than once' % (edge['to_instance'], port['name']))
        bindings[edge['to_instance']][port['name']] = {
            'source': 'edge', 'from': edge['from'], 'type': edge['from_port']['type'],
            'schema': edge['from_port'].get('schema')}
    for item in external:
        port = item['port']
        if port['name'] in bindings[item['instance']]:
            raise FrameworkError('E_GRAPH_INPUT_DUP',
                                 '%s.%s bound more than once' % (item['instance'], port['name']))
        bindings[item['instance']][port['name']] = {
            'source': 'external:' + item['source'], 'type': item['type'],
            'schema': port.get('schema')}

    configs = {}
    for iid, rec in instances.items():
        comp = catalog['components'][rec['component']]
        for port in comp['inputs']:
            if port.get('required', True) and port['name'] not in bindings[iid]:
                raise FrameworkError('E_GRAPH_INPUT',
                                     '%s.%s is required but unbound' % (iid, port['name']))
        if 'config' in rec:
            if comp['launch']['kind'] not in ('node', 'plugin'):
                raise FrameworkError('E_CFG_CONFIG_KIND',
                                     '%s: config only applies to node/plugin components' % iid)
            path = Path(rec['config'])
            if not path.is_absolute():
                path = Path(graph['path']).resolve().parent / path
            value, sha = load_yaml(path)
            configs[iid] = {'path': str(path.resolve()), 'sha256': sha,
                            'keys': sorted(value)}

    # A legacy graph may acquire a simulation context only from explicit,
    # robot-independent positive declarations, never from its name or CPU.
    execution_origin = 'declared' if execution_context else 'unclassified'
    if execution_context is None and all(
            isinstance(catalog['components'][rec['component']].get('execution'), dict)
            and catalog['components'][rec['component']]['execution'].get('robot_id', 'unknown') is None
            and 'simulation' in catalog['components'][rec['component']]['execution'].get('modes', [])
            for rec in instances.values()):
        execution_context = {'execution_mode': 'simulation', 'robot_id': 'generic_sim'}
        execution_origin = 'legacy_sim'

    # Resolve backend defaults/config before hashing or emitting any runnable artifact.
    for iid, rec in instances.items():
        comp = catalog['components'][rec['component']]
        checked_instance = dict(rec)
        if iid in configs:
            checked_instance.update(config=configs[iid]['path'], config_sha256=configs[iid]['sha256'])
        if execution_context is not None:
            rec['params'] = execution.check_component(checked_instance, comp, execution_context, load_yaml)
        elif comp.get('execution') is not None:
            rec['params'] = execution.effective_params(checked_instance, comp, load_yaml)

    writers = {}
    for iid, rec in instances.items():
        comp = catalog['components'][rec['component']]
        for port in comp['outputs']:
            # 按**计划实际写的话题**判定（实例 output_topic 可覆盖静态声明）：
            # 同一个复用器在旧图直接写 /cmd_vel、在 EST 图只写安全前候选流。
            topic = safety._effective_command(rec, port)
            if topic is None:
                continue
            if topic in writers:
                raise FrameworkError('E_GRAPH_COMMAND',
                                     '%s written by %s and %s' % (topic, writers[topic], iid))
            writers[topic] = iid

    order = _topological(instances, edges)
    feedback = [{'from': e['from'], 'to': e['to'], 'policy': e['policy']}
                for e in edges if e['feedback']]
    checked_components = {iid: {'component': rec['component'],
                                'sha256': execution.component_digest(catalog['components'][rec['component']])}
                          for iid, rec in instances.items()}
    normalized = {
        'components': checked_components,
        'catalog': catalog['sha256'],
        'execution': execution_context,
        'graph': {
            'name': graph['name'],
            'instances': [{'id': iid, 'component': rec['component'],
                           'params': rec['params'], 'namespace': rec['namespace'],
                           'config_sha256': configs.get(iid, {}).get('sha256')}
                          for iid, rec in sorted(instances.items())],
            'edges': [{'from': e['from'], 'to': e['to'], 'feedback': e['feedback'],
                       'policy': e['policy']} for e in edges],
            'external': [{'to': e['to'], 'type': e['type'], 'source': e['source']}
                         for e in external],
        },
    }
    digest = hashlib.sha256(json.dumps(normalized, sort_keys=True, ensure_ascii=False,
                                       separators=(',', ':')).encode()).hexdigest()
    report = dict({'ok': True, 'name': graph['name'], 'digest': digest,
            'checked_components': checked_components,
            'source_graph_sha256': execution.graph_input_digest(graph),
            'catalog_sha256': catalog['sha256'],
            'execution_origin': execution_origin,
            'instances': instances, 'edges': edges, 'external': external,
            'bindings': bindings, 'startup_order': order,
            'feedback': feedback, 'command_writers': dict(sorted(writers.items())),
            'configs': configs}, **(execution_context or {}))
    # Ports/policies/params formerly aliased mutable graph/catalog objects.
    # Preserve the exact checked snapshot before sealing its report envelope.
    report = copy.deepcopy(report)
    report['report_sha256'] = execution.report_digest(report)
    return report
