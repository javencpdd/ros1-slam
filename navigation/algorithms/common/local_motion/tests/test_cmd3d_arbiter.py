#!/usr/bin/env python3
"""Pure tests for the 3D command arbiter (R3-06D 迁入 local_motion)."""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(HERE))
import cmd3d_mux_node as mux  # noqa: E402


class CommandArbiterTests(unittest.TestCase):
    def test_fresh_map_command_is_tracked(self):
        values, reason = mux.arbitrate([.2, -.1, .05], 'map', 10., False, 10.1)
        self.assertEqual(reason, 'track')
        self.assertEqual(values, (.2, -.1, .05, 0.))

    def test_stale_hold_and_bad_frame_zero(self):
        self.assertEqual(mux.arbitrate([.2, 0., 0.], 'map', 9., False, 10.)[1],
                         'E_CMD3D_STALE')
        self.assertEqual(mux.arbitrate([.2, 0., 0.], 'map', 10., True, 10.1)[1], 'hold')
        self.assertEqual(mux.arbitrate([.2, 0., 0.], 'base_link', 10., False, 10.1)[1],
                         'E_CMD3D_FRAME')

    def test_nonfinite_and_bool_are_rejected(self):
        self.assertEqual(mux.arbitrate([float('inf'), 0., 0.], 'map', 10., False, 10.1)[1],
                         'E_CMD3D_INVALID')
        self.assertEqual(mux.arbitrate([True, 0., 0.], 'map', 10., False, 10.1)[1],
                         'E_CMD3D_INVALID')
        self.assertEqual(mux.arbitrate(None, 'map', 10., False, 10.1)[1],
                         'E_CMD3D_INVALID')


if __name__ == '__main__':
    unittest.main()
