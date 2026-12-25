#!/usr/bin/env python3
"""CLI regression tests for the read-only multi-layer map query probes."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / 'navigation/platform/nav_platform/contracts/fixtures/map_ml_two_surfaces.json'
SAME_XY_PROBE = ROOT / 'scripts/verify/same_xy_query_probe.py'
MULTI_LAYER_PROBE = ROOT / 'scripts/verify/multi_layer_probe.py'


def run_probe(script, *args):
    return subprocess.run([sys.executable, str(script), *map(str, args)], cwd=ROOT,
                          capture_output=True, text=True, check=True)


class MapQueryProbeTest(unittest.TestCase):
    def test_same_xy_probe_reports_two_supported_layers(self):
        result = run_probe(SAME_XY_PROBE)
        payload = json.loads(result.stdout)
        self.assertEqual(payload['asset_kind'], 'contract_fixture')
        self.assertEqual(payload['clearance_profile'], [[0.0, 0.6], [0.6, None]])
        self.assertEqual(payload['exact_layer_query']['surface_id'], 'ground')
        self.assertEqual([row['diagnosis']['surface_id'] for row in payload['queries']],
                         ['ground', 'mezz'])

    def test_multi_layer_probe_accepts_fixture_and_explicit_query_heights(self):
        result = run_probe(MULTI_LAYER_PROBE, FIXTURE, '--x', 3, '--y', 2,
                           '--z', 0.05, '--z', 0.62)
        payload = json.loads(result.stdout)
        self.assertEqual(payload['surface_count'], 2)
        self.assertEqual(payload['clearance_profile'], [[0.0, 0.6], [0.6, None]])
        self.assertEqual([row['diagnosis']['surface_id'] for row in payload['queries']],
                         ['ground', 'mezz'])

    def test_both_probe_clis_write_json_output_file(self):
        with tempfile.TemporaryDirectory(prefix='map-query-probes-') as temp_dir:
            for index, script in enumerate((SAME_XY_PROBE, MULTI_LAYER_PROBE)):
                output_path = Path(temp_dir) / f'probe-{index}.json'
                args = () if script == SAME_XY_PROBE else (FIXTURE,)
                result = run_probe(script, *args, '--out', output_path)
                stdout_value = json.loads(result.stdout)
                file_value = json.loads(output_path.read_text(encoding='utf-8'))
                self.assertEqual(file_value, stdout_value)


if __name__ == '__main__':
    unittest.main()
