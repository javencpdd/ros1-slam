#!/usr/bin/env python3
"""lio_real_bag_extract.py — 从真机 bag 抽取 LIO 输入契约读数（只读，无回放）。

在装有 ROS1 的容器内运行：读取 /livox/imu（sensor_msgs/Imu）、/Odometry、
/rslidar_points（sensor_msgs/PointCloud2）与 /tf_static，输出：
  - real_imu_turn.jsonl   转向窗 ±2 s 的逐帧 IMU（stamp/acc/gyro）
  - real_cloud_frames.jsonl 每帧点数与 time/timestamp 字段统计
  - real_cloud_fields.json  PointCloud2 字段签名（逐帧一致性）
  - real_odom_turn.jsonl  转向窗 ±2 s 的在线里程计
  - real_meta.json        bag 身份、帧数、转向窗定义与 yaw 峰值、全段/转向窗 IMU 统计（L1 O2）

用法（容器内）：
  source /opt/ros/noetic/setup.bash
  python3 lio_real_bag_extract.py --bag /tmp/lio_simreal/lite3_turn_20261208.bag \
      --out /opt/ros1-slam/note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_lio_simreal
"""
import argparse
import hashlib
import json
import math
import os


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def yaw_of(q):
    x, y, z, w = q
    return math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))


def quat_rpy(q):
    x, y, z, w = q
    roll = math.atan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y))
    pitch = math.asin(max(-1.0, min(1.0, 2 * (w * y - z * x))))
    yaw = math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))
    return [math.degrees(v) for v in (roll, pitch, yaw)]


