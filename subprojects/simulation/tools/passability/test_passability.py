#!/usr/bin/env python3
"""Offline regression tests for the passability annotation tool."""
import contextlib
import importlib.util
import io
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from PIL import Image
import yaml


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
SCRIPT = HERE / 'passability.py'
SPEC = importlib.util.spec_from_file_location('passability_tool', SCRIPT)
TOOL = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(TOOL)


class PassabilityTest(unittest.TestCase):
    def test_default_paths_resolve_from_repository(self):
        self.assertEqual(Path(TOOL.ROOT).resolve(), ROOT)
        self.assertEqual(
            Path(TOOL.DEF_SRC).resolve(),
            ROOT / 'subprojects/simulation/config/passability/passability.yaml',
        )
        self.assertEqual(
            Path(TOOL.DEF_MAP).resolve(),
            ROOT / 'data/maps/legacy/lite3.yaml',
        )
        self.assertEqual(
            Path(TOOL.DEF_OUT).resolve(),
            ROOT / 'subprojects/simulation/config/passability/generated',
        )
        self.assertTrue(Path(TOOL.DEF_SRC).is_file())
        self.assertEqual(
            Path(TOOL.load_map(TOOL.DEF_MAP)['image']).resolve(),
            ROOT / 'data/maps/legacy/lite3.pgm',
        )

    def test_missing_absolute_image_falls_back_to_map_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            image = root / 'lite3.pgm'
            image.write_bytes(b'P5\n1 1\n255\n\xff')
            map_yaml = root / 'map.yaml'
            map_yaml.write_text(yaml.safe_dump({
                'image': '/old/repository/data/maps/lite3.pgm',
                'resolution': 0.05,
                'origin': [0.0, 0.0, 0.0],
            }), encoding='utf-8')

            loaded = TOOL.load_map(str(map_yaml))

        self.assertEqual(Path(loaded['image']), image)

    def test_verify_built_honors_requested_map(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            maps = {}
            for name, size in (('first', (20, 20)), ('second', (21, 21))):
                image = root / (name + '.pgm')
                with Image.new('L', size, 0) as rendered:
                    rendered.save(image)
                map_yaml = root / (name + '.yaml')
                map_yaml.write_text(yaml.safe_dump({
                    'image': image.name,
                    'resolution': 0.05,
                    'origin': [0.0, 0.0, 0.0],
                }), encoding='utf-8')
                maps[name] = str(map_yaml)
            source = root / 'regions.yaml'
            source.write_text(yaml.safe_dump({
                'frame_id': 'map',
                'regions': [],
            }), encoding='utf-8')
            output = root / 'generated'
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(TOOL.build(str(source), maps['first'], str(output)), 0)
                self.assertEqual(
                    TOOL.verify_built(str(source), str(output), maps['first']), 0
                )
                self.assertEqual(
                    TOOL.verify_built(str(source), str(output), maps['second']), 5
                )

    def test_selftest_positional_and_legacy_flag(self):
        with mock.patch.object(TOOL, 'selftest', return_value=17):
            self.assertEqual(TOOL.main(['selftest']), 17)
            self.assertEqual(TOOL.main(['--selftest']), 17)

    def test_full_selftest(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            rc = TOOL.selftest()
        self.assertEqual(rc, 0, output.getvalue())
        self.assertIn('PASSABILITY SELFTEST: FAIL=0', output.getvalue())


if __name__ == '__main__':
    unittest.main()
