"""v2 单源多 Profile：结构校验、唯一选择、fail-closed 与 T2 派生。"""
import copy
import json
import math
import unittest
from pathlib import Path

from navigation_localization import extrinsics as ex
from navigation_localization import pose_contract as pc

REPO = Path(__file__).resolve().parents[4]
CALIBRATION = (REPO / 'navigation/robots/lite3_calibration/calibration/'
               'robot_extrinsics.json')
PRODUCTION = 'lite3-m2-mid360-factory-20261128'
SIM = 'lite3-m2-mid360-sim-zero-20261205'
REAL = dict(execution_mode='real_robot', robot_model='lite3', sensor_set='mid360',
            estimator_mode='faster_lio', extrinsic_est_en=True, robot_id='lite3')
SIM_SELECT = dict(execution_mode='simulation', robot_model='lite3', sensor_set='mid360',
                  estimator_mode='faster_lio', extrinsic_est_en=False,
                  robot_id='generic_sim')


def document():
    return json.loads(CALIBRATION.read_text(encoding='utf-8'))


def selected(selection=None, calibration_id=None):
    doc = ex.parse(document(), source=str(CALIBRATION))
    if selection is not None:
        return ex.select(doc, **selection)
    return ex.resolve(doc, calibration_id or PRODUCTION, **REAL)


class SelectionTests(unittest.TestCase):
    def test_production_selection_keeps_v1_numbers(self):
        ext = selected(REAL)
        self.assertEqual(ext.calibration_id, PRODUCTION)
        self.assertEqual(ext.execution_mode, 'real_robot')
        self.assertTrue(ext.extrinsic_est_en)
        self.assertEqual(ext.t2_status, 'nominal_pending_field_freeze')
        xyz, rpy = ex.body_to_base_rpy(ext)
        self.assertAlmostEqual(xyz[0], 0.076998, places=5)
        self.assertAlmostEqual(xyz[1], -0.02329, places=9)
        self.assertAlmostEqual(xyz[2], -0.284295, places=5)
        self.assertAlmostEqual(rpy[1], -math.radians(15), places=9)

    def test_sim_selection_uses_identity_body_but_t2_is_not_identity(self):
        ext = selected(SIM_SELECT)
        self.assertEqual(ext.calibration_id, SIM)
        self.assertFalse(ext.extrinsic_est_en)
        self.assertEqual(ext.t2_status, 'exact')
        # 注意：body 是 identity，T2 仍由共享 base_from_sensor 派生。
        self.assertTrue(ex.describe(ext)['body_is_identity'])
        xyz, rpy = ex.body_to_base_rpy(ext)
        self.assertAlmostEqual(xyz[0], 0.0879984753, places=9)
        self.assertAlmostEqual(xyz[1], 0.0, places=9)
        self.assertAlmostEqual(xyz[2], -0.3284147809, places=9)
        self.assertAlmostEqual(rpy[1], -math.radians(15), places=9)
        self.assertFalse(ex.describe(ext)['effective_t2_body_to_base']['is_identity'])

    def test_sim_profile_rejects_estimator_mode_mismatch(self):
        with self.assertRaises(ex.ExtrinsicError) as caught:
            selected(dict(SIM_SELECT, extrinsic_est_en=True))
        self.assertEqual(caught.exception.code, 'E_EXTRINSIC_NO_PROFILE')

    def test_real_profile_rejects_disabled_estimator(self):
        with self.assertRaises(ex.ExtrinsicError) as caught:
            selected(dict(REAL, extrinsic_est_en=False))
        self.assertEqual(caught.exception.code, 'E_EXTRINSIC_NO_PROFILE')

    def test_explicit_id_cannot_cross_domain(self):
        doc = ex.parse(document())
        with self.assertRaises(ex.ExtrinsicError) as caught:
            ex.resolve(doc, PRODUCTION, **SIM_SELECT)
        self.assertEqual(caught.exception.code, 'E_EXTRINSIC_PROFILE_MISMATCH')
        with self.assertRaises(ex.ExtrinsicError) as caught:
            ex.resolve(doc, SIM, **REAL)
        self.assertEqual(caught.exception.code, 'E_EXTRINSIC_PROFILE_MISMATCH')

    def test_missing_robot_binding_rejects_production(self):
        with self.assertRaises(ex.ExtrinsicError) as caught:
            selected(dict(REAL, robot_id=None))
        self.assertEqual(caught.exception.code, 'E_EXTRINSIC_NO_PROFILE')

    def test_ambiguous_profiles_are_rejected(self):
        raw = document()
        raw['profiles'].append(copy.deepcopy(raw['profiles'][0]))
        raw['profiles'][-1]['calibration_id'] = 'duplicate-facet'
        doc = ex.parse(raw)
        with self.assertRaises(ex.ExtrinsicError) as caught:
            ex.select(doc, **REAL)
        self.assertEqual(caught.exception.code, 'E_EXTRINSIC_AMBIGUOUS')

    def test_unknown_profile_id(self):
        with self.assertRaises(ex.ExtrinsicError) as caught:
            selected(calibration_id='no-such-profile')
        self.assertEqual(caught.exception.code, 'E_EXTRINSIC_PROFILE_ID')


