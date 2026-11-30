"""v9.1 安全域公共契约的 Python 视图（纯 stdlib，不 import ROS）。

只做三件事：字段承载、字典互转、与 `docs/contracts/safety_runtime.md` 对齐的最小语义校验。
与 `navigation_interfaces` 的 JSON Schema 一致性由 tests/test_contracts.py 交叉核对，
运行时不依赖该包（容器内未安装），避免安全核心被 Python 包环境绑架。
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

TYPE_MOTION_REQUEST = 'v9.motion_request/1'
TYPE_HEALTH = 'v9.health/1'
TYPE_MOTION_PERMIT = 'v9.motion_permit/1'
TYPE_PERMIT_REQUEST = 'v9.permit_request/1'
TYPE_STOP_REQUEST = 'v9.stop_request/1'
TYPE_STOP_STATUS = 'v9.stop_status/1'
TYPE_AUTHORIZED_MOTION = 'v9.authorized_motion/1'

FROZEN_MAX_LINEAR_MPS = 0.5
FROZEN_MAX_ANGULAR_RPS = 1.0
DEFAULT_PERMIT_TTL_S = 1.0

SOURCE_STATES = ('healthy', 'degraded', 'unhealthy', 'unknown')
STOP_SCOPES = ('task', 'all')
STOP_ORIGINS = ('bt', 'operator', 'safety', 'watchdog')
STOP_STAGES = ('accepted', 'revoked', 'suppressed', 'stopped')
CAP_SOURCES = ('static', 'dynamic', 'blind', 'none')


class ContractViolation(Exception):
    """契约拒绝；code 与 safety_runtime.md §9 的拒绝码表一致。"""

    def __init__(self, code: str, detail: str):
        super().__init__('%s: %s' % (code, detail))
        self.code = code
        self.detail = detail


def finite(value: Any, where: str) -> float:
    """数值必须有限且非 bool；bool 是 int 子类，必须先排除。"""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ContractViolation('E_SAFETY_NONFINITE', '%s must be a number' % where)
    number = float(value)
    if not math.isfinite(number):
        raise ContractViolation('E_SAFETY_NONFINITE', '%s is not finite' % where)
    return number


def _text(value: Any, where: str, max_len: int = 128) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ContractViolation('E_SAFETY_FIELD', '%s must be a non-empty string' % where)
    if len(value) > max_len:
        raise ContractViolation('E_SAFETY_FIELD', '%s exceeds %s chars' % (where, max_len))
    return value


def _uint(value: Any, where: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ContractViolation('E_SAFETY_FIELD', '%s must be a non-negative integer' % where)
    return value


def _enum(value: Any, allowed: Sequence[str], where: str) -> str:
    if value not in allowed:
        raise ContractViolation('E_SAFETY_FIELD', '%s %r not in %s' % (where, value, list(allowed)))
    return value


@dataclass(frozen=True)
class Identity:
    request_id: str
    execution_generation: int
    sender: str
    mission_id: Optional[str] = None
    task_id: Optional[str] = None
    goal_seq: Optional[int] = None
    session_id: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, value: Dict[str, Any]) -> 'Identity':
        if not isinstance(value, dict):
            raise ContractViolation('E_SAFETY_FIELD', 'identity must be an object')
        return cls(request_id=_text(value.get('request_id'), 'identity.request_id'),
                   execution_generation=_uint(value.get('execution_generation'),
                                              'identity.execution_generation'),
                   sender=_text(value.get('sender'), 'identity.sender'),
                   mission_id=value.get('mission_id'),
                   task_id=value.get('task_id'),
                   goal_seq=value.get('goal_seq'),
                   session_id=value.get('session_id'))


@dataclass(frozen=True)
class Twist:
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0
    wz: float = 0.0

    @property
    def is_zero(self) -> bool:
        return self.x == 0.0 and self.y == 0.0 and self.z == 0.0 and self.wz == 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {'x': self.x, 'y': self.y, 'z': self.z, 'wz': self.wz}

    @classmethod
    def from_dict(cls, value: Dict[str, Any], where: str = 'twist') -> 'Twist':
        if not isinstance(value, dict):
            raise ContractViolation('E_SAFETY_FIELD', '%s must be an object' % where)
        missing = [key for key in ('x', 'y', 'z', 'wz') if key not in value]
        if missing:
            raise ContractViolation('E_SAFETY_FIELD', '%s missing %s' % (where, missing))
        return cls(*[finite(value[key], '%s.%s' % (where, key)) for key in ('x', 'y', 'z', 'wz')])


@dataclass(frozen=True)
class MotionRequest:
    identity: Identity
    robot_id: str
    capability_version: str
    source_id: str
    seq: int
    frame: str
    kind: str
    source_stamp: float
    ttl_s: float
    stop_capability: str
    twist: Optional[Twist] = None
    trajectory_ref: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        value = {
            'type_id': TYPE_MOTION_REQUEST,
            'schema_version': 1,
            'identity': self.identity.to_dict(),
            'robot_id': self.robot_id,
            'capability_version': self.capability_version,
            'source_id': self.source_id,
            'seq': self.seq,
            'frame': self.frame,
            'kind': self.kind,
            'source_stamp': self.source_stamp,
            'validity': {'ttl_s': self.ttl_s},
            'stop_capability': self.stop_capability,
        }
        if self.twist is not None:
            value['twist'] = self.twist.to_dict()
        if self.trajectory_ref is not None:
            value['trajectory_ref'] = dict(self.trajectory_ref)
        return value

    @classmethod
    def from_dict(cls, value: Dict[str, Any]) -> 'MotionRequest':
        if value.get('type_id') != TYPE_MOTION_REQUEST:
            raise ContractViolation('E_SAFETY_TYPE', 'expected %s' % TYPE_MOTION_REQUEST)
        kind = value.get('kind')
        if kind not in ('twist', 'trajectory_ref'):
            raise ContractViolation('E_SAFETY_FIELD', 'kind must be twist|trajectory_ref')
        if kind == 'twist':
            if value.get('trajectory_ref') is not None:
                raise ContractViolation('E_SAFETY_PAYLOAD', 'twist request must not carry trajectory_ref')
            if 'twist' not in value:
                raise ContractViolation('E_SAFETY_PAYLOAD', 'twist request requires twist')
            twist = Twist.from_dict(value['twist'])
            ref = None
        else:
            if value.get('twist') is not None:
                raise ContractViolation('E_SAFETY_PAYLOAD', 'trajectory request must not carry twist')
            twist = None
            ref = value.get('trajectory_ref')
            if not isinstance(ref, dict) or 'trajectory_id' not in ref or 'revision' not in ref:
                raise ContractViolation('E_SAFETY_PAYLOAD', 'trajectory_ref requires trajectory_id and revision')
        validity = value.get('validity') or {}
        ttl = finite(validity.get('ttl_s'), 'validity.ttl_s')
        if not 0.001 <= ttl <= 5.0:
            raise ContractViolation('E_SAFETY_FIELD', 'validity.ttl_s out of range')
        return cls(identity=Identity.from_dict(value.get('identity', {})),
                   robot_id=_text(value.get('robot_id'), 'robot_id'),
                   capability_version=_text(value.get('capability_version'), 'capability_version'),
                   source_id=_text(value.get('source_id'), 'source_id'),
                   seq=_uint(value.get('seq'), 'seq'),
                   frame=_text(value.get('frame'), 'frame'),
                   kind=kind,
                   source_stamp=finite(value.get('source_stamp'), 'source_stamp'),
                   ttl_s=ttl,
                   stop_capability=_enum(value.get('stop_capability'),
                                         ('service_stop', 'process_group_signal', 'none'),
                                         'stop_capability'),
                   twist=twist, trajectory_ref=ref)


@dataclass(frozen=True)
class Health:
    source_id: str
    state: str
    observed_wall: float
    ttl_s: float
    reasons: Tuple[str, ...] = field(default_factory=tuple)
    detail: Optional[str] = None

    def fresh(self, now: float) -> bool:
        return 0.0 <= now - self.observed_wall <= self.ttl_s

    def to_dict(self) -> Dict[str, Any]:
        value = {'type_id': TYPE_HEALTH, 'schema_version': 1, 'source_id': self.source_id,
                 'state': self.state, 'observed_wall': self.observed_wall,
                 'ttl_s': self.ttl_s, 'reasons': list(self.reasons)}
        if self.detail is not None:
            value['detail'] = self.detail
        return value

    @classmethod
    def from_dict(cls, value: Dict[str, Any]) -> 'Health':
        if value.get('type_id') != TYPE_HEALTH:
            raise ContractViolation('E_SAFETY_TYPE', 'expected %s' % TYPE_HEALTH)
        reasons = value.get('reasons') or []
        if not isinstance(reasons, list):
            raise ContractViolation('E_SAFETY_FIELD', 'reasons must be a list')
        if len(reasons) > 16:
            raise ContractViolation('E_SAFETY_FIELD', 'reasons exceeds 16 entries')
        if len(set(reasons)) != len(reasons):
            raise ContractViolation('E_SAFETY_FIELD', 'reasons must be unique')
        ttl = finite(value.get('ttl_s'), 'ttl_s')
        if not 0.001 <= ttl <= 60.0:
            raise ContractViolation('E_SAFETY_FIELD', 'ttl_s out of range')
        return cls(source_id=_text(value.get('source_id'), 'source_id'),
                   state=_enum(value.get('state'), SOURCE_STATES, 'state'),
                   observed_wall=finite(value.get('observed_wall'), 'observed_wall'),
                   ttl_s=ttl,
                   reasons=tuple(_text(item, 'reasons[]') for item in reasons),
                   detail=value.get('detail'))


@dataclass(frozen=True)
class MotionPermit:
    permit_id: str
    robot_id: str
    capability_version: str
    execution_generation: int
    sources: Tuple[str, ...]
    capabilities: Tuple[str, ...]
    issued_wall: float
    expires_wall: float
    limits_digest: str
    max_linear_mps: float
    max_angular_rps: float

    def __post_init__(self) -> None:
        """许可必须自洽：窗口递增、限值不宽于冻结门值、范围非空。"""
        if self.expires_wall <= self.issued_wall:
            raise ContractViolation('E_SAFETY_PERMIT_WINDOW',
                                    'expires_wall must exceed issued_wall')
        if self.max_linear_mps > FROZEN_MAX_LINEAR_MPS or self.max_angular_rps > FROZEN_MAX_ANGULAR_RPS:
            raise ContractViolation('E_SAFETY_LIMIT_WIDEN', 'permit exceeds frozen limits')
        if self.max_linear_mps < 0 or self.max_angular_rps < 0:
            raise ContractViolation('E_SAFETY_FIELD', 'limits must be non-negative')
        if not self.sources or not self.capabilities:
            raise ContractViolation('E_SAFETY_FIELD', 'permit scope must not be empty')

    def fresh(self, now: float) -> bool:
        return 0.0 <= now - self.issued_wall and now <= self.expires_wall

    def allows(self, source_id: str, capability: str) -> bool:
        return source_id in self.sources and capability in self.capabilities

    def to_dict(self) -> Dict[str, Any]:
        return {'type_id': TYPE_MOTION_PERMIT, 'schema_version': 1,
                'permit_id': self.permit_id, 'robot_id': self.robot_id,
                'capability_version': self.capability_version,
                'execution_generation': self.execution_generation,
                'scope': {'sources': list(self.sources), 'capabilities': list(self.capabilities)},
                'issued_wall': self.issued_wall, 'expires_wall': self.expires_wall,
                'limits_digest': self.limits_digest,
                'max_linear_mps': self.max_linear_mps, 'max_angular_rps': self.max_angular_rps}

    @classmethod
    def from_dict(cls, value: Dict[str, Any]) -> 'MotionPermit':
        if value.get('type_id') != TYPE_MOTION_PERMIT:
            raise ContractViolation('E_SAFETY_TYPE', 'expected %s' % TYPE_MOTION_PERMIT)
        scope = value.get('scope') or {}
        sources = scope.get('sources') or []
        capabilities = scope.get('capabilities') or []
        if not sources or not capabilities:
            raise ContractViolation('E_SAFETY_FIELD', 'permit scope must not be empty')
        linear = finite(value.get('max_linear_mps'), 'max_linear_mps')
        angular = finite(value.get('max_angular_rps'), 'max_angular_rps')
        if linear > FROZEN_MAX_LINEAR_MPS or angular > FROZEN_MAX_ANGULAR_RPS:
            raise ContractViolation('E_SAFETY_LIMIT_WIDEN',
                                    'permit must not exceed frozen limits')
        if linear < 0 or angular < 0:
            raise ContractViolation('E_SAFETY_FIELD', 'limits must be non-negative')
        issued = finite(value.get('issued_wall'), 'issued_wall')
        expires = finite(value.get('expires_wall'), 'expires_wall')
        if expires <= issued:
            raise ContractViolation('E_SAFETY_PERMIT_WINDOW', 'expires_wall must exceed issued_wall')
        return cls(permit_id=_text(value.get('permit_id'), 'permit_id'),
                   robot_id=_text(value.get('robot_id'), 'robot_id'),
                   capability_version=_text(value.get('capability_version'), 'capability_version'),
                   execution_generation=_uint(value.get('execution_generation'),
                                              'execution_generation'),
                   sources=tuple(_text(item, 'scope.sources[]') for item in sources),
                   capabilities=tuple(_text(item, 'scope.capabilities[]') for item in capabilities),
                   issued_wall=issued, expires_wall=expires,
                   limits_digest=_text(value.get('limits_digest'), 'limits_digest', 64),
                   max_linear_mps=linear, max_angular_rps=angular)


@dataclass(frozen=True)
class StopRequest:
    stop_seq: int
    scope: str
    reason: str
    origin: str
    execution_generation: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        return {'type_id': TYPE_STOP_REQUEST, 'schema_version': 1, 'stop_seq': self.stop_seq,
                'scope': self.scope, 'reason': self.reason, 'origin': self.origin,
                'execution_generation': self.execution_generation}

    @classmethod
    def from_dict(cls, value: Dict[str, Any]) -> 'StopRequest':
        if value.get('type_id') != TYPE_STOP_REQUEST:
            raise ContractViolation('E_SAFETY_TYPE', 'expected %s' % TYPE_STOP_REQUEST)
        generation = value.get('execution_generation')
        if generation is not None:
            generation = _uint(generation, 'execution_generation')
        return cls(stop_seq=_uint(value.get('stop_seq'), 'stop_seq'),
                   scope=_enum(value.get('scope'), STOP_SCOPES, 'scope'),
                   reason=_text(value.get('reason'), 'reason'),
                   origin=_enum(value.get('origin'), STOP_ORIGINS, 'origin'),
                   execution_generation=generation)


@dataclass(frozen=True)
class StopStatus:
    stop_seq: int
    stage: str
    reason: str
    evidence_kind: Optional[str] = None
    evidence_at: Optional[float] = None
    evidence_detail: Optional[str] = None

    def __post_init__(self) -> None:
        """四段分证：stopped 必须有独立证据，且不得用 not_applicable 冒充。"""
        if self.stage not in STOP_STAGES:
            raise ContractViolation('E_SAFETY_FIELD', 'stage %r not in %s'
                                    % (self.stage, list(STOP_STAGES)))
        if self.stage == 'stopped':
            if self.evidence_kind is None:
                raise ContractViolation('E_SAFETY_STOP_EVIDENCE', 'stopped requires evidence')
            if self.evidence_kind == 'not_applicable':
                raise ContractViolation('E_SAFETY_STOP_EVIDENCE',
                                        'stopped cannot cite not_applicable evidence')
        if self.evidence_kind is not None and self.evidence_at is None:
            raise ContractViolation('E_SAFETY_FIELD', 'evidence requires a timestamp')

    def to_dict(self) -> Dict[str, Any]:
        value = {'type_id': TYPE_STOP_STATUS, 'schema_version': 1, 'stop_seq': self.stop_seq,
                 'stage': self.stage, 'reason': self.reason}
        if self.evidence_kind is not None:
            value['evidence'] = {'kind': self.evidence_kind, 'at': self.evidence_at}
            if self.evidence_detail is not None:
                value['evidence']['detail'] = self.evidence_detail
        return value

    @classmethod
    def from_dict(cls, value: Dict[str, Any]) -> 'StopStatus':
        if value.get('type_id') != TYPE_STOP_STATUS:
            raise ContractViolation('E_SAFETY_TYPE', 'expected %s' % TYPE_STOP_STATUS)
        stage = _enum(value.get('stage'), STOP_STAGES, 'stage')
        evidence = value.get('evidence') or {}
        kind = evidence.get('kind') if evidence else None
        at = evidence.get('at') if evidence else None
        if stage == 'stopped':
            if not evidence:
                raise ContractViolation('E_SAFETY_STOP_EVIDENCE', 'stopped requires evidence')
            if kind == 'not_applicable':
                raise ContractViolation('E_SAFETY_STOP_EVIDENCE',
                                        'stopped cannot cite not_applicable evidence')
            at = finite(at, 'evidence.at')
        elif evidence:
            kind = _enum(kind, ('device_reported', 'measured_velocity_window', 'not_applicable'),
                         'evidence.kind')
            at = finite(at, 'evidence.at')
        return cls(stop_seq=_uint(value.get('stop_seq'), 'stop_seq'), stage=stage,
                   reason=_text(value.get('reason'), 'reason'),
                   evidence_kind=kind, evidence_at=at, evidence_detail=evidence.get('detail'))


@dataclass(frozen=True)
class AuthorizedMotion:
    permit_id: str
    execution_generation: int
    seq: int
    frame: str
    twist: Twist
    issued_wall: float
    expires_wall: float
    max_linear_mps: Optional[float]
    max_angular_rps: Optional[float]
    cap_source: str
    source_id: str

    def __post_init__(self) -> None:
        if self.expires_wall <= self.issued_wall:
            raise ContractViolation('E_SAFETY_MOTION_WINDOW',
                                    'expires_wall must exceed issued_wall')

    def to_dict(self) -> Dict[str, Any]:
        return {'type_id': TYPE_AUTHORIZED_MOTION, 'schema_version': 1,
                'permit_id': self.permit_id, 'execution_generation': self.execution_generation,
                'seq': self.seq, 'frame': self.frame, 'source_id': self.source_id,
                'twist': self.twist.to_dict(), 'issued_wall': self.issued_wall,
                'expires_wall': self.expires_wall,
                'limits_applied': {'max_linear_mps': self.max_linear_mps,
                                   'max_angular_rps': self.max_angular_rps,
                                   'cap_source': self.cap_source}}

    @classmethod
    def from_dict(cls, value: Dict[str, Any]) -> 'AuthorizedMotion':
        if value.get('type_id') != TYPE_AUTHORIZED_MOTION:
            raise ContractViolation('E_SAFETY_TYPE', 'expected %s' % TYPE_AUTHORIZED_MOTION)
        limits = value.get('limits_applied') or {}
        issued = finite(value.get('issued_wall'), 'issued_wall')
        expires = finite(value.get('expires_wall'), 'expires_wall')
        if expires <= issued:
            raise ContractViolation('E_SAFETY_MOTION_WINDOW', 'expires_wall must exceed issued_wall')
        linear = limits.get('max_linear_mps')
        angular = limits.get('max_angular_rps')
        return cls(permit_id=_text(value.get('permit_id'), 'permit_id'),
                   execution_generation=_uint(value.get('execution_generation'),
                                              'execution_generation'),
                   seq=_uint(value.get('seq'), 'seq'),
                   frame=_text(value.get('frame'), 'frame'),
                   twist=Twist.from_dict(value.get('twist', {})),
                   issued_wall=issued, expires_wall=expires,
                   max_linear_mps=None if linear is None else finite(linear, 'max_linear_mps'),
                   max_angular_rps=None if angular is None else finite(angular, 'max_angular_rps'),
                   cap_source=_enum(limits.get('cap_source'), CAP_SOURCES, 'cap_source'),
                   source_id=_text(value.get('source_id'), 'source_id'))


def dumps(contract: Any) -> str:
    """稳定序列化（键排序），供 std_msgs/String 载荷与证据摘要使用。"""
    import json
    return json.dumps(contract.to_dict(), sort_keys=True, separators=(',', ':'))


def loads(text: str) -> Dict[str, Any]:
    import json
    try:
        value = json.loads(text)
    except ValueError as error:
        raise ContractViolation('E_SAFETY_JSON', str(error))
    if not isinstance(value, dict):
        raise ContractViolation('E_SAFETY_JSON', 'payload must be a JSON object')
    return value


def parse(text: str) -> Any:
    """按 type_id 解析成对应 dataclass；未知类型拒绝。"""
    value = loads(text)
    type_id = value.get('type_id')
    table: Dict[str, Any] = {TYPE_MOTION_REQUEST: MotionRequest,
                             TYPE_HEALTH: Health,
                             TYPE_MOTION_PERMIT: MotionPermit,
                             TYPE_STOP_REQUEST: StopRequest,
                             TYPE_STOP_STATUS: StopStatus,
                             TYPE_AUTHORIZED_MOTION: AuthorizedMotion}
    if type_id not in table:
        raise ContractViolation('E_SAFETY_TYPE', 'unknown type_id %r' % (type_id,))
    return table[type_id].from_dict(value)


__all__ = ['TYPE_MOTION_REQUEST', 'TYPE_HEALTH', 'TYPE_MOTION_PERMIT', 'TYPE_PERMIT_REQUEST',
           'TYPE_STOP_REQUEST', 'TYPE_STOP_STATUS', 'TYPE_AUTHORIZED_MOTION', 'FROZEN_MAX_LINEAR_MPS',
           'FROZEN_MAX_ANGULAR_RPS', 'DEFAULT_PERMIT_TTL_S', 'SOURCE_STATES', 'STOP_SCOPES',
           'STOP_ORIGINS', 'STOP_STAGES', 'CAP_SOURCES', 'ContractViolation', 'finite',
           'Identity', 'Twist', 'MotionRequest', 'Health', 'MotionPermit', 'StopRequest',
           'StopStatus', 'AuthorizedMotion', 'dumps', 'loads', 'parse']
