#!/usr/bin/env python3
"""lio_offline_bag_deskew_extract.py — T-20261209-12：回放录包 → 紧凑 jsonl。

输入：
  --replay-bag  本次回放录到的 bag（/Odometry /cloud_registered /sim/odom_gt）
  --src-bag     原始转向 bag（只读取 /cmd_vel 相位、/livox/imu 时戳、/Odometry 实跑参考）
输出（写入 --out，供 lio_t54_update_analysis.py 与 lio_offline_bag_deskew_summary.py 使用）：
  gt.jsonl / odom.jsonl / src_odom.jsonl / cloud_meta.jsonl / imu.jsonl / cmd.jsonl / extract_meta.json

口径说明：
  * gt/odom/src_odom 与 lio_turn_capture.py 同形（stamp/frame/p/q/rpy_deg）。
  * cmd.jsonl 的 phase 由原始 bag 的 /cmd_vel（Twist 无头，用 bag 记录时间＝仿真时间）按 vx/wz 推出；
    该话题**不在回放中播放**，仅用于复现 T-54 的相位窗口。
  * imu.jsonl 只保留 wall/stamp 且 wall==stamp（恒等映射）：T-54 只用 imu 的 wall→stamp 插值把相位
    换算到仿真时间，恒等映射使相位直接落在仿真时间轴上；不保留陀螺/姿态（本次指标不需要）。
  * /cloud_registered 只保留逐帧点数与布局，不保留点云本体（留存边界，见 README）。
"""
import argparse
import json
import math
import os
import sys

import rosbag


def rpy_deg(q):
    x, y, z, w = q
    sinr = 2.0 * (w * x + y * z)
    cosr = 1.0 - 2.0 * (x * x + y * y)
    roll = math.atan2(sinr, cosr)
    sinp = 2.0 * (w * y - z * x)
    pitch = math.asin(max(-1.0, min(1.0, sinp)))
    siny = 2.0 * (w * z + x * y)
    cosy = 1.0 - 2.0 * (y * y + z * z)
    yaw = math.atan2(siny, cosy)
    return [round(math.degrees(roll), 4), round(math.degrees(pitch), 4), round(math.degrees(yaw), 4)]


def pose_row(stamp, msg):
    p = msg.pose.pose.position
    q = msg.pose.pose.orientation
    qq = [q.x, q.y, q.z, q.w]
    return {"stamp": round(stamp, 9), "frame": msg.header.frame_id,
            "p": [p.x, p.y, p.z], "q": qq, "rpy_deg": rpy_deg(qq)}


def write_jsonl(path, rows):
    with open(path, 'w', encoding='utf-8') as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + '\n')


def read_poses(bag_path, topic):
    rows = []
    with rosbag.Bag(bag_path) as bag:
        for _, msg, _ in bag.read_messages(topics=[topic]):
            rows.append(pose_row(msg.header.stamp.to_sec(), msg))
    rows.sort(key=lambda r: r['stamp'])
    return rows


def read_cloud_meta(bag_path, topic):
    rows = []
    with rosbag.Bag(bag_path) as bag:
        for _, msg, _ in bag.read_messages(topics=[topic]):
            rows.append({"stamp": round(msg.header.stamp.to_sec(), 9),
                         "frame": msg.header.frame_id,
                         "n_points": int(msg.width) * int(msg.height),
                         "point_step": int(msg.point_step),
                         "data_bytes": len(msg.data),
                         "fields": [f.name for f in msg.fields]})
    rows.sort(key=lambda r: r['stamp'])
    return rows


def classify(vx, wz, seen):
    if abs(wz) > 0.05:
        return 'turn'
    if vx > 0.05:
        return 'back' if 'turn' in seen else 'out'
    return 'pre' if not seen else 'post'


def read_cmd(bag_path, topic):
    rows = []
    with rosbag.Bag(bag_path) as bag:
        for _, msg, t in bag.read_messages(topics=[topic]):
            rows.append((t.to_sec(), float(msg.linear.x), float(msg.angular.z)))
    rows.sort(key=lambda r: r[0])
    out, seen, prev = [], set(), None
    for stamp, vx, wz in rows:
        ph = classify(vx, wz, seen)
        seen.add(ph)
        out.append({"wall": round(stamp, 9), "stamp": round(stamp, 9),
                    "vx": vx, "wz": wz, "phase": ph})
        prev = ph
    bounds, last = [], None
    for r in out:
        if r['phase'] != last:
            bounds.append({"phase": r['phase'], "stamp": r['stamp'], "vx": r['vx'], "wz": r['wz']})
            last = r['phase']
    return out, bounds


def read_imu_stamps(bag_path, topic):
    rows = []
    with rosbag.Bag(bag_path) as bag:
        for _, msg, _ in bag.read_messages(topics=[topic]):
            s = msg.header.stamp.to_sec()
            rows.append({"wall": round(s, 9), "stamp": round(s, 9)})
    rows.sort(key=lambda r: r['stamp'])
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--replay-bag', default='')
    ap.add_argument('--src-bag', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    meta = {"src_bag": os.path.abspath(a.src_bag),
            "replay_bag": os.path.abspath(a.replay_bag) if a.replay_bag else None,
            "identity_wall_equals_stamp": True,
            "cmd_source": "src_bag /cmd_vel（未在回放中播放）",
            "cloud_retained": "仅逐帧点数/布局，未保留点云本体"}

    if a.replay_bag:
        gt = read_poses(a.replay_bag, '/sim/odom_gt')
        odom = read_poses(a.replay_bag, '/Odometry')
        cloud = read_cloud_meta(a.replay_bag, '/cloud_registered')
        write_jsonl(os.path.join(a.out, 'gt.jsonl'), gt)
        write_jsonl(os.path.join(a.out, 'odom.jsonl'), odom)
        write_jsonl(os.path.join(a.out, 'cloud_meta.jsonl'), cloud)
        meta["replay_counts"] = {"gt": len(gt), "odom": len(odom), "cloud": len(cloud)}

    src_odom = read_poses(a.src_bag, '/Odometry')
    write_jsonl(os.path.join(a.out, 'src_odom.jsonl'), src_odom)
    cmd, bounds = read_cmd(a.src_bag, '/cmd_vel')
    write_jsonl(os.path.join(a.out, 'cmd.jsonl'), cmd)
    imu = read_imu_stamps(a.src_bag, '/livox/imu')
    write_jsonl(os.path.join(a.out, 'imu.jsonl'), imu)
    meta["src_counts"] = {"src_odom": len(src_odom), "cmd": len(cmd), "imu": len(imu)}
    meta["phase_bounds_from_cmd"] = bounds

    with open(os.path.join(a.out, 'extract_meta.json'), 'w', encoding='utf-8') as fh:
        json.dump(meta, fh, ensure_ascii=False, indent=1)
        fh.write('\n')
    print(json.dumps(meta, ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
