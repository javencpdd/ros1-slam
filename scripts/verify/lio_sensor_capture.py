#!/usr/bin/env python3
"""Capture A1/A4 evidence: first /Odometry quaternion + raw-frame map-z counts.

Read-only recorder: no commands, no LIO/launch/threshold changes.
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
from sensor_msgs.msg import PointCloud2
from tf2_msgs.msg import TFMessage


def cloud_xyz(msg):
    fields = {f.name: f for f in msg.fields}
    if not all(n in fields for n in ("x", "y", "z")):
        return None
    count = msg.width * msg.height
    if count <= 0 or len(msg.data) < count * msg.point_step:
        return None
    raw = np.frombuffer(msg.data, dtype=np.uint8, count=count * msg.point_step)
    raw = raw.reshape(count, msg.point_step)
    out = []
    for name in ("x", "y", "z"):
        f = fields[name]
        if f.datatype == 7:
            v = raw[:, f.offset:f.offset + 4].copy().view("<f4").reshape(-1)
        elif f.datatype == 6:
            v = raw[:, f.offset:f.offset + 8].copy().view("<f8").reshape(-1)
        else:
            return None
        out.append(v.astype(np.float32))
    return np.stack(out, axis=1)


def qmat(x, y, z, w):
    n = x * x + y * y + z * z + w * w
    if n <= 0:
        return None
    s = 2.0 / n
    return np.array([
        [1 - s * (y * y + z * z), s * (x * y - z * w), s * (x * z + y * w)],
        [s * (x * y + z * w), 1 - s * (x * x + z * z), s * (y * z - x * w)],
        [s * (x * z - y * w), s * (y * z + x * w), 1 - s * (x * x + y * y)],
    ])


def qrpy(q):
    x, y, z, w = q
    roll = math.atan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y))
    pitch = math.asin(max(-1.0, min(1.0, 2 * (w * y - z * x))))
    yaw = math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))
    return [round(math.degrees(v), 3) for v in (roll, pitch, yaw)]


class Recorder:
    def __init__(self, out, duration):
        self.out = Path(out)
        self.out.mkdir(parents=True, exist_ok=True)
        (self.out / "raw_fly").mkdir(exist_ok=True)
        self.duration = duration
        self.started = time.time()
        self.frames = (self.out / "raw_frames.jsonl").open("w", buffering=1)
        self.odom = (self.out / "odometry.jsonl").open("w", buffering=1)
        self.gt = (self.out / "gt.jsonl").open("w", buffering=1)
        self.clock = (self.out / "clock.jsonl").open("w", buffering=1)
        self.tf_static = {}
        self.odom_first = None
        self.latest_gt = None
        self.phase = "pre"
        self.count = 0

    def on_tf(self, msg):
        for tr in msg.transforms:
            self.tf_static[(tr.header.frame_id, tr.child_frame_id)] = {
                "p": [tr.transform.translation.x, tr.transform.translation.y, tr.transform.translation.z],
                "q": [tr.transform.rotation.x, tr.transform.rotation.y,
                      tr.transform.rotation.z, tr.transform.rotation.w],
            }
        (self.out / "tf_static.json").write_text(json.dumps(
            {"%s<- %s" % k: v for k, v in sorted(self.tf_static.items())}, indent=2))

    def on_clock(self, msg):
        if self.count < 5000:
            self.clock.write(json.dumps({"wall": time.time(), "stamp": msg.clock.to_sec()}) + "\n")

    def on_cmd(self, msg):
        vx, wz = msg.linear.x, msg.angular.z
        if self.phase == "pre" and vx > 0.1:
            self.phase = "out"
        elif self.phase == "out" and abs(wz) > 0.2:
            self.phase = "turn"
        elif self.phase == "turn" and abs(wz) < 0.05 and vx > 0.1:
            self.phase = "back"
        elif self.phase == "back" and abs(vx) < 0.05 and abs(wz) < 0.05:
            self.phase = "post"

    def on_odom(self, msg):
        q = msg.pose.pose.orientation
        row = {"wall": time.time(), "stamp": msg.header.stamp.to_sec(),
               "frame_id": msg.header.frame_id,
               "p": [msg.pose.pose.position.x, msg.pose.pose.position.y, msg.pose.pose.position.z],
               "q": [q.x, q.y, q.z, q.w]}
        self.odom.write(json.dumps(row) + "\n")
        if self.odom_first is None:
            self.odom_first = {"stamp": row["stamp"], "frame_id": row["frame_id"],
                               "q": row["q"], "rpy_deg": qrpy(row["q"])}
            (self.out / "odom_first.json").write_text(json.dumps(self.odom_first, indent=2) + "\n")

    def on_gt(self, msg):
        q = msg.pose.pose.orientation
        self.latest_gt = {"stamp": msg.header.stamp.to_sec(),
                          "p": [msg.pose.pose.position.x, msg.pose.pose.position.y, msg.pose.pose.position.z],
                          "q": [q.x, q.y, q.z, q.w]}
        self.gt.write(json.dumps(self.latest_gt) + "\n")

    def to_map(self, points, frame):
        if self.latest_gt is None:
            return None, "no_gt"
        frame = str(frame).lstrip("/")
        tr = self.tf_static.get(("base_link", frame)) or self.tf_static.get(("body", frame))
        if not tr:
            return None, "no_static_base_to_" + str(frame)
        r1 = qmat(*tr["q"])
        r2 = qmat(*self.latest_gt["q"])
        if r1 is None or r2 is None:
            return None, "bad_quat"
        base = points.astype(np.float64) @ r1.T + np.array(tr["p"])
        world = base @ r2.T + np.array(self.latest_gt["p"])
        return world.astype(np.float32), None

    def on_cloud(self, msg):
        if time.time() - self.started > self.duration:
            return
        points = cloud_xyz(msg)
        if points is None:
            return
        mapped, why = self.to_map(points, msg.header.frame_id)
        fly = 0 if mapped is None else int((np.abs(mapped[:, 2]) > 10.0).sum())
        gt_age = None
        if self.latest_gt is not None:
            gt_age = round(msg.header.stamp.to_sec() - self.latest_gt["stamp"], 3)
        row = {"index": self.count, "wall": time.time(), "stamp": msg.header.stamp.to_sec(),
               "frame_id": msg.header.frame_id, "phase": self.phase, "total": int(len(points)),
               "fly_map": fly, "map_error": why, "gt_age": gt_age}
        if fly and mapped is not None:
            np.save(self.out / "raw_fly" / ("frame_%06d.npy" % self.count), mapped[np.abs(mapped[:, 2]) > 10.0])
        self.frames.write(json.dumps(row) + "\n")
        self.frames.flush()
        self.count += 1
        if self.count % 50 == 0:
            self.write_meta()

    def write_meta(self):
        meta = {"frames": self.count, "duration_s": round(time.time() - self.started, 1),
                "phase_end": self.phase,
                "static_edges": ["%s<- %s" % k for k in sorted(self.tf_static)],
                "odom_first": self.odom_first}
        (self.out / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")

    def stop(self):
        for stream in (self.frames, self.odom, self.gt, self.clock):
            stream.close()
        self.write_meta()
        print((self.out / "meta.json").read_text(), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--duration", type=float, default=120.0)
    args = parser.parse_args()
    rospy.init_node("lio_sensor_capture", anonymous=True)
    rec = Recorder(args.out, args.duration)
    rospy.Subscriber("/tf_static", TFMessage, rec.on_tf, queue_size=10)
    rospy.Subscriber("/tf", TFMessage, rec.on_tf, queue_size=50)
    from rosgraph_msgs.msg import Clock
    rospy.Subscriber("/clock", Clock, rec.on_clock, queue_size=50)
    rospy.Subscriber("/cmd_vel", Twist, rec.on_cmd, queue_size=50)
    rospy.Subscriber("/Odometry", Odometry, rec.on_odom, queue_size=20)
    rospy.Subscriber("/sim/odom_gt", Odometry, rec.on_gt, queue_size=20)
    rospy.Subscriber("/rslidar_points", PointCloud2, rec.on_cloud, queue_size=5)
    timer = rospy.Timer(rospy.Duration(max(1.0, args.duration)),
                        lambda _evt: rospy.signal_shutdown("capture duration reached"),
                        oneshot=True)
    try:
        rospy.spin()
    finally:
        timer.shutdown()
        rec.stop()


if __name__ == "__main__":
    main()