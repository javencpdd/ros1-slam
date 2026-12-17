"""Middleware-independent MuJoCo/ONNX rollout and ROS message builders."""
import math

import numpy as np

DEFAULT_POSE = np.array([0, -0.65, 1.3] * 4)
SCALE = np.array([0.125, 0.25, 0.25] * 4)


def rot(q):
    w, x, y, z = q
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
        [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
        [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])


def yaw_of(q):
    w, x, y, z = q
    return math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))


def validate_args(args):
    if args.realtime_factor <= 0 or args.scan_rate <= 0 or args.scan_rays < 8:
        raise SystemExit('positive realtime/scan rate and >=8 rays required')
    if not 0 <= args.scan_tilt_deg < 89 or not 0 < args.scan_fov_deg <= 360:
        raise SystemExit('scan tilt in [0,89) and fov in (0,360] required')


def load_simulation(mujoco, xml_path, initial_z):
    model = mujoco.MjModel.from_xml_path(xml_path)
    data = mujoco.MjData(model)
    data.qpos[:3] = [0., 0., initial_z]
    data.qpos[7:19] = DEFAULT_POSE
    mujoco.mj_forward(model, data)
    # Rays must see only the static world: put robot geoms in group 1 in memory.
    for index in range(model.ngeom):
        if model.geom_bodyid[index] != 0:
            model.geom_group[index] = 1
    return model, data


def load_policy(ort, policy_path):
    session = ort.InferenceSession(policy_path, providers=['CPUExecutionProvider'])
    return session, session.get_inputs()[0].name


def resolve_leg_joints(mujoco, model):
    joint_names = []
    for leg in ('FL', 'FR', 'HL', 'HR'):
        joint_names += [leg + '_HipX_joint', leg + '_HipY_joint', leg + '_Knee_joint']
    joint_indices = [mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, name)
                     for name in joint_names]
    if any(index < 0 for index in joint_indices):
        raise SystemExit('cannot resolve the 12 leg joints by name')
    qpos_adr = np.array([model.jnt_qposadr[index] for index in joint_indices])
    qvel_adr = np.array([model.jnt_dofadr[index] for index in joint_indices])
    return joint_names, qpos_adr, qvel_adr


class Rollout:
    def __init__(self, mujoco, model, data, session, inp):
        self.mujoco = mujoco
        self.model = model
        self.data = data
        self.session = session
        self.inp = inp
        self.scan_group = np.array([1, 0, 0, 0, 0, 0], dtype=np.uint8)
        self.joint_names, self.qpos_adr, self.qvel_adr = resolve_leg_joints(mujoco, model)
        self.dt = model.opt.timestep
        self.stride = max(1, int(round(0.02 / self.dt)))

    def step(self, command, last_action):
        obs = np.concatenate([
            self.data.qvel[3:6] * 0.25,
            rot(self.data.qpos[3:7]).T @ np.array([0, 0, -1.0]),
            command / 0.8,
            self.data.qpos[7:19] - DEFAULT_POSE,
            self.data.qvel[6:18] * 0.05,
            last_action]).astype(np.float32)
        out = self.session.run(None, {self.inp: obs.reshape(1, -1)})[0].reshape(-1)
        last_action = out.astype(np.float32)
        target = out * SCALE + DEFAULT_POSE
        for _ in range(self.stride):
            tau = np.clip(30.0 * (target - self.data.qpos[7:19]) - 1.0 * self.data.qvel[6:18],
                          -30, 30)
            self.data.qfrc_applied[6:18] = tau
            self.mujoco.mj_step(self.model, self.data)
        return last_action

    def scan_ranges(self, yaw, scan_rays, scan_range, scan_fov_deg, scan_tilt_deg):
        lidar = np.array([self.data.qpos[0], self.data.qpos[1], self.data.qpos[2] + 0.34])
        fov = math.radians(scan_fov_deg)
        tilt = math.radians(scan_tilt_deg)
        angle_min = -fov / 2
        angle_increment = fov / scan_rays
        ranges = []
        geom_id = np.zeros(1, dtype=np.int32)
        for ray in range(scan_rays):
            angle = angle_min + ray * angle_increment + yaw
            vector = np.array([math.cos(angle) * math.cos(tilt),
                               math.sin(angle) * math.cos(tilt),
                               -math.sin(tilt)])
            distance = self.mujoco.mj_ray(self.model, self.data, lidar, vector,
                                          self.scan_group, 1, -1, geom_id)
            ranges.append(scan_range if distance < 0 else min(distance, scan_range))
        return ranges


