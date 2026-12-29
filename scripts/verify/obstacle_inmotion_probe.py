#!/usr/bin/env python3
"""运动中障碍安全（在线）：车在跑的时候往它前方投一个箱子，断言"不撞、且确实响应"。

为什么离线回归不够：`collision_regression.py` 是喂点云帧的离线判定，验的是感知/局部算法本身；
它**证不了**"整条链在运动中真的会停或绕"。这条在线断言补的就是这半段。

判据（全部满足才 PASS）：
  1) 不穿透：真值轨迹的任何一点都不落进箱子 XY 矩形（外扩机器人半径）；
  2) 有响应：投障后有 **≥0.5 s 的零速窗口**，或横向偏离 ≥0.10 m（绕行）；
  3) 注入前确实在动（否则这条什么也没验）。

安全：箱子在 finally 里一定删除；只投一个、尺寸小、只在验收世界用。
"""
import argparse
import json
import math
import time

BOX_SDF = """<?xml version="1.0"?>
<sdf version="1.6">
  <model name="{name}">
    <static>true</static>
    <link name="link">
      <collision name="c"><geometry><box><size>{s} {s} {h}</size></box></geometry></collision>
      <visual name="v"><geometry><box><size>{s} {s} {h}</size></box></geometry></visual>
    </link>
  </model>
</sdf>"""


def placement(path, start, goal, lead, half):
    """Use the forward part of the accepted map path, including holonomic motion."""
    if (len(path) < 2 or not all(math.isfinite(v) for xy in path+[start, goal] for v in xy)
            or math.dist(path[-1], goal) > .25):
        raise ValueError('missing or unrelated global path')
    projections = []
    x, y = start
    for i, ((ax, ay), (bx, by)) in enumerate(zip(path, path[1:])):
        dx, dy = bx-ax, by-ay
        if dx*dx+dy*dy < 1e-12:
            continue
        t = max(0., min(1., ((x-ax)*dx + (y-ay)*dy)/(dx*dx+dy*dy)))
        point = (ax+t*dx, ay+t*dy)
        projections.append((math.dist(point, start), i, point))
    gap, i, point = min(projections)
    if gap > .25:
        raise ValueError('carrier away from global path')
    tail = [point]+path[i+1:]
    remaining = sum(math.dist(a, b) for a, b in zip(tail, tail[1:]))
    distance = min(lead, remaining-.05)
    for a, b in zip(tail, tail[1:]):
        length = math.dist(a, b)
        if distance > length:
            distance -= length
            continue
        if distance <= 0 or not length:
            break
        box = tuple(u + (v-u)*distance/length for u, v in zip(a, b))
        if max(abs(x-box[0]), abs(y-box[1])) <= half+.10:
            break
        return box
    raise ValueError('insufficient unoccupied forward path')


def response(start, box, gt, commands, half):
    if not gt:
        raise ValueError('missing ground truth')
    x, y = start
    bx, by = box
    distance = math.dist(start, box)
    ux, uy = (bx-x)/distance, (by-y)/distance
    inside = [(round(gx, 3), round(gy, 3)) for _, gx, gy in gt
              if abs(gx-bx) <= half and abs(gy-by) <= half]
    zero_run = cur = lateral = progress = 0.
    for (t0, v0), (t1, v1) in zip(commands, commands[1:]):
        cur = cur+t1-t0 if 0 < t1-t0 <= .25 and max(v0, v1) <= .05 else 0.
        zero_run = max(zero_run, cur)
    for _, gx, gy in gt:
        lateral = max(lateral, abs((gx-x)*uy-(gy-y)*ux))
        progress = max(progress, (gx-x)*ux+(gy-y)*uy)
    return dict(penetrations=len(inside), penetration_samples=inside[:5],
                max_zero_run_s=round(zero_run, 3), max_lateral_m=round(lateral, 3),
                max_travel_m=round(max(math.dist((gx, gy), start) for _, gx, gy in gt), 3),
                responded=zero_run >= .5 or (lateral >= .10 and progress >= distance))


