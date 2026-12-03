"""Exercise a real trajectory check with only the public distributions."""
import sys
import unittest
from unittest.mock import patch

from trajectory_validation.checker import check


class StandaloneTrajectoryCheck(unittest.TestCase):
    def test_checker_does_not_need_the_map_producer(self):
        support_map = {
            'schema_version': 3,
            'map_id': 'observed_cells',
            'map_version': 1,
            'frame': 'map',
            'kind': 'support_map',
            'resolution': .1,
            'origin': [0., 0., 0.],
            'extent': {'width': 10, 'height': 10},
            'cell_states': ['free', 'occupied', 'unknown'],
            'unknown_policy': 'unknown_not_traversable',
            'multiple_surfaces_per_xy': False,
            'source': {'uri': 'fixture://support', 'sha256': '0' * 64},
            'surfaces': [{
                'surface_id': 'ground',
                'z_reference': 0.,
                'thickness_m': .05,
                'representation': 'elevation_grid',
                'traversability': 'supported',
                'clearance_min_m': .05,
                'data_uri': 'fixture://ground',
                'footprint': {'min_x': 0., 'max_x': 1., 'min_y': 0., 'max_y': 1.},
                'cells': {'encoding': 'rle', 'runs': [[0, 0, 2]]},
                'edges': [],
            }],
        }
        with patch.dict(sys.modules, {'support_map': None}):
            accepted = check(support_map, [(.05, .05, 0., 0.), (.15, .05, 0., 1.)])
            unobserved = check(support_map, [(.25, .05, 0., 0.)])
        self.assertTrue(accepted['ok'], accepted)
        self.assertIn('E_TRAJ_UNSUPPORTED', {item[0] for item in unobserved['violations']})
