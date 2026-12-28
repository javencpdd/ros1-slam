"""Patrol dispatch, generated inputs, independent receipts and fail-closed cases."""
import copy
from contextlib import contextmanager
import shutil
import json
import tempfile
import unittest
from pathlib import Path

import live_telemetry
import patrol
import scenarios
import test_tasks

ROOT = Path(__file__).resolve().parents[3]
RUN = 'run-20261227-000000-abc123'


def request():
    return {
        'flow': 'free', 'test_type': 'navigation', 'scene': 'two_floor_open',
        'idempotency_key': 'patrol-test-key', 'initial_pose': [-5.1, 1.1, 1.1, 0],
        'patrol': {'laps': 2, 'waypoints': [
            {'pose': [-7.1, 1.1, 1.1, 0], 'dwell_s': 1},
            {'pose': [-5.1, 1.1, 1.1, 0], 'dwell_s': 2}]},
    }


def prepared(body):
    return test_tasks.prepare_dispatch(body, ROOT)['scenario_request']


@contextmanager
def private_world():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        scene = patrol.world.SCENE
        shutil.copytree(ROOT / scene, root / scene)
        folder = root / 'data/gazebo/runs' / RUN
        folder.mkdir(parents=True)
        yield root, folder


class PatrolTests(unittest.TestCase):
    def test_reject_mixed_fields_bad_loops_and_non_navigation(self):
        for change in [{'goal_pose': None}, {'test_type': 'mapping'}, {'visualize': False},
                       {'flow': 'fixed', 'task_id': 'two_floor_upstairs'},
                       {'patrol': None}, {'initial_pose': [True, 1, 2, 3]}]:
            with self.subTest(change=change), self.assertRaises(test_tasks.TaskError):
                prepared(dict(request(), **change))
        for count in (False, 0, 1.2, '2', -1, 9):
            body = request()
            body['patrol']['laps'] = count
            with self.subTest(laps=count), self.assertRaises(test_tasks.TaskError):
                prepared(body)
        body = request()
        body['patrol']['laps'] = 8
        self.assertEqual(prepared(body)['patrol']['laps'], 8)
        body['patrol']['waypoints'].pop()
        with self.assertRaises(test_tasks.TaskError):
            prepared(body)

    def test_bad_waypoint_rejects_entire_mission(self):
        for bad in ({'pose': [0, 1, 2]}, {'pose': [0, 0, float('nan'), 0]},
                    {'pose': [0, True, 0, 0]}, {'dwell_s': False}, {'dwell_s': 0},
                    {'dwell_s': 30.01}, {'dwell_s': 1.0001}, {'app': '/tmp/untrusted'}):
            body = request()
            body['patrol']['waypoints'][-1].update(bad)
            with self.subTest(bad=bad), self.assertRaises(test_tasks.TaskError):
                prepared(body)

    def test_normalize_before_command_and_bind_view(self):
        req = prepared(request())
        out = scenarios.validate_request(req, root=ROOT)
        self.assertEqual(out['timeout_s'], 426)
        plan = scenarios.build_dispatch(out, root=ROOT, data_dir=ROOT / 'data/gazebo', run_id=RUN)
        self.assertIn('--app-path /opt/ros1-slam/data/gazebo/runs/' + RUN, plan['preview'])
        self.assertNotIn('--initial-pose', plan['preview'])
        self.assertNotIn('--goal-pose', plan['preview'])
        self.assertIn('--traversability-view', plan['preview'])
        self.assertTrue(plan['live'])
        for override in ({'task_kind': 'fixed'}, {'window_id': 'invalid'}, {'traversability_view': None},
                         {'goal_pose': [1, 2, 3, 4]}, {'mode': 'plan'}, {'patrol': {}}):
            with self.assertRaises(scenarios.ScenarioError):
                scenarios.validate_request(dict(req, **override), root=ROOT)

    def test_reject_redirect_before_dispatch_and_before_input_write(self):
        req = scenarios.validate_request(prepared(request()), root=ROOT)
        for link in ('gazebo', 'gazebo/runs', 'gazebo/tasks', 'gazebo/runs/' + RUN):
            with self.subTest(link=link), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                field = root / 'data/lite3'
                field.mkdir(parents=True)
                redirect = root / 'data' / link
                redirect.parent.mkdir(parents=True, exist_ok=True)
                redirect.symlink_to(field)
                with self.assertRaisesRegex(scenarios.ScenarioError, 'linked'):
                    scenarios.build_dispatch(req, root=root, data_dir=root / 'data/gazebo', run_id=RUN)
                self.assertEqual(list(field.iterdir()), [])
        with private_world() as (root, folder):
            field = root / 'data/lite3/runs' / RUN
            field.mkdir(parents=True)
            with self.assertRaises(ValueError):
                patrol.prepare_inputs(root, field, RUN, req)
            self.assertEqual(list(field.iterdir()), [])
            with self.assertRaises(scenarios.ScenarioError):
                scenarios.build_dispatch(req, root=root, data_dir=root / 'data/lite3', run_id=RUN)

    def test_private_graph_uses_bt_identity_and_preserves_order(self):
        req = scenarios.validate_request(prepared(request()), root=ROOT)
        before = copy.deepcopy(req)
        with private_world() as (root, folder):
            mission, app = patrol.prepare_inputs(root, folder, RUN, req)
            task = json.loads((root / mission).read_text())
            graph_path = json.loads((root / app).read_text())['graph']
            graph = json.loads((root / graph_path).read_text())
            bt = next(n for n in graph['instances'] if n['id'] == 'bt')['params']
            self.assertEqual(task['robot_id'], req['patrol_robot_id'])
            self.assertEqual(task['robot_id'], bt['robot_id'])
            self.assertTrue(bt['stop_on_terminal_failure'])
            self.assertEqual(bt['queue_max'], 16)
            self.assertEqual(task['goal'], task['goals'][0])
            self.assertEqual([g['dwell_s'] for g in task['goals']], [1, 2, 1, 2])
            self.assertEqual([g['xyz'][0] for g in task['goals']], [-7.1, -5.1] * 2)
            self.assertTrue(all(g['surface_hint'] == 'upper_floor' for g in task['goals']))
            with self.assertRaises(FileExistsError):
                patrol.prepare_inputs(root, folder, RUN, req)
        self.assertEqual(req, before)

    def test_outside_height_obstacle_and_lap_boundary(self):
        req = prepared(request())
        for pose in [[15, 0, 0, 0], [-7.1, 1, 4, 0], [-5.7, -3, 1.1, 0],
                     req['patrol']['waypoints'][0]['pose']]:
            req['patrol']['waypoints'][1]['pose'] = pose
            with private_world() as (root, folder):
                with self.assertRaises(ValueError):
                    patrol.prepare_inputs(root, folder, RUN, req)
                self.assertFalse(list(Path(folder).iterdir()))
        req = prepared(request())
        req['patrol']['waypoints'].append(req['patrol']['waypoints'][0])
        with private_world() as (root, folder):
            with self.assertRaisesRegex(ValueError, '第 4 个目标'):
                patrol.prepare_inputs(root, folder, RUN, req)

    def test_progress_ignores_stale_outcome_and_resets_session(self):
        bt = dict(task_session='a', goal_index=1, goals_total=4, outcome='reached',
                  current_seq=1, outcome_seq=1)
        p = live_telemetry.mission_progress(None, json.dumps(bt))
        self.assertEqual(p['reached_indices'], [1])
        self.assertEqual(live_telemetry.mission_progress(p, json.dumps(bt)), p)
        bt.update(goal_index=2, current_seq=2)
        self.assertEqual(live_telemetry.mission_progress(p, json.dumps(bt)), p)
        bt.update(outcome_seq=2)
        self.assertEqual(live_telemetry.mission_progress(p, json.dumps(bt))['reached_indices'], [1, 2])
        bt.update(task_session='b', outcome='')
        self.assertEqual(live_telemetry.mission_progress(p, json.dumps(bt))['reached_indices'], [])

    def test_success_requires_ordered_receipts_and_cancel_keeps_partial(self):
        def progress(order):
            return {'mission_progress': {'total': 4, 'reached_indices': order}}
        with tempfile.TemporaryDirectory() as tmp:
            result = Path(tmp) / 'result.app.json'
            state = dict(status='cancelled', patrol=request()['patrol'])
            patrol.finish(state, result, progress([1]))
            self.assertEqual(state['mission_progress']['reached_indices'], [1])
            self.assertEqual(state['status'], 'cancelled')
            for order, expected in [([1, 2, 4], 'failed'), ([1, 2, 2, 4], 'failed'),
                                    ([1, 3, 2, 4], 'failed'), ([1, 2, 3, 4], 'done')]:
                state = dict(status='done', patrol=request()['patrol'])
                result.write_text(json.dumps(dict(ok=True, **progress(order))))
                patrol.finish(state, result, None)
                self.assertEqual(state['status'], expected)
