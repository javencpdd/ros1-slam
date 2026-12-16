from pathlib import Path
import sys
import types
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from mcl_status_policy import quality_from_status


def status(error=0, status=0, convergence=0):
    return types.SimpleNamespace(error=error, status=status, convergence_status=convergence)


class StatusPolicyTest(unittest.TestCase):
    def test_mapping(self):
        self.assertEqual(quality_from_status(None), 'unknown')
        self.assertEqual(quality_from_status(status(convergence=1)), 'converged')
        self.assertEqual(quality_from_status(status(convergence=2)), 'relocalizing')
        self.assertEqual(quality_from_status(status(status=1)), 'relocalizing')
        self.assertEqual(quality_from_status(status(error=1, convergence=1)), 'lost')


if __name__ == '__main__':
    unittest.main()
