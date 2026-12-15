#!/usr/bin/env python3
"""第二层 EST 链受控探针：EST/GT 配对、原始 Odom 对照、T1∘Odom∘T2 不变式。

字段定义见同目录 `m2_est_chain_probe_fields.md`。本探针只读，不改任何阈值、
不注入数据、不把 GT 送进位姿；GT 只用于事后统计配对。

用法（容器内，链路已起）：
  m2_est_chain_probe.py --seconds 120 \
      --out /tmp/m2_est_chain_probe.json \
      --raw-out /tmp/m2_est_chain_probe.raw.jsonl
"""
import argparse
import bisect
import hashlib
import json
import math
import os
import socket
import statistics
import subprocess
import sys
import time
import traceback

SCHEMA = "m2_est_chain_probe/2"
SCRIPT_PATH = os.path.abspath(__file__)
FIELD_DOC = "scripts/verify/m2_est_chain_probe_fields.md"
DEFAULT_TOPICS = {
    "cloud": "/rslidar_points",
    "imu": "/livox/imu",
    "odom": "/Odometry",
    "est": "/nav/local/pose",
    "gt": "/sim/odom_gt",
    "status": "/nav/local/localization_status",
}


# ---------------------------------------------------------------- pure helpers
def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def stamp_key(value):
    return round(float(value), 3)


def quat_to_matrix(q):
    x, y, z, w = [float(v) for v in q]
    norm = math.sqrt(x * x + y * y + z * z + w * w)
    if norm <= 0.0:
        raise ValueError("zero quaternion")
    x, y, z, w = x / norm, y / norm, z / norm, w / norm
    return [
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ]


def pose_to_matrix(xyz, quat):
    rot = quat_to_matrix(quat)
    matrix = [[0.0] * 4 for _ in range(4)]
    for row in range(3):
        for col in range(3):
            matrix[row][col] = rot[row][col]
        matrix[row][3] = float(xyz[row])
    matrix[3][3] = 1.0
    return matrix


def matmul(left, right):
    return [[sum(left[row][k] * right[k][col] for k in range(4))
             for col in range(4)] for row in range(4)]


def transform_point(matrix, point):
    x, y, z = [float(v) for v in point]
    return (
        matrix[0][0] * x + matrix[0][1] * y + matrix[0][2] * z + matrix[0][3],
        matrix[1][0] * x + matrix[1][1] * y + matrix[1][2] * z + matrix[1][3],
        matrix[2][0] * x + matrix[2][1] * y + matrix[2][2] * z + matrix[2][3],
    )


def matrix_rpy_deg(matrix):
    yaw = math.atan2(matrix[1][0], matrix[0][0])
    pitch = math.asin(max(-1.0, min(1.0, -matrix[2][0])))
    roll = math.atan2(matrix[2][1], matrix[2][2])
    return [round(math.degrees(v), 3) for v in (roll, pitch, yaw)]


def stats(values):
    values = [float(v) for v in values]
    if not values:
        return {"n": 0, "mean": None, "std": None, "min": None, "max": None}
    return {
        "n": len(values),
        "mean": round(statistics.mean(values), 4),
        "std": round(statistics.pstdev(values), 4),
        "min": round(min(values), 4),
        "max": round(max(values), 4),
    }


def ols_slope(xs, ys):
    if len(xs) < 2:
        return None
    mean_x = statistics.mean(xs)
    mean_y = statistics.mean(ys)
    denom = sum((x - mean_x) ** 2 for x in xs)
    if denom <= 0.0:
        return None
    return round(sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys)) / denom, 6)


def index_by_stamp(records):
    indexed = {}
    for record in records:
        indexed[stamp_key(record["stamp"])] = record
    return dict(sorted(indexed.items()))


def rate_hz(stamps):
    stamps = sorted(stamp_key(v) for v in stamps)
    if len(stamps) < 2:
        return 0.0
    span = stamps[-1] - stamps[0]
    if span <= 0.0:
        return 0.0
    return round((len(stamps) - 1) / span, 3)


