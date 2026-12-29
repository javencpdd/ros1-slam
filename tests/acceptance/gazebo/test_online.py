"""Offline controls for the Gazebo projection, using the installed observer."""
import json
import queue
import time
import unittest
from unittest import mock

from targets.gazebo.operations.online import Run, TTL, axes


class CarrierTest(unittest.TestCase):
    def test_external_drive_does_not_write_model_state(self):
        from subprojects.simulation.ws.src.simulation.scripts import gazebo_carrier3d_node as carrier
        with mock.patch.object(carrier, 'rospy') as ros, mock.patch.object(carrier, 'TransformBroadcaster'):
            ros.get_param.side_effect = lambda name, default: False if name == '~spawn' else default
            ros.Time.now.return_value = carrier.PoseStamped().header.stamp
            ros.is_shutdown.side_effect = [False, True]
            carrier.main()
            ros.ServiceProxy.assert_not_called()
            ros.wait_for_service.assert_not_called()
            self.assertTrue(ros.Publisher.return_value.publish.called)


class ObservationTest(unittest.TestCase):
    def setUp(self):
        self.bt = dict(current_seq=4, path_state='ready', cancel_requested=False, leg_active=True,
                       outcome='', nodes=[dict(name='wait_arrival', status='RUNNING')])
        self.bt.update(task_session='current', task_mission='mission')
        identity = dict(goal_seq=4, mission_id='mission', session_id='current', execution_generation=1)
        ref = dict(revision=8, path_revision=8, route_id='active', identity=identity)
        self.route = dict(ref, validity=dict(valid_from=2., valid_until=9.))
        self.local = dict(mission_id=4, reason='track', stop=False, reference=ref)
        self.mux = dict(reason='track')

    def project(self, node='wait_arrival', lock=True, **changes):
        self.bt['nodes'][0]['name'] = node
        return axes(self.bt, dict(self.local, **changes), self.mux, {}, lock, self.route, 5000)

    def test_global_vs_local_and_unrelated_feedback(self):
        self.assertEqual(self.project('wait_path')['stage'], 'planning')
        self.assertEqual(self.project()['stage'], 'following')
        previous = self.project(mission_id=3)
        self.assertEqual(previous['stage'], 'waiting_local')
        self.assertIsNone(previous['path_version'])
        self.assertEqual(previous['local'], 'unknown')
        self.assertEqual(self.project()['path_version'], 8)
        self.mux['reason'] = 'hold'
        self.assertEqual(self.project()['stage'], 'waiting_local')
        self.assertEqual(self.project('wait_path', lock=False)['stage'], 'localization_lost')

    def test_same_sequence_foreign_session_or_replan_stays_unknown(self):
        ref = self.local['reference']
        valid = self.route
        for bad in (dict(route_id='previous'), dict(revision=9),
                    dict(identity=dict(ref['identity'], execution_generation=2)),
                    dict(validity=dict(valid_from=1., valid_until=5.))):
            self.route = dict(valid, **bad)
            out = self.project()
            self.assertEqual(out['stage'], 'waiting_local')
            self.assertIsNone(out['path_version'])
        self.route = valid
        self.assertEqual(self.project(reference=dict(ref, path_revision=7))['tracking'], 'unknown')
        for field in ('task_session', 'task_mission'):
            with mock.patch.dict(self.bt, {field: 'foreign'}):
                self.assertEqual(self.project()['local'], 'unknown')
        self.assertEqual(self.project('wait_path')['tracking'], 'unknown')

    def test_terminal_local_reason_does_not_hide_dwell_or_cancel(self):
        stopped = dict(latched=True, stop=True)
        self.assertEqual(self.project('dwell_at_goal', reason='E_LOCAL_ROUTE_COMPLETE',
                                      **stopped)['stage'], 'dwell')
        self.assertEqual(self.project(reason='E_LOCAL_COLLISION', **stopped)['stage'], 'blocked')
        self.assertEqual(self.project(reason='E_LOCAL_CANCELLED', **stopped)['stage'], 'stop_pending')
        self.assertEqual(self.project(reason='hold', stop=True,
                                      hold_branch='waiting_target_time')['stage'], 'waiting_target_time')
        self.assertEqual(self.project('recovery_on_failure')['stage'], 'replanning')

    def test_gap_and_stale_arrival_cannot_complete(self):
        run = Run.__new__(Run)
        run.packet = {'seq': 2}
        run.failure = ''
        run.messages = queue.SimpleQueue()
        run.record = lambda *args, **kwargs: None
        run.cancel_at = None
        packet = dict(seq=4, status=dict(event='done', current_seq=1, outcome_seq=1,
                      outcome='reached', leg_active=False, queue_depth=0), changes=[])
        run.messages.put(('bt', time.monotonic(), json.dumps(packet)))
        run.drain()
        self.assertEqual(run.failure, 'bt_stream_gap')
        self.assertFalse(run.arrival_confirmed())
        run.failure = ''
        self.assertTrue(run.arrival_confirmed())
        run.last -= TTL + 1
        self.assertFalse(run.arrival_confirmed())
