"""R2-02：安全域六类公共契约（motion_request/health/motion_permit/stop_*）合法与非法输入。"""
import hashlib
import json
import unittest

import navigation_interfaces as ni


def ni_hash(path):
    with open(path, 'rb') as stream:
        return hashlib.sha256(stream.read()).hexdigest()


def motion_request(**over):
    value = {
        'type_id': 'v9.motion_request/1',
        'schema_version': 1,
        'identity': {'request_id': 'r1', 'execution_generation': 3, 'sender': '/local'},
        'robot_id': 'lite3-01',
        'capability_version': 'cap-1',
        'source_id': 'navigation',
        'seq': 10,
        'frame': 'base_link',
        'kind': 'twist',
        'twist': {'x': 0.2, 'y': 0.0, 'z': 0.0, 'wz': 0.1},
        'source_stamp': 100.0,
        'validity': {'ttl_s': 0.5},
        'stop_capability': 'service_stop',
    }
    value.update(over)
    return value


def motion_permit(**over):
    value = {
        'type_id': 'v9.motion_permit/1',
        'schema_version': 1,
        'permit_id': 'p1',
        'robot_id': 'lite3-01',
        'capability_version': 'cap-1',
        'execution_generation': 3,
        'scope': {'sources': ['navigation'], 'capabilities': ['planar_twist']},
        'issued_wall': 1000.0,
        'expires_wall': 1001.0,
        'limits_digest': 'abcdef12',
        'max_linear_mps': 0.5,
        'max_angular_rps': 1.0,
    }
    value.update(over)
    return value


def permit_request(**over):
    value = {
        'type_id': 'v9.permit_request/1',
        'schema_version': 1,
        'seq': 4,
        'sources': ['navigation'],
        'capabilities': ['planar_twist'],
    }
    value.update(over)
    return value


