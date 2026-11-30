"""停止协议：accepted / revoked / suppressed / stopped 四段分证，互不替代。

语义（05 §5、SAF-05）：
- `accepted` 只证明执行方收到并受理停止请求；
- `revoked` 证明该执行代次的许可已撤销（后续候选不再被接受）；
- `suppressed` 证明输出通道已抑制（连续零速、无候选可入选）；
- `stopped` 必须有**独立**停稳证据（设备自报 / 实测速度窗口），不得由前三段推出。

实现上把"阶段推进"与"许可状态"绑在一起：撤销阶段必须真的调用 AuthorizationCore.revoke，
避免记录与状态机各说一套。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .authorization import AuthorizationCore
from .contracts import STOP_STAGES, ContractViolation, StopRequest, StopStatus, finite

EVIDENCE_KINDS = ('device_reported', 'measured_velocity_window')


@dataclass
class StopRecord:
    stop_seq: int
    scope: str
    reason: str
    origin: str
    generation: Optional[int]
    stage: str = 'accepted'
    request_wall: float = 0.0
    evidence_kind: Optional[str] = None
    evidence_at: Optional[float] = None
    history: List[str] = field(default_factory=list)

    def snapshot(self) -> StopStatus:
        return StopStatus(stop_seq=self.stop_seq, stage=self.stage, reason=self.reason,
                          evidence_kind=self.evidence_kind, evidence_at=self.evidence_at)


class StopController:
    def __init__(self, authorization: AuthorizationCore):
        self.authorization = authorization
        self._records: Dict[int, StopRecord] = {}
        self._latest_seq = -1
        self._foreign: List[Tuple[int, str]] = []

    # ---- 请求 -------------------------------------------------------
    def request(self, request: StopRequest, *, now: float) -> StopStatus:
        """受理停止请求：只到 accepted；请求时刻必填，否则停稳因果不可验证。"""
        if request.stop_seq <= self._latest_seq:
            raise ContractViolation('E_SAFETY_SEQ_REPLAY',
                                    'stop_seq %s <= last %s' % (request.stop_seq, self._latest_seq))
        request_wall = finite(now, 'now')
        if request_wall < 0.0:
            raise ContractViolation('E_SAFETY_STOP_EVIDENCE',
                                    'now %.3f is not a monotonic timestamp' % request_wall)
        current = self.authorization.generation
        if request.execution_generation is not None and request.execution_generation != current:
            # 过期代次的停止请求不得影响当前执行：记录后拒绝，且不推进 stop_seq。
            self._foreign.append((request.stop_seq, request.reason))
            raise ContractViolation('E_SAFETY_GEN_MISMATCH',
                                    'stop for generation %s while current is %s'
                                    % (request.execution_generation, current))
        record = StopRecord(stop_seq=request.stop_seq, scope=request.scope,
                            reason=request.reason, origin=request.origin,
                            generation=current, history=['accepted'],
                            request_wall=request_wall)
        self._records[request.stop_seq] = record
        self._latest_seq = request.stop_seq
        return record.snapshot()

    # ---- 阶段推进 ---------------------------------------------------
    def revoke(self, stop_seq: int, reason: str = '') -> StopStatus:
        record = self._require(stop_seq, 'accepted')
        if record.generation != self.authorization.generation:
            raise ContractViolation('E_SAFETY_GEN_MISMATCH',
                                    'stop for generation %s while current is %s'
                                    % (record.generation, self.authorization.generation))
        self.authorization.revoke(reason or record.reason)
        # revoke 会换代次（作废旧候选）；记录跟到新代次，后续阶段才不会被误判为异地。
        record.generation = self.authorization.generation
        record.stage = 'revoked'
        record.history.append('revoked')
        return record.snapshot()

    def suppress(self, stop_seq: int, reason: str = '') -> StopStatus:
        record = self._require(stop_seq, 'revoked')
        self._same_generation(record)
        record.stage = 'suppressed'
        record.reason = reason or record.reason
        record.history.append('suppressed')
        return record.snapshot()

    def confirm_stopped(self, stop_seq: int, evidence_kind: str, at: float,
                        *, now: float, reason: str = '') -> StopStatus:
        """B6：停稳证据必须晚于请求，且不得晚于调用方提供的当前单调时刻。"""
        if evidence_kind not in EVIDENCE_KINDS:
            raise ContractViolation('E_SAFETY_STOP_EVIDENCE',
                                    'stopped requires independent evidence, got %r' % (evidence_kind,))
        stamp = finite(at, 'evidence.at')
        current = finite(now, 'now')
        record = self._require(stop_seq, 'suppressed')
        self._same_generation(record)
        if current < record.request_wall:
            raise ContractViolation('E_SAFETY_STOP_EVIDENCE',
                                    'now %.3f predates stop request %.3f'
                                    % (current, record.request_wall))
        if stamp < record.request_wall:
            raise ContractViolation('E_SAFETY_STOP_EVIDENCE',
                                    'evidence at %.3f predates stop request %.3f'
                                    % (stamp, record.request_wall))
        if stamp > current:
            raise ContractViolation('E_SAFETY_STOP_EVIDENCE',
                                    'evidence at %.3f is in the future of now %.3f'
                                    % (stamp, current))
        record.stage = 'stopped'
        record.evidence_kind = evidence_kind
        record.evidence_at = stamp
        record.reason = reason or record.reason
        record.history.append('stopped')
        return record.snapshot()

    # ---- 查询 -------------------------------------------------------
    def status(self, stop_seq: int) -> Optional[StopStatus]:
        record = self._records.get(stop_seq)
        return None if record is None else record.snapshot()

    def foreign_requests(self) -> Tuple[Tuple[int, str], ...]:
        return tuple(self._foreign)

    def is_stopped(self, stop_seq: int) -> bool:
        record = self._records.get(stop_seq)
        return bool(record is not None and record.stage == 'stopped')

    def _same_generation(self, record: StopRecord) -> None:
        if record.generation != self.authorization.generation:
            raise ContractViolation('E_SAFETY_GEN_MISMATCH',
                                    'stop for generation %s while current is %s'
                                    % (record.generation, self.authorization.generation))

    def _require(self, stop_seq: int, expected: str) -> StopRecord:
        record = self._records.get(stop_seq)
        if record is None:
            raise ContractViolation('E_SAFETY_STOP_PENDING', 'unknown stop_seq %s' % stop_seq)
        if record.stage != expected:
            raise ContractViolation('E_SAFETY_STOP_PENDING',
                                    'stop_seq %s at %s, expected %s'
                                    % (stop_seq, record.stage, expected))
        return record


__all__ = ['StopController', 'StopRecord', 'EVIDENCE_KINDS']
