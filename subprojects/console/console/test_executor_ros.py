#!/usr/bin/env python3
"""R4-03C integration: executor publishes identity, observes cancel ACK and zero cmd.

Runs against a throwaway roscore; no navigation stack is started. It proves the
console path carries task identity, associates a local cancel ACK, and records
the first zero /cmd_vel after the ACK as a separate observation (physical stop
remains the navigation stack's judgement).
"""
import json
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

import rospy
from geometry_msgs.msg import PoseStamped, Twist
from std_msgs.msg import String

HERE = Path(__file__).resolve().parent
EXECUTOR = HERE / 'task_executor.py'
MASTER_PORT = 11503


def free_master():
    return 'http://127.0.0.1:%d' % MASTER_PORT


class ExecutorRosTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.core = subprocess.Popen(['roscore', '-p', str(MASTER_PORT)],
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        cls.env = dict(os.environ, ROS_MASTER_URI=free_master(), ROS_IP='127.0.0.1')
        time.sleep(4)
        cls.tmp = tempfile.TemporaryDirectory()
        queue = Path(cls.tmp.name) / 'tasks.dir'
        queue.mkdir(parents=True)
        cls.task = {
            'task_id': 'task-testc', 'mission_id': 7, 'state': 'accepted',
            'request': {
                'type': 'goal3d', 'idempotency_key': 'key-testc', 'generation': 3,
                'map': {'id': 'v8_m1_hdl', 'version': 2},
                'start': {'x': 5.2, 'y': 2.45, 'z': 0.0, 'yaw': 0.0},
                'goal': {'x': 3.9, 'y': 2.45, 'z': 0.0, 'yaw': 0.0, 'surface_id': 'floor'},
            },
        }
        (queue / 'task-testc.json').write_text(json.dumps(cls.task))
        cls.proc = subprocess.Popen(
            ['python3', str(EXECUTOR), '--run-dir', cls.tmp.name,
             '--idle-timeout', '20'],
            env=cls.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        try:
            cls.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            cls.proc.kill()
        cls.core.terminate()
        cls.tmp.cleanup()

    def test_identity_ack_and_zero_cmd(self):
        os.environ['ROS_MASTER_URI'] = free_master()
        rospy.init_node('test_executor_ros', anonymous=True, disable_signals=True)
        got = {'goal': None, 'task': None}
        rospy.Subscriber('/nav/bt/goal', PoseStamped,
                         lambda m: got.__setitem__('goal', m), queue_size=5)
        rospy.Subscriber('/nav/bt/goal_task', String,
                         lambda m: got.__setitem__('task', json.loads(m.data)), queue_size=5)
        deadline = time.time() + 12
        while time.time() < deadline and (got['goal'] is None or got['task'] is None):
            time.sleep(0.2)
        self.assertIsNotNone(got['goal'], 'goal not published')
        self.assertIsNotNone(got['task'], 'goal_task identity not published')
        self.assertEqual(got['goal'].header.frame_id, 'map')
        self.assertAlmostEqual(got['goal'].pose.position.x, 3.9, places=3)
        self.assertEqual(got['task']['mission_id'], 7)
        self.assertEqual(got['task']['task_id'], 'task-testc')
        self.assertEqual(got['task']['execution_generation'], 3)
        self.assertEqual(got['task']['map_id'], 'v8_m1_hdl')

        queue = Path(self.tmp.name) / 'tasks.dir'
        (queue / 'task-testc.cancel').write_text('{}')
        ack = rospy.Publisher('/nav/local/cancel_ack', String, queue_size=5)
        cmd = rospy.Publisher('/cmd_vel', Twist, queue_size=10)
        time.sleep(1.0)
        ack.publish(String(data=json.dumps({'reason': 'E_LOCAL_CANCELLED'})))
        time.sleep(0.5)
        cmd.publish(Twist())
        time.sleep(2.0)

        results = Path(self.tmp.name) / 'tasks_result.jsonl'
        records = [json.loads(line) for line in results.read_text().splitlines()]
        actions = {r['action'] for r in records if r['task_id'] == 'task-testc'}
        self.assertIn('publish', actions)
        self.assertIn('cancelled_after_publish', actions)
        self.assertTrue(any(r['action'] == 'publish' and 'goal_task' in r['detail']
                            for r in records))
        self.assertIn('cancel_ack', actions)
        self.assertIn('cmd_zero', actions)
        self.assertTrue(any(r['action'] == 'cancel_ack' and
                            'E_LOCAL_CANCELLED' in r['detail'] for r in records))


if __name__ == '__main__':
    unittest.main(verbosity=2)
