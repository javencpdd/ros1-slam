#!/usr/bin/env python3
"""Regression tests for offline 2D map regridding (temp output)."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / 'scripts/ops/regrid_map.py'
SPEC = importlib.util.spec_from_file_location('regrid_map', SCRIPT)
REGRID = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(REGRID)


class RegridMapTest(unittest.TestCase):
    def setUp(self):
        self.original_root = REGRID.ROOT
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.root = self.base / 'root'
        self.root.mkdir()
        REGRID.ROOT = self.root

    def tearDown(self):
        REGRID.ROOT = self.original_root
        self.temp.cleanup()

    @staticmethod
    def _write_pcd(path):
        lines = [
            'VERSION .7', 'FIELDS x y z', 'SIZE 4 4 4', 'TYPE F F F',
            'COUNT 1 1 1', 'WIDTH 12', 'HEIGHT 1',
            'VIEWPOINT 0 0 0 1 0 0 0', 'POINTS 12', 'DATA ascii',
        ]
        lines.extend(
            '%.2f %.2f 0.0' % ((i // 4) * 0.05, (i % 2) * 0.05)
            for i in range(12)
        )
        path.write_text('\n'.join(lines) + '\n', encoding='ascii')

    def _run(self, pcd, name):
        old_argv = sys.argv
        try:
            sys.argv = [
                'regrid_map.py', '--pcd', str(pcd), '--name', name,
            ]
            with contextlib.redirect_stdout(io.StringIO()):
                rc = REGRID.main()
        finally:
            sys.argv = old_argv
        return rc

    def test_relative_source_writes_complete_output(self):
        pcd = self.root / 'inside.pcd'
        self._write_pcd(pcd)

        self.assertEqual(self._run(pcd, 'inside'), 0)

        output = self.root / 'data/maps/console/inside'
        self.assertEqual(
            {path.name for path in output.iterdir()},
            {'map.pgm', 'map.yaml', 'preview.png', 'meta.json'},
        )
        meta = json.loads((output / 'meta.json').read_text(encoding='utf-8'))
        self.assertEqual(meta['source_pcd'], 'inside.pcd')
        self.assertGreater(meta['occupied_cells'], 0)

    def test_external_source_stays_absolute(self):
        pcd = self.base / 'outside' / 'external.pcd'
        pcd.parent.mkdir()
        self._write_pcd(pcd)

        self.assertEqual(self._run(pcd, 'outside'), 0)

        meta_path = self.root / 'data/maps/console/outside/meta.json'
        meta = json.loads(meta_path.read_text(encoding='utf-8'))
        self.assertEqual(meta['source_pcd'], str(pcd))


if __name__ == '__main__':
    unittest.main()
