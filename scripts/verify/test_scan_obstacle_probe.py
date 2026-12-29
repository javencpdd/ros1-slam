"""Adversarial placement and response checks without ROS or Gazebo."""
import unittest
from unittest.mock import patch

import p4_judge

from obstacle_inmotion_probe import placement, response


class ObstacleTests(unittest.TestCase):
    def test_known_failures_survive_incomplete_evidence(self):
        failed = dict(guard='scan_local_bridge.swept_blocked', judgement=dict(verdict='FAIL'))
        for offline, online in [(failed, dict(verdict='INVALID')),
                                (None, dict(verdict='FAIL', penetrations=1, cleanup_error=True))]:
            with patch.object(p4_judge, 'load', side_effect=[offline, online]):
                self.assertEqual(p4_judge.judge_obstacle('')[0], 'FAIL')
        with patch.object(p4_judge, 'load', side_effect=[dict(verdict='PASS'), dict(verdict='PASS')]):
            self.assertEqual(p4_judge.judge_obstacle('')[0], 'INVALID')

    def test_sideways_motion_towards_negative_x(self):
        start, target = (.05, -.05), (-.85, -1.25)
        box = placement([start, target], start, target, 1.2, .55)
        self.assertAlmostEqual(box[0], -.67)
        self.assertAlmostEqual(box[1], -1.01)
        with self.assertRaises(ValueError):
            placement([start, (.7, .5)], start, target, 1.2, .55)
        with self.assertRaises(ValueError):
            placement([start, target], (-.8, -1.2), target, 1.2, .55)

    def test_forward_travel_and_missing_commands_do_not_count_as_avoidance(self):
        start, box = (0., 0.), (1., 0.)
        gt = [(0., 0., 0.), (1., .2, 0.)]
        for cmds in ([(0., .3), (1., .2)], [(0., 0.), (1., 0.)]):
            v = response(start, box, gt, cmds, .55)
            self.assertFalse(v['responded'])
            self.assertEqual(v['max_lateral_m'], 0.)
        self.assertTrue(response(start, box, gt, [(i/10., 0.) for i in range(8)], .55)['responded'])
        self.assertEqual(response(start, box, gt+[(2., .65, .2)], cmds, .55)['penetrations'], 1)
        self.assertTrue(response(start, box, gt+[(2., 1.1, .7)], cmds, .55)['responded'])


if __name__ == '__main__':
    unittest.main()
