"""Conservative road-network route planning from the terrain capability table.

A route's success probability is the product of its edge probabilities, so
risk = -ln(p_success) is additive.  Each physical segment expands to parallel
candidate edges (one per measured speed); Dijkstra minimizes
    time + lambda * risk
with p_success = max(0, posterior_mean - posterior_std) per capability row.
"""
from __future__ import annotations

import heapq
import math

import capability as cap

MAX_NODES = 500
MAX_EDGES = 2000


class RouteError(ValueError):
    """Rejected route planning input."""


def _parse_nodes(raw):
    nodes = {}
    if isinstance(raw, dict):
        items = [{'id': key, **value} if isinstance(value, dict) else {'id': key}
                 for key, value in raw.items()]
    elif isinstance(raw, list):
        items = raw
    else:
        raise RouteError('nodes must be a list or object')
    if not items:
        raise RouteError('network has no nodes')
    if len(items) > MAX_NODES:
        raise RouteError('too many nodes')
    for item in items:
        if isinstance(item, str):
            item = {'id': item}
        if not isinstance(item, dict):
            raise RouteError('node must be an object or id string')
        node_id = item.get('id')
        if not isinstance(node_id, str) or not node_id.strip() or len(node_id) > 64:
            raise RouteError('node id must be a non-empty string')
        node_id = node_id.strip()
        if node_id in nodes:
            raise RouteError('duplicate node id: %s' % node_id)
        coords = {}
        for axis in ('x', 'y'):
            if item.get(axis) is not None:
                value = item[axis]
                if isinstance(value, bool) or not isinstance(value, (int, float)) \
                        or not math.isfinite(value):
                    raise RouteError('node %s coordinate must be finite' % node_id)
                coords[axis] = float(value)
        nodes[node_id] = coords
    return nodes


def validate_network(network):
    if not isinstance(network, dict):
        raise RouteError('network must be an object')
    nodes = _parse_nodes(network.get('nodes'))
    raw_edges = network.get('edges')
    if not isinstance(raw_edges, list) or not raw_edges:
        raise RouteError('network needs at least one edge')
    if len(raw_edges) > MAX_EDGES:
        raise RouteError('too many edges')
    default_directed = bool(network.get('directed'))
    edges, seen = [], set()
    for index, item in enumerate(raw_edges):
        if not isinstance(item, dict):
            raise RouteError('edge must be an object')
        edge_id = str(item.get('id') or ('edge-%d' % (index + 1)))
        if len(edge_id) > 80 or not edge_id.strip():
            raise RouteError('invalid edge id')
        if edge_id in seen:
            raise RouteError('duplicate edge id: %s' % edge_id)
        seen.add(edge_id)
        source, target = item.get('from'), item.get('to')
        if source not in nodes or target not in nodes:
            raise RouteError('edge %s references unknown node' % edge_id)
        if source == target:
            raise RouteError('edge %s is a self-loop' % edge_id)
        length = item.get('length_m')
        if isinstance(length, bool) or not isinstance(length, (int, float)) \
                or not math.isfinite(length) or length <= 0.:
            raise RouteError('edge %s length_m must be finite and > 0' % edge_id)
        terrain = item.get('terrain')
        if not isinstance(terrain, str) or not terrain.strip() or len(terrain) > 64:
            raise RouteError('edge %s terrain is required' % edge_id)
        directed = bool(item.get('directed', default_directed))
        if item.get('bidirectional') is True and 'directed' not in item:
            directed = False
        edges.append({
            'id': edge_id,
            'from': source,
            'to': target,
            'length_m': float(length),
            'terrain': terrain.strip(),
            'directed': directed,
        })
    return {'network_id': str(network.get('network_id') or 'network')[:80],
            'nodes': nodes, 'edges': edges}


def _capability_index(rows, robot_id, terrain_length_m):
    if not isinstance(rows, list):
        raise RouteError('capability rows must be a list')
    index = {}
    for row in rows:
        if not isinstance(row, dict) or row.get('robot_id') != robot_id:
            continue
        terrain = row.get('terrain')
        speed = row.get('speed_mps')
        if not isinstance(terrain, str) or speed is None:
            continue
        try:
            speed = cap.validate_speed(speed)
        except cap.CapabilityError:
            continue
        mean, std = row.get('posterior_mean'), row.get('posterior_std')
        if (isinstance(mean, bool) or isinstance(std, bool)
                or not isinstance(mean, (int, float)) or not isinstance(std, (int, float))
                or not math.isfinite(mean) or not math.isfinite(std)
                or std < 0. or not 0. <= mean <= 1.):
            continue
        probability = max(0., min(1., float(mean) - float(std)))
        pass_time = row.get('mean_pass_time_s')
        if pass_time is not None:
            if (isinstance(pass_time, bool) or not isinstance(pass_time, (int, float))
                    or not math.isfinite(pass_time) or pass_time <= 0.):
                pass_time = None
        meta = cap.TERRAIN_BY_ID.get(terrain, {})
        terrain_length = float(meta.get('length_m') or terrain_length_m)
        index.setdefault((terrain, speed), {
            'robot_id': robot_id,
            'terrain': terrain,
            'speed_mps': speed,
            'posterior_mean': float(mean),
            'posterior_std': float(std),
            'probability': probability,
            'mean_pass_time_s': float(pass_time) if pass_time is not None else None,
            'terrain_length_m': terrain_length,
            'beta_alpha': row.get('beta_alpha'),
            'beta_beta': row.get('beta_beta'),
            'n': row.get('n'),
        })
    return index