def nearest_key(keys, target):
    if not keys:
        return None
    pos = bisect.bisect_left(keys, target)
    candidates = []
    if pos < len(keys):
        candidates.append(keys[pos])
    if pos > 0:
        candidates.append(keys[pos - 1])
    return min(candidates, key=lambda key: (abs(key - target), key))


def pair_by_stamp(est_index, other_index, tol):
    keys = sorted(other_index)
    pairs = []
    for est_key in sorted(est_index):
        match = nearest_key(keys, est_key)
        if match is not None and abs(match - est_key) <= tol:
            pairs.append((est_key, match))
    return pairs


def steady_start_stamp(est_index, skip_s):
    if not est_index:
        return None
    return min(est_index) + float(skip_s)


def _pos(record):
    return record["pos"]


def summarize(est_raw, gt_raw, odom_raw, cloud_stamps, cloud_points,
              imu_stamps, status_msgs, tf_edges, tf_matrices, args,
              started_wall, finished_wall, identity):
    est_index = index_by_stamp(est_raw)
    gt_index = index_by_stamp(gt_raw)
    odom_index = index_by_stamp(odom_raw)

    all_pairs = pair_by_stamp(est_index, gt_index, args.pair_tol)
    steady_from = steady_start_stamp(est_index, args.skip)
    steady_pairs = [(ek, gk) for ek, gk in all_pairs
                    if steady_from is not None and ek >= steady_from]

    est_span = 0.0
    if est_index:
        keys = sorted(est_index)
        est_span = keys[-1] - keys[0]

    report = {
        "schema": SCHEMA,
        "identity": identity,
        "counts": {
            "cloud": len(cloud_stamps),
            "imu": len(imu_stamps),
            "est": len(est_index),
            "est_raw": len(est_raw),
            "gt": len(gt_index),
            "gt_raw": len(gt_raw),
            "odom": len(odom_index),
            "odom_raw": len(odom_raw),
            "status": len(status_msgs),
            "ok": sum(1 for item in status_msgs if item.get("ok") is True),
            "ok_false": sum(1 for item in status_msgs if item.get("ok") is False),
        },
        "hz": {
            "cloud": rate_hz(cloud_stamps),
            "imu": rate_hz(imu_stamps),
            "est": rate_hz(est_index.keys()),
            "gt": rate_hz(gt_index.keys()),
            "odom": rate_hz(odom_index.keys()),
        },
        "pairs": len(all_pairs),
        "pair_quality": round(len(all_pairs) / len(est_index), 3) if est_index else 0.0,
        "wall_s": round(float(finished_wall - started_wall), 2),
        "sim_span_s": round(est_span, 3),
        "skip_s": round(float(args.skip), 3),
        "est_gap_max_s": round(max((b - a for a, b in
                                    zip(sorted(est_index), sorted(est_index)[1:])),
                                   default=0.0), 3),
    }

    report["cloud_points"] = stats(cloud_points)
    report["est_z_all"] = stats([_pos(record)[2] for record in est_raw])
    report["gt_z_all"] = stats([_pos(record)[2] for record in gt_raw])
    report["raw_odom_z_all"] = stats([_pos(record)[2] for record in odom_raw])

    pair_rows = []
    for est_key, gt_key in steady_pairs:
        est_pos = _pos(est_index[est_key])
        gt_pos = _pos(gt_index[gt_key])
        odom_key = nearest_key(sorted(odom_index), est_key)
        odom_pos = None
        if odom_key is not None and abs(odom_key - est_key) <= args.pair_tol:
            odom_pos = _pos(odom_index[odom_key])
        pair_rows.append({
            "est_key": est_key,
            "gt_key": gt_key,
            "odom_key": odom_key if odom_pos is not None else None,
            "dx": est_pos[0] - gt_pos[0],
            "dy": est_pos[1] - gt_pos[1],
            "dz": est_pos[2] - gt_pos[2],
            "dxy": math.hypot(est_pos[0] - gt_pos[0], est_pos[1] - gt_pos[1]),
            "est_z": est_pos[2],
            "gt_z": gt_pos[2],
            "raw_z": odom_pos[2] if odom_pos is not None else None,
        })

    steady = {
        "n": len(pair_rows),
        "dx_signed": stats([row["dx"] for row in pair_rows]),
        "dy_signed": stats([row["dy"] for row in pair_rows]),
        "dxy": stats([row["dxy"] for row in pair_rows]),
        "dz": stats([row["dz"] for row in pair_rows]),
        "est_z": stats([row["est_z"] for row in pair_rows]),
        "gt_z": stats([row["gt_z"] for row in pair_rows]),
        "raw_z": stats([row["raw_z"] for row in pair_rows if row["raw_z"] is not None]),
    }
    if steady_from is not None:
        times = [row["est_key"] - steady_from for row in pair_rows]
        steady["est_z_slope_mps"] = ols_slope(times, [row["est_z"] for row in pair_rows])
        steady["dz_slope_mps"] = ols_slope(times, [row["dz"] for row in pair_rows])
    else:
        steady["est_z_slope_mps"] = None
        steady["dz_slope_mps"] = None
    report["steady"] = steady

    timeline = {}
    if steady_from is not None:
        for row in pair_rows:
            bucket = int(math.floor(row["est_key"] - steady_from))
            timeline.setdefault(bucket, []).append(row)
    report["err_timeline"] = [
        {
            "sim_s": bucket,
            "n": len(rows),
            "dxy": round(statistics.mean(row["dxy"] for row in rows), 4),
            "dz": round(statistics.mean(row["dz"] for row in rows), 4),
            "est_z": round(statistics.mean(row["est_z"] for row in rows), 4),
            "gt_z": round(statistics.mean(row["gt_z"] for row in rows), 4),
        }
        for bucket, rows in sorted(timeline.items())
    ]

    invariant_rows = []
    t1 = tf_matrices.get("map->camera_init")
    t2 = tf_matrices.get("body->base_link")
    if t1 is not None and t2 is not None:
        for row in pair_rows:
            if row["odom_key"] is None:
                continue
            odom = odom_index[row["odom_key"]]
            predicted = transform_point(
                matmul(matmul(t1, pose_to_matrix(_pos(odom), odom["quat"])), t2),
                (0.0, 0.0, 0.0),
            )
            est_pos = _pos(est_index[row["est_key"]])
            resid = [est_pos[i] - predicted[i] for i in range(3)]
            invariant_rows.append({
                "est_key": row["est_key"],
                "resid": resid,
                "norm": math.sqrt(sum(v * v for v in resid)),
            })
    report["invariant"] = {
        "n": len(invariant_rows),
        "resid_dx": stats([row["resid"][0] for row in invariant_rows]),
        "resid_dy": stats([row["resid"][1] for row in invariant_rows]),
        "resid_dz": stats([row["resid"][2] for row in invariant_rows]),
        "resid_norm_max": round(max((row["norm"] for row in invariant_rows), default=0.0), 6),
    }

    report["t1_t2_found"] = bool(t1 is not None and t2 is not None)
    report["tf_chain"] = tf_edges
    if status_msgs:
        last = dict(status_msgs[-1])
        last["age_s"] = round(float(finished_wall - last.pop("_observed_wall", finished_wall)), 3)
        report["status_last"] = last
    else:
        report["status_last"] = None

    return report, pair_rows, est_index, gt_index, odom_index


