"""The HDL gate must not revive an old mission or forward an unrelated waypoint."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from scan_path_gate import Match


class PathGateTests(unittest.TestCase):
    def setUp(self):
        ids = dict(mission_id=1, path_revision=3, execution_generation=2)
        self.path = dict(ids, poses=[[0, 0, 0], [1, 0, 0], [1, 2, 0]])
        self.task = dict(ids, reference_type='path', waypoint_index=1, x=1, y=0, z=0)
        self.bt = dict(current_seq=1, leg_active=True, outcome='')

    def ready(self, gate, seq=1):
        gate.receive('loc', True, 0.)
        gate.receive('bt', dict(self.bt, current_seq=seq), 0.)
        gate.receive('task', dict(self.task, mission_id=seq), 0.)
        self.assertIsNone(gate.current(.1))
        gate.receive('path', dict(self.path, mission_id=seq), 0.)

    def test_identity_and_freshness(self):
        gate = Match()
        self.ready(gate)
        self.assertEqual(gate.current(.1), ((1, 3, 2, 1), (1, 0, 0)))
        self.assertIsNone(gate.current(1.1))
        gate.receive('path', dict(self.path, path_revision=4), .2)
        self.assertIsNone(gate.current(.3))
        gate.receive('task', dict(self.task, path_revision=4, x=7), .3)
        self.assertIsNone(gate.current(.3))
        for key in ('mission_id', 'path_revision', 'execution_generation'):
            invalid = self.path.copy()
            del invalid[key]
            with self.assertRaises(ValueError):
                gate.receive('path', invalid, .4)

    def test_in_flight_new_goal_cannot_accept_recent_command_from_old_goal(self):
        gate = Match()
        self.ready(gate)
        old = gate.current(.1)
        gate.sent, gate.sent_at = old[0], 10.
        self.assertTrue(gate.allows_command(old, 10., 10.01))
        gate.receive('task', dict(self.task, waypoint_index=2, y=2), .2)
        current = gate.current(.2)
        gate.sent, gate.sent_at = current[0], 11.
        self.assertFalse(gate.allows_command(current, 10., 11.01))
        self.assertFalse(gate.allows_command(old, 11., 11.01))
        self.assertTrue(gate.allows_command(current, 11., 11.01))
        gate.revoke()
        self.assertFalse(gate.allows_command(current, 11., 11.02))

    def test_map_change_revokes_p4_sequence(self):
        gate = Match(require_map=True)
        self.ready(gate)
        self.assertIsNone(gate.current(.1))
        gate.receive('map', dict(map_id='a', map_version=1), .1)
        self.assertTrue(gate.current(.1))
        gate.receive('map', dict(map_id='a', map_version=2), .2)
        self.ready(gate)
        self.assertIsNone(gate.current(.3))
        self.ready(gate, 2)
        self.assertEqual(gate.current(.3)[0][0], 2)

    def test_out_of_order_waypoints(self):
        gate = Match()
        self.ready(gate)
        gate.receive('task', dict(self.task, waypoint_index=2, y=2), .2)
        gate.receive('task', self.task, .3)
        self.assertEqual(gate.current(.3)[1], (1, 2, 0))

    def test_revocation_requires_new_mission(self):
        for kind, value in (('cancel', 'cancel'), ('bt', dict(self.bt, outcome='failed')),
                            ('loc', False), ('path', dict(self.path, invalidated=True))):
            gate = Match()
            self.ready(gate)
            gate.receive(kind, value, .1)
            self.ready(gate)
            self.assertIsNone(gate.current(.2))
            self.ready(gate, 2)
            self.assertEqual(gate.current(.3)[0][0], 2)

    def test_atomic_path_without_bt_matches_and_revokes(self):
        gate = Match(require_bt=False)
        gate.receive('loc', True, .1)
        gate.receive('path', self.path, .1)
        gate.receive('task', self.task, .1)
        self.assertEqual(gate.current(.2)[1], (1, 0, 0))
        gate.receive('path', dict(self.path, poses=[[0, 0, float('nan')], [1, 0, 0]]), .3)
        self.assertIsNone(gate.current(.4))
        gate.receive('cancel', {}, .5)
        gate.receive('path', self.path, .6)
        gate.receive('task', self.task, .6)
        self.assertIsNone(gate.current(.7))


if __name__ == '__main__':
    unittest.main()
