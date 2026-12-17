#!/usr/bin/env python3
"""ROS2 (Foxy) topic bridge for a MuJoCo Lite3 rollout.

Mirrors mj_ros_bridge.py on ROS2: /cmd_vel in; /odom, /sim/odom_gt,
/joint_states, /imu, /scan, /clock and TF odom->base_link out. Test harness
only; the PPO policy is the same flat-locomotion checkpoint.
"""
import argparse
import time

import numpy as np
import mj_bridge_core as core


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--xml', required=True)
    parser.add_argument('--policy', required=True)
    parser.add_argument('--initial-z', type=float, default=0.35)
    parser.add_argument('--realtime-factor', type=float, default=1.0)
    parser.add_argument('--cmd-timeout', type=float, default=0.5)
    parser.add_argument('--scan-rate', type=float, default=10.0)
    parser.add_argument('--scan-rays', type=int, default=360)
    parser.add_argument('--scan-range', type=float, default=8.0)
    parser.add_argument('--scan-tilt-deg', type=float, default=0.0)
    parser.add_argument('--scan-fov-deg', type=float, default=360.0)
    parser.add_argument('--max-seconds', type=float, default=0.0)
    args = parser.parse_args()
    core.validate_args(args)

    import mujoco
    import onnxruntime as ort
    import rclpy
    from rclpy.node import Node
    from geometry_msgs.msg import Twist, TransformStamped
    from nav_msgs.msg import Odometry
    from rosgraph_msgs.msg import Clock
    from sensor_msgs.msg import Imu, JointState, LaserScan
    from tf2_ros import TransformBroadcaster

    rclpy.init()
    node = Node('mj_ros2_bridge')
    model, data = core.load_simulation(mujoco, args.xml, args.initial_z)
    session, inp = core.load_policy(ort, args.policy)
    rollout = core.Rollout(mujoco, model, data, session, inp)
    last_action = np.zeros(12)
    state = {'command': np.zeros(3), 'stamp': time.monotonic()}
    acceleration = np.zeros(3)
    previous_velocity = None
    previous_time = None

    def on_cmd(message):
        state['command'] = np.array([message.linear.x, message.linear.y, message.angular.z])
        state['stamp'] = time.monotonic()

    node.create_subscription(Twist, '/cmd_vel', on_cmd, 10)
    odom_pub = node.create_publisher(Odometry, '/odom', 20)
    gt_pub = node.create_publisher(Odometry, '/sim/odom_gt', 20)
    joint_pub = node.create_publisher(JointState, '/joint_states', 20)
    imu_pub = node.create_publisher(Imu, '/imu', 20)
    scan_pub = node.create_publisher(LaserScan, '/scan', 5)
    clock_pub = node.create_publisher(Clock, '/clock', 20)
    broadcaster = TransformBroadcaster(node)

    scan_every = max(1, int(round(1.0 / (args.scan_rate * 0.02))))
    tick = 0
    wall_start = time.monotonic()
    sim_start = float(data.time)
    try:
        while rclpy.ok():
            rclpy.spin_once(node, timeout_sec=0.0)
            if time.monotonic() - state['stamp'] > args.cmd_timeout:
                state['command'] = np.zeros(3)
            last_action = rollout.step(state['command'], last_action)

            stamp = node.get_clock().now().to_msg()
            stamp.sec = int(data.time)
            stamp.nanosec = int(round((data.time - int(data.time)) * 1e9))
            clock_pub.publish(Clock(clock=stamp))
            quat = data.qpos[3:7]
            body_velocity, acceleration = core.body_velocity_and_acceleration(
                data, quat, previous_velocity, previous_time, acceleration)
            previous_velocity, previous_time = body_velocity.copy(), float(data.time)
            pose = core.build_odometry(
                Odometry, stamp, 'odom', 'base_link', data, quat, body_velocity)
            odom_pub.publish(pose)
            gt_pub.publish(pose)
            joint_pub.publish(core.build_joint_state(
                JointState, stamp, rollout.joint_names, rollout.qpos_adr, rollout.qvel_adr, data))
            imu_pub.publish(core.build_imu(
                Imu, stamp, 'base_link', quat, data, acceleration))

            if tick % scan_every == 0:
                yaw = core.yaw_of(quat)
                ranges = rollout.scan_ranges(
                    yaw, args.scan_rays, args.scan_range, args.scan_fov_deg, args.scan_tilt_deg)
                scan_pub.publish(core.build_laser_scan(
                    LaserScan, stamp, 'base_link', args.scan_fov_deg,
                    args.scan_rays, args.scan_range, ranges))

            broadcaster.sendTransform(core.build_transform(
                TransformStamped, stamp, 'odom', 'base_link', data, quat))

            tick += 1
            if args.max_seconds > 0 and data.time - sim_start >= args.max_seconds:
                break
            deadline = wall_start + (data.time - sim_start) / args.realtime_factor
            sleep = deadline - time.monotonic()
            if sleep > 0:
                time.sleep(sleep)
    finally:
        node.destroy_node()
        rclpy.shutdown()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