def build_identity(args, topics, started_wall, finished_wall, extra=None):
    repo_root = args.git_root or _guess_repo_root()
    identity = {
        "schema": SCHEMA,
        "field_doc": FIELD_DOC,
        "probe_script": os.path.relpath(SCRIPT_PATH, repo_root) if repo_root else SCRIPT_PATH,
        "probe_blob_sha256": sha256_file(SCRIPT_PATH),
        "probe_source": SCRIPT_PATH,
        "git_root": repo_root,
        "git_commit": _git(repo_root, "rev-parse", "HEAD"),
        "git_dirty": _git_dirty(repo_root),
        "git_status": _git_status(repo_root),
        "argv": list(sys.argv),
        "cwd": os.getcwd(),
        "hostname": socket.gethostname(),
        "user": os.environ.get("USER") or os.environ.get("LOGNAME"),
        "python": sys.version.split()[0],
        "ros_distro": os.environ.get("ROS_DISTRO"),
        "ros_master_uri": os.environ.get("ROS_MASTER_URI"),
        "gazebo_master_uri": os.environ.get("GAZEBO_MASTER_URI"),
        "nav_install_prefix": os.environ.get("NAV_INSTALL_PREFIX"),
        "started_wall": started_wall,
        "finished_wall": finished_wall,
        "seconds_requested": args.seconds,
        "pair_tol_s": args.pair_tol,
        "skip_s": args.skip,
        "topics": topics,
    }
    if extra:
        identity.update(extra)
    return identity


