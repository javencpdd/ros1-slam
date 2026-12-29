"""Exercise the installed SCAN bridge on a private master without a chassis or a simulator."""
import json
import os
from pathlib import Path
import time

from isolated_ros import private_master, process, wait_for


def probe(prefix):
    import rospy
    from geometry_msgs.msg import Point, PoseStamped, Twist, TwistStamped
    from nav_msgs.msg import Path as Reference
    from scan_planner.msg import BoundCommand, BoundSpline
    from sensor_msgs import point_cloud2
    from sensor_msgs.msg import PointCloud2
    from std_msgs.msg import Bool, String, Header

    messages = []
    stamps = []
    rospy.Subscriber('/initial_path', Reference, lambda m: stamps.append(m.header.stamp))
    goals = []
    rospy.Subscriber('/probe/command', TwistStamped, lambda m: messages.append(m.twist.linear.x))
    rospy.Subscriber('/scan_planner/goal', PoseStamped, lambda m: goals.append(m.pose.position.x))
    channels = {'path': ('/nav/3d/global/path_task', String), 'task': ('/nav/local/goal_task', String),
                'map': ('/nav_support_map', String), 'boxes': ('/nav/local/obstacles', String),
                'raw': ('/nav/local/goal', PoseStamped), 'cancel': ('/nav/local/cancel', String),
                'pose': ('/nav/local/pose', PoseStamped), 'loc': ('/nav/local/localization_ok', Bool),
                'cloud': ('/cloud_registered', PointCloud2), 'vel': ('/scan_local/bound_command', BoundCommand),
                'curve': ('/scan_local/bound_spline', BoundSpline)}
    pubs = {name: rospy.Publisher(topic, typ, queue_size=4) for name, (topic, typ) in channels.items()}
    command = BoundCommand()
    command.twist.linear.x = .1
    pose = PoseStamped()
    pose.header.frame_id = 'map'
    pose.pose.orientation.w = 1.
    cloud = point_cloud2.create_cloud_xyz32(Header(frame_id='map'), [(1., 0., 0.)])
    step = 0

    def pulse(omit=None):
        pose.header.stamp = cloud.header.stamp = command.stamp = rospy.Time.now()
        for name, value in [('loc', True), ('pose', pose), ('cloud', cloud), ('boxes', '[]'), ('vel', command)]:
            if name != omit:
                pubs[name].publish(value)
        time.sleep(.045)

    def task(seq):
        ids = dict(mission_id=seq, execution_generation=1, path_revision=1)
        pubs['task'].publish(json.dumps(dict(ids, reference_type='path', waypoint_index=1, x=1, y=0, z=0)))
        pubs['path'].publish(json.dumps(dict(ids, poses=[[0, 0, 0], [1, 0, 0]])))

    def bind(number):
        wait_for(lambda: len(stamps) >= number, 'no reference', node)
        curve = BoundSpline()
        curve.reference_stamp = stamps[-1]
        curve.curve.start_time = rospy.Time.now()
        curve.curve.traj_id = number
        curve.curve.order = 1
        curve.curve.pos_pts = [Point(), Point(1., 0., 0.)]
        curve.curve.knots = [0., 0., 60., 60.]
        command.trajectory_start = curve.curve.start_time
        command.reference_stamp = curve.reference_stamp
        command.traj_id = number
        pubs['curve'].publish(curve)
        return curve

    def check(label, expected, omit=None):
        nonlocal step
        count = len(messages)
        for _ in range(17):
            pulse(omit)
        if len(messages) < count+5 or any(abs(x-expected) > 1e-6 for x in messages[-4:]):
            raise RuntimeError('%s got %s instead of %s' % (label, messages[-4:], expected))
        step += 1
        print(step, label, messages[-1], flush=True)

    args = [str(prefix/'lib/scan_planner/scan_local_bridge.py'), '_execution_domain:=simulation',
            '_input_max_age_s:=0.35', '_local_cmd_topic:=/probe/command', '_local_twist_topic:=/probe/raw']
    with process(args) as node:
        wait_for(lambda: all(p.get_num_connections() for p in pubs.values()), 'bridge inputs', node, 15)
        pubs['map'].publish(json.dumps(dict(map_id='probe', map_version=1)))
        check('no task', 0.)
        task(1)
        check('no curve', 0.)
        old = bind(1)
        check('atomic waypoint received', .1)
        if goals != [1.]:
            raise RuntimeError('unexpected goals %s' % goals)
        for topic in ('cloud', 'boxes', 'pose'):
            check(topic+' stale', 0., topic)
            check(topic+' restored', .1)
        pubs['loc'].publish(False)
        time.sleep(.1)
        task(1)
        pubs['raw'].publish(pose)
        check('no resurrection on relocalization', 0.)
        task(2)
        pubs['curve'].publish(old)
        check('old curve after new task', 0.)
        bind(2)
        command.traj_id = 1
        check('wrong trajectory on current reference', 0.)
        command.traj_id = 2
        check('fresh mission', .1)
        pubs['cancel'].publish('cancel')
        time.sleep(.1)
        task(2)
        pubs['raw'].publish(pose)
        check('no resurrection after cancel', 0.)
        task(3)
        check('cancelled motion cannot bleed into new goal', 0.)
        bind(3)
        check('fresh mission after cancel', .1)
        pubs['map'].publish(json.dumps(dict(map_id='probe', map_version=2)))
        check('map version changed', 0.)
        task(3)
        check('old task on new map', 0.)
        task(4)
        check('wait for new curve on new map', 0.)
        bind(4)
        check('new mission and curve on new map', .1)
        pubs['map'].publish('{}')
        check('invalid map', 0.)
        pubs['map'].publish(json.dumps(dict(map_id='probe', map_version=2)))
        task(4)
        check('old task after map recovery', 0.)


if __name__ == '__main__':
    root = Path(os.environ['NAV_INSTALL_PREFIX']).resolve()
    with private_master():
        probe(root)
