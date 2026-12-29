"""G1 tool exercise in a network-disabled x86 container, with an owned master."""
import argparse
from collections import Counter
import hashlib
import json
import math
import os
from pathlib import Path
import shlex
import signal
import socket
import subprocess
import sys
import time
from xmlrpc.client import ServerProxy

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from targets.gazebo.operations import tools
from targets.gazebo.maps.collections import localization_prior

WINDOW = 'T20261229-SCAN-mapping'
PORTS = (11657, 11658)


def idle():
    for port in PORTS:
        with socket.socket() as sock:
            if sock.connect_ex(('127.0.0.1', port)) == 0:
                return False
    return True


def wait(predicate, timeout):
    end = time.monotonic()+timeout
    while time.monotonic() < end:
        if predicate():
            return True
        time.sleep(.1)
    return False


def gate(out):
    if set(os.listdir('/sys/class/net')) != {'lo'} or not idle():
        raise RuntimeError('requires isolated container and unused loopback ports')
    receipt = (ROOT / 'scripts/verify/_window_receipt.tsv').read_text().splitlines()
    entries = [s.split('\t') for s in receipt if s.startswith(WINDOW+'\t')]
    if len(entries) != 1 or entries[0][2] != 'sim' or not (ROOT/entries[0][1]).is_dir():
        raise ValueError('missing registration')
    with (out/'preflight.log').open('x') as stream:
        subprocess.run(['bash', 'scripts/verify/nav_window_preflight.sh'], check=True,
                       cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT, timeout=120)
    if not idle():
        raise RuntimeError('ports occupied')
    os.environ.update(ROS_IP='127.0.0.1', ROS_MASTER_URI='http://127.0.0.1:11657',
                      GAZEBO_MASTER_URI='http://127.0.0.1:11658',
                      ROS_LOG_DIR=str(out/'roslogs'), ROS_HOME=str(out/'roshome'))


