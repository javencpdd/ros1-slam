#!/usr/bin/env python3
"""Graph-compatible kinematic 3D carrier backed by a Gazebo static box.

Subscribes the mux output (geometry_msgs/Twist), integrates map-frame velocity
and applies it with SetModelState. Publishes the same pose/localization contract
as the pure-ROS carrier. This is a kinematic pose sink: no contact dynamics.
"""
import json
import os
import sys
import time
import traceback

# catkin_install_python relays run with sys.path[0] = devel/lib/<pkg>, not the
# source scripts dir; make the sibling modules (carrier_kinematics/support_cells)
# importable in both source and relayed execution.
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))

import rospy
from gazebo_msgs.msg import ModelState
from gazebo_msgs.srv import DeleteModel, SetModelState, SpawnModel
from geometry_msgs.msg import Pose, PoseStamped, TransformStamped, Twist
from tf2_ros import TransformBroadcaster
from std_msgs.msg import Bool, String

import carrier_kinematics


def main():
    rospy.init_node('gazebo_carrier3d')
    model = rospy.get_param('~model_name', 'app_carrier')
    start = (float(rospy.get_param('~start_x', 0.)),
             float(rospy.get_param('~start_y', 0.)),
             float(rospy.get_param('~start_z', 0.)))
    center_z = float(rospy.get_param('~center_z', .1))
    snap_m = float(rospy.get_param('~snap_m', .03))
    # 运动学载体不能走到 local 支撑关联半径之外的“足迹边缘带”：那里地图仍算
    # contained，但 local 按机体半径内缩后已判无支撑，会 fail-closed 停车。
    body_radius_m = float(rospy.get_param('~body_radius_m', 0.))
    rate_hz = float(rospy.get_param('~rate_hz', 50.))
    cmd_topic = rospy.get_param('~cmd_topic', '/cmd_vel')
    map_topic = rospy.get_param('~map_topic', '/nav_support_map')
    pose_topic = rospy.get_param('~pose_topic', '/nav/local/pose')
    loc_topic = rospy.get_param('~localization_topic', '/nav/local/localization_ok')
    status_topic = rospy.get_param('~status_topic', '/nav/3d/carrier/status')
    spawn = bool(rospy.get_param('~spawn', True))
    reference = rospy.get_param('~reference_frame', 'world')
    cloud_topic = rospy.get_param('~cloud_topic', '/cloud_registered')

    # In externally driven worlds (P4) this instance has no owned box.
    # Leave all Gazebo model writes to the world plugin in that case.
    if spawn:
        rospy.wait_for_service('/gazebo/set_model_state', timeout=20.)
        set_state = rospy.ServiceProxy('/gazebo/set_model_state', SetModelState)
        delete = rospy.ServiceProxy('/gazebo/delete_model', DeleteModel)
        rospy.wait_for_service('/gazebo/spawn_sdf_model', timeout=20.)
        spawner = rospy.ServiceProxy('/gazebo/spawn_sdf_model', SpawnModel)
        # 2026-11-23 P1：给载体挂 Gazebo 原生 ray 传感器，由 libgazebo_ros_block_laser.so
        # 输出**真实测距**生成的 PointCloud2（不是伪造心跳）。frameName 用模型 link 的真实名字，
        # 由本节点按自身位姿广播 map→link 的 TF，禁用"直接把 frame 写成 map"的掩盖手法。
        sdf = ('<sdf version="1.6"><model name="%s"><static>true</static>'
               '<link name="link"><visual name="visual"><geometry>'
               '<box><size>0.45 0.30 0.20</size></box></geometry>'
               '<material><ambient>0.2 0.5 0.9 1</ambient></material>'
               '</visual>'
               '<sensor type="depth" name="lidar">'
               '<pose>0 0 0.25 0 0 0</pose>'
               '<update_rate>10</update_rate>'
               '<visualize>false</visualize>'
               '<camera><horizontal_fov>1.047</horizontal_fov>'
               '<image><width>160</width><height>120</height></image>'
               '<clip><near>0.15</near><far>12.0</far></clip></camera>'
               # ★必须用能发标准 PointCloud2 的插件★：libgazebo_ros_block_laser 发的是旧
               # sensor_msgs/PointCloud，订阅 PointCloud2 的 perception 永远收不到（2026-11-23 实测）。
               '<plugin filename="libgazebo_ros_depth_camera.so" name="carrier_cloud">'
               '<pointCloudTopicName>%s</pointCloudTopicName><frameName>%s/link/camera</frameName>'
               '</plugin></sensor>'
               '</link></model></sdf>' % (model, cloud_topic, model))
        result = spawner(model, sdf, '', Pose(), reference)
        if not result.success:
            raise SystemExit('spawn failed: ' + result.status_message)

    shared = {'commands': [], 'map': {'surfaces': []}}
    lock = __import__('threading').Lock()

    def on_cmd(message):
        with lock:
            shared['commands'].append((time.monotonic(),
                                       (message.linear.x, message.linear.y, message.linear.z)))

    def on_map(message):
        try:
            value = json.loads(message.data)
        except ValueError:
            return
        if isinstance(value, dict) and isinstance(value.get('map'), dict):
            value = value['map']
        with lock:
            shared['map'] = value

    rospy.Subscriber(cmd_topic, Twist, on_cmd, queue_size=50)
    rospy.Subscriber(map_topic, String, on_map, queue_size=1)
    pose_pub = rospy.Publisher(pose_topic, PoseStamped, queue_size=50)
    # P1：TF 与 pose 同源（都是 map 下的载体位姿），供点云按真实链 map→link 变换；
    # 不把点云 frame 直接写成 map，避免掩盖缺失的 TF。
    tf_broadcaster = TransformBroadcaster()
    loc_pub = rospy.Publisher(loc_topic, Bool, queue_size=1)
    status_pub = rospy.Publisher(status_topic, String, queue_size=20)

    position = start
    current = (-1e9, (0., 0., 0.))
    last = time.monotonic()
    tick = 0
    print('READY', flush=True)
    rate = rospy.Rate(rate_hz)
    try:
        while not rospy.is_shutdown():
            with lock:
                now = time.monotonic()
                commands, shared['commands'] = shared['commands'], []
                map_value = dict(shared['map'])
                map_value['surfaces'] = list(map_value.get('surfaces', []))
            for dt, velocity in carrier_kinematics.command_steps(last, now, current, commands):
                if dt <= 0.:
                    continue
                position = carrier_kinematics.piecewise_advance(
                    position, velocity, dt, map_value['surfaces'],
                    resolution=map_value.get('resolution'), snap_m=snap_m,
                    body_radius_m=body_radius_m)
                position = carrier_kinematics.snap_position(
                    position, velocity, map_value['surfaces'], snap_m,
                    body_radius_m=body_radius_m, resolution=map_value.get('resolution'))
            if commands:
                current = commands[-1]
            last = now
            stamp = rospy.Time.now()
            pose = PoseStamped()
            pose.header.frame_id, pose.header.stamp = 'map', stamp
            pose.pose.position.x, pose.pose.position.y, pose.pose.position.z = position
            pose.pose.orientation.w = 1.
            pose_pub.publish(pose)
            tf_msg = TransformStamped()
            tf_msg.header.stamp, tf_msg.header.frame_id = stamp, 'map'
            tf_msg.child_frame_id = model + '/link'
            tf_msg.transform.translation.x = position[0]
            tf_msg.transform.translation.y = position[1]
            tf_msg.transform.translation.z = position[2] if len(position) > 2 else 0.0
            tf_msg.transform.rotation.w = 1.0
            tf_broadcaster.sendTransform(tf_msg)
            # 深度相机的光学坐标系（z 前/x 右/y 下）与 link 差一个绕 x 的 -90°；
            # 不补这条 TF 会把地面/墙面按 link 轴解释，产生"恒在 +y 0.35 m"的幻影障碍。
            cam = TransformStamped()
            cam.header.stamp, cam.header.frame_id = stamp, model + '/link'
            cam.child_frame_id = model + '/link/camera'
            cam.transform.rotation.x = -0.70710678
            cam.transform.rotation.w = 0.70710678
            tf_broadcaster.sendTransform(cam)
            loc_pub.publish(Bool(data=True))
            if spawn:
                state = ModelState()
                state.model_name, state.reference_frame = model, reference
                state.pose.position.x, state.pose.position.y = position[0], position[1]
                state.pose.position.z = position[2] + center_z
                state.pose.orientation.w = 1.
                try:
                    set_state(state)
                except rospy.ServiceException:
                    pass
            if tick % 10 == 0:
                status_pub.publish(String(data=json.dumps({
                    'ok': True, 'position': list(position), 'velocity': list(velocity),
                    'surfaces': len(map_value['surfaces']), 'model': model},
                    ensure_ascii=False)))
            tick += 1
            rate.sleep()
    except Exception:
        # ProcessRunner discards stderr; retain the original loop traceback in
        # the already captured ROS log before normal owned-model cleanup.
        rospy.logerr('kinematic carrier loop failed:\n%s', traceback.format_exc())
        raise
    finally:
        if spawn:
            try:
                delete(model)
            except rospy.ServiceException:
                pass


if __name__ == '__main__':
    main()