class SafetyContractTest(unittest.TestCase):
    def _reject(self, kind, value, code):
        with self.assertRaises(ni.ContractError) as ctx:
            ni.validate(kind, value)
        self.assertEqual(ctx.exception.code, code, ctx.exception.detail)

    def test_motion_request_accepts_twist(self):
        self.assertTrue(ni.validate('motion_request', motion_request()))

    def test_motion_request_rejects_mixed_payload(self):
        bad = motion_request()
        bad['trajectory_ref'] = {'trajectory_id': 't1', 'revision': 1}
        self._reject('motion_request', bad, 'E_SAFETY_PAYLOAD')

    def test_motion_request_rejects_nonfinite(self):
        bad = motion_request()
        bad['twist']['x'] = float('nan')
        self._reject('motion_request', bad, 'E_SCHEMA_NONFINITE')

    def test_motion_request_rejects_unknown_field(self):
        bad = motion_request()
        bad['allow_any'] = True
        self._reject('motion_request', bad, 'E_SCHEMA_UNKNOWN_FIELD')

    def test_permit_accepts_frozen_limits(self):
        self.assertTrue(ni.validate('motion_permit', motion_permit()))

    def test_permit_rejects_widened_limit(self):
        self._reject('motion_permit', motion_permit(max_linear_mps=0.9), 'E_SCHEMA_MAXIMUM')

    def test_permit_rejects_empty_scope(self):
        bad = motion_permit()
        bad['scope']['sources'] = []
        self._reject('motion_permit', bad, 'E_SCHEMA_MINITEMS')

    def test_permit_rejects_bad_window(self):
        self._reject('motion_permit', motion_permit(expires_wall=1000.0),
                     'E_SAFETY_PERMIT_WINDOW')

    def test_permit_request_accepts_valid_scope(self):
        self.assertTrue(ni.validate('permit_request', permit_request()))

    def test_permit_request_rejects_unknown_field(self):
        self._reject('permit_request', permit_request(origin='operator'),
                     'E_SCHEMA_UNKNOWN_FIELD')

    def test_permit_request_requires_seq(self):
        bad = permit_request()
        del bad['seq']
        self._reject('permit_request', bad, 'E_SCHEMA_REQUIRED')

    def test_permit_request_rejects_bool_seq(self):
        self._reject('permit_request', permit_request(seq=True), 'E_SCHEMA_TYPE')

    def test_permit_request_rejects_duplicate_sources(self):
        self._reject('permit_request', permit_request(sources=['navigation', 'navigation']),
                     'E_SCHEMA_UNIQUE')

    def test_health_accepts_fact(self):
        value = {'type_id': 'v9.health/1', 'schema_version': 1, 'source_id': 'supervisor',
                 'state': 'healthy', 'observed_wall': 10.0, 'ttl_s': 3.0, 'reasons': []}
        self.assertTrue(ni.validate('health', value))

    def test_health_rejects_unknown_state(self):
        value = {'type_id': 'v9.health/1', 'schema_version': 1, 'source_id': 'supervisor',
                 'state': 'ok', 'observed_wall': 10.0, 'ttl_s': 3.0}
        self._reject('health', value, 'E_SCHEMA_ENUM')

    def test_stop_request_accepts(self):
        value = {'type_id': 'v9.stop_request/1', 'schema_version': 1, 'stop_seq': 2,
                 'scope': 'task', 'reason': 'cancel', 'origin': 'bt', 'execution_generation': 3}
        self.assertTrue(ni.validate('stop_request', value))

    def test_stop_request_rejects_unknown_origin(self):
        value = {'type_id': 'v9.stop_request/1', 'schema_version': 1, 'stop_seq': 2,
                 'scope': 'task', 'reason': 'cancel', 'origin': 'app', 'execution_generation': 3}
        self._reject('stop_request', value, 'E_SCHEMA_ENUM')

    def test_stop_status_accepted_needs_no_evidence(self):
        value = {'type_id': 'v9.stop_status/1', 'schema_version': 1, 'stop_seq': 2,
                 'stage': 'accepted', 'reason': 'cancel'}
        self.assertTrue(ni.validate('stop_status', value))

    def test_stop_status_stopped_requires_evidence(self):
        value = {'type_id': 'v9.stop_status/1', 'schema_version': 1, 'stop_seq': 2,
                 'stage': 'stopped', 'reason': 'cancel'}
        self._reject('stop_status', value, 'E_SAFETY_STOP_EVIDENCE')

    def test_stop_status_rejects_na_evidence(self):
        value = {'type_id': 'v9.stop_status/1', 'schema_version': 1, 'stop_seq': 2,
                 'stage': 'stopped', 'reason': 'cancel',
                 'evidence': {'kind': 'not_applicable', 'at': 5.0}}
        self._reject('stop_status', value, 'E_SAFETY_STOP_EVIDENCE')

    def test_stop_status_stopped_with_device_evidence(self):
        value = {'type_id': 'v9.stop_status/1', 'schema_version': 1, 'stop_seq': 2,
                 'stage': 'stopped', 'reason': 'cancel',
                 'evidence': {'kind': 'device_reported', 'at': 5.0}}
        self.assertTrue(ni.validate('stop_status', value))

    def test_authorized_motion_window(self):
        value = {'type_id': 'v9.authorized_motion/1', 'schema_version': 1, 'permit_id': 'p1',
                 'execution_generation': 3, 'seq': 1, 'frame': 'base_link', 'source_id': 'navigation',
                 'twist': {'x': 0.1, 'y': 0.0, 'z': 0.0, 'wz': 0.0},
                 'issued_wall': 1000.0, 'expires_wall': 1001.0,
                 'limits_applied': {'max_linear_mps': 0.5, 'max_angular_rps': 1.0,
                                    'cap_source': 'static'}}
        self.assertTrue(ni.validate('authorized_motion', value))
        bad = json.loads(json.dumps(value))
        bad['expires_wall'] = 999.0
        self._reject('authorized_motion', bad, 'E_SAFETY_MOTION_WINDOW')

    def test_registry_registers_seven_safety_types(self):
        import os
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(here, 'navigation_interfaces', 'type_registry.json'),
                  encoding='utf-8') as stream:
            registry = json.load(stream)
        by_id = {item['type_id']: item for item in registry['types']}
        for type_id in ('v9.motion_request/1', 'v9.health/1', 'v9.motion_permit/1',
                        'v9.permit_request/1', 'v9.stop_request/1', 'v9.stop_status/1',
                        'v9.authorized_motion/1'):
            self.assertIn(type_id, by_id)
            self.assertEqual(by_id[type_id]['ros_type'], 'std_msgs/String', type_id)
            self.assertEqual(by_id[type_id]['ros_md5'], '992ce8a1687cec8c8bd883ec73ca41d1', type_id)
            digest = by_id[type_id]['schema_sha256']
            path = os.path.join(here, 'navigation_interfaces', by_id[type_id]['schema_path'])
            self.assertEqual(ni_hash(path), digest, type_id)


if __name__ == '__main__':
    unittest.main()