def field_stats(msg, name, np):
    fields = {f.name: f for f in msg.fields}
    f = fields.get(name)
    if f is None:
        return None
    count = int(msg.width * msg.height)
    if count <= 0 or f.datatype not in (7, 8, 5, 6, 4):
        return {'present': True, 'datatype': int(f.datatype), 'bad_layout': True}
    raw = np.frombuffer(msg.data, dtype=np.uint8, count=count * msg.point_step)
    raw = raw.reshape(count, msg.point_step)
    if f.datatype == 7:
        vals = raw[:, f.offset:f.offset + 4].copy().view('<f4').reshape(-1)
    elif f.datatype == 8:
        vals = raw[:, f.offset:f.offset + 8].copy().view('<f8').reshape(-1)
    elif f.datatype == 5:
        vals = raw[:, f.offset:f.offset + 4].copy().view('<u4').reshape(-1)
    elif f.datatype == 6:
        vals = raw[:, f.offset:f.offset + 2].copy().view('<u2').reshape(-1)
    else:
        vals = raw[:, f.offset:f.offset + 1].reshape(-1)
    return {'present': True, 'datatype': int(f.datatype),
            'min': round(float(np.min(vals)), 6), 'max': round(float(np.max(vals)), 6),
            'nonzero': int(np.count_nonzero(vals))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--bag', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--turn-threshold', type=float, default=0.3, help='rad/s')
    ap.add_argument('--full', action='store_true',
                    help='另写 real_imu_all.jsonl / real_odom_all.jsonl（全段，供分相位对照）')
    a = ap.parse_args()

    import rosbag
    import numpy as np

    os.makedirs(a.out, exist_ok=True)
    meta = {'bag': os.path.abspath(a.bag), 'sha256': sha256_file(a.bag)}
    bag = rosbag.Bag(a.bag)
    meta['duration_s'] = round(bag.get_end_time() - bag.get_start_time(), 3)
    meta['topics'] = {t: n for t, n in bag.get_type_and_topic_info().topics.items()}

    imu = []   # (stamp, ax,ay,az, wx,wy,wz, frame, orient_present)
    odom = []  # (stamp, x,y,z, qx..qw, frame, child)
    cloud_rows = []
    field_sigs = set()
    imu_frames = set()
    for topic, msg, _t in bag.read_messages(topics=['/livox/imu', '/Odometry', '/rslidar_points']):
        if topic == '/livox/imu':
            la, av = msg.linear_acceleration, msg.angular_velocity
            stamp = msg.header.stamp.to_sec()
            imu.append((stamp, la.x, la.y, la.z, av.x, av.y, av.z))
            imu_frames.add(msg.header.frame_id)
        elif topic == '/Odometry':
            p, q = msg.pose.pose.position, msg.pose.pose.orientation
            odom.append((msg.header.stamp.to_sec(), p.x, p.y, p.z,
                         q.x, q.y, q.z, q.w, msg.header.frame_id, msg.child_frame_id))
        else:
            fields = [(f.name, f.offset, f.datatype, f.count) for f in msg.fields]
            field_sigs.add(tuple(fields))
            n = int(msg.width * msg.height)
            row = {'stamp': round(msg.header.stamp.to_sec(), 6), 'n': n,
                   'point_step': int(msg.point_step), 'frame': msg.header.frame_id}
            for name in ('time', 'timestamp', 'offset_time', 't'):
                st = field_stats(msg, name, np)
                if st is not None:
                    row[name] = st
            cloud_rows.append(row)
    bag.close()

    imu.sort()
    odom.sort()
    meta['counts'] = {'imu': len(imu), 'odom': len(odom), 'cloud': len(cloud_rows)}
    meta['imu_frames'] = sorted(imu_frames)
    meta['cloud_field_signatures'] = [list(s) for s in field_sigs]
    meta['odom_frames'] = [odom[0][8:10], odom[-1][8:10]] if odom else None

    # 转向窗：在线 odom 的 yaw 速率峰值，|rate|>阈值 的连续段（前后各扩 1 s）
    rates = []
    for i in range(1, len(odom)):
        dt = odom[i][0] - odom[i - 1][0]
        if dt <= 0 or dt > 0.5:
            continue
        dy = yaw_of(odom[i][4:8]) - yaw_of(odom[i - 1][4:8])
        dy = (dy + math.pi) % (2 * math.pi) - math.pi
        rates.append((odom[i][0], dy / dt))
    peak_t, peak_rate = max(rates, key=lambda x: abs(x[1])) if rates else (None, 0.0)
    turn_lo = turn_hi = peak_t
    for t, r in rates:
        if abs(r) > a.turn_threshold and abs(t - peak_t) < 10.0:
            turn_lo = min(turn_lo, t)
            turn_hi = max(turn_hi, t)
    meta['turn'] = {'threshold_rps': a.turn_threshold,
                    'peak_t': round(peak_t, 3) if peak_t else None,
                    'peak_rate_rps': round(peak_rate, 3),
                    'window_s': [round(turn_lo - 1.0, 3), round(turn_hi + 1.0, 3)]}

    def stats(rows, lo, hi):
        sel = [r for r in rows if lo <= r[0] <= hi]
        if not sel:
            return None
        acc = np.array([[r[1], r[2], r[3]] for r in sel])
        gyr = np.array([[r[4], r[5], r[6]] for r in sel])
        an = np.linalg.norm(acc, axis=1)
        gn = np.linalg.norm(gyr, axis=1)
        return {'n': len(sel),
                'acc_norm_mean': round(float(an.mean()), 4), 'acc_norm_std': round(float(an.std()), 4),
                'acc_norm_min': round(float(an.min()), 4), 'acc_norm_max': round(float(an.max()), 4),
                'gyro_norm_mean': round(float(gn.mean()), 4), 'gyro_norm_max': round(float(gn.max()), 4),
                'gyro_z_mean': round(float(gyr[:, 2].mean()), 4),
                'acc_mean': [round(float(v), 4) for v in acc.mean(axis=0)],
                'gyro_mean': [round(float(v), 4) for v in gyr.mean(axis=0)]}

    lo, hi = (meta['turn']['window_s'] if peak_t else (0, 0))
    meta['imu_stats_all'] = stats(imu, imu[0][0], imu[-1][0]) if imu else None
    meta['imu_stats_turn'] = stats(imu, lo, hi) if imu else None
    meta['odom_turn'] = {'yaw_rate_peak': round(peak_rate, 4)}
    if odom:
        sel = [r for r in odom if lo <= r[0] <= hi]
        if sel:
            rpy = np.array([quat_rpy(r[4:8]) for r in sel])
            meta['odom_turn'].update({
                'n': len(sel),
                'rpy_range_deg': [[round(float(rpy[:, k].min()), 2),
                                   round(float(rpy[:, k].max()), 2)] for k in range(3)],
            })

    def dump_jsonl(name, rows):
        with open(os.path.join(a.out, name), 'w', encoding='utf-8') as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=True) + '\n')

    if a.full:
        dump_jsonl('real_imu_all.jsonl', [
            {'stamp': round(r[0], 6), 'acc': [round(v, 6) for v in r[1:4]],
             'gyro': [round(v, 6) for v in r[4:7]]} for r in imu])
        dump_jsonl('real_odom_all.jsonl', [
            {'stamp': round(r[0], 6), 'p': [round(v, 6) for v in r[1:4]],
             'q': [round(v, 8) for v in r[4:8]]} for r in odom])
    dump_jsonl('real_imu_turn.jsonl', [
        {'stamp': round(r[0], 6), 'acc': [round(v, 6) for v in r[1:4]],
         'gyro': [round(v, 6) for v in r[4:7]]}
        for r in imu if lo <= r[0] <= hi])
    dump_jsonl('real_cloud_frames.jsonl', cloud_rows)
    dump_jsonl('real_odom_turn.jsonl', [
        {'stamp': round(r[0], 6), 'p': [round(v, 6) for v in r[1:4]],
         'q': [round(v, 8) for v in r[4:8]]}
        for r in odom if lo <= r[0] <= hi])
    with open(os.path.join(a.out, 'real_cloud_fields.json'), 'w', encoding='utf-8') as fh:
        json.dump({'signatures': [list(s) for s in field_sigs],
                   'n_frames': len(cloud_rows)}, fh, ensure_ascii=False, indent=1)
    with open(os.path.join(a.out, 'real_meta.json'), 'w', encoding='utf-8') as fh:
        json.dump(meta, fh, ensure_ascii=False, indent=1)
    print('extracted', a.out)
    print(json.dumps({k: meta[k] for k in ('counts', 'imu_frames', 'turn') if k in meta},
                     ensure_ascii=False))


if __name__ == '__main__':
    main()