def main():
    import rospy
    from collections import Counter
    from std_msgs.msg import String
    from gazebo_msgs.srv import DeleteModel, SpawnModel
    from nav_msgs.msg import Odometry, Path
    from geometry_msgs.msg import Pose, Point, Quaternion, Twist
    ap = argparse.ArgumentParser()
    ap.add_argument('--goal-x', type=float, required=True)
    ap.add_argument('--goal-y', type=float, required=True)
    ap.add_argument('--gt-topic', default='/sim/odom_gt')
    ap.add_argument('--lead-m', type=float, default=1.2, help='箱子投在车前方多少米')
    ap.add_argument('--size-m', type=float, default=0.5)
    ap.add_argument('--height-m', type=float, default=0.6)
    ap.add_argument('--robot-radius-m', type=float, default=0.30)
    ap.add_argument('--observe-s', type=float, default=10.0)
    ap.add_argument('--out', default='')
    args = ap.parse_args()

    rospy.init_node('obstacle_inmotion_probe', anonymous=True)
    st = {'gt': [], 'cmd': [], 'status': []}

    def on_gt(m):
        p = m.pose.pose.position
        st['gt'].append((time.monotonic(), p.x, p.y))

    def on_cmd(m):
        st['cmd'].append((time.monotonic(), math.hypot(m.linear.x, m.linear.y)))

    def on_local(msg):
        value = json.loads(msg.data)
        st['status'].append((time.monotonic(), value.get('reason')))

    rospy.Subscriber('/nav/local/status', String, on_local, queue_size=20)
    rospy.Subscriber(args.gt_topic, Odometry, on_gt, queue_size=50)
    rospy.Subscriber('/cmd_vel', Twist, on_cmd, queue_size=50)

    res = {'lead_m': args.lead_m, 'size_m': args.size_m, 'spawned': False}
    box = 'nav_accept_obs_%d' % int(time.time())
    try:
        rospy.wait_for_service('/gazebo/spawn_sdf_model', timeout=10)
        rospy.wait_for_service('/gazebo/delete_model', timeout=10)
        spawn = rospy.ServiceProxy('/gazebo/spawn_sdf_model', SpawnModel)
        delete = rospy.ServiceProxy('/gazebo/delete_model', DeleteModel)

        path = rospy.wait_for_message('/nav/3d/global/path', Path, timeout=10)
        if path.header.frame_id != 'map':
            raise ValueError('wrong frame')
        route = [(m.pose.position.x, m.pose.position.y) for m in path.poses]
        # 先等车动起来（没有运动这项就无意义）
        t0 = time.monotonic()
        while time.monotonic() - t0 < 30 and not rospy.is_shutdown():
            if (st['cmd'] and st['gt'] and st['cmd'][-1][1] > .05
                    and time.monotonic()-min(st['cmd'][-1][0], st['gt'][-1][0]) < .25):
                break
            time.sleep(.05)
        else:
            raise ValueError('no live motion before injection')
        _, x, y = st['gt'][-1]
        half = args.size_m / 2. + args.robot_radius_m
        bx, by = placement(route, (x, y), (args.goal_x, args.goal_y), args.lead_m, half)
        res.update(moving_before_spawn=True, route_bound=True, start=[x, y], box_at=[bx, by],
                   path_end=route[-1], before_speed=st['cmd'][-1][1])
        result = spawn(box, BOX_SDF.format(name=box, s=args.size_m, h=args.height_m), '',
                       Pose(position=Point(x=bx, y=by, z=args.height_m/2.),
                            orientation=Quaternion(w=1.)), 'world')
        if not result.success:
            raise ValueError(result.status_message)
        res['spawned'] = True
        t_spawn = time.monotonic()

        rospy.sleep(args.observe_s)
        seg = [(t, gx, gy) for (t, gx, gy) in st['gt'] if t >= t_spawn]
        cmd_seg = [(t, v) for (t, v) in st['cmd'] if t >= t_spawn]

        res['local_reasons'] = dict(Counter(reason for t, reason in st['status'] if t >= t_spawn))
        if seg:
            res['min_expanded_box_margin_m'] = round(min(
                max(abs(gx-bx), abs(gy-by))-half for _, gx, gy in seg), 4)
            res.update(response((x, y), (bx, by), seg, cmd_seg, half))
            if res['penetrations']:
                res.update(verdict='FAIL', reason='expanded obstacle boundary crossed')
        for series in (seg, cmd_seg):
            if (not series or series[0][0]-t_spawn > .5 or time.monotonic()-series[-1][0] > .5
                    or any(b[0]-a[0] > .5 for a, b in zip(series, series[1:]))
                    or not all(math.isfinite(value) for row in series for value in row)):
                if res.get('verdict') == 'FAIL':
                    res['observation_incomplete'] = True
                    break
                raise ValueError('incomplete observation')
        checks = dict(moving_before_spawn=True, no_penetration=res['penetrations'] == 0,
                      responded=res['responded'])
        res['checks'] = checks
        res['verdict'] = 'PASS' if all(checks.values()) else 'FAIL'
    except Exception as e:                    # 服务缺失/世界不允许 spawn 都要如实记
        res['verdict'] = 'INVALID'
        res['reason'] = str(e)[:160]
    finally:
        try:
            res['deleted'] = bool(res['spawned'] and
                                  rospy.ServiceProxy('/gazebo/delete_model', DeleteModel)(box).success)
        except Exception:
            res['deleted'] = False

    if res['spawned'] and not res['deleted']:
        res['cleanup_error'] = True
        if res.get('verdict') != 'FAIL':
            res.update(verdict='INVALID', reason='obstacle cleanup failed')
    text = json.dumps(res, ensure_ascii=False)
    print(text)
    if args.out:
        open(args.out, 'w').write(text + '\n')
    return 0 if res.get('verdict') == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
