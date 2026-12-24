import json
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
SOURCE = (HERE.parent / 'src/bt_console.cpp').read_text(encoding='utf-8')
TREE = (HERE.parent / 'trees/navigate_with_planner.xml').read_text(encoding='utf-8')
MANIFEST = json.loads((ROOT / 'navigation/platform/nav_platform/framework/fixtures/manifests'
                       / 'manifest_bt_console.json').read_text(encoding='utf-8'))
GRAPH = (ROOT / 'subprojects/simulation/ws/src/gazebo_sim/scenarios/two_floor_nav/graphs'
         / 'navigation_bt.yaml').read_text(encoding='utf-8')


class MissionRouteStartTests(unittest.TestCase):
    def test_mission_start_is_atomic_with_goal_not_a_sleep_race(self):
        request = SOURCE.split('class RequestPath', 1)[1].split('class FollowPath', 1)[0]
        self.assertIn('include_start = g_state.has_pose', request)
        self.assertIn('\\"start\\":{\\"x\\":', request)
        self.assertIn('\\\"seq\\\":', request)
        self.assertNotIn('WallDuration(0.02).sleep()', request)

    def test_single_goal_keeps_legacy_start_topic_but_sends_atomic_start_when_known(self):
        request = SOURCE.split('class RequestPath', 1)[1].split('class FollowPath', 1)[0]
        self.assertIn('if (refresh_start)', request)
        self.assertIn('refresh_start = g_state.current_policy.goals_total > 1', request)
        self.assertGreater(request.index('if (refresh_start)'),
                           request.index('include_start = g_state.has_pose'))

    def test_start_topic_is_declared_and_wired_consistently(self):
        outputs = MANIFEST['ports']['outputs']
        port = next(item for item in outputs if item['name'] == 'planner_start')
        self.assertEqual(port['topic'], '/nav/3d/global/start')
        self.assertIn('"planner_start_topic": "/nav/3d/global/start"', GRAPH)

    def test_tree_uses_independent_xy_and_z_arrival_tolerances(self):
        self.assertIn('distance="0.2" z_distance="0.02"', TREE)

    def test_status_exposes_persistent_terminal_failure_fields(self):
        self.assertIn('g_state.terminal_failure.record', SOURCE)
        for field in ('terminal_failure', 'terminal_failure_seq', 'terminal_failure_index'):
            self.assertIn('\\"' + field + '\\":', SOURCE)


if __name__ == '__main__':
    unittest.main()
