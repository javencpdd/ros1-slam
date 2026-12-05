"""R3-03 S5：支撑关联诊断（同 XY 异层歧义、容差外、上方-only），不改定位事实。"""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str((Path(__file__).resolve().parents[5] / 'navigation' / 'interfaces').resolve()))
import support_map as rep  # noqa: E402


def surface(surface_id, z):
    return {'surface_id': surface_id, 'z_reference': z}


class DiagnosisTests(unittest.TestCase):
    def test_unique_lower_surface_is_selected(self):
        result = rep.support_diagnosis([surface('ground', 0.0),
                                        surface('mezz', 0.6)], 0.7, tolerance=0.2)
        self.assertEqual(result['state'], 'selected')
        self.assertEqual(result['surface_id'], 'mezz')

    def test_same_xy_same_z_is_ambiguous_not_arbitrary(self):
        result = rep.support_diagnosis([surface('a', 0.0), surface('b', 0.0)],
                                       0.05, tolerance=0.1)
        self.assertEqual(result['state'], 'ambiguous')
        self.assertEqual(sorted(result['candidates']), ['a', 'b'])

    def test_tolerance_does_not_fall_back_to_far_surface(self):
        result = rep.support_diagnosis([surface('ground', 0.0)], 0.5,
                                       tolerance=1e-6)
        self.assertEqual(result['state'], 'out_of_window')

    def test_above_only_and_none(self):
        self.assertEqual(rep.support_diagnosis([], 0.0)['state'], 'none')
        result = rep.support_diagnosis([surface('mezz', 0.6)], 0.2,
                                       tolerance=1.0)
        self.assertEqual(result['state'], 'above_only')
        self.assertEqual(result['candidates'], ['mezz'])

    def test_default_tolerance_keeps_legacy_point_below_rule(self):
        result = rep.support_diagnosis([surface('ground', 0.0),
                                        surface('mezz', 0.6)], 0.3)
        self.assertEqual(result['state'], 'selected')
        self.assertEqual(result['surface_id'], 'ground')


if __name__ == '__main__':
    unittest.main()