def _guess_repo_root():
    current = os.path.dirname(SCRIPT_PATH)
    while current and current != os.path.dirname(current):
        if os.path.isdir(os.path.join(current, ".git")):
            return current
        current = os.path.dirname(current)
    return None


def _git(repo_root, *args):
    if not repo_root:
        return None
    try:
        result = subprocess.run(["git", "-C", repo_root] + list(args),
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                universal_newlines=True, timeout=5)
        if result.returncode != 0:
            return None
        return result.stdout.strip()
    except Exception:
        return None


def _git_dirty(repo_root):
    output = _git(repo_root, "status", "--porcelain")
    return None if output is None else bool(output)


def _git_status(repo_root):
    output = _git(repo_root, "status", "--porcelain")
    if output is None:
        return None
    counts = {"entries": 0, "deleted": 0, "modified": 0, "untracked": 0, "other": 0}
    for line in output.splitlines():
        if not line.strip():
            continue
        counts["entries"] += 1
        code = line[:2]
        if line.startswith("??"):
            counts["untracked"] += 1
        elif "D" in code:
            counts["deleted"] += 1
        elif "M" in code:
            counts["modified"] += 1
        else:
            counts["other"] += 1
    return counts


def transform_to_edge(transform):
    translation = transform.transform.translation
    rotation = transform.transform.rotation
    xyz = [float(translation.x), float(translation.y), float(translation.z)]
    matrix = pose_to_matrix(xyz, (rotation.x, rotation.y, rotation.z, rotation.w))
    return {
        "xyz": [round(v, 5) for v in xyz],
        "rpy_deg": matrix_rpy_deg(matrix),
    }, matrix


