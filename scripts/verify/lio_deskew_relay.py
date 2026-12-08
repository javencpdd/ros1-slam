#!/usr/bin/env python3
"""lio_deskew_relay.py — 点云 time 字段单变量中继（T-62）。

time' = tmax - K * (tmax - time)：
  K=1 原消息直接转发（字节等价）；K=0 全部置为帧尾 tmax（帧内 deskew no-op）。
header/其他字段/点原样；逐帧 JSONL 记录输入/输出统计与订阅数。
用法：python3 lio_deskew_relay.py --in /rslidar_points --out /rslidar_points_dsk --k 0 --log <jsonl>
"""
import argparse
import json
import signal
import sys

import numpy as np
import rospy
from sensor_msgs.msg import PointCloud2

LOG = None
STATE = {"n": 0, "max_subs": 0, "in_nonzero": 0, "out_nonzero": 0}


def log(row):
    if LOG:
        LOG.write(json.dumps(row, ensure_ascii=False) + "\n")
        LOG.flush()


def field_time(msg):
    for f in msg.fields:
        if f.name == "time":
            return f.offset, f.datatype
    return None, None


def main():
    global LOG
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", default="/rslidar_points")
    ap.add_argument("--out", dest="out", default="/rslidar_points_dsk")
    ap.add_argument("--k", type=float, required=True)
    ap.add_argument("--log", required=True)
    a = ap.parse_args()
    LOG = open(a.log, "w", buffering=1)
    rospy.init_node("lio_deskew_relay", anonymous=True)
    pub = rospy.Publisher(a.out, PointCloud2, queue_size=10)

    def cb(msg):
        off, dtype = field_time(msg)
        if off is None or dtype != 7:
            pub.publish(msg)
            log({"seq": STATE["n"], "skip": "no_time"})
            STATE["n"] += 1
            return
        n = int(msg.width * msg.height)
        row = {"seq": STATE["n"], "k": a.k, "n": n}
        if a.k == 1.0:
            pub.publish(msg)
            row["passthrough"] = True
        else:
            raw = np.frombuffer(msg.data, dtype=np.uint8).reshape(n, msg.point_step).copy()
            times = raw[:, off:off + 4].copy().view("<f4").reshape(-1).astype(np.float64)
            tmax = float(times.max())
            out_t = (tmax - a.k * (tmax - times)).astype("<f4")
            raw[:, off:off + 4] = out_t.view(np.uint8).reshape(n, 4)
            out = PointCloud2(header=msg.header, height=msg.height, width=msg.width,
                              fields=msg.fields, is_bigendian=msg.is_bigendian,
                              point_step=msg.point_step, row_step=msg.row_step,
                              data=raw.tobytes(), is_dense=msg.is_dense)
            pub.publish(out)
            row.update({"tmin": round(float(times.min()), 6), "tmax": round(tmax, 6),
                        "in_nonzero": int(np.count_nonzero(times)),
                        "out_tmin": round(float(out_t.min()), 6),
                        "out_tmax": round(float(out_t.max()), 6),
                        "out_nonzero": int(np.count_nonzero(out_t))})
            STATE["in_nonzero"] += row["in_nonzero"]
            STATE["out_nonzero"] += row["out_nonzero"]
        row["subs"] = int(pub.get_num_connections())
        STATE["max_subs"] = max(STATE["max_subs"], row["subs"])
        log(row)
        STATE["n"] += 1

    rospy.Subscriber(a.inp, PointCloud2, cb, queue_size=20, buff_size=2 ** 26)

    def stop(*_):
        rospy.signal_shutdown("done")

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    rospy.spin()
    summary = {"k": a.k, "frames": STATE["n"], "max_subs": STATE["max_subs"],
               "in_nonzero": STATE["in_nonzero"], "out_nonzero": STATE["out_nonzero"]}
    with open(a.log + ".summary.json", "w") as fh:
        json.dump(summary, fh, indent=1)
    print(json.dumps(summary), flush=True)
    LOG.close()


if __name__ == "__main__":
    try:
        main()
    except rospy.ROSInterruptException:
        sys.exit(0)