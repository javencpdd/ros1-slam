#!/usr/bin/env python3
"""Passive recorder for LIO turn input contract (B0-1/B0-2).

Records /livox/imu, /sim/odom_gt, /Odometry, /cmd_vel and per-frame
/rslidar_points `time` field ranges. Read-only: no commands, no parameter changes.
"""
import argparse
import json
import math
import time
from pathlib import Path

import numpy as np
import rospy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from sensor_msgs.msg import Imu, PointCloud2
from rosgraph_msgs.msg import Clock


def quat_rpy(q):
    x, y, z, w = q
    roll = math.atan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y))
    pitch = math.asin(max(-1.0, min(1.0, 2 * (w * y - z * x))))
    yaw = math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))
    return [round(math.degrees(v), 4) for v in (roll, pitch, yaw)]


def cloud_time_stats(msg):
    fields = {f.name: f for f in msg.fields}
    if "time" not in fields:
        return {"total": int(msg.width * msg.height), "time_field": None}
    f = fields["time"]
    count = msg.width * msg.height
    if count <= 0 or len(msg.data) < count * msg.point_step or f.datatype != 7:
        return {"total": int(count), "time_field": "bad_layout"}
    raw = np.frombuffer(msg.data, dtype=np.uint8, count=count * msg.point_step)
    raw = raw.reshape(count, msg.point_step)
    t = raw[:, f.offset:f.offset + 4].copy().view("<f4").reshape(-1)
    return {"total": int(count), "time_field": "float32",
            "time_min": round(float(np.min(t)), 6), "time_max": round(float(np.max(t)), 6),
            "time_nonzero": int(np.count_nonzero(t)), "point_step": int(msg.point_step)}


class Recorder:
    def __init__(self, out, duration):
        self.out = Path(out)
        self.out.mkdir(parents=True, exist_ok=True)
        self.duration = duration
        self.started = time.time()
        self.phase = "pre"
        self.phase_log = []
        self.count = {"imu": 0, "cloud": 0, "gt": 0, "odom": 0, "cmd": 0}
        self._open = {}
        for name in ("imu", "cloud_time", "gt", "odom", "cmd"):
            self._open[name] = (self.out / (name + ".jsonl")).open("w", buffering=1)

    def _w(self, name, row):
        self._open[name].write(json.dumps(row) + "\n")

    def on_cmd(self, msg):
        vx, wz = msg.linear.x, msg.angular.z
        old = self.phase
        if self.phase == "pre" and vx > 0.1:
            self.phase = "out"
        elif self.phase == "out" and abs(wz) > 0.2:
            self.phase = "turn"
        elif self.phase == "turn" and abs(wz) < 0.05 and vx > 0.1:
            self.phase = "back"
        elif self.phase == "back" and abs(vx) < 0.05 and abs(wz) < 0.05:
            self.phase = "post"
        if self.phase != old:
            self.phase_log.append({"wall": time.time(), "from": old, "to": self.phase,
                                   "vx": vx, "wz": wz})
        self.count["cmd"] += 1
        self._w("cmd", {"wall": time.time(), "vx": vx, "wz": wz, "phase": self.phase})

    def on_imu(self, msg):
        q = msg.orientation
        a = msg.angular_velocity
        self.count["imu"] += 1
        self._w("imu", {"wall": time.time(), "stamp": msg.header.stamp.to_sec(),
                        "frame": msg.header.frame_id,
                        "gyro": [a.x, a.y, a.z],
                        "q": [q.x, q.y, q.z, q.w], "rpy_deg": quat_rpy([q.x, q.y, q.z, q.w])})

    def on_gt(self, msg):
        p, q = msg.pose.pose.position, msg.pose.pose.orientation
        self.count["gt"] += 1
        self._w("gt", {"stamp": msg.header.stamp.to_sec(), "frame": msg.header.frame_id,
                       "p": [p.x, p.y, p.z], "q": [q.x, q.y, q.z, q.w],
                       "rpy_deg": quat_rpy([q.x, q.y, q.z, q.w])})

    def on_odom(self, msg):
        p, q = msg.pose.pose.position, msg.pose.pose.orientation
        self.count["odom"] += 1
        self._w("odom", {"stamp": msg.header.stamp.to_sec(), "frame": msg.header.frame_id,
                         "p": [p.x, p.y, p.z], "q": [q.x, q.y, q.z, q.w],
                         "rpy_deg": quat_rpy([q.x, q.y, q.z, q.w])})

    def on_cloud(self, msg):
        st = cloud_time_stats(msg)
        self.count["cloud"] += 1
        self._w("cloud_time", {"stamp": msg.header.stamp.to_sec(), "frame": msg.header.frame_id,
                               "phase": self.phase, **st})

    def stop(self):
        for f in self._open.values():
            f.close()
        meta = {"duration_s": round(time.time() - self.started, 1), "phase_end": self.phase,
                "phase_log": self.phase_log, "counts": self.count}
        (self.out / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")
        print(json.dumps(meta, indent=2), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--duration", type=float, default=120.0)
    args = ap.parse_args()
    rospy.init_node("lio_turn_capture", anonymous=True)
    rec = Recorder(args.out, args.duration)
    rospy.Subscriber("/livox/imu", Imu, rec.on_imu, queue_size=100, buff_size=2 ** 22)
    rospy.Subscriber("/sim/odom_gt", Odometry, rec.on_gt, queue_size=20)
    rospy.Subscriber("/Odometry", Odometry, rec.on_odom, queue_size=20)
    rospy.Subscriber("/rslidar_points", PointCloud2, rec.on_cloud, queue_size=5, buff_size=2 ** 26)
    rospy.Subscriber("/cmd_vel", Twist, rec.on_cmd, queue_size=50)
    timer = rospy.Timer(rospy.Duration(max(1.0, args.duration)),
                        lambda _e: rospy.signal_shutdown("capture duration reached"), oneshot=True)
    try:
        rospy.spin()
    finally:
        timer.shutdown()
        rec.stop()


if __name__ == "__main__":
    main()