def validate_capability_rows(rows):
    if not isinstance(rows, list):
        raise RouteError('capability rows must be a list')


def plan_route(network, capability_rows, robot_id, start, goal, lam=1.0):
    validate_capability_rows(capability_rows)
    graph = validate_network(network)
    if not isinstance(robot_id, str) or not robot_id.strip():
        raise RouteError('robot_id is required')
    robot_id = robot_id.strip()
    if start not in graph['nodes'] or goal not in graph['nodes']:
        raise RouteError('start/goal must be existing node ids')
    if isinstance(lam, bool) or not isinstance(lam, (int, float)) \
            or not math.isfinite(lam) or lam < 0.:
        raise RouteError('lambda must be finite and >= 0')
    lam = float(lam)
    index = _capability_index(capability_rows, robot_id, cap.TERRAIN_LENGTH_M)
    adjacency = {node: [] for node in graph['nodes']}
    skipped = []
    for edge in graph['edges']:
        options = sorted((item for (terrain, _), item in index.items()
                          if terrain == edge['terrain']),
                         key=lambda item: item['speed_mps'])
        if not options:
            skipped.append({'edge_id': edge['id'], 'reason': 'no_capability'})
            continue
        for option in options:
            if option['probability'] <= 0.:
                skipped.append({'edge_id': edge['id'], 'speed_mps': option['speed_mps'],
                                'reason': 'zero_conservative_success'})
                continue
            if option['mean_pass_time_s'] is not None:
                time_s = option['mean_pass_time_s'] * edge['length_m'] / option['terrain_length_m']
                basis = 'capability_mean_pass_time'
            else:
                time_s = edge['length_m'] / option['speed_mps']
                basis = 'nominal_speed'
            risk = -math.log(option['probability'])
            candidate = {
                'edge_id': edge['id'],
                'direction': 'forward',
                'from': edge['from'],
                'to': edge['to'],
                'terrain': edge['terrain'],
                'length_m': edge['length_m'],
                'speed_mps': option['speed_mps'],
                'time_s': time_s,
                'time_basis': basis,
                'probability': option['probability'],
                'risk': risk,
                'cost': time_s + lam * risk,
                'posterior_mean': option['posterior_mean'],
                'posterior_std': option['posterior_std'],
                'beta_alpha': option['beta_alpha'],
                'beta_beta': option['beta_beta'],
                'n': option['n'],
            }
            adjacency[edge['from']].append(candidate)
            if not edge['directed']:
                reverse = dict(candidate)
                reverse['from'], reverse['to'] = edge['to'], edge['from']
                reverse['direction'] = 'reverse'
                candidate['direction'] = 'forward'
                adjacency[edge['to']].append(reverse)
    result = {
        'ok': True,
        'verdict': 'NO_ROUTE',
        'network_id': graph['network_id'],
        'robot_id': robot_id,
        'start': start,
        'goal': goal,
        'lambda': lam,
        'skipped': skipped,
        'steps': [],
    }
    if not any(adjacency.values()):
        result['reason'] = 'E_ROUTE_NO_CAPABILITY'
        return result
    if not adjacency.get(start):
        result['reason'] = 'E_ROUTE_NO_PATH'
        return result
    distances = {start: 0.}
    previous = {}
    heap = [(0., start)]
    explored = 0
    while heap:
        cost, node = heapq.heappop(heap)
        if cost > distances.get(node, math.inf) + 1e-12:
            continue
        explored += 1
        if node == goal:
            break
        for candidate in adjacency.get(node, ()):
            nxt = candidate['to']
            new_cost = cost + candidate['cost']
            if new_cost + 1e-12 < distances.get(nxt, math.inf):
                distances[nxt] = new_cost
                previous[nxt] = (node, candidate)
                heapq.heappush(heap, (new_cost, nxt))
    result['explored'] = explored
    if goal not in distances:
        result['reason'] = 'E_ROUTE_NO_PATH'
        return result
    steps = []
    node = goal
    while node != start:
        prev_node, candidate = previous[node]
        steps.append(candidate)
        node = prev_node
    steps.reverse()
    total_time = sum(step['time_s'] for step in steps)
    total_risk = sum(step['risk'] for step in steps)
    total_cost = sum(step['cost'] for step in steps)
    probability = math.exp(-total_risk)
    result.update({
        'verdict': 'ROUTE',
        'steps': steps,
        'time_s': total_time,
        'risk': total_risk,
        'total_cost': total_cost,
        'success_probability': probability,
        'cost_formula': 'time_s + lambda * (-ln(conservative_p))',
        'conservative_p_formula': 'max(0, posterior_mean - posterior_std)',
        'route_success_formula': 'exp(-sum(-ln(p_i))) = product(p_i)',
    })
    return result