def body_velocity_and_acceleration(data, quat, previous_velocity, previous_time, acceleration):
    body_velocity = rot(quat).T @ data.qvel[:3]
    if previous_velocity is not None and data.time > previous_time + 1e-9:
        acceleration = (body_velocity - previous_velocity) / (data.time - previous_time)
    return body_velocity, acceleration


def build_odometry(Odometry, stamp, odom_frame, base_frame, data, quat, body_velocity):
    pose = Odometry()
    pose.header.stamp = stamp
    pose.header.frame_id = odom_frame
    pose.child_frame_id = base_frame
    pose.pose.pose.position.x, pose.pose.pose.position.y, pose.pose.pose.position.z = data.qpos[:3]
    pose.pose.pose.orientation.w, pose.pose.pose.orientation.x = quat[0], quat[1]
    pose.pose.pose.orientation.y, pose.pose.pose.orientation.z = quat[2], quat[3]
    pose.twist.twist.linear.x, pose.twist.twist.linear.y, pose.twist.twist.linear.z = body_velocity
    pose.twist.twist.angular.x, pose.twist.twist.angular.y, pose.twist.twist.angular.z = data.qvel[3:6]
    return pose


def build_joint_state(JointState, stamp, joint_names, qpos_adr, qvel_adr, data):
    joint = JointState()
    joint.header.stamp = stamp
    joint.name = joint_names
    joint.position = np.asarray(data.qpos)[qpos_adr].tolist()
    joint.velocity = np.asarray(data.qvel)[qvel_adr].tolist()
    return joint


def build_imu(Imu, stamp, base_frame, quat, data, acceleration):
    imu = Imu()
    imu.header.stamp = stamp
    imu.header.frame_id = base_frame
    imu.orientation.w, imu.orientation.x = quat[0], quat[1]
    imu.orientation.y, imu.orientation.z = quat[2], quat[3]
    imu.angular_velocity.x, imu.angular_velocity.y, imu.angular_velocity.z = data.qvel[3:6]
    imu.linear_acceleration.x = float(acceleration[0])
    imu.linear_acceleration.y = float(acceleration[1])
    imu.linear_acceleration.z = float(acceleration[2] + 9.81)
    return imu


def build_laser_scan(LaserScan, stamp, base_frame, scan_fov_deg,
                     scan_rays, scan_range, ranges):
    scan = LaserScan()
    scan.header.stamp = stamp
    scan.header.frame_id = base_frame
    fov = math.radians(scan_fov_deg)
    scan.angle_min = -fov / 2
    scan.angle_max = fov / 2
    scan.angle_increment = fov / scan_rays
    scan.range_min, scan.range_max = 0.1, scan_range
    scan.ranges = ranges
    return scan


def build_transform(TransformStamped, stamp, odom_frame, base_frame, data, quat):
    transform = TransformStamped()
    transform.header.stamp = stamp
    transform.header.frame_id = odom_frame
    transform.child_frame_id = base_frame
    transform.transform.translation.x = float(data.qpos[0])
    transform.transform.translation.y = float(data.qpos[1])
    transform.transform.translation.z = float(data.qpos[2])
    transform.transform.rotation.w, transform.transform.rotation.x = quat[0], quat[1]
    transform.transform.rotation.y, transform.transform.rotation.z = quat[2], quat[3]
    return transform
