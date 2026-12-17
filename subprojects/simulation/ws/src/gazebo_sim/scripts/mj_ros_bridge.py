#!/usr/bin/env python3
"""ROS1 topic bridge for a MuJoCo Lite3 rollout.

One process owns the model, advances physics in real time and exposes the
standard ROS1 surface the navigation stack already consumes:

  subscribe  /cmd_vel                     geometry_msgs/Twist
  publish    /odom                        nav_msgs/Odometry (world frame)
  publish    /sim/odom_gt                 same pose, for GT-style evaluators
  publish    /joint_states                sensor_msgs/JointState (12 joints)
  publish    /imu                         sensor_msgs/Imu
  publish    /scan                        sensor_msgs/LaserScan (360 rays)
  publish    /clock                       rosgraph_msgs/Clock (sim time)
  publish    TF odom -> base_link

The policy is the same ONNX used by mj_step_baseline. This bridges topics; it
does not claim contact dynamics fidelity for navigation acceptance.
"""
import argparse
import time

import numpy as np
import mj_bridge_core as core


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--xml', required=True)
    parser.add_argument('--policy', required=True)
    parser.add_argument('--cmd-topic', default='/cmd_vel')
    parser.add_argument('--odom-topic', default='/odom')
    parser.add_argument('--gt-topic', default='/sim/odom_gt')
    parser.add_argument('--imu-topic', default='/imu')
    parser.add_argument('--scan-topic', default='/scan')
    parser.add_argument('--scan-rate', type=float, default=10.0)
    parser.add_argument('--scan-rays', type=int, default=360)
    parser.add_argument('--scan-range', type=float, default=8.0)
    parser.add_argument('--scan-tilt-deg', type=float, default=0.0)
    parser.add_argument('--scan-fov-deg', type=float, default=360.0)
    parser.add_argument('--odom-frame', default='odom')
    parser.add_argument('--base-frame', default='base_link')
    parser.add_argument('--initial-z', type=float, default=0.35)
    parser.add_argument('--realtime-factor', type=float, default=1.0)
    parser.add_argument('--cmd-timeout', type=float, default=0.5)
    parser.add_argument('--max-seconds', type=float, default=0.0,
                        help='0 = run until shutdown')
    parser.add_argument('--viewer', action='store_true',
                        help='open the passive MuJoCo viewer (needs a display)')
    args = parser.parse_args()
    core.validate_args(args)

    import mujoco
    import onnxruntime as ort
    import rospy
    from geometry_msgs.msg import Twist, TransformStamped
    from nav_msgs.msg import Odometry
    from rosgraph_msgs.msg import Clock
    from sensor_msgs.msg import Imu, JointState, LaserScan
    from tf2_ros import TransformBroadcaster

    rospy.init_node('mj_ros_bridge', anonymous=False, disable_signals=True)
    model, data = core.load_simulation(mujoco, args.xml, args.initial_z)
    viewer = None
    if args.viewer:
        import mujoco.viewer
        viewer = mujoco.viewer.launch_passive(model, data)

    session, inp = core.load_policy(ort, args.policy)
    rollout = core.Rollout(mujoco, model, data, session, inp)
    last_action = np.zeros(12)

    command = np.zeros(3)
    command_time = 0.0
    acceleration = np.zeros(3)
    previous_velocity = None
    previous_time = None

    def on_cmd(message):
        nonlocal command, command_time
        command = np.array([message.linear.x, message.linear.y, message.angular.z])
        command_time = time.monotonic()

    rospy.Subscriber(args.cmd_topic, Twist, on_cmd, queue_size=10)
    odom_pub = rospy.Publisher(args.odom_topic, Odometry, queue_size=20)
    gt_pub = rospy.Publisher(args.gt_topic, Odometry, queue_size=20)
    joint_pub = rospy.Publisher('/joint_states', JointState, queue_size=20)
    imu_pub = rospy.Publisher(args.imu_topic, Imu, queue_size=20)
    scan_pub = rospy.Publisher(args.scan_topic, LaserScan, queue_size=5)
    clock_pub = rospy.Publisher('/clock', Clock, queue_size=20)
    broadcaster = TransformBroadcaster()

    scan_every = max(1, int(round(1.0 / (args.scan_rate * 0.02))))
    tick = 0
    wall_start = time.monotonic()
    sim_start = float(data.time)
    try:
        while not rospy.is_shutdown():
            if time.monotonic() - command_time > args.cmd_timeout:
                command = np.zeros(3)
            last_action = rollout.step(command, last_action)

            stamp = rospy.Time.from_sec(float(data.time))
            clock_pub.publish(Clock(clock=stamp))
            quat = data.qpos[3:7]
            body_velocity, acceleration = core.body_velocity_and_acceleration(
                data, quat, previous_velocity, previous_time, acceleration)
            previous_velocity, previous_time = body_velocity.copy(), float(data.time)
            pose = core.build_odometry(
                Odometry, stamp, args.odom_frame, args.base_frame, data, quat, body_velocity)
            odom_pub.publish(pose)
            gt_pub.publish(pose)
            joint_pub.publish(core.build_joint_state(
                JointState, stamp, rollout.joint_names, rollout.qpos_adr, rollout.qvel_adr, data))
            imu_pub.publish(core.build_imu(
                Imu, stamp, args.base_frame, quat, data, acceleration))

            if tick % scan_every == 0:
                yaw = core.yaw_of(quat)
                ranges = rollout.scan_ranges(
                    yaw, args.scan_rays, args.scan_range, args.scan_fov_deg, args.scan_tilt_deg)
                scan_pub.publish(core.build_laser_scan(
                    LaserScan, stamp, args.base_frame, args.scan_fov_deg,
                    args.scan_rays, args.scan_range, ranges))

            broadcaster.sendTransform(core.build_transform(
                TransformStamped, stamp, args.odom_frame, args.base_frame, data, quat))

            if viewer is not None:
                viewer.sync()
            tick += 1
            if args.max_seconds > 0 and data.time - sim_start >= args.max_seconds:
                break
            deadline = wall_start + (data.time - sim_start) / args.realtime_factor
            sleep = deadline - time.monotonic()
            if sleep > 0:
                time.sleep(sleep)
    finally:
        if viewer is not None:
            viewer.close()
        rospy.signal_shutdown('bridge stopped')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
