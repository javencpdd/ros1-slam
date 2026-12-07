#!/usr/bin/env python3
"""二次定向 L1 残余 B3/B6 的核心 API 边界复现：绕过路径仍可利用则非零退出。"""
from safety_core.authorization import AuthorizationCore, PreflightFacts
from safety_core.arbiter import Arbiter, SourceSpec
from safety_core.contracts import ContractViolation, Identity, MotionRequest, StopRequest, Twist
from safety_core.stop import StopController

facts = PreflightFacts('lite3-01', 'cap-1', True, True)
core = AuthorizationCore()
core.preflight(facts)
core.enable()
core.grant(100.0, ['navigation'], ['planar_twist'], request_seq=1)

future = MotionRequest(Identity('next', 1, '/navigation'), 'lite3-01', 'cap-1',
                       'navigation', 1, 'base_link', 'twist', 100.0, 0.5,
                       'service_stop', Twist(0.2, 0.0, 0.0, 0.0))
arbiter = Arbiter([SourceSpec('navigation', 5)])
try:
    arbiter.submit(future, 100.0)
except TypeError:
    pass
else:
    raise AssertionError('B3: submit without expected_generation accepted')
selection = arbiter.select(100.1, ['navigation'], 1)
assert not selection.allowed and selection.code == 'E_SAFETY_SOURCE_STALE'
print('B3 submit_without_generation: TypeError', selection.code)

stops = StopController(core)
try:
    stops.request(StopRequest(1, 'task', 'cancel', 'operator', core.generation))
except TypeError:
    pass
else:
    raise AssertionError('B6: request without now accepted')
try:
    stops.request(StopRequest(1, 'task', 'cancel', 'operator', core.generation), now=float('nan'))
except ContractViolation as error:
    assert error.code == 'E_SAFETY_NONFINITE'
else:
    raise AssertionError('B6: request with nonfinite now accepted')
print('B6 request_without_timestamp: TypeError E_SAFETY_NONFINITE')

stops.request(StopRequest(2, 'task', 'cancel', 'operator', core.generation), now=100.0)
stops.revoke(2)
stops.suppress(2)
try:
    stops.confirm_stopped(2, 'device_reported', 1.0, now=100.0)
except ContractViolation as error:
    assert error.code == 'E_SAFETY_STOP_EVIDENCE'
else:
    raise AssertionError('B6: evidence predating real request accepted')
print('B6 early_evidence: E_SAFETY_STOP_EVIDENCE')