def write_raw(path, identity, est_index, gt_index, odom_index, pair_rows,
              steady_from, est_gap_max_s, pair_tol):
    count = 0
    with open(path, "w", encoding="utf-8") as stream:
        header = {
            "schema": SCHEMA,
            "kind": "header",
            "identity": identity,
            "steady_from": steady_from,
            "est_gap_max_s": est_gap_max_s,
        }
        stream.write(json.dumps(header, ensure_ascii=False, sort_keys=True) + "\n")
        count += 1
        for key, record in est_index.items():
            stream.write(json.dumps({
                "kind": "est", "stamp": key, "wall": record.get("wall"),
                "pos": record["pos"],
            }, ensure_ascii=False, sort_keys=True) + "\n")
            count += 1
        for key, record in gt_index.items():
            stream.write(json.dumps({
                "kind": "gt", "stamp": key, "wall": record.get("wall"),
                "pos": record["pos"],
            }, ensure_ascii=False, sort_keys=True) + "\n")
            count += 1
        for key, record in odom_index.items():
            stream.write(json.dumps({
                "kind": "odom", "stamp": key, "wall": record.get("wall"),
                "pos": record["pos"], "quat": record["quat"],
            }, ensure_ascii=False, sort_keys=True) + "\n")
            count += 1
        for row in pair_rows:
            stream.write(json.dumps({
                "kind": "pair", "est_stamp": row["est_key"], "gt_stamp": row["gt_key"],
                "odom_stamp": row["odom_key"], "dx": row["dx"], "dy": row["dy"],
                "dz": row["dz"], "dxy": row["dxy"], "est_z": row["est_z"],
                "gt_z": row["gt_z"], "raw_z": row["raw_z"],
                "steady": steady_from is not None and row["est_key"] >= steady_from,
            }, ensure_ascii=False, sort_keys=True) + "\n")
            count += 1
        for est_key, gt_key in pair_by_stamp(est_index, gt_index, pair_tol):
            if steady_from is not None and est_key >= steady_from:
                continue
            est_pos = est_index[est_key]["pos"]
            gt_pos = gt_index[gt_key]["pos"]
            stream.write(json.dumps({
                "kind": "pair", "est_stamp": est_key, "gt_stamp": gt_key,
                "odom_stamp": None,
                "dx": est_pos[0] - gt_pos[0], "dy": est_pos[1] - gt_pos[1],
                "dz": est_pos[2] - gt_pos[2],
                "dxy": math.hypot(est_pos[0] - gt_pos[0], est_pos[1] - gt_pos[1]),
                "est_z": est_pos[2], "gt_z": gt_pos[2], "raw_z": None,
                "steady": False,
            }, ensure_ascii=False, sort_keys=True) + "\n")
            count += 1
    return count


