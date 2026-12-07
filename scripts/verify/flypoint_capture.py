#!/usr/bin/env python3
"""Record Stage A clouds/poses/commands for flypoint attribution.

Verification tool only: subscribes and writes evidence, never publishes commands
or changes production/LIO parameters.
"""
import argparse
import json
import math
import os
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
    if not all(name in fields for name in ("x", "y", "z")):
        return None
    count = msg.width * msg.height
    if count <= 0 or len(msg.data) < count * msg.point_step:
        return None
    raw = np.frombuffer(msg.data, dtype=np.uint8, count=count * msg.point_step)
    raw = raw.reshape(count, msg.point_step)
    axes = []
    for name in ("x", "y", "z"):
        field = fields[name]
        if field.datatype == 7:
            values = raw[:, field.offset:field.offset + 4].copy().view("<f4").reshape(-1)
        elif field.datatype == 6:
            values = raw[:, field.offset:field.offset + 8].copy().view("<f8").reshape(-1)
        else:
            return None
        axes.append(values.astype(np.float32))
    return np.stack(axes, axis=1)


def quat_matrix(x, y, z, w):
    norm = x * x + y * y + z * z + w * w
    if norm <= 0:
        return None
    s = 2.0 / norm
    return np.array([
        [1 - s * (y * y + z * z), s * (x * y - z * w), s * (x * z + y * w)],
        [s * (x * y + z * w), 1 - s * (x * x + z * z), s * (y * z - x * w)],
        [s * (x * z - y * w), s * (y * z + x * w), 1 - s * (x * x + y * y)],
    ], dtype=np.float64)


