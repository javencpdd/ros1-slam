"""Private ROS graph per probe, limited to estimation and planning, no controllers."""
from contextlib import contextmanager
import math
import os
from pathlib import Path
import signal
import socket
import subprocess
import time
import uuid
import xmlrpc.client

from cases import measure_path, points


def wait_for(predicate, reason, process, timeout=6):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if process.poll() is not None:
            raise RuntimeError('process exited %s: %s' % (process.returncode, reason))
        if predicate():
            return
        time.sleep(.03)
    raise TimeoutError(reason)


@contextmanager
def process(argv):
    proc = subprocess.Popen(argv, start_new_session=True)
    try:
        yield proc
    finally:
        for sig, timeout in [(signal.SIGINT, 2), (signal.SIGTERM, 1), (signal.SIGKILL, 1)]:
            try:
                os.killpg(proc.pid, sig)
                proc.wait(timeout=timeout)
            except ProcessLookupError:
                break
            except subprocess.TimeoutExpired:
                continue
            try:
                os.killpg(proc.pid, 0)
            except ProcessLookupError:
                break


@contextmanager
def private_master():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    uri = 'http://127.0.0.1:%d' % port
    os.environ.pop('ROS_HOSTNAME', None)
    os.environ.update(ROS_MASTER_URI=uri, ROS_IP='127.0.0.1', ROS_HOME=os.getcwd(),
                      ROS_LOG_DIR=os.getcwd(), OMP_NUM_THREADS='2', OPENBLAS_NUM_THREADS='1')
    with process(['rosmaster', '--core', '-p', str(port)]) as master:
        def own_master():
            try:
                return xmlrpc.client.ServerProxy(uri).getPid('/probe')[2] == master.pid
            except OSError:
                return False
        wait_for(own_master, 'private rosmaster not ready', master)
        import rospy
        rospy.init_node('component_probe', disable_signals=True)
        rospy.set_param('/run_id', str(uuid.uuid4()))
        try:
            yield
        finally:
            rospy.signal_shutdown('probe ended')


