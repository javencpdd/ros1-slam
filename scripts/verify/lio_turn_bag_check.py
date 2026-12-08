#!/usr/bin/env python3
"""lio_turn_bag_check.py — 原始 bag 转向窗覆盖检查（T-20261209-04）。

按消息头 stamp（仿真时间）统计必需话题在转向窗内的条数与最大间隔；
/tf_static 为 latched 静态件，仅要求存在。输出 JSON 供证据引用。
用法：python3 lio_turn_bag_check.py --bag <turn_raw.bag> --out <bag_check.json> [--lo 20] [--hi 45]
"""
import argparse
import json

import rosbag

TOPICS = ["/clock", "/rslidar_points", "/livox/imu", "/sim/odom_gt", "/Odometry",
          "/tf", "/tf_static", "/cloud_registered", "/cmd_vel"]
GAP_TOPICS = ["/rslidar_points", "/livox/imu", "/sim/odom_gt", "/Odometry",
              "/tf", "/cloud_registered"]


def stamp_of(topic, msg):
    if topic == "/clock":
        return msg.clock.to_sec()
    if topic in ("/tf", "/tf_static") and getattr(msg, "transforms", None):
        return msg.transforms[0].header.stamp.to_sec()
    if hasattr(msg, "header"):
        return msg.header.stamp.to_sec()
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bag", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--lo", type=float, default=20.0)
    ap.add_argument("--hi", type=float, default=45.0)
    a = ap.parse_args()

    bag = rosbag.Bag(a.bag)
    counts = {t: 0 for t in TOPICS}
    stamps = {t: [] for t in TOPICS}
    first = {t: None for t in TOPICS}
    last = {t: None for t in TOPICS}
    for topic, msg, _t in bag.read_messages(topics=TOPICS):
        counts[topic] += 1
        st = stamp_of(topic, msg)
        if st is None:
            continue
        stamps[topic].append(st)
        if first[topic] is None or st < first[topic]:
            first[topic] = st
        if last[topic] is None or st > last[topic]:
            last[topic] = st
    info = {"path": a.bag, "duration_s": round(bag.get_end_time() - bag.get_start_time(), 3),
            "window": [a.lo, a.hi], "topics": {}}
    overall = True
    for t in TOPICS:
        ss = sorted(s for s in stamps[t] if a.lo <= s <= a.hi)
        gaps = [round(ss[i + 1] - ss[i], 4) for i in range(len(ss) - 1)]
        max_gap = max(gaps) if gaps else None
        if t in ("/tf_static", "/cmd_vel"):
            ok = counts[t] > 0
        else:
            ok = bool(ss) and (max_gap is not None and max_gap <= 0.5)
        overall = overall and ok
        info["topics"][t] = {"total": counts[t], "in_window": len(ss), "max_gap_s": max_gap,
                             "first": round(first[t], 3) if first[t] is not None else None,
                             "last": round(last[t], 3) if last[t] is not None else None,
                             "ok": ok}
    info["pass"] = overall
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump(info, fh, ensure_ascii=False, indent=1)
    print(json.dumps(info, ensure_ascii=False, indent=1))
    return 0 if overall else 1


if __name__ == "__main__":
    raise SystemExit(main())