class Recorder:
    def __init__(self, out, duration):
        self.out = Path(out)
        self.out.mkdir(parents=True, exist_ok=True)
        (self.out / "fly").mkdir(exist_ok=True)
        (self.out / "raw_fly").mkdir(exist_ok=True)
        self.duration = duration
        self.started = time.time()
        self.frames = (self.out / "frames.jsonl").open("w")
        self.poses = (self.out / "poses.jsonl").open("w")
        self.cmds = (self.out / "cmd.jsonl").open("w")
        self.tf_static = {}
        self.phase = "pre"
        self.turn_seen = False
        self.last_cmd = (0.0, 0.0)
        self.latest_gt = None
        self.latest_lio = None
        self.frame_index = 0
        self.raw = {}

    def on_tf(self, msg):
        for tr in msg.transforms:
            key = (tr.header.frame_id, tr.child_frame_id)
            self.tf_static[key] = {
                "p": [tr.transform.translation.x, tr.transform.translation.y, tr.transform.translation.z],
                "q": [tr.transform.rotation.x, tr.transform.rotation.y,
                      tr.transform.rotation.z, tr.transform.rotation.w],
            }
        (self.out / "tf_static.json").write_text(json.dumps(
            {"%s<- %s" % key: value for key, value in sorted(self.tf_static.items())}, indent=2))

    def on_cmd(self, msg):
        vx, wz = msg.linear.x, msg.angular.z
        self.last_cmd = (vx, wz)
        self.cmds.write(json.dumps({"wall": time.time(), "vx": vx, "wz": wz}) + "\n")
        if self.phase == "pre" and vx > 0.1:
            self.phase = "out"
        elif self.phase == "out" and abs(wz) > 0.2:
            self.phase = "turn"
            self.turn_seen = True
        elif self.phase == "turn" and abs(wz) < 0.05 and vx > 0.1:
            self.phase = "back"
        elif self.phase == "back" and abs(vx) < 0.05 and abs(wz) < 0.05:
            self.phase = "post"

    def on_gt(self, msg):
        self.latest_gt = msg
        p = msg.pose.pose.position
        self.poses.write(json.dumps({"wall": time.time(), "stamp": msg.header.stamp.to_sec(),
                                     "topic": "gt", "x": p.x, "y": p.y, "z": p.z}) + "\n")

    def on_lio(self, msg):
        self.latest_lio = msg
        p = msg.pose.pose.position
        self.poses.write(json.dumps({"wall": time.time(), "stamp": msg.header.stamp.to_sec(),
                                     "topic": "lio", "x": p.x, "y": p.y, "z": p.z}) + "\n")

    def on_raw(self, msg):
        points = cloud_xyz(msg)
        if points is None:
            return
        stamp = msg.header.stamp.to_sec()
        fly = np.abs(points[:, 2]) > 10.0
        key = round(stamp, 3)
        self.raw[key] = {
            "stamp": stamp,
            "frame_id": msg.header.frame_id,
            "total": int(len(points)),
            "fly": int(fly.sum()),
            "fly_points": points[fly] if fly.any() else None,
        }
        cutoff = stamp - 5.0
        for old in [k for k in self.raw if k < cutoff]:
            self.raw.pop(old, None)

    def match_raw(self, stamp):
        if not self.raw:
            return None
        key = min(self.raw, key=lambda k: abs(k - stamp))
        if abs(key - stamp) > 0.2:
            return None
        return self.raw[key]

    def to_map(self, points, frame_id):
        if frame_id in ("map", "world"):
            return points, True, None
        tr = self.tf_static.get(("map", frame_id)) or self.tf_static.get(("world", frame_id))
        if not tr:
            return None, False, "no_static_map_to_" + str(frame_id)
        rot = quat_matrix(*tr["q"])
        if rot is None:
            return None, False, "bad_quaternion"
        translated = points.astype(np.float64) @ rot.T + np.array(tr["p"], dtype=np.float64)
        return translated.astype(np.float32), True, None

    def on_cloud(self, msg):
        if time.time() - self.started > self.duration:
            return
        points = cloud_xyz(msg)
        if points is None:
            return
        fly = np.abs(points[:, 2]) > 10.0
        fly_count = int(fly.sum())
        mapped, ok, reason = self.to_map(points[fly], msg.header.frame_id)
        record = {
            "index": self.frame_index,
            "wall": time.time(),
            "stamp": msg.header.stamp.to_sec(),
            "frame_id": msg.header.frame_id,
            "total": int(len(points)),
            "fly": fly_count,
            "phase": self.phase,
            "mapped": bool(ok),
            "map_error": reason,
        }
        raw = self.match_raw(msg.header.stamp.to_sec())
        if raw is None:
            record["raw_missing"] = True
        else:
            record.update({
                "raw_stamp": raw["stamp"],
                "raw_dt": round(raw["stamp"] - msg.header.stamp.to_sec(), 3),
                "raw_frame_id": raw["frame_id"],
                "raw_total": raw["total"],
                "raw_fly": raw["fly"],
            })
            if raw["fly"] and self.frame_index < 100000:
                np.save(self.out / "raw_fly" / ("frame_%06d.npy" % self.frame_index),
                        raw["fly_points"])
        if fly_count and ok:
            np.save(self.out / "fly" / ("frame_%06d.npy" % self.frame_index), mapped)
            record["fly_min"] = [round(float(v), 3) for v in mapped.min(axis=0)]
            record["fly_max"] = [round(float(v), 3) for v in mapped.max(axis=0)]
            record["fly_centroid"] = [round(float(v), 3) for v in mapped.mean(axis=0)]
        self.frames.write(json.dumps(record) + "\n")
        self.frames.flush()
        self.frame_index += 1

    def stop(self):
        for stream in (self.frames, self.poses, self.cmds):
            stream.close()
        meta = {
            "frames": self.frame_index,
            "phase_end": self.phase,
            "duration_s": round(time.time() - self.started, 1),
            "static_edges": ["%s<- %s" % key for key in sorted(self.tf_static)],
            "install_prefix": os.environ.get("NAV_INSTALL_PREFIX", ""),
            "git_head": os.environ.get("FLYPOINT_GIT_HEAD", ""),
        }
        (self.out / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")
        print(json.dumps(meta, indent=2), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--duration", type=float, default=150.0)
    args = parser.parse_args()
    rospy.init_node("flypoint_capture", anonymous=True)
    rec = Recorder(args.out, args.duration)
    rospy.Subscriber("/tf_static", TFMessage, rec.on_tf, queue_size=10)
    rospy.Subscriber("/cmd_vel", Twist, rec.on_cmd, queue_size=50)
    rospy.Subscriber("/sim/odom_gt", Odometry, rec.on_gt, queue_size=10)
    rospy.Subscriber("/Odometry", Odometry, rec.on_lio, queue_size=10)
    rospy.Subscriber("/rslidar_points", PointCloud2, rec.on_raw, queue_size=5)
    rospy.Subscriber("/cloud_registered", PointCloud2, rec.on_cloud, queue_size=5)
    try:
        rospy.spin()
    finally:
        rec.stop()


if __name__ == "__main__":
    main()