def cloud(raw, frame):
    from sensor_msgs.msg import PointCloud2, PointField
    msg = PointCloud2(width=len(raw) // 32, height=1, point_step=32, row_step=len(raw), data=raw)
    msg.header.frame_id = frame
    msg.fields = [PointField(name, offset, PointField.FLOAT32, 1)
                  for name, offset in zip(('x', 'y', 'z', 'intensity', 'time'), (0, 4, 8, 16, 20))]
    msg.fields.append(PointField('ring', 24, PointField.UINT16, 1))
    return msg


def estimator(prefix, package, meta, inputs, topic):
    import rospy
    import yaml
    params = meta['overrides']
    if meta['role'] == 'mapping':
        if params['liveness'] is not False or params['pcd_save'] is not False:
            raise ValueError('expected isolated mapping configuration')
        config = yaml.safe_load((prefix / meta['config']).read_text())
        if package == 'faster_lio_adapter':
            config['publish']['scan_publish_en'] = params['publish/scan_publish_en']
            config['path_save_en'] = params['path_save_en']
            # run_mapping_online writes this relative to ROS_HOME on SIGINT.
            (Path.cwd() / 'Log').mkdir()
        path = Path.cwd() / 'mapping.yaml'
        path.write_text(yaml.safe_dump(config))
        return ['roslaunch', '--wait', str(prefix / meta['entry']), 'config:=' + str(path),
                'liveness:=false', 'pcd_save:=false']
    if package == 'hdl_localization':
        if params['reg_method'] != 'NDT_OMP' or params['use_global_localization'] is not False:
            raise ValueError('expected isolated NDT')
        return ['rosrun', 'nodelet', 'nodelet', 'standalone', 'hdl_localization/HdlLocalizationNodelet',
                '__name:=hdl_probe', '_use_global_localization:=false',
                '_odom_child_frame_id:=' + params['odom_child_frame_id'],
                '_reg_method:=NDT_OMP']
    if package != 'mcl_3dl_adapter':
        raise ValueError('no estimator binding')
    config = yaml.safe_load((prefix / meta['config']).read_text())['mcl_3dl']
    config.update(params)
    rospy.set_param('/mcl_3dl', config)
    return [str(prefix / 'lib/mcl_3dl/mcl_3dl'), '__name:=mcl_3dl', 'cloud:=' + inputs['points'],
            'odom:=' + inputs['odom'], 'imu/data:=' + inputs['imu'], 'mapcloud:=' + inputs['prior'],
            'amcl_pose:=' + topic]


def read_trajectory(path, count):
    """Require an actual complete trajectory even when the process exits zero."""
    if not path.is_file():
        raise ValueError('missing Faster-LIO trajectory')
    lines = path.read_text().splitlines()
    if not lines or lines[0] != '#timestamp x y z q_x q_y q_z q_w':
        raise ValueError('invalid trajectory header')
    rows = [[float(value) for value in line.split()] for line in lines[1:]]
    if (len(rows) != count or count < 2
            or any(len(row) != 8 or not all(map(math.isfinite, row)) for row in rows)
            or any(a[0] >= b[0] for a, b in zip(rows, rows[1:]))):
        raise ValueError('invalid or incomplete Faster-LIO trajectory')
    return rows


def estimate(prefix, package, row, case, artifacts, *, measurement=None,
             prior_cloud=None, seed=None):
    import rospy
    from geometry_msgs.msg import PoseWithCovarianceStamped
    from nav_msgs.msg import Odometry
    from sensor_msgs.msg import Imu, PointCloud2
    meta = row['component']
    ports = row['manifest']['ports']
    inputs = {p['name']: p['topic'] for p in ports['inputs']}
    outputs = {p['name']: p['topic'] for p in ports['outputs']}
    mapping = meta['role'] == 'mapping'
    hdl = package == 'hdl_localization'
    lidar = rospy.Publisher(inputs['points'], PointCloud2, queue_size=5)
    imu = rospy.Publisher(inputs['imu'], Imu, queue_size=100)
    if not mapping:
        prior_pub = rospy.Publisher(inputs['prior'], PointCloud2, latch=True, queue_size=1)
        if not hdl:
            odom = rospy.Publisher(inputs['odom'], Odometry, queue_size=10)
    observations, scans, status = [], [], []
    topic = outputs['odometry' if mapping else meta['pose_output']]
    rospy.Subscriber(topic, Odometry if mapping or hdl else PoseWithCovarianceStamped, observations.append)
    if mapping:
        rospy.Subscriber(outputs['point_cloud2'], PointCloud2, lambda m: scans.append(m.width * m.height))
    if hdl:
        from hdl_localization.msg import ScanMatchingStatus
        rospy.Subscriber('/status', ScanMatchingStatus, status.append)
    frame = 'rslidar' if mapping else 'base_link'
    scan = cloud(measurement if measurement is not None else points(case), frame)
    accel = Imu()
    accel.header.frame_id = frame
    accel.orientation.w = 1.
    accel.linear_acceleration.z = case['acceleration'][2]
    prediction = Odometry(child_frame_id=frame)
    prediction.header.frame_id = 'odom'
    prediction.pose.pose.orientation.w = 1.
    with process(estimator(prefix, package, meta, inputs, topic)) as node:
        wait_for(lambda: lidar.get_num_connections() and imu.get_num_connections(),
                 'missing lidar/imu subscriber', node)
        if not mapping:
            # The stationary prediction is identity in odom. Neither estimator
            # receives a map transform or ground-truth localization.
            from geometry_msgs.msg import TransformStamped
            from tf2_ros import StaticTransformBroadcaster
            predictor = StaticTransformBroadcaster()
            tf = TransformStamped(child_frame_id=frame)
            tf.header.frame_id = 'odom'
            tf.header.stamp = rospy.Time.now()
            tf.transform.rotation.w = 1.
            predictor.sendTransform(tf)
            prior = cloud(prior_cloud if prior_cloud is not None else points(case, prior=True), 'map')
            prior.header.stamp = rospy.Time.now()
            wait_for(prior_pub.get_num_connections, 'missing prior subscriber', node)
            if not hdl:
                wait_for(odom.get_num_connections, 'missing prediction subscriber', node)
            prior_pub.publish(prior)
            if seed is not None:
                init = rospy.Publisher('/initialpose', PoseWithCovarianceStamped, queue_size=1)
                wait_for(init.get_num_connections, 'missing seed subscriber', node)
                msg = PoseWithCovarianceStamped()
                msg.header.frame_id, msg.header.stamp = 'map', rospy.Time.now()
                p = msg.pose.pose
                p.position.x, p.position.y, p.position.z, yaw = seed['pose']
                p.orientation.w, p.orientation.z = math.cos(yaw / 2), math.sin(yaw / 2)
                for i, v in enumerate(seed['variance']):
                    msg.pose.covariance[7 * i] = v
                init.publish(msg)
        time.sleep(.6)
        ratio = case['imu_hz'] // case['hz']
        start = time.monotonic()
        stamp = rospy.Time.now()
        for tick in range(case['frames'] * ratio):
            elapsed = tick / case['imu_hz']
            time.sleep(max(0., start + elapsed - time.monotonic()))
            accel.header.stamp = stamp + rospy.Duration.from_sec(elapsed)
            imu.publish(accel)
            if tick % ratio == 0:
                prediction.header.stamp = scan.header.stamp = accel.header.stamp
                if not mapping and not hdl:
                    odom.publish(prediction)
                lidar.publish(scan)
        time.sleep(.4)
        if node.poll() is not None:
            raise RuntimeError('estimator exited during replay')
    poses = [m.pose.pose.position for m in observations]
    stats = dict(frames=case['frames'], poses=len(poses))
    if not poses:
        return stats, 'no estimated pose'
    distances = [math.hypot(p.x, p.y, p.z) for p in poses]
    if not all(map(math.isfinite, distances)):
        return stats, 'nonfinite pose'
    stats['max_radius_m'] = round(max(distances), 6)
    if measurement is not None:
        p = observations[-1].pose.pose
        q = p.orientation
        artifacts['last_pose'] = [p.position.x, p.position.y, p.position.z, q.x, q.y, q.z, q.w]
    if seed is not None:
        p = observations[-1].pose.pose
        q = p.orientation
        stats['pose'] = [p.position.x, p.position.y, p.position.z,
                         math.atan2(2*(q.w*q.z+q.x*q.y), 1-2*(q.y*q.y+q.z*q.z))]
    if mapping:
        stats.update(registered_scans=len(scans), registered_points=sum(scans))
        if not sum(scans):
            return stats, 'no registered cloud'
        if package == 'faster_lio_adapter':
            try:
                rows = read_trajectory(Path('Log/traj.txt'), len(poses))
            except (OSError, ValueError) as exc:
                return stats, str(exc)
            artifacts['trajectory_t_xyz_xyzw'] = rows
            stats['archived_poses'] = len(rows)
    elif hdl:
        stats.update(converged=sum(s.has_converged for s in status), matches=len(status))
        if not status or not status[-1].has_converged or not status[-1].inlier_fraction > 0:
            return stats, 'no converged NDT alignment'
        stats['inlier_fraction'] = round(status[-1].inlier_fraction, 6)
    else:
        cov = observations[-1].pose.covariance
        if not all(math.isfinite(v) and v >= 0 for v in cov[::7]):
            return stats, 'invalid covariance'
        stats['variance_xy'] = round(cov[0] + cov[7], 6)
    return stats, None if len(poses) >= 2 else 'insufficient observations'


def scan_plan(prefix, meta, case):
    import rospy
    import numpy as np
    from geometry_msgs.msg import PoseStamped
    from nav_msgs.msg import Odometry, Path as Route
    from scan_planner.msg import Bspline
    from scipy.interpolate import BSpline
    from sensor_msgs import point_cloud2
    from sensor_msgs.msg import PointCloud2
    from std_msgs.msg import Header
    from xml.etree import ElementTree

    params = prefix / meta['config']
    if meta['overrides'] != dict(navi_mode=3, is_real_world=False, sensor_type='lidar', cloud_is_world=True):
        raise ValueError('expected simulated reference path input')
    launch = ElementTree.parse(params)
    nodes = launch.findall('.//node')
    if len(nodes) != 1 or nodes[0].get('type') != 'scan_planner_node' or launch.findall('.//include'):
        raise ValueError('expected single isolated planner')
    value = launch.find(".//param[@name='grid_map/body_height']").get('value')
    if value == '$(arg body_height)':
        value = launch.find("./arg[@name='body_height']").get('default')
    height = float(value)
    if not math.isfinite(height) or height <= 0.0:
        raise ValueError('invalid SCAN body height')
    args = ['roslaunch', '--wait', str(params), 'is_real_world:=false', 'navi_mode:=3',
            'sensor_type:=lidar', 'body_pose_topic:=/quad_0/body_pose', 'sensor_pose_topic:=/sensor',
            'cloud_topic:=/cloud', 'cloud_is_world:=true', 'depth_topic:=/unused',
            'cx:=321', 'cy:=243', 'fx:=387', 'fy:=387']
    body = rospy.Publisher('/quad_0/body_pose', Odometry, queue_size=5)
    sensor = rospy.Publisher('/sensor', Odometry, queue_size=5)
    lidar = rospy.Publisher('/cloud', PointCloud2, queue_size=5)
    route = rospy.Publisher('/initial_path', Route, queue_size=1)
    splines = []
    rospy.Subscriber('/planning/bspline', Bspline, splines.append)
    pose = Odometry(child_frame_id='base_link')
    pose.header.frame_id = 'map'
    pose.pose.pose.orientation.w = 1.
    pose.pose.pose.position.z = height
    path = Route(header=Header(frame_id='map'))
    for x, y, z in np.linspace(case['start'], case['goal'], 16):
        p = PoseStamped(header=path.header)
        p.pose.orientation.w = 1.
        p.pose.position.x, p.pose.position.y, p.pose.position.z = x, y, z
        path.poses.append(p)
    bounds = case['mapping']['surfaces'][0]['footprint']
    step = case['mapping']['resolution']
    floor = [(x, y, 0.) for x in np.arange(bounds['min_x'], bounds['max_x'], step)
             for y in np.arange(bounds['min_y'], bounds['max_y'], step)]
    scan = point_cloud2.create_cloud_xyz32(Header(frame_id='map'), floor)
    with process(args) as node:
        wait_for(lambda: all(pub.get_num_connections() for pub in (route, body, sensor, lidar)),
                 'missing SCAN subscriber', node)
        for tick in range(110):
            pose.header.stamp = path.header.stamp = scan.header.stamp = rospy.Time.now()
            body.publish(pose)
            sensor.publish(pose)
            if tick % 2 == 0:
                lidar.publish(scan)
            if tick == 35:
                route.publish(path)
            if splines:
                break
            time.sleep(.05)
        if not splines:
            raise ValueError('no SCAN spline')
    msg = splines[0]
    xyz = [(p.x, p.y, p.z - height) for p in msg.pos_pts]
    spline = BSpline(msg.knots, xyz, msg.order, extrapolate=False)
    samples = spline(np.linspace(msg.knots[msg.order], msg.knots[-1 - msg.order], 51))
    return dict(measure_path(samples, case['goal']), controls=len(xyz))
