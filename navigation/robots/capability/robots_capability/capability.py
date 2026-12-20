"""机器人能力校验/查询公共模块（R1-03 从平台 enforcement 抽取）。

职责：profile 校验、能力查询、证据适用性、能力约束评估。
能力条件满足 ≠ 运动授权；最终许可/停止归 Safety（OPN-02/R2-02）。
"""
import sys
from pathlib import Path

try:
    import navigation_interfaces.validator as contract
except ModuleNotFoundError:  # 构建期安装前的源码树回退（仅独立包）
    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'interfaces'))
    import navigation_interfaces.validator as contract


class CapabilityError(Exception):
    def __init__(self, code, detail):
        super().__init__(code + ': ' + detail)
        self.code = code
        self.detail = detail


EnforcementError = CapabilityError


def validated_robot(profile):
    try:
        contract.validate('robot', profile)
    except contract.ContractError as error:
        raise CapabilityError('E_ENF_ROBOT_INVALID', '%s: %s' % (error.code, error.detail))
    return profile


def usable(capability_block, name):
    """铁则：任何 prohibited 能力值不得用于判定（含 tested+prohibited）。"""
    if capability_block.get('composition_use') == 'prohibited':
        raise CapabilityError('E_TRAJ_CAPABILITY_UNVERIFIED',
                              '%s 为 %s+prohibited，未验证值不得用于判定（22 号铁则）' %
                              (name, capability_block.get('level')))
    return capability_block.get('value', capability_block.get('max_decel_mps2'))


# CAP-03: unified query over the existing robot.v2 contract. It never promotes
# declared/simulated values to motion authorization. `safety_limits` can only
# tighten maxima and raise minima, never widen them.
QUERY_MAX_FIELDS = ('max_slope_deg', 'max_step_height_m', 'max_roughness_m', 'max_speed_mps')
QUERY_MIN_FIELDS = ('min_clearance_m',)
QUERY_FIELDS = QUERY_MAX_FIELDS + QUERY_MIN_FIELDS


def query_capabilities(profile, safety_limits=None):
    validated_robot(profile)
    safety_limits = safety_limits or {}
    values, unknown, unverified = {}, [], []
    for name in QUERY_FIELDS:
        item = profile['capability'].get(name)
        if item is None:
            unknown.append(name)
            continue
        try:
            value = usable(item, name)
        except CapabilityError:
            unverified.append(name)
            continue
        if name in safety_limits:
            cap = float(safety_limits[name])
            value = min(value, cap) if name in QUERY_MAX_FIELDS else max(value, cap)
        values[name] = value
    brake = {}
    for name, key in (('max_decel_mps2', 'max_decel_mps2'), ('latency_s', 'latency_s')):
        block = profile['brake']
        item = block.get(name)
        try:
            if isinstance(item, dict):
                value = usable(item, 'brake.' + name)
            else:
                usable(block, 'brake.' + name)
                value = block.get('value', block.get(name))
        except CapabilityError:
            unverified.append('brake.' + name)
            continue
        if name in safety_limits:
            value = min(value, float(safety_limits[name])) if name == 'max_decel_mps2' else value
        brake[key] = value
    success = profile['capability'].get('success_rate')
    success_rate = None
    if success is not None:
        try:
            success_rate = usable(success, 'success_rate')
            if 'success_rate' in safety_limits:
                success_rate = min(success_rate, float(safety_limits['success_rate']))
        except CapabilityError:
            unverified.append('success_rate')
    return {
        'robot_id': profile['robot_id'],
        'model': profile.get('model'),
        'capabilities': values,
        'brake': brake,
        'success_rate': success_rate,
        'unknown': unknown,
        'unverified': unverified,
        'evidence': profile.get('evidence'),
    }


def assess_capabilities(profile, request, safety_limits=None):
    """Return capability compatibility; NOT a motion authorization."""
    query = query_capabilities(profile, safety_limits)
    reasons = []
    for name, wanted in (request or {}).items():
        if name == 'success_rate':
            if query['success_rate'] is None:
                reasons.append({'code': 'E_ROBOT_UNVERIFIED', 'field': name})
            elif float(wanted) > query['success_rate'] + 1e-12:
                reasons.append({'code': 'E_ROBOT_INSUFFICIENT', 'field': name,
                                'requested': float(wanted), 'available': query['success_rate']})
            continue
        if name in query['brake']:
            available = query['brake'][name]
        else:
            available = query['capabilities'].get(name)
        if available is None:
            reasons.append({'code': 'E_ROBOT_UNVERIFIED', 'field': name})
            continue
        if name in QUERY_MAX_FIELDS or name == 'max_decel_mps2':
            if float(wanted) > available + 1e-12:
                reasons.append({'code': 'E_ROBOT_INSUFFICIENT', 'field': name,
                                'requested': float(wanted), 'available': available})
        elif name in QUERY_MIN_FIELDS or name == 'latency_s':
            if float(wanted) < available - 1e-12:
                reasons.append({'code': 'E_ROBOT_INSUFFICIENT', 'field': name,
                                'requested': float(wanted), 'available': available})
    return {'allowed': not reasons, 'reasons': reasons, 'query': query}


# 兼容旧名；语义是能力相容性，不是运动授权。
authorize_capabilities = assess_capabilities

__all__ = ['CapabilityError', 'EnforcementError', 'validated_robot', 'usable',
           'QUERY_MAX_FIELDS', 'QUERY_MIN_FIELDS', 'QUERY_FIELDS',
           'query_capabilities', 'assess_capabilities', 'authorize_capabilities']
