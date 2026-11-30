#!/usr/bin/env python3
"""定向 L1 复审五项残余的收紧验证：任一边界仍可利用则非零退出。"""
from safety_core.authorization import AuthorizationCore, PreflightFacts, SafetyState
from safety_core.arbiter import Arbiter, SourceSpec
from safety_core.contracts import ContractViolation, Identity, MotionRequest, StopRequest, Twist
from safety_core.stop import StopController
import navigation_interfaces as ni

facts = PreflightFacts('lite3-01', 'cap-1', True, True)

core = AuthorizationCore()
core.preflight(facts)
core.enable()
core.grant(10.0, ['navigation'], ['planar_twist'], request_seq=1)
core.estop('operator')
core.fault('E_SAFETY_TICK_FAULT')
assert core.state is SafetyState.ESTOP
try:
    core.reset_fault()
except ContractViolation as error:
    assert error.code == 'E_SAFETY_RESET'
else:
    raise AssertionError('B1: fault cleared ESTOP')
print('B1 estop_fault: ESTOP E_SAFETY_RESET')

core2 = AuthorizationCore()
core2.preflight(facts)
core2.enable()
try:
    core2.grant(10.0, ['navigation'], ['planar_twist'])
except TypeError:
    pass
else:
    raise AssertionError('B2: grant without request_seq accepted')
print('B2 grant_without_seq: TypeError None')

arbiter = Arbiter([SourceSpec('navigation', 5)])
future = MotionRequest(Identity('next', 1, '/navigation'), 'lite3-01', 'cap-1',
                       'navigation', 1, 'base_link', 'twist', 100.0, 0.5,
                       'service_stop', Twist(0.2, 0.0, 0.0, 0.0))
try:
    arbiter.submit(future, 100.0, expected_generation=0)
except ContractViolation as error:
    assert error.code == 'E_SAFETY_GEN_MISMATCH'
else:
    raise AssertionError('B3: future generation candidate accepted')
assert arbiter.select(100.1, ['navigation'], 0).code == 'E_SAFETY_SOURCE_STALE'
print('B3 future_generation_submit: E_SAFETY_GEN_MISMATCH E_SAFETY_SOURCE_STALE')

payload = {'type_id': 'v9.permit_request/1', 'schema_version': 1, 'seq': 1,
           'sources': ['navigation'], 'capabilities': ['planar_twist']}
assert ni.validate('permit_request', payload)
payload['surprise'] = True
try:
    ni.validate('permit_request', payload)
except ni.ContractError as error:
    assert error.code == 'E_SCHEMA_UNKNOWN_FIELD'
else:
    raise AssertionError('B5: unknown permit_request field accepted')
print('B5 permit_request_schema: True E_SCHEMA_UNKNOWN_FIELD')

core3 = AuthorizationCore()
core3.preflight(facts)
core3.enable()
core3.grant(100.0, ['navigation'], ['planar_twist'], request_seq=1)
stops = StopController(core3)
stops.request(StopRequest(1, 'task', 'cancel', 'operator', core3.generation), now=100.0)
stops.revoke(1)
stops.suppress(1)
try:
    stops.confirm_stopped(1, 'device_reported', 100.5, now=100.0)
except ContractViolation as error:
    assert error.code == 'E_SAFETY_STOP_EVIDENCE'
else:
    raise AssertionError('B6: future evidence accepted')
try:
    stops.confirm_stopped(1, 'device_reported', 1e100)
except TypeError:
    pass
else:
    raise AssertionError('B6: confirm_stopped without now accepted')
print('B6 stop_evidence: E_SAFETY_STOP_EVIDENCE TypeError')
