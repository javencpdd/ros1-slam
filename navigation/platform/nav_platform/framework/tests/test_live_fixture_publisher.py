#!/usr/bin/env python3
"""Publish-side snapshot/heartbeat split contract tests."""
import json
import sys
import unittest
from unittest.mock import patch
from pathlib import Path

_PKG_SRC = Path(__file__).resolve().parents[3] / 'src'
if _PKG_SRC.is_dir() and str(_PKG_SRC) not in sys.path:
    sys.path.insert(0, str(_PKG_SRC))
_BASE = Path(__file__).resolve().parent.parent
for _entry in ('', 'nodes'):
    sys.path.insert(0, str(_BASE / _entry) if _entry else str(_BASE))
ROOT = Path(__file__).resolve().parents[5]
for _path in (
        ROOT / 'navigation/algorithms/common/traversability',
        ROOT / 'navigation/algorithms/common/geometry',
        ROOT / 'navigation/maps/nav_maps',
        ROOT / 'navigation/robots/capability',
        ROOT / 'navigation/robots/capability/robots_capability',
        ROOT / 'navigation/interfaces'):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import app_runner_execute as runner  # noqa: E402
from navigation_traversability import live  # noqa: E402


class LiveFixturePublisherTests(unittest.TestCase):
    def _template(self):
        return {
            'observation_id': 'fixture-live', 'source': 'fixture',
            'frame': 'map', 'map_id': 'fixture_map', 'map_version': 1,
            'unknown_policy': 'keep_unknown',
            'validity': {'max_age_s': 4.0},
            'tf': {'source_frame': 'map', 'target_frame': 'map'},
            'cells': [
                {'surface_id': 'floor', 'ix': 0, 'iy': 0, 'covered': True,
                 'unknown': False, 'z_mean': 0.0, 'z_min': 0.0, 'z_max': 0.0,
                 'step_height_m': 0.0, 'slope_deg': 0.0, 'roughness_m': 0.0,
                 'overhead_clearance_m': 1.0, 'support_width_m': 1.0},
                {'surface_id': 'floor', 'ix': 1, 'iy': 0, 'covered': True,
                 'unknown': False, 'z_mean': 0.0, 'z_min': 0.0, 'z_max': 0.0,
                 'step_height_m': 0.0, 'slope_deg': 0.0, 'roughness_m': 0.0,
                 'overhead_clearance_m': 1.0, 'support_width_m': 1.0},
            ],
        }

    def test_fixed_gazebo_geometry_reuses_snapshot_and_advances_heartbeat(self):
        publisher = runner.LiveFixturePublisher(live, self._template(), 'fixed', static_geometry=True)
        first = publisher.next_messages(2.)
        with patch.object(live, 'geometry_digest', side_effect=AssertionError('unneeded digest')):
            second = publisher.next_messages(3.)
        self.assertIsNone(second['snapshot'])
        self.assertEqual(second['heartbeat']['snapshot_digest'], first['snapshot']['snapshot_digest'])
        self.assertEqual(second['heartbeat']['seq'], 2)
        self.assertEqual(second['heartbeat']['stamp'], 3.)

    def test_snapshot_only_on_first_or_geometry_change_heartbeat_is_light(self):
        template = self._template()
        publisher = runner.LiveFixturePublisher(
            live, template, 'gen-1', capability_version='cap-1')
        first = publisher.next_messages(10.0)
        self.assertIsNotNone(first['snapshot'])
        self.assertEqual(first['snapshot']['schema'], live.SNAPSHOT_SCHEMA)
        self.assertEqual(first['snapshot']['snapshot_version'], 1)
        self.assertEqual(first['snapshot']['capability_version'], 'cap-1')
        self.assertEqual(len(first['snapshot']['cells']), 2)
        self.assertEqual(first['heartbeat']['schema'], live.HEARTBEAT_SCHEMA)
        self.assertNotIn('cells', first['heartbeat'])
        self.assertEqual(first['heartbeat']['seq'], 1)
        self.assertEqual(first['heartbeat']['snapshot_digest'],
                         first['snapshot']['snapshot_digest'])
        self.assertLess(len(json.dumps(first['heartbeat'], separators=(',', ':'))),
                        len(json.dumps(first['snapshot'], separators=(',', ':'))))
        second = publisher.next_messages(11.0)
        self.assertIsNone(second['snapshot'])
        self.assertEqual(second['heartbeat']['seq'], 2)
        self.assertNotIn('cells', second['heartbeat'])
        template['cells'][0]['unknown'] = True
        third = publisher.next_messages(12.0)
        self.assertIsNotNone(third['snapshot'])
        self.assertEqual(third['snapshot']['snapshot_version'], 2)
        self.assertNotEqual(third['heartbeat']['snapshot_digest'],
                            first['heartbeat']['snapshot_digest'])
        self.assertEqual(third['heartbeat']['seq'], 3)
        self.assertNotIn('cells', third['heartbeat'])


if __name__ == '__main__':
    unittest.main()