class Window:
    def __init__(self, out):
        self.out, self.processes, self.history = out, {}, {}
        self.counts, self.models = Counter(), set()
        self.track = []
        self.config = json.loads((ROOT/'apps/sim_console/stacks.json').read_bytes())
        self.stacks = {s['name']: s for s in self.config['stacks']}

    def spawn(self, name, argv):
        log = self.out / (name+'.log')
        with log.open('x') as stream:
            p = subprocess.Popen(argv, cwd=ROOT, start_new_session=True, stdout=stream,
                                 stderr=subprocess.STDOUT)
        self.processes[name] = p
        self.history[name] = dict(pid=p.pid, argv=list(map(str, argv)))
        return p

    def end(self, name):
        p = self.processes[name]
        for sig, delay in [(signal.SIGINT, 32), (signal.SIGTERM, 10), (signal.SIGKILL, 5)]:
            if p.poll() is None:
                try:
                    os.killpg(p.pid, sig)
                    p.wait(timeout=delay)
                except (ProcessLookupError, subprocess.TimeoutExpired):
                    continue
        self.history[name]['exit'] = p.poll()
        return p.poll() is not None

    def master(self):
        p = self.spawn('master', ['rosmaster', '--core', '-p', str(PORTS[0])])

        def owner():
            try:
                return ServerProxy(os.environ['ROS_MASTER_URI']).getPid('/owner')[2] == p.pid
            except OSError:
                return False

        if not wait(owner, 10):
            raise RuntimeError('master not owned')
        import rospy
        from gazebo_msgs.msg import ModelStates
        from nav_msgs.msg import Odometry
        from sensor_msgs.msg import PointCloud2, Imu
        rospy.init_node('g1_probe', disable_signals=True)

        def receive(msg, key):
            self.counts[key] += 1
            if key == '/gazebo/model_states':
                self.models.update(msg.name)
            elif hasattr(msg, 'pose'):
                pt = msg.pose.pose.position
                self.track.append([key, msg.header.stamp.to_sec(), pt.x, pt.y, pt.z])

        for key, kind in [('/gazebo/model_states', ModelStates), ('/sim/odom_gt', Odometry),
                          ('/Odometry', Odometry), ('/hdl_odom', Odometry),
                          ('/hdl_odom_gated', Odometry), ('/rslidar_points', PointCloud2),
                          ('/livox/imu', Imu)]:
            rospy.Subscriber(key, kind, receive, callback_args=key, queue_size=20)

    def start(self, stack, selected_world=None):
        name = stack['name']
        argv = shlex.split(stack['cmd'])
        if name == 'sim_m1':
            item = next(w for w in tools.MAPPING_WORLDS if w['id'] == selected_world)
            world = ROOT / item['path']
            argv.append('world:='+str(world))
            self.world_sha = hashlib.sha256(world.read_bytes()).hexdigest()
        elif name == 'mapping_save':
            argv[-1] = 'pcd_save_path:='+str(self.out/'map.pcd')
        elif name == 'bag_record':
            argv[3] = str(self.out/'observations')
        elif name == 'loc_sim_hdl':
            argv.append('map_name:='+localization_prior(ROOT, 'm1_world.world'))
        p = self.spawn(name, argv)
        required = {'sim_m1': ['/sim/odom_gt', '/rslidar_points', '/livox/imu'],
                    'mapping_save': ['/Odometry'], 'stairstudy': ['/gazebo/model_states'],
                    'loc_sim_hdl': ['/hdl_odom', '/hdl_odom_gated']}.get(name)
        if required:
            wait(lambda: p.poll() is not None or all(self.counts[t] > 4 for t in required), 45)
            if not all(self.counts[t] > 4 for t in required):
                return False, 'missing data '+str(required)
        return p.poll() is None, 'pid %d' % p.pid

    def stop(self, stack, cascade=False):
        return self.end(stack['name']), 'exit '+str(self.history[stack['name']]['exit'])

    def log(self, stack, n):
        return (self.out/(stack['name']+'.log')).read_text(errors='replace').splitlines()[-n:]

    def wait(self, _):
        # Simulated operator on the dedicated demo mux input. Never send a final command.
        import rospy
        from geometry_msgs.msg import Twist
        from apps.sim_console.teleop import APP_TOPIC
        pub = rospy.Publisher(APP_TOPIC, Twist, queue_size=1)
        if not wait(pub.get_num_connections, 5):
            raise RuntimeError('no demo mux')
        for speed, frames in [(.12, 28), (0., 12)]:
            msg = Twist()
            msg.linear.x = speed
            for _ in range(frames):
                pub.publish(msg)
                time.sleep(.1)
        pub.unregister()
        return True

    def run(self, request):
        gate(self.out)
        result = dict(window=WINDOW, request=request, ok=False)
        try:
            self.master()
            result.update(tools.execute_tool(request, self.stacks, self.start, self.stop,
                                             self.log, print, time.sleep, manual_event=self))
            if request['tool'].startswith('mapping'):
                from navigation.maps.geometry.pointcloud import read_cloud
                path = self.out/'map.pcd'
                cloud, sha, dropped = read_cloud(path)
                poses = [p[2:] for p in self.track if p[0] == '/sim/odom_gt']
                distance = max(math.dist(p, poses[0]) for p in poses)
                result.update(pcd_points=len(cloud), pcd_sha256=sha, dropped=dropped,
                              max_travel=distance, world_sha256=self.world_sha)
                if not len(cloud) or distance < .05:
                    raise RuntimeError('no mapping movement or points')
                if request['tool'] == 'mapping_auto' and not any(
                        'returned to start' in line for line in self.log(self.stacks['mapping_drive'], 120)):
                    raise RuntimeError('automatic drive incomplete')
            if request.get('record_bag'):
                import rosbag
                samples = 0
                for f in self.out.glob('*.bag'):
                    with rosbag.Bag(str(f)) as bag:
                        samples += bag.get_message_count()
                result['bag_messages'] = samples
                if not samples:
                    raise RuntimeError('empty bag')
        except Exception as error:
            result.update(ok=False, error=repr(error))
        finally:
            for name in reversed(self.processes):
                if self.processes[name].poll() is None:
                    self.end(name)
            result.update(processes=self.history, counts=self.counts, models=sorted(self.models),
                          released=wait(idle, 5))
            (self.out/'track.json').write_text(json.dumps(self.track))
            (self.out/'summary.json').write_text(json.dumps(result, indent=2, ensure_ascii=False))
        print('ok', result['ok'], result.get('error'), result['counts'], flush=True)
        return result['ok'] and result['released']


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('out', type=Path)
    parser.add_argument('tool', choices=tools.TOOL_SPECS)
    parser.add_argument('--world')
    parser.add_argument('--bag', action='store_true')
    args = parser.parse_args()
    req = dict(tool=args.tool, record_bag=args.bag, manual=args.tool == 'mapping_save')
    if args.world:
        req.update(world=args.world)
    args.out.mkdir(parents=True, exist_ok=False)
    sys.exit(0 if Window(args.out.resolve()).run(req) else 1)