# ------------------------------------------------------------------- runtime
def run(args):
    import rospy
    from geometry_msgs.msg import PoseStamped
    from nav_msgs.msg import Odometry
    from sensor_msgs.msg import Imu, PointCloud2
    from std_msgs.msg import String

    topics = {
        "cloud": args.cloud_topic,
        "imu": args.imu_topic,
        "odom": args.odom_topic,
        "est": args.est_topic,
        "gt": args.gt_topic,
        "status": args.status_topic,
    }
    est_raw, gt_raw, odom_raw = [], [], []
    cloud_stamps, cloud_points, imu_stamps = [], [], []
    status_msgs = []
    state = {"parse_errors": 0}

    def on_cloud(msg):
        cloud_stamps.append(round(msg.header.stamp.to_sec(), 3))
        cloud_points.append(int(msg.width) * int(msg.height))

    def on_imu(msg):
        imu_stamps.append(round(msg.header.stamp.to_sec(), 3))

    def on_odom(msg):
        pose = msg.pose.pose
        odom_raw.append({
            "stamp": msg.header.stamp.to_sec(),
            "wall": time.time(),
            "pos": (pose.position.x, pose.position.y, pose.position.z),
            "quat": (pose.orientation.x, pose.orientation.y, pose.orientation.z,
                     pose.orientation.w),
        })

    def on_est(msg):
        pose = msg.pose
        est_raw.append({
            "stamp": msg.header.stamp.to_sec(),
            "wall": time.time(),
            "pos": (pose.position.x, pose.position.y, pose.position.z),
        })

    def on_gt(msg):
        pose = msg.pose.pose
        gt_raw.append({
            "stamp": msg.header.stamp.to_sec(),
            "wall": time.time(),
            "pos": (pose.position.x, pose.position.y, pose.position.z),
        })

    def on_status(msg):
        try:
            parsed = json.loads(msg.data)
        except Exception:
            state["parse_errors"] += 1
            return
        if isinstance(parsed, dict):
            parsed["_observed_wall"] = time.time()
            status_msgs.append(parsed)

    rospy.init_node("m2_est_chain_probe", anonymous=True, disable_signals=True)
    rospy.Subscriber(topics["cloud"], PointCloud2, on_cloud, queue_size=50)
    rospy.Subscriber(topics["imu"], Imu, on_imu, queue_size=400)
    rospy.Subscriber(topics["odom"], Odometry, on_odom, queue_size=50)
    rospy.Subscriber(topics["est"], PoseStamped, on_est, queue_size=50)
    rospy.Subscriber(topics["gt"], Odometry, on_gt, queue_size=200)
    rospy.Subscriber(topics["status"], String, on_status, queue_size=100)

    import tf2_ros
    buffer = tf2_ros.Buffer(cache_time=rospy.Duration(60.0))
    tf2_ros.TransformListener(buffer)

    started_wall = time.time()
    deadline = started_wall + float(args.seconds)
    while not rospy.is_shutdown() and time.time() < deadline:
        rospy.sleep(0.1)
    finished_wall = time.time()

    tf_edges, tf_matrices = {}, {}
    for parent, child in (("map", "camera_init"), ("camera_init", "body"),
                          ("body", "base_link"), ("base_link", "rslidar"),
                          ("map", "base_link")):
        edge = "%s->%s" % (parent, child)
        try:
            transform = buffer.lookup_transform(parent, child, rospy.Time(0),
                                               rospy.Duration(0.5))
            tf_edges[edge], tf_matrices[edge] = transform_to_edge(transform)
        except Exception as exc:
            tf_edges[edge] = {"error": str(exc)}
            tf_matrices[edge] = None

    identity = build_identity(args, topics, started_wall, finished_wall)
    report, pair_rows, est_index, gt_index, odom_index = summarize(
        est_raw, gt_raw, odom_raw, cloud_stamps, cloud_points, imu_stamps,
        status_msgs, tf_edges, tf_matrices, args,
        started_wall, finished_wall, identity,
    )

    raw_path = args.raw_out or (args.out + ".raw.jsonl")
    steady_from = steady_start_stamp(est_index, args.skip)
    raw_lines = write_raw(raw_path, identity, est_index, gt_index, odom_index,
                          pair_rows, steady_from, report["est_gap_max_s"],
                          args.pair_tol)
    report["counts"]["status_parse_errors"] = state["parse_errors"]
    report["raw_readings"] = {
        "path": os.path.abspath(raw_path),
        "sha256": sha256_file(raw_path),
        "lines": raw_lines,
        "field_doc": FIELD_DOC,
    }
    report["identity"] = build_identity(
        args, topics, started_wall, finished_wall,
        extra={"raw_readings": report["raw_readings"]},
    )

    rendered = json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False)
    with open(args.out, "w", encoding="utf-8") as stream:
        stream.write(rendered + "\n")
    print(rendered)


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=float, default=120.0)
    parser.add_argument("--skip", type=float, default=5.0,
                        help="steady window start = first EST stamp + skip")
    parser.add_argument("--pair-tol", type=float, default=0.02)
    parser.add_argument("--out", required=True)
    parser.add_argument("--raw-out", default="")
    parser.add_argument("--git-root", default="")
    parser.add_argument("--cloud-topic", default=DEFAULT_TOPICS["cloud"])
    parser.add_argument("--imu-topic", default=DEFAULT_TOPICS["imu"])
    parser.add_argument("--odom-topic", default=DEFAULT_TOPICS["odom"])
    parser.add_argument("--est-topic", default=DEFAULT_TOPICS["est"])
    parser.add_argument("--gt-topic", default=DEFAULT_TOPICS["gt"])
    parser.add_argument("--status-topic", default=DEFAULT_TOPICS["status"])
    return parser


def main():
    args = build_parser().parse_args()
    try:
        run(args)
    except BaseException:
        traceback.print_exc()
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(1)
    # rospy 的订阅线程不是 daemon，正常返回后进程仍会挂住；一次性 CLI 直接退出。
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
