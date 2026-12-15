#!/usr/bin/env python3
"""Real ROS smoke: hdl nodelets fed by Gazebo m1 points/IMU, watch /odom."""
import sys as _sys
from pathlib import Path as _Path

_BASE = _Path(__file__).resolve().parent.parent
for _entry in ('', 'nodes', 'tools', 'smokes'):
    _sys.path.insert(0, str(_BASE / _entry) if _entry else str(_BASE))
import json
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
FRAMEWORK = HERE.parent
sys.path.insert(0, str(FRAMEWORK))
_PKG_SRC = Path(__file__).resolve().parents[2] / 'src'  # 源码树直跑；安装态由 dist-packages 提供
if _PKG_SRC.is_dir() and str(_PKG_SRC) not in sys.path:
    sys.path.insert(0, str(_PKG_SRC))
from nav_platform.assembly import config  # noqa: E402
from nav_platform.assembly import graph as graph_mod  # noqa: E402
from nav_platform.assembly import render  # noqa: E402
from nav_platform.runtime import runtime  # noqa: E402

OUT = Path('/tmp/r1018_smoke.json')
PORT = 11496
GAZEBO_PORT = 11497
os.environ.update(ROS_MASTER_URI='http://127.0.0.1:%d' % PORT,
                  GAZEBO_MASTER_URI='http://127.0.0.1:%d' % GAZEBO_PORT,
                  ROS_IP='127.0.0.1', ROS_HOME='/tmp/r1018_ros',
                  ROS_LOG_DIR='/tmp/r1018_logs', PYTHONDONTWRITEBYTECODE='1')
Path('/tmp/r1018_ros').mkdir(exist_ok=True)
Path('/tmp/r1018_logs').mkdir(exist_ok=True)


def start(argv, log):
    # ★2026-11-18：stream 原先没人 close —— 每 start 一次泄漏一个文件句柄。
    # 长跑/反复 start-stop 会一直涨（本项目 ulimit -n 1024，gz 类进程已用百余个）。
    # 挂到 Popen 对象上，由 stop() 统一关闭；进程对象生命周期与句柄一致。
    stream = open(log, 'ab')
    proc = subprocess.Popen(argv, stdout=stream, stderr=subprocess.STDOUT,
                            start_new_session=True, env=dict(os.environ))
    proc._log_stream = stream
    return proc


def stop(process):
    try:
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=5)
    finally:
        # 关闭 start() 里打开的日志流；即便 kill 路径抛异常也要关
        stream = getattr(process, '_log_stream', None)
        if stream is not None and not stream.closed:
            stream.close()


