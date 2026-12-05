import copy
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from navigation_traversability import TraversabilityError, assess  # noqa: E402
from navigation_traversability.fixtures import tested_profile  # noqa: E402

NOW = 1000.0
MAP = {'map_id': 'trav_map', 'map_version': 3, 'frame': 'map'}


def observation():
    return {
        'observation_id': 'obs-1',
        'source': 'declared',
        'map_id': MAP['map_id'],
        'map_version': MAP['map_version'],
        'frame': MAP['frame'],
        'stamp': NOW - 1.0,
        'coverage': {'extent_m': [0, 0, 2, 1], 'resolution_m': 0.1},
        'unknown_policy': 'keep_unknown',
        'validity': {'max_age_s': 2.0},
        'cells': [
            {'cell_id': 'free', 'x': 0.1, 'y': 0.1, 'slope_deg': 5.0, 'step_height_m': 0.0,
             'roughness_m': 0.01, 'clearance_m': 1.0, 'supported': True},
            {'cell_id': 'risky', 'x': 0.3, 'y': 0.1, 'slope_deg': 19.0, 'step_height_m': 0.0,
             'roughness_m': 0.01, 'clearance_m': 1.0, 'supported': True},
            {'cell_id': 'step', 'x': 0.5, 'y': 0.1, 'slope_deg': 0.0, 'step_height_m': 0.2,
             'roughness_m': 0.0, 'clearance_m': 1.0, 'supported': True},
            {'cell_id': 'blind', 'x': 0.7, 'y': 0.1, 'unknown': True},
            {'cell_id': 'missing', 'x': 0.9, 'y': 0.1, 'slope_deg': None,
             'step_height_m': 0.0, 'roughness_m': 0.0, 'clearance_m': 1.0, 'supported': True},
            {'cell_id': 'unsupported', 'x': 1.1, 'y': 0.1, 'slope_deg': 0.0,
             'step_height_m': 0.0, 'roughness_m': 0.0, 'clearance_m': 1.0,
             'supported': False},
        ],
    }


def context(profile=None, **overrides):
    value = {
        'robot': tested_profile(),
        'robot_id': 'trav_fixture_robot',
        'capability_version': 'trav-cap-1',
        'map_id': MAP['map_id'],
        'map_version': MAP['map_version'],
        'now': NOW,
        'conditions': {'speed_mps': 0.4, 'mode': 'walk', 'payload_kg': 0.0},
        'assessment_version': 'trav-fixture-v1',
        'provenance': {'algorithm': 'fixture', 'source': 'unit-test'},
    }
    if profile is not None:
        value['robot'] = profile
    value.update(overrides)
    return value


class AssessmentTests(unittest.TestCase):
    def test_classes_and_no_motion_authority(self):
        result = assess(observation(), context())
        self.assertEqual(result['summary'],
                         {'free': 1, 'risky': 1, 'infeasible': 3, 'unknown': 1})
        classes = {cell['cell_id']: cell['class'] for cell in result['cells']}
        self.assertEqual(classes['free'], 'free')
        self.assertEqual(classes['risky'], 'risky')
        self.assertEqual(classes['step'], 'infeasible')
        self.assertEqual(classes['blind'], 'unknown')
        self.assertEqual(classes['missing'], 'infeasible')
        self.assertEqual(classes['unsupported'], 'infeasible')
        self.assertFalse(result['grants_motion'])
        self.assertEqual(result['map_version'], MAP['map_version'])
        self.assertEqual(result['robot_id'], 'trav_fixture_robot')
        self.assertEqual(result['capability_version'], 'trav-cap-1')
        self.assertGreater(result['brake']['stopping_distance_m'], 0.0)

    def test_assessment_id_is_deterministic(self):
        first = assess(observation(), context())
        second = assess(observation(), context())
        self.assertEqual(first['assessment_id'], second['assessment_id'])
        self.assertTrue(first['assessment_id'].startswith('trav-'))

    def test_unknown_as_free_rejected(self):
        value = observation()
        value['unknown_policy'] = 'free'
        with self.assertRaises(TraversabilityError) as caught:
            assess(value, context())
        self.assertEqual(caught.exception.code, 'E_TRAV_UNKNOWN_AS_FREE')

    def test_expired_observation_rejected(self):
        with self.assertRaises(TraversabilityError) as caught:
            assess(observation(), context(now=NOW + 5.0))
        self.assertEqual(caught.exception.code, 'E_TRAV_OBSERVATION_EXPIRED')

    def test_wrong_map_rejected(self):
        with self.assertRaises(TraversabilityError) as caught:
            assess(observation(), context(map_version=4))
        self.assertEqual(caught.exception.code, 'E_TRAV_MAP_MISMATCH')

    def test_wrong_robot_rejected(self):
        with self.assertRaises(TraversabilityError) as caught:
            assess(observation(), context(robot_id='other-robot'))
        self.assertEqual(caught.exception.code, 'E_TRAV_ROBOT_MISMATCH')

    def test_capability_prohibited_rejected(self):
        profile = copy.deepcopy(tested_profile())
        profile['capability']['max_step_height_m']['level'] = 'declared'
        profile['capability']['max_step_height_m']['composition_use'] = 'prohibited'
        with self.assertRaises(TraversabilityError) as caught:
            assess(observation(), context(profile=profile))
        self.assertEqual(caught.exception.code, 'E_TRAV_CAPABILITY_UNVERIFIED')

    def test_tested_prohibited_cell_rejected(self):
        value = observation()
        value['cells'][0]['tested_prohibited'] = True
        with self.assertRaises(TraversabilityError) as caught:
            assess(value, context())
        self.assertEqual(caught.exception.code, 'E_TRAV_CAPABILITY_UNVERIFIED')

    def test_speed_above_limit_rejected(self):
        with self.assertRaises(TraversabilityError) as caught:
            assess(observation(), context(conditions={'speed_mps': 2.0}))
        self.assertEqual(caught.exception.code, 'E_TRAV_BRAKE_BOUNDARY')

    def test_brake_margin_rejected(self):
        value = observation()
        value['coverage']['brake_margin_m'] = 0.05
        with self.assertRaises(TraversabilityError) as caught:
            assess(value, context())
        self.assertEqual(caught.exception.code, 'E_TRAV_BRAKE_BOUNDARY')

    def test_missing_conditions_rejected(self):
        value = context()
        del value['conditions']
        with self.assertRaises(TraversabilityError) as caught:
            assess(observation(), value)
        self.assertEqual(caught.exception.code, 'E_TRAV_CONDITIONS_MISSING')

    def test_unknown_policy_and_identity_echoed(self):
        result = assess(observation(), context())
        self.assertEqual(result['unknown_policy'], 'keep_unknown')
        self.assertEqual(result['provenance']['observation_source'], 'declared')
        self.assertEqual(result['validity']['valid_until'], NOW + 1.0)


if __name__ == '__main__':
    unittest.main()
