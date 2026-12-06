#!/usr/bin/env python3
"""Motion-tracking probe for the M2 lidar/LIO chain.

Records, on one timeline:
  * /rslidar_points frame identity (point count, sensor-frame centroid, coarse hash)
  * raw LIO /Odometry and Gazebo /sim/odom_gt poses
The comparison separates "scans do not follow the model" from "LIO does not
follow the scans": if the GT pose moves but the scan hash stays frozen, the
sensor side is at fault; if the hash changes but /Odometry does not, the LIO
estimator is at fault.

Install-only (rospy/sensor_msgs only).
"""
import argparse
import json
import math
import time

import rospy
from nav_msgs.msg import Odometry
from sensor_msgs.msg import Imu
from geometry_msgs.msg import Twist
from sensor_msgs.msg import PointCloud2
import sensor_msgs.point_cloud2 as pc2


def ros_stamp(msg):
    try:
        return round(msg.header.stamp.to_sec(), 6)
    except Exception:  # noqa: BLE001
        return None


def xyz(msg):
    p = msg.pose.pose.position
    return (round(p.x, 4), round(p.y, 4), round(p.z, 4))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seconds', type=float, default=45.0)
    ap.add_argument('--out', required=True)
    ap.add_argument('--max-points', type=int, default=6000)
    ap.add_argument('--odom-topic', default='/Odometry')
    args = ap.parse_args()
    rospy.init_node('m2_lio_motion_probe', anonymous=True)
    data = {'clouds': [], 'odom': [], 'gt': [], 'imu': [], 'cmd': []}

    def on_cloud(msg):
        count = 0
        sx = sy = sz = 0.0
        fwd = 0.0
        n_fwd = 0
        h = 1469598103934665603
        try:
            for i, (x, y, z, *_rest) in enumerate(
                    pc2.read_points(msg, field_names=('x', 'y', 'z'),
                                    skip_nans=True)):
                if i >= args.max_points:
                    break
                count += 1
                sx += x
                sy += y
                sz += z
                if x > 0.0 and abs(math.atan2(y, x)) < 0.1745:
                    fwd += math.sqrt(x * x + y * y + z * z)
                    n_fwd += 1
                h = ((h ^ (int(round(x * 100)) & 0xffffffff)) * 1099511628211) & 0xffffffffffffffff
                h = ((h ^ (int(round(y * 100)) & 0xffffffff)) * 1099511628211) & 0xffffffffffffffff
                h = ((h ^ (int(round(z * 100)) & 0xffffffff)) * 1099511628211) & 0xffffffffffffffff
        except Exception as error:  # noqa: BLE001
            data['clouds'].append({'t': time.monotonic(), 'error': repr(error)})
            return
        if count:
            data['clouds'].append({'t': time.monotonic(), 'stamp': ros_stamp(msg), 'n': count,
                                   'centroid': [round(sx / count, 4), round(sy / count, 4),
                                                round(sz / count, 4)],
                                   'fwd_mean': round(fwd / n_fwd, 4) if n_fwd else None,
                                   'n_fwd': n_fwd,
                                   'hash': h})

    rospy.Subscriber('/rslidar_points', PointCloud2, on_cloud, queue_size=3)
    rospy.Subscriber(args.odom_topic, Odometry,
                     lambda m: data['odom'].append({'t': time.monotonic(), 'stamp': ros_stamp(m), 'xyz': xyz(m)}),
                     queue_size=50)
    rospy.Subscriber('/sim/odom_gt', Odometry,
                     lambda m: data['gt'].append({'t': time.monotonic(), 'stamp': ros_stamp(m), 'xyz': xyz(m)}),
                     queue_size=50)
    def on_imu(m):
        a = m.linear_acceleration
        g = m.angular_velocity
        data['imu'].append({'t': time.monotonic(), 'stamp': ros_stamp(m),
                            'a': [round(a.x, 4), round(a.y, 4), round(a.z, 4)],
                            'w': [round(g.x, 4), round(g.y, 4), round(g.z, 4)]})
    rospy.Subscriber('/livox/imu', Imu, on_imu, queue_size=200)
    def on_cmd(m):
        data['cmd'].append({'t': time.monotonic(), 'ros': round(rospy.Time.now().to_sec(), 6),
                            'vx': round(m.linear.x, 4), 'wz': round(m.angular.z, 4)})
    rospy.Subscriber('/cmd_vel', Twist, on_cmd, queue_size=200)
    started = time.monotonic()
    while not rospy.is_shutdown() and time.monotonic() - started < args.seconds:
        time.sleep(.1)

    def travel(series):
        if len(series) < 2:
            return None
        total = sum(math.dist(series[i - 1]['xyz'][:2], series[i]['xyz'][:2])
                    for i in range(1, len(series)))
        return {'n': len(series), 'first': series[0]['xyz'], 'last': series[-1]['xyz'],
                'travel_xy_m': round(total, 4)}

    hashes = [c['hash'] for c in data['clouds'] if 'hash' in c]
    centroids = [c['centroid'] for c in data['clouds'] if 'centroid' in c]
    summary = {'schema': 'm2_lio_motion_probe/v1',
               'duration_s': round(time.monotonic() - started, 2),
               'gt': travel(data['gt']), 'odom': travel(data['odom']),
               'cloud_frames': len(hashes),
               'cloud_unique_hashes': len(set(hashes)),
               'cloud_counts': sorted({c['n'] for c in data['clouds'] if 'n' in c}),
               'cloud_centroid_first': centroids[0] if centroids else None,
               'cloud_centroid_last': centroids[-1] if centroids else None}
    cmds = data['cmd']
    if cmds:
        summary['cmd'] = {'n': len(cmds), 'first': cmds[0], 'last': cmds[-1],
                          'max_vx': max(abs(c['vx']) for c in cmds)}
    imu = data['imu']
    if imu:
        ax = [i['a'][0] for i in imu]; ay = [i['a'][1] for i in imu]; az = [i['a'][2] for i in imu]
        wx = [i['w'][0] for i in imu]; wy = [i['w'][1] for i in imu]; wz = [i['w'][2] for i in imu]
        summary['imu'] = {'n': len(imu),
                          'a_range': [[round(min(v), 4), round(max(v), 4)] for v in (ax, ay, az)],
                          'w_range': [[round(min(v), 4), round(max(v), 4)] for v in (wx, wy, wz)]}
    if len(centroids) > 1:
        summary['cloud_centroid_range'] = [round(max(c[i] for c in centroids)
                                                - min(c[i] for c in centroids), 4)
                                           for i in range(3)]
    with open(args.out, 'w', encoding='utf-8') as handle:
        json.dump({'summary': summary,
                   'clouds': data['clouds'], 'odom': data['odom'], 'gt': data['gt']},
                  handle, ensure_ascii=False)
        handle.write('\n')
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())