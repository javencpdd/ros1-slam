#!/usr/bin/env python3
"""Operator goal with bounded re-issue on a latched local fault.

The M2 local planner can latch E_LOCAL_SUPPORT on the first plan frame after a
mission is admitted (support z transient).  A new mission identity clears the
latch; the carrier then proceeds.  The operator channel in the harness therefore
re-issues the same target with an incremented mission id every couple of
seconds until the local estimate moves off the start, or the deadline passes.
"""
import argparse
import json
import math
import time

import rospy
from geometry_msgs.msg import PoseStamped
from std_msgs.msg import String


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--x', type=float, default=3.9)
    ap.add_argument('--y', type=float, default=2.45)
    ap.add_argument('--start-x', type=float, default=5.2)
    ap.add_argument('--start-y', type=float, default=2.45)
    ap.add_argument('--move-eps', type=float, default=0.2)
    ap.add_argument('--period-s', type=float, default=2.0)
    ap.add_argument('--deadline-s', type=float, default=40.0)
    ap.add_argument('--max-missions', type=int, default=6)
    ap.add_argument('--start-mission', type=int, default=1)
    ap.add_argument('--warmup-wait-s', type=float, default=6.0)
    ap.add_argument('--far-status-topic', default='/nav/3d/global/status')
    ap.add_argument('--session', default='run-11537')
    ap.add_argument('--map-id', default='v8_m1_hdl')
    ap.add_argument('--map-version', type=int, default=2)
    ap.add_argument('--events', default='/out/m2_goal_retry.jsonl')
    args = ap.parse_args()

    rospy.init_node('m2_goal_retry', anonymous=True)
    goal_pub = rospy.Publisher('/nav/bt/goal', PoseStamped, queue_size=1, latch=True)
    task_pub = rospy.Publisher('/nav/bt/goal_task', String, queue_size=5, latch=True)
    state = {'status': None, 'pose': None, 'far_ok': False}

    def on_status(msg):
        try:
            state['status'] = json.loads(msg.data)
        except Exception:  # noqa: BLE001
            pass

    def on_pose(msg):
        p = msg.pose.position
        state['pose'] = (p.x, p.y, p.z)

    def on_far(msg):
        try:
            j = json.loads(msg.data)
        except Exception:  # noqa: BLE001
            return
        if j.get('ok') and int(j.get('points', 0) or 0) >= 1:
            state['far_ok'] = True

    rospy.Subscriber('/nav/local/status', String, on_status, queue_size=5)
    rospy.Subscriber('/nav/local/pose_plan', PoseStamped, on_pose, queue_size=10)
    rospy.Subscriber(args.far_status_topic, String, on_far, queue_size=5)

    def log(event, **extra):
        row = {'event': event, 'sim': rospy.Time.now().to_sec()}
        row.update(extra)
        with open(args.events, 'a') as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + '\n')

    def send(mission):
        goal = PoseStamped()
        goal.header.frame_id = 'map'
        goal.header.stamp = rospy.Time.now()
        goal.pose.position.x = args.x
        goal.pose.position.y = args.y
        goal.pose.orientation.w = 1.0
        goal_pub.publish(goal)
        task_pub.publish(String(data=json.dumps({
            'x': args.x, 'y': args.y, 'z': 0.0,
            'mission_id': mission, 'path_revision': 0, 'waypoint_index': 0,
            'execution_generation': 1, 'session_id': args.session,
            'robot_id': 'generic_sim', 'map_id': args.map_id,
            'map_version': args.map_version, 'reference_type': 'path',
            'frame': 'map'}, ensure_ascii=False)))

    def moved():
        p = state['pose']
        return p is not None and math.hypot(p[0] - args.start_x, p[1] - args.start_y) > args.move_eps

    def latched():
        s = state['status'] or {}
        return bool((s.get('contract') or {}).get('stop_latched'))

    # ★FAR 预热门★：栈刚起时首个 mission 会撞 E_FAR_WARMUP/E_FAR_STALE_WAYPOINT，
    # 三个任务在 4 s 内被耗尽（L1 无效起步实测）。等首份 ok 全局状态（限时兜底），
    # 再用更多次限次重试覆盖预热窗口。
    warmup_deadline = time.monotonic() + args.warmup_wait_s
    while not rospy.is_shutdown() and not state['far_ok'] and time.monotonic() < warmup_deadline:
        rospy.sleep(0.1)
    log('warmup_done', far_ok=state['far_ok'])
    started = time.monotonic()
    mission = max(args.start_mission - 1, 0)
    last_send = 0.0
    while not rospy.is_shutdown():
        now = time.monotonic()
        if moved():
            log('moved', mission=mission, pose=list(state['pose']))
            print(json.dumps({'ok': True, 'mission': mission, 'pose': list(state['pose'])}))
            return 0
        if now - started > args.deadline_s:
            log('timeout', mission=mission, status=state['status'] is not None)
            print(json.dumps({'ok': False, 'reason': 'E_GOAL_RETRY_TIMEOUT', 'mission': mission}))
            return 1
        if now - last_send >= args.period_s and mission < args.max_missions:
            mission += 1
            last_send = now
            send(mission)
            log('goal_sent', mission=mission, latched=latched())
        rospy.sleep(0.1)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())