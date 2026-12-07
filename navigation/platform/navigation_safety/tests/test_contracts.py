"""R2-02 公共契约：字典互转、拒绝码，以及与 navigation_interfaces 的 Schema 交叉核对。"""
import unittest

from safety_core import contracts
from safety_core.contracts import (ContractViolation, Health, Identity, MotionPermit,
                                   MotionRequest, StopRequest, StopStatus, Twist,
                                   AuthorizedMotion)


def request(**over):
    base = dict(identity=Identity('r1', 3, '/local', mission_id='m1'),
                robot_id='lite3-01', capability_version='cap-1', source_id='navigation',
                seq=10, frame='base_link', kind='twist', source_stamp=100.0, ttl_s=0.5,
                stop_capability='service_stop', twist=Twist(0.2, 0.0, 0.0, 0.1))
    base.update(over)
    return MotionRequest(**base)


class ContractRoundTripTest(unittest.TestCase):
    def test_motion_request_round_trip(self):
        value = request().to_dict()
        back = MotionRequest.from_dict(value)
        self.assertEqual(back.to_dict(), value)
        self.assertEqual(back.twist.x, 0.2)

    def test_motion_request_rejects_mixed_payload(self):
        value = request().to_dict()
        value['trajectory_ref'] = {'trajectory_id': 't1', 'revision': 1}
        with self.assertRaises(ContractViolation) as ctx:
            MotionRequest.from_dict(value)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_PAYLOAD')

    def test_motion_request_rejects_nan(self):
        value = request().to_dict()
        value['twist']['x'] = float('nan')
        with self.assertRaises(ContractViolation) as ctx:
            MotionRequest.from_dict(value)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_NONFINITE')

    def test_motion_request_rejects_bool(self):
        value = request().to_dict()
        value['twist']['z'] = True
        with self.assertRaises(ContractViolation) as ctx:
            MotionRequest.from_dict(value)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_NONFINITE')

    def test_health_freshness(self):
        health = Health('supervisor', 'healthy', 100.0, 3.0)
        self.assertTrue(health.fresh(102.0))
        self.assertFalse(health.fresh(104.0))
        self.assertFalse(health.fresh(99.0))

    def test_permit_rejects_widened_limits(self):
        with self.assertRaises(ContractViolation) as ctx:
            MotionPermit('p1', 'lite3-01', 'cap-1', 3, ('navigation',), ('planar_twist',),
                         100.0, 101.0, 'abcdef12', 0.8, 1.0)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_LIMIT_WIDEN')

    def test_stop_status_stopped_requires_evidence(self):
        with self.assertRaises(ContractViolation) as ctx:
            StopStatus(1, 'stopped', 'cancel')
        self.assertEqual(ctx.exception.code, 'E_SAFETY_STOP_EVIDENCE')

    def test_stop_status_na_evidence_rejected(self):
        with self.assertRaises(ContractViolation) as ctx:
            StopStatus(1, 'stopped', 'cancel', 'not_applicable', 5.0)
        self.assertEqual(ctx.exception.code, 'E_SAFETY_STOP_EVIDENCE')

    def test_stop_status_stopped_with_device_evidence(self):
        status = StopStatus(1, 'stopped', 'cancel', 'device_reported', 5.0)
        self.assertEqual(status.to_dict()['evidence']['kind'], 'device_reported')

    def test_stop_request_round_trip(self):
        value = StopRequest(2, 'task', 'cancel', 'bt', 3).to_dict()
        self.assertEqual(StopRequest.from_dict(value).to_dict(), value)

    def test_authorized_motion_window(self):
        with self.assertRaises(ContractViolation) as ctx:
            AuthorizedMotion('p1', 3, 1, 'base_link', Twist(), 10.0, 10.0,
                             0.5, 1.0, 'static', 'navigation')
        self.assertEqual(ctx.exception.code, 'E_SAFETY_MOTION_WINDOW')

    def test_dumps_is_stable_and_parseable(self):
        text = contracts.dumps(request())
        self.assertEqual(text, contracts.dumps(request()))
        self.assertIsInstance(contracts.parse(text), MotionRequest)

    def test_parse_rejects_unknown_type(self):
        with self.assertRaises(ContractViolation) as ctx:
            contracts.parse('{"type_id": "v9.nope/9"}')
        self.assertEqual(ctx.exception.code, 'E_SAFETY_TYPE')


class SchemaCrossCheckTest(unittest.TestCase):
    """契约 dataclass 产出的字典必须通过 navigation_interfaces 的 JSON Schema。"""

    def test_contracts_pass_registered_schemas(self):
        try:
            import navigation_interfaces as ni
        except ImportError:  # 容器内未安装该包时跳过，不把缺包当通过
            self.skipTest('navigation_interfaces not importable')
        cases = [(request().to_dict(), 'motion_request'),
                 (Health('supervisor', 'healthy', 100.0, 3.0).to_dict(), 'health'),
                 (MotionPermit('p1', 'lite3-01', 'cap-1', 3, ('navigation',), ('planar_twist',),
                               100.0, 101.0, 'abcdef12', 0.5, 1.0).to_dict(), 'motion_permit'),
                 (StopRequest(2, 'task', 'cancel', 'bt', 3).to_dict(), 'stop_request'),
                 (StopStatus(2, 'accepted', 'cancel').to_dict(), 'stop_status'),
                 (AuthorizedMotion('p1', 3, 1, 'base_link', Twist(), 10.0, 11.0,
                                   0.5, 1.0, 'static', 'navigation').to_dict(), 'authorized_motion')]
        for value, kind in cases:
            self.assertTrue(ni.validate(kind, value), kind)


if __name__ == '__main__':
    unittest.main()
