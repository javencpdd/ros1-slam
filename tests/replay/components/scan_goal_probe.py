"""Check delayed SCAN outputs at the installed P4 forwarding gate on a private ROS master."""
import json
import os
from pathlib import Path
import time

from isolated_ros import private_master, process, wait_for


def probe(prefix):
    import rospy
    from geometry_msgs.msg import PoseStamped, TwistStamped
    from rosgraph_msgs.msg import Clock
    from scan_planner.msg import BoundCommand
    from std_msgs.msg import Bool, String

    rospy.set_param('/use_sim_time', True)
    clock = rospy.Publisher('/clock', Clock, queue_size=1, latch=True)
    goals, speeds = [], []
    rospy.Subscriber('/p4/scan_goal', PoseStamped, lambda msg: goals.append(msg.header.stamp))
    rospy.Subscriber('/nav/local/cmd_vel_3d', TwistStamped, lambda msg: speeds.append(msg.twist.linear.x))
    channels = {'map': ('/nav_support_map', String), 'path': ('/nav/3d/global/path_task', String),
                'bt': ('/nav/bt/status', String), 'task': ('/probe/task', String),
                'loc': ('/probe/loc', Bool), 'cmd': ('/p4/bound_command', BoundCommand)}
    pubs = {k: rospy.Publisher(topic, typ, queue_size=4) for k, (topic, typ) in channels.items()}
    ids = dict(mission_id=1, path_revision=1, execution_generation=1)

    def advance(t):
        clock.publish(Clock(clock=rospy.Time(t)))
        time.sleep(.08)

    def send_target(index):
        count = len(speeds)
        pubs['loc'].publish(True)
        pubs['bt'].publish(json.dumps(dict(current_seq=1, leg_active=True)))
        pubs['task'].publish(json.dumps(dict(ids, reference_type='path', waypoint_index=index, x=index, y=0, z=0)))
        wait_for(lambda: len(goals) == index and len(speeds) == count + 1, 'missing goal or stop', gate)
        assert goals[-1] == rospy.Time(index) and speeds[-1] == 0.

    def command(goal_index, seconds, expected):
        msg = BoundCommand()
        msg.stamp = rospy.Time(seconds)
        msg.reference_stamp = goals[goal_index - 1]
        msg.twist.linear.x = .1
        count = len(speeds)
        pubs['cmd'].publish(msg)
        wait_for(lambda: len(speeds) > count, 'no response to command', gate)
        assert speeds[count:] == [expected], (speeds, expected)
        print('goal', goal_index, 'stamp', seconds, 'output', speeds[-1])

    with process([str(prefix / 'lib/scan_planner/scan_path_gate.py'), '_execution_domain:=simulation',
                  '_goal_task_topic:=/probe/task', '_localization_topic:=/probe/loc',
                  '_cancel_topic:=/probe/cancel']) as gate:
        advance(1)
        wait_for(lambda: clock.get_num_connections() and all(p.get_num_connections() for p in pubs.values()),
                 'gate subscriptions not ready', gate)
        advance(1)
        pubs['map'].publish(json.dumps(dict(map_id='probe', map_version=1)))
        pubs['path'].publish(json.dumps(dict(ids, poses=[[0, 0, 0], [1, 0, 0], [2, 0, 0]])))
        send_target(1)
        advance(2)
        command(1, 2, .1)
        send_target(2)
        advance(3)
        command(1, 3, 0.)  # Fresh time, wrong target.
        command(2, 3, .1)
        advance(4)
        command(2, 3, 0.)  # Correct target, stale velocity.


if __name__ == '__main__':
    with private_master():
        probe(Path(os.environ['NAV_INSTALL_PREFIX']).resolve())