def main():
    catalog = config.load_components(FRAMEWORK / 'fixtures' / 'manifests')
    graph = config.load_graph(FRAMEWORK / 'fixtures' / 'graphs' / 'graph_hdl_group.yaml')
    pcd = os.environ.get('V8_HDL_PCD')
    if pcd:
        catalog['components']['nav.fw.hdl_nodelet_group']['launch']['plugins'][0][
            'params']['globalmap_pcd'] = pcd
    if os.environ.get('V8_HDL_USE_IMU') == '0':
        catalog['components']['nav.fw.hdl_nodelet_group']['launch']['plugins'][1][
            'params']['use_imu'] = False
    hdl_params = catalog['components']['nav.fw.hdl_nodelet_group']['launch']['plugins'][1][
        'params']
    for env_name, key, cast in (('V8_HDL_REG_METHOD', 'reg_method', str),
                                ('V8_HDL_SEARCH', 'ndt_neighbor_search_method', str),
                                ('V8_HDL_NDT_RES', 'ndt_resolution', float)):
        if os.environ.get(env_name):
            hdl_params[key] = cast(os.environ[env_name])
    plan = render.render_plan(graph, catalog, graph_mod.check(graph, catalog))
    result = {'startup_order': [item['id'] for item in plan['instances']],
              'hdl_params': {key: hdl_params[key] for key in
                             ('reg_method', 'ndt_neighbor_search_method',
                              'ndt_resolution', 'use_imu')}}
    master = start(['roscore', '-p', str(PORT)], '/tmp/r1018_master.log')
    gazebo = None
    assembly = None
    try:
        time.sleep(3)
        sim_launch = os.environ.get('V8_SIM_LAUNCH')
        if not sim_launch:
            raise SystemExit('V8_SIM_LAUNCH is required (simulation launch path)')
        gazebo = start(['roslaunch', sim_launch, 'gui:=false'], '/tmp/r1018_gazebo.log')
        import rospy
        from nav_msgs.msg import Odometry
        from sensor_msgs.msg import Imu, PointCloud2
        from nodelet.srv import NodeletList
        rospy.init_node('r1018_smoke', anonymous=True, disable_signals=True)
        cloud = rospy.wait_for_message('/rslidar_points', PointCloud2, timeout=90)
        imu = rospy.wait_for_message('/livox/imu', Imu, timeout=90)
        result['sensor'] = {'cloud_points': len(cloud.data),
                            'cloud_frame': cloud.header.frame_id,
                            'imu_frame': imu.header.frame_id}
        cloud_pub = rospy.Publisher('/velodyne_points', PointCloud2, queue_size=5)
        imu_pub = rospy.Publisher('/gpsimu_driver/imu_data', Imu, queue_size=20)
        leg_pub = rospy.Publisher('/leg_odom2', Odometry, queue_size=5)
        counts = {'cloud': 0, 'imu': 0}

        def on_cloud(message):
            counts['cloud'] += 1
            cloud_pub.publish(message)

        def on_imu(message):
            counts['imu'] += 1
            imu_pub.publish(message)

        def leg_loop():
            while not rospy.is_shutdown():
                message = Odometry()
                message.header.frame_id, message.header.stamp = 'map', rospy.Time.now()
                message.child_frame_id = 'base_link'
                message.pose.pose.orientation.w = 1.0
                leg_pub.publish(message)
                time.sleep(.05)
        threading.Thread(target=leg_loop, daemon=True).start()
        from geometry_msgs.msg import TransformStamped
        from tf2_ros import StaticTransformBroadcaster
        transform = TransformStamped()
        transform.header.frame_id = 'base_link'
        transform.child_frame_id = 'rslidar'
        transform.transform.rotation.w = 1.0
        broadcaster = StaticTransformBroadcaster()
        broadcaster.sendTransform(transform)
        rospy.Subscriber('/rslidar_points', PointCloud2, on_cloud, queue_size=5)
        rospy.Subscriber('/livox/imu', Imu, on_imu, queue_size=20)
        assembly = runtime.Assembly(plan, catalog, ready_timeout=30)
        assembly.start()
        result['started'] = assembly.started
        rospy.wait_for_service('/nav/hdl/hdl_manager/list', timeout=45)
        result['nodelets'] = sorted(
            rospy.ServiceProxy('/nav/hdl/hdl_manager/list', NodeletList)().nodelets)
        odom_messages = []
        rospy.Subscriber('/odom', Odometry,
                         lambda message: odom_messages.append(message), queue_size=20)
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline and not odom_messages:
            time.sleep(.2)
        window_s = float(os.environ.get('V8_HDL_ODOM_WINDOW', '0'))
        if odom_messages and window_s > 0:
            window_deadline = time.monotonic() + window_s
            while time.monotonic() < window_deadline:
                time.sleep(.1)
        result['counts'] = dict(counts)
        result['odom_frames'] = len(odom_messages)
        if odom_messages and window_s > 0:
            result['odom_rate_hz'] = round(len(odom_messages) / max(window_s, 1e-9), 2)
            result['leg_odom_heartbeat'] = True
        if odom_messages:
            message = odom_messages[-1]
            result['odom'] = {'frame_id': message.header.frame_id,
                              'child_frame_id': message.child_frame_id,
                              'position': [round(value, 4) for value in
                                           (message.pose.pose.position.x,
                                            message.pose.pose.position.y,
                                            message.pose.pose.position.z)]}
        runner = assembly.runners.get('hdl')
        result['manager_alive'] = bool(runner and runner.is_alive())
        result['manager_crashed'] = not result['manager_alive']
        assembly.stop()
        result['stopped'] = all(r.is_stopped() for r in assembly.runners.values())
        result['ok'] = (result['started'] and result['nodelets']
                        and result['counts']['cloud'] > 0
                        and result['counts']['imu'] > 0
                        and result['odom_frames'] > 0
                        and result['stopped'])
    finally:
        if assembly is not None and assembly.started:
            assembly.stop()
        if gazebo is not None:
            stop(gazebo)
        stop(master)
        OUT.write_text(json.dumps(result, ensure_ascii=False, indent=1) + '\n')
        print(json.dumps(result, ensure_ascii=False, indent=1))
        sys.exit(0 if result.get('ok') else 6)


if __name__ == '__main__':
    raise SystemExit(main())
