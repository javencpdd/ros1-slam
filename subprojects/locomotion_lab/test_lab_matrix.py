#!/usr/bin/env python3
"""OPN-07 matrix: 50 pre-registered cells, NOT_RUN on missing assets, no merging."""
import hashlib
import os
import sys
import tempfile
import unittest
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lab_matrix  # noqa: E402


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class LabMatrixTest(unittest.TestCase):
    def test_matrix_shape_and_digest(self):
        cells = lab_matrix.build_cells()
        self.assertEqual(len(cells), 50)
        self.assertEqual(len({c['cell_id'] for c in cells}), 50)
        self.assertEqual(lab_matrix.matrix_digest(cells), lab_matrix.matrix_digest())
        self.assertEqual(lab_matrix.validate_matrix(cells), [])
        dims = {c['policy_id']: c['input_dim'] for c in cells}
        self.assertEqual(dims, {'dreamwaq270': 270, 'stop45': 45})

    def test_missing_assets_all_not_run(self):
        report = lab_matrix.ledger({})
        self.assertEqual(report['counts'].get('NOT_RUN'), 50)
        self.assertTrue(all(c['reason'] == 'asset_not_provided' for c in report['cells']))

    def test_provided_assets_mark_only_that_policy(self):
        with tempfile.TemporaryDirectory() as tmp:
            xml = os.path.join(tmp, 'Lite3.xml')
            policy = os.path.join(tmp, 'walk.onnx')
            Path(xml).write_bytes(b'<mujoco/>')
            Path(policy).write_bytes(b'onnx-fixture')
            assets = {'dreamwaq270': {'xml': xml, 'xml_sha256': sha(xml),
                                      'policy': policy, 'policy_sha256': sha(policy)}}
            report = lab_matrix.ledger(assets)
            self.assertEqual(report['counts'].get('RUNNABLE'), 25)
            stop = [c for c in report['cells'] if c['policy_id'] == 'stop45']
            self.assertTrue(all(c['status'] == 'NOT_RUN' for c in stop))
            bad = {'dreamwaq270': dict(assets['dreamwaq270'],
                                       policy_sha256='0' * 64)}
            report = lab_matrix.ledger(bad)
            self.assertEqual(report['counts'].get('NOT_RUN'), 50)
            self.assertTrue(any(c['reason'] == 'asset_hash_mismatch:policy'
                                for c in report['cells']))

    def test_duplicate_and_missing_detected(self):
        cells = lab_matrix.build_cells()
        self.assertIn('duplicate', lab_matrix.validate_matrix(cells + [cells[0]])[0])
        self.assertIn('missing', lab_matrix.validate_matrix(cells[:-1])[0])


if __name__ == '__main__':
    unittest.main(verbosity=2)
