import sys
import unittest
from pathlib import Path

FRAMEWORK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRAMEWORK / 'nodes'))
from app_runner_execute import (FixtureInputHeartbeat, bt_mission_failure,
                                carrier_velocity_stopped, mission_goal_arrived)


class _Publisher:
    def __init__(self):
        self.values = []

    def publish(self, value):
        self.values.append(value)


class _Message:
    def __init__(self, data):
        self.data = data


class MissionCompletionTests(unittest.TestCase):
    def setUp(self):
        self.state = {'trajectory': {'reason': 'arrived'}, 'pose': (1., 2., 1.)}

    def test_single_goal_keeps_existing_arrival_semantics(self):
        self.assertTrue(mission_goal_arrived(self.state, 1, .1, .01))

    def test_first_arrival_does_not_finish_queued_mission(self):
        self.state['bt_status'] = {'goal_index': 1, 'goals_total': 4, 'outcome': 'reached', 'outcome_seq': 1, 'current_seq': 1, 'queue_depth': 3, 'leg_active': True}
        self.assertFalse(mission_goal_arrived(self.state, 4, .1, .01))

    def test_all_goals_and_final_bt_reached_event_required(self):
        self.state['bt_status'] = {'goal_index': 4, 'goals_total': 4, 'outcome': '', 'outcome_seq': 0, 'current_seq': 4, 'queue_depth': 0, 'leg_active': False}
        self.assertFalse(mission_goal_arrived(self.state, 4, .1, .01))
        self.state['bt_status'].update(outcome='reached', outcome_seq=4, current_seq=4)
        self.assertTrue(mission_goal_arrived(self.state, 4, .1, .01))

    def test_bad_or_out_of_tolerance_arrival_fails_closed(self):
        self.state['bt_status'] = {'goal_index': 4, 'goals_total': 4, 'outcome': 'reached', 'outcome_seq': 4, 'current_seq': 4, 'queue_depth': 0, 'leg_active': False}
        self.assertFalse(mission_goal_arrived(self.state, 4, None, .01))
        self.assertFalse(mission_goal_arrived(self.state, 4, .1, .03))

    def test_terminal_bt_failure_latch_survives_later_heartbeat(self):
        self.state['bt_failures'] = ['recovered_abort']
        self.state['bt_status'] = {'event': 'localization_ok'}
        self.assertEqual(bt_mission_failure(self.state),
                         'BT mission failed: recovered_abort')

    def test_recovered_skip_with_failed_outcome_aborts_immediately(self):
        self.state['bt_status'] = {'event': 'recovered_skip', 'outcome': 'failed'}
        self.assertEqual(bt_mission_failure(self.state),
                         'BT mission failed: recovered_skip')

    def test_persistent_bt_terminal_failure_bridges_goal_reset_race(self):
        self.state['bt_status'] = {
            'event': 'goal', 'outcome': '', 'terminal_failure': 'recovered_skip',
            'terminal_failure_seq': 2, 'terminal_failure_index': 2}
        self.assertEqual(bt_mission_failure(self.state),
                         'BT mission failed: recovered_skip')

    def test_persistent_failure_without_sequence_is_not_trusted(self):
        self.state['bt_status'] = {
            'event': 'goal', 'terminal_failure': 'recovered_skip',
            'terminal_failure_seq': 0}
        self.assertIsNone(bt_mission_failure(self.state))

    def test_transient_faults_are_left_to_recovery(self):
        for event in ('planner_fail', 'timeout', 'arrival_stalled'):
            self.state['bt_status'] = {'event': event, 'outcome': 'failed',
                                       'recovery_mode': 'retry'}
            self.assertIsNone(bt_mission_failure(self.state), event)

    def test_terminal_event_without_final_failed_outcome_does_not_abort(self):
        self.state['bt_status'] = {'event': 'recovered_skip', 'outcome': 'reached'}
        self.assertIsNone(bt_mission_failure(self.state))

    def test_direct_rejection_still_aborts(self):
        self.state['bt_status'] = {'event': 'task_reject', 'outcome': ''}
        self.assertEqual(bt_mission_failure(self.state),
                         'BT mission failed: task_reject')

    def test_nonfailure_bt_event_does_not_abort(self):
        self.state['bt_status'] = {'event': 'localization_ok'}
        self.assertIsNone(bt_mission_failure(self.state))

    def test_declared_goal_tolerance_is_used(self):
        self.assertTrue(mission_goal_arrived(
            self.state, 1, .24, .01, position_tolerance_m=.25))
        self.assertFalse(mission_goal_arrived(
            self.state, 1, .24, .01, position_tolerance_m=.20))


class FixtureInputHeartbeatTests(unittest.TestCase):
    def test_fixture_inputs_continue_independently_until_stopped(self):
        obstacles, hold = _Publisher(), _Publisher()
        heartbeat = FixtureInputHeartbeat(obstacles, hold, _Message, _Message,
                                          period_s=.01)
        heartbeat.start()
        heartbeat.stop_event.wait(.06)
        heartbeat.stop()
        self.assertGreaterEqual(len(obstacles.values), 3)
        self.assertEqual(len(obstacles.values), len(hold.values))
        self.assertTrue(all(value.data == '[]' for value in obstacles.values))
        self.assertTrue(all(value.data is False for value in hold.values))
        self.assertFalse(heartbeat.thread.is_alive())

    def test_carrier_velocity_stop_requires_all_three_finite_components(self):
        self.assertTrue(carrier_velocity_stopped({'velocity': [0., .04, -.02]}))
        self.assertFalse(carrier_velocity_stopped({'velocity': [0., .4, 0.]}))
        self.assertFalse(carrier_velocity_stopped({'velocity': [0., float('nan'), 0.]}))
        self.assertFalse(carrier_velocity_stopped({'velocity': [0., 0.]}))
        self.assertFalse(carrier_velocity_stopped(None))

    def test_nonpositive_fixture_heartbeat_period_is_rejected(self):
        with self.assertRaises(ValueError):
            FixtureInputHeartbeat(_Publisher(), _Publisher(), _Message, _Message,
                                  period_s=0)


if __name__ == '__main__':
    unittest.main()
