#!/usr/bin/env python3
"""Short closed-loop drive for console mapping on m1 corridor worlds.

Drives forward along the spawn heading, turns around and returns to the spawn
point so the static LiDAR scans sweep enough floor area to produce a usable
support map. Intended only for m1_world / m1_world_v2; other worlds must not
start this profile.
"""
import argparse
import math
import time

import rospy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry


def wrap(angle):
    while angle > math.pi:
        angle -= 2.0 * math.pi
    while angle < -math.pi:
        angle += 2.0 * math.pi
    return angle


def yaw_of(q):
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y),
                      1.0 - 2.0 * (q.y * q.y + q.z * q.z))


class MappingDrive(object):
    def __init__(self, args):
        self.args = args
        self.pub = rospy.Publisher(args.topic, Twist, queue_size=1)
        self.pose = None
        self.stamp = None
        rospy.Subscriber(args.odom_topic, Odometry, self.on_odom, queue_size=10)
        rospy.on_shutdown(self.stop)

    def on_odom(self, msg):
        p = msg.pose.pose.position
        self.pose = (p.x, p.y, yaw_of(msg.pose.pose.orientation))
        self.stamp = time.monotonic()

    def stop(self):
        try:
            self.pub.publish(Twist())
        except Exception:
            pass

    def wait_pose(self, timeout):
        deadline = time.monotonic() + timeout
        while not rospy.is_shutdown() and time.monotonic() < deadline:
            if self.pose is not None and time.monotonic() - self.stamp < 1.0:
                return True
            time.sleep(0.05)
        return False

    def hold_zero(self):
        rate = rospy.Rate(10)
        while not rospy.is_shutdown():
            self.pub.publish(Twist())
            try:
                rate.sleep()
            except rospy.ROSInterruptException:
                break

    def drive_to_point(self, target, yaw_ref, speed, deadline):
        rate = rospy.Rate(10)
        while not rospy.is_shutdown():
            if time.monotonic() > deadline:
                self.stop()
                rospy.logwarn('[mapping_drive] timeout before target %s', target)
                return False
            x, y, yaw = self.pose
            dx, dy = target[0] - x, target[1] - y
            dist = math.hypot(dx, dy)
            if dist <= self.args.tolerance:
                self.stop()
                return True
            heading = math.atan2(dy, dx) if dist > 0.25 else yaw_ref
            err = wrap(heading - yaw)
            cmd = Twist()
            if abs(err) > 0.45:
                cmd.angular.z = 0.8 if err > 0 else -0.8
            else:
                cmd.linear.x = min(speed, 1.5 * dist) * max(0.15, math.cos(err))
                cmd.angular.z = max(-0.8, min(0.8, 1.6 * err))
            self.pub.publish(cmd)
            try:
                rate.sleep()
            except rospy.ROSInterruptException:
                break
        self.stop()
        return False

    def run(self):
        if not self.wait_pose(15.0):
            rospy.logerr('[mapping_drive] no odometry on %s', self.args.odom_topic)
            return 1
        x0, y0, yaw0 = self.pose
        forward = (math.cos(yaw0), math.sin(yaw0))
        far = (x0 + forward[0] * self.args.distance,
               y0 + forward[1] * self.args.distance)
        rospy.loginfo('[mapping_drive] start=(%.2f, %.2f, %.2f) forward->=(%.2f, %.2f)',
                      x0, y0, yaw0, far[0], far[1])
        deadline = time.monotonic() + self.args.max_wall_s
        if not self.drive_to_point(far, yaw0, self.args.speed, deadline):
            return self.finish()
        back_yaw = wrap(yaw0 + math.pi)
        rospy.loginfo('[mapping_drive] reached forward target; turning back')
        if not self.drive_to_point((x0, y0), back_yaw, self.args.speed, deadline):
            return self.finish()
        rospy.loginfo('[mapping_drive] returned to start')
        return self.finish()

    def finish(self):
        self.stop()
        self.hold_zero()
        return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--topic', default='/cmd_vel')
    parser.add_argument('--odom-topic', default='/sim/odom_gt')
    parser.add_argument('--speed', type=float, default=0.35)
    parser.add_argument('--distance', type=float, default=2.5)
    parser.add_argument('--tolerance', type=float, default=0.12)
    parser.add_argument('--max-wall-s', type=float, default=60.0)
    args = parser.parse_args()
    rospy.init_node('mapping_drive', disable_signals=False)
    return MappingDrive(args).run()


if __name__ == '__main__':
    raise SystemExit(main())