class FailClosedTests(unittest.TestCase):
    def test_v1_is_retired(self):
        raw = document()
        raw['schema_version'] = 1
        with self.assertRaises(ex.ExtrinsicError) as caught:
            ex.parse(raw)
        self.assertEqual(caught.exception.code, 'E_EXTRINSIC_SCHEMA')

    def test_duplicate_calibration_id(self):
        raw = document()
        raw['profiles'][1]['calibration_id'] = raw['profiles'][0]['calibration_id']
        with self.assertRaises(ex.ExtrinsicError) as caught:
            ex.parse(raw)
        self.assertEqual(caught.exception.code, 'E_EXTRINSIC_PROFILE_ID')

    def test_identity_body_without_allow(self):
        raw = document()
        del raw['profiles'][1]['allow_identity_body']
        with self.assertRaises(ex.ExtrinsicError) as caught:
            ex.parse(raw)
        self.assertEqual(caught.exception.code, 'E_EXTRINSIC_IDENTITY')

    def test_identity_base_is_uncalibrated(self):
        raw = document()
        raw['base_from_sensor'] = {'xyz': [0, 0, 0], 'rpy': [0, 0, 0]}
        with self.assertRaises(ex.ExtrinsicError) as caught:
            ex.parse(raw)
        self.assertEqual(caught.exception.code, 'E_EXTRINSIC_IDENTITY')

    def test_duplicate_frame_names(self):
        raw = document()
        raw['frames']['body'] = raw['frames']['sensor']
        with self.assertRaises(ex.ExtrinsicError) as caught:
            ex.parse(raw)
        self.assertEqual(caught.exception.code, 'E_EXTRINSIC_FIELD')

    def test_non_finite_number(self):
        raw = document()
        raw['profiles'][0]['body_from_sensor']['xyz'][0] = float('nan')
        with self.assertRaises(ex.ExtrinsicError) as caught:
            ex.parse(raw)
        self.assertEqual(caught.exception.code, 'E_EXTRINSIC_FIELD')

    def test_unknown_profile_key_is_rejected(self):
        raw = document()
        raw['profiles'][0]['body_from_sensor_xyz'] = [0, 0, 0]
        with self.assertRaises(ex.ExtrinsicError) as caught:
            ex.parse(raw)
        self.assertEqual(caught.exception.code, 'E_EXTRINSIC_FIELD')

    def test_missing_profiles(self):
        raw = document()
        raw['profiles'] = []
        with self.assertRaises(ex.ExtrinsicError) as caught:
            ex.parse(raw)
        self.assertEqual(caught.exception.code, 'E_EXTRINSIC_FIELD')


class DigestsAndObservedTests(unittest.TestCase):
    def test_digest_binds_profile_identity_and_values(self):
        prod = selected(REAL)
        sim = selected(SIM_SELECT)
        self.assertNotEqual(ex.digest(prod), ex.digest(sim))
        raw = document()
        raw['profiles'][0]['body_from_sensor']['xyz'][0] += 0.001
        changed = ex.select(ex.parse(raw), **REAL)
        self.assertNotEqual(ex.digest(prod), ex.digest(changed))

    def test_describe_separates_nominal_and_effective(self):
        ext = selected(REAL)
        view = ex.describe(ext)
        self.assertEqual(view['t2_status'], 'nominal_pending_field_freeze')
        self.assertEqual(tuple(view['nominal_body_from_sensor']['xyz']),
                         ext.body_from_sensor_xyz)
        self.assertFalse(view['effective_t2_body_to_base']['is_identity'])
        self.assertEqual(view['digest'], ex.digest(ext))

    def test_check_observed(self):
        ext = selected(REAL)
        self.assertEqual(ex.check_observed(ext, ext.base_from_sensor_xyz,
                                           ext.base_from_sensor_rpy), (True, 'ok'))
        self.assertEqual(ex.check_observed(ext, (0.1, 0, 0), (0, 0, 0))[0], False)

    def test_t2_is_inverse_of_composed_pair(self):
        ext = selected(REAL)
        t2 = ex.body_to_base(ext)
        base_from_body = pc.compose(
            pc.rigid(ext.base_from_sensor_xyz, ext.base_from_sensor_rpy),
            pc.inverse(pc.rigid(ext.body_from_sensor_xyz, ext.body_from_sensor_rpy)))
        round_trip = pc.compose(base_from_body, t2)
        for index in range(3):
            self.assertAlmostEqual(round_trip[index], 0.0, places=9)
        self.assertAlmostEqual(abs(round_trip[6]), 1.0, places=9)


if __name__ == '__main__':
    unittest.main()
