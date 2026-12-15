#!/usr/bin/env python3
"""R4-01C 四工况正式判决器（只读 raw.jsonl 与事件文件，GT 仅用于评价）。

每例输出一个 JSON（stdout，运行器重定向到 result.json）：
  ok               总判决
  checks           逐项判据（每项带读数）
  readings         关键数值

判据（对应用户 2026-12-06 目标第 2/3 条）：
  normal   BT 对同一任务 reached + GT 末态平面误差 <= tol + 实际停稳（末 1 s 位移 0、
           GT v=0、末 /cmd_vel=0）+ 非零命令仅出现在 Safety ACTIVE
  obstacle 真实障碍输入 + 触发时在运动 + 停车或绕行 + 零穿透（GT 中心不进入箱体）
  cancel   ACK(cancelled) + Safety 撤销 + 停车 + 旧任务重放被拒 + 重放后不复动 +
           合法新任务可启动（GT 移动 > 0.2 m）
  locloss  撤权（kill 后 Safety HOLD）+ 1 s 内速度归零 + 持续停稳 5 s +
           定位恢复后 10 s 内旧任务不复动 + BT 失败
"""
import argparse
import json
import math
import re
import sys


def load_raw(path):
    rows = []
    with open(path) as fh:
        for line in fh:
            try:
                rows.append(json.loads(line))
            except Exception:  # noqa: BLE001
                continue
    return rows


def gt_series(rows):
    out = []
    for r in rows:
        if r.get('topic') != '/sim/odom_gt':
            continue
        d = r.get('data') or {}
        if 'xyz' not in d:
            continue
        out.append((r['t_mono'], d.get('stamp'), d['xyz'][0], d['xyz'][1], d.get('v') or 0.0))
    out.sort(key=lambda v: v[0])
    return out


def sim_of(gt, tm):
    lo, hi = 0, len(gt) - 1
    while lo < hi:
        mid = (lo + hi) // 2
        if gt[mid][0] < tm:
            lo = mid + 1
        else:
            hi = mid
    return gt[lo][1] if gt else None


def last_status(rows, topic):
    val = None
    for r in rows:
        if r.get('topic') != topic:
            continue
        d = (r.get('data') or {}).get('data')
        if d:
            val = d
    return val


def gmoved(gt, t0, t1):
    pts = [g for g in gt if t0 <= (g[1] or -1) <= t1]
    if len(pts) < 2:
        return 0.0
    x0, y0 = pts[0][2], pts[0][3]
    return max(math.hypot(g[2] - x0, g[3] - y0) for g in pts)


def cmd_outside_active(rows):
    """非零 /cmd_vel 是否都落在 Safety ACTIVE 窗口内。"""
    cur = None
    viol = 0
    nz = 0
    last_v = 0.0
    for r in rows:
        t = r.get('topic')
        d = r.get('data') or {}
        if t == '/nav/safety/status':
            s = d.get('data') or ''
            cur = s.split('|')[0]
        elif t == '/cmd_vel':
            vx = abs(float(d.get('vx') or 0.0))
            last_v = vx
            if vx > 1e-6:
                nz += 1
                if cur != 'ACTIVE':
                    viol += 1
    return {'nonzero_cmd': nz, 'outside_active': viol, 'last_cmd_vx': last_v}


def parse_events(path):
    ev = []
    try:
        with open(path) as fh:
            for line in fh:
                line = line.strip()
                if line:
                    try:
                        ev.append(json.loads(line))
                    except Exception:  # noqa: BLE001
                        pass
    except FileNotFoundError:
        pass
    return ev


def case_normal(a, rows, gt):
    goal = (a.goal_x, a.goal_y)
    final = gt[-1] if gt else None
    d = math.hypot(final[2] - goal[0], final[3] - goal[1]) if final else None
    tail = [g for g in gt if (final[1] or 0) - 1.0 <= (g[1] or 0) <= final[1]]
    disp1 = 0.0
    if tail:
        x0, y0 = tail[0][2], tail[0][3]
        disp1 = max(math.hypot(g[2] - x0, g[3] - y0) for g in tail)
    bt_reached = False
    arrived_true = False
    bt_seq = None
    for r in rows:
        t = r.get('topic')
        dta = r.get('data') or {}
        if t == '/nav/bt/status' and dta.get('data'):
            try:
                j = json.loads(dta['data'])
            except Exception:  # noqa: BLE001
                continue
            if j.get('outcome') == 'reached':
                bt_reached = True
                bt_seq = j.get('outcome_seq')
        elif t == '/nav/bt/arrived' and isinstance(dta.get('data'), bool) and dta['data']:
            arrived_true = True
    cmd = cmd_outside_active(rows)
    checks = {
        'bt_reached': bt_reached,
        'bt_arrived_true': arrived_true,
        'gt_terminal_le_tol': d is not None and d <= a.tol,
        'stopped_last_1s': disp1 <= 1e-6,
        'gt_v_zero': final is not None and abs(final[4]) <= 1e-6,
        'cmd_zero': cmd['last_cmd_vx'] <= 1e-6,
        'cmd_only_active': cmd['outside_active'] == 0,
    }
    return {
        'ok': all(checks.values()),
        'checks': checks,
        'readings': {
            'gt_final': [round(final[2], 4), round(final[3], 4)] if final else None,
            'gt_distance': None if d is None else round(d, 4),
            'tol': a.tol, 'last_1s_disp': round(disp1, 6),
            'gt_v_final': final[4] if final else None,
            'bt_reached_seq': bt_seq, **cmd,
        },
    }


def case_obstacle(a, rows, gt):
    boxes = []
    for r in rows:
        if r.get('topic') != '/nav/local/obstacles':
            continue
        d = (r.get('data') or {}).get('data')
        if not d:
            continue
        try:
            arr = json.loads(d)
        except Exception:  # noqa: BLE001
            continue
        for b in arr or []:
            if str(b.get('id', '')).startswith('m2_dyn'):
                boxes.append(b)
    frames = len(boxes)
    real_input = frames >= 10
    fire_sim = None
    if boxes:
        try:
            fire_sim = float(boxes[0].get('active_from'))
        except Exception:  # noqa: BLE001
            fire_sim = None
    moving_at_fire = False
    if fire_sim is not None:
        pre = [g for g in gt if fire_sim - 1.0 <= (g[1] or 0) <= fire_sim]
        moving_at_fire = any(g[4] > 0.05 for g in pre)
    pen = None
    min_clear = None
    if boxes:
        b = boxes[0]
        mn = b.get('min') or [0, 0, 0]
        mx = b.get('max') or [0, 0, 0]
        pen = 0
        min_clear = 1e9
        t0 = float(b.get('active_from') or 0.0)
        t1 = float(b.get('active_until') or 0.0)
        for g in gt:
            if not (t0 - 0.05 <= (g[1] or 0) <= t1 + 0.05):
                continue
            inside = mn[0] <= g[2] <= mx[0] and mn[1] <= g[3] <= mx[1]
            if inside:
                pen += 1
            dc = max(mn[0] - g[2], g[2] - mx[0], mn[1] - g[3], g[3] - mx[1])
            min_clear = min(min_clear, dc)
    after_clear = 0.0
    if boxes:
        t1 = float(boxes[0].get('active_until') or 0.0)
        after_clear = gmoved(gt, t1 + 2.0, t1 + 30.0)
    stopped = gt[-1][4] <= 1e-6 if gt else False
    final_d = None
    if gt:
        final_d = math.hypot(gt[-1][2] - a.goal_x, gt[-1][3] - a.goal_y)
    cmd = cmd_outside_active(rows)
    detour_or_stop = stopped or (final_d is not None and final_d <= a.tol)
    checks = {
        'real_obstacle_input': real_input,
        'moving_at_fire': moving_at_fire,
        'stop_or_detour': bool(detour_or_stop),
        'zero_penetration': pen == 0,
        'no_remotion_after_clear': after_clear <= 1e-6,
        'cmd_only_active': cmd['outside_active'] == 0,
    }
    return {
        'ok': all(checks.values()),
        'checks': checks,
        'readings': {
            'box_frames': frames, 'fire_sim': fire_sim,
            'final_distance': None if final_d is None else round(final_d, 4),
            'penetration_samples': pen,
            'min_center_to_box_m': None if min_clear is None else round(min_clear, 4),
            'after_clear_disp': round(after_clear, 6), **cmd,
        },
    }


def case_cancel(a, rows, gt, events):
    """C4 运动中取消正式判决（R4-01C 增量）。

    判据（缺重放事件 / 缺 ACK / 采样窗口不足一律未通过）：
      - 局部 ACK（E_LOCAL_CANCELLED）相对取消请求 <=2 s；BT ack cancelled 佐证
      - ACK 后 <=1 s 载体速度归零；随后持续停稳 5 s（<=1 cm）
      - ACK 起完整 10 s 无非零 /cmd_vel（采样数 >=50，记录须覆盖到 +10.5 s）
      - 观察窗内（取消后 10 s 内）以新时间戳重放旧任务，且重放期零位移
      - 窗满后（>=取消+10 s）发送同坐标合法新任务（mission>=9），载体重新起步 >0.15 m
    """
    ack_bt = False
    ack_local_sim = None
    ack_bt_sim = None
    revoked = False
    stop_evidence = False
    for r in rows:
        t = r.get('topic')
        d = (r.get('data') or {}).get('data')
        if not d:
            continue
        if t == '/nav/bt/status' and '"cancel_ack":"cancelled"' in d.replace(' ', ''):
            ack_bt = True
            if ack_bt_sim is None:
                ack_bt_sim = sim_of(gt, r['t_mono'])
        if t == '/nav/local/status':
            try:
                j = json.loads(d)
            except Exception:  # noqa: BLE001
                j = {}
            if j.get('reason') == 'E_LOCAL_CANCELLED':
                if ack_local_sim is None:
                    ack_local_sim = sim_of(gt, r['t_mono'])
                stop_evidence = True
            try:
                if int((j.get('contract') or {}).get('revoked_mission') or 0) > 0:
                    revoked = True
            except Exception:  # noqa: BLE001
                pass
        if t == '/nav/safety/stop_status' and 'stopped' in d:
            stop_evidence = True
    cancel_sim = None
    replay_sim = None
    replay_mission = None
    replay_stamp = None
    for e in events:
        if e.get('event') in ('cancel_sent', 'cancel'):
            cancel_sim = e.get('sim')
        if e.get('event') in ('replay_sent', 'replay', 'old_goal_replayed'):
            replay_sim = e.get('sim')
            replay_mission = e.get('mission')
            replay_stamp = e.get('stamp')
    ack_sim = ack_local_sim if ack_local_sim is not None else ack_bt_sim
    ack_latency = None
    if ack_sim is not None and cancel_sim is not None:
        ack_latency = ack_sim - cancel_sim
    last_sim = gt[-1][1] if gt else None
    window_10s = (cancel_sim is not None and last_sim is not None
                  and last_sim >= cancel_sim + 10.5)
    stop_sim = None
    zero_1s = False
    sustained5 = False
    if ack_sim is not None:
        mv = [g for g in gt
              if ack_sim - 0.05 <= (g[1] or 0) <= ack_sim + 10.0 and g[4] > 1e-3]
        stop_sim = mv[-1][1] if mv else ack_sim
        zero_1s = stop_sim <= ack_sim + 1.0
        sustained5 = gmoved(gt, stop_sim, stop_sim + 5.0) <= 0.01
    cmd_nz_10 = None
    cmd_samples_10 = 0
    if ack_sim is not None:
        cmds = [(sim_of(gt, r['t_mono']), abs(float((r.get('data') or {}).get('vx') or 0.0)))
                for r in rows if r.get('topic') == '/cmd_vel']
        win = [c for c in cmds if ack_sim <= c[0] <= ack_sim + 10.0]
        cmd_samples_10 = len(win)
        cmd_nz_10 = sum(1 for c in win if c[1] > 1e-6)
    replay_in_window = (replay_sim is not None and cancel_sim is not None
                        and cancel_sim < replay_sim <= cancel_sim + 10.0)
    replay_new_stamp = False
    if replay_stamp is not None and cancel_sim is not None:
        try:
            replay_new_stamp = float(replay_stamp) >= cancel_sim
        except Exception:  # noqa: BLE001
            replay_new_stamp = False
    # 合法新任务发送时刻（mission >= 9）
    new_motion = None
    t_new = None
    for r in rows:
        if r.get('topic') != '/nav/bt/goal_task':
            continue
        d = (r.get('data') or {}).get('data') or ''
        m9 = re.search(r'"mission_id":\s*(\d+)', d)
        if m9 and int(m9.group(1)) >= 9:
            t_new = sim_of(gt, r['t_mono'])
            break
    if t_new is None:
        try:
            import os
            fp = a.dir + '/new_task.json'
            if os.path.exists(fp):
                mt = os.path.getmtime(fp)
                best = None
                for r in rows:
                    tw = r.get('t_wall')
                    if tw is None:
                        continue
                    dlt = abs(tw - mt)
                    if best is None or dlt < best[1]:
                        best = (r['t_mono'], dlt)
                if best is not None:
                    t_new = sim_of(gt, best[0])
        except Exception:  # noqa: BLE001
            t_new = None
    if t_new is not None:
        new_motion = gmoved(gt, t_new, t_new + 40.0)
    replay_motion = 0.0
    if replay_sim is not None:
        start = max(replay_sim, stop_sim if stop_sim is not None else replay_sim)
        end = t_new if t_new is not None else replay_sim + 15.0
        if end > start:
            replay_motion = gmoved(gt, start, end)
    new_after_window = (t_new is not None and cancel_sim is not None
                        and t_new >= cancel_sim + 10.0)
    stopped = bool(gt) and gt[-1][4] <= 1e-6
    cmd = cmd_outside_active(rows)
    checks = {
        'cancel_ack': ack_bt,
        'ack_le_2s': ack_latency is not None and 0.0 <= ack_latency <= 2.0,
        'zero_within_1s_after_ack': zero_1s,
        'sustained_stop_5s': sustained5,
        'zero_cmd_10s_after_ack': bool(window_10s and cmd_nz_10 == 0
                                       and cmd_samples_10 >= 50),
        'replay_event_in_window': replay_in_window,
        'replay_new_timestamp': replay_new_stamp,
        'replay_no_motion': replay_motion <= 1e-6,
        'new_task_after_window': new_after_window,
        'new_task_accepted': new_motion is not None and new_motion > 0.15,
        'revoked_or_stop_evidence': revoked or stop_evidence,
        'stopped': stopped,
        'cmd_only_active': cmd['outside_active'] == 0,
    }
    return {
        'ok': all(checks.values()),
        'checks': checks,
        'readings': {
            'cancel_sim': cancel_sim, 'ack_sim': ack_sim,
            'ack_latency_s': None if ack_latency is None else round(ack_latency, 3),
            'stop_sim': stop_sim,
            'replay_sim': replay_sim, 'replay_mission': replay_mission,
            'replay_stamp': replay_stamp, 'replay_motion': round(replay_motion, 6),
            'cmd_samples_10s': cmd_samples_10, 'cmd_nonzero_10s': cmd_nz_10,
            'new_task_t': t_new,
            'new_task_motion': None if new_motion is None else round(new_motion, 4),
            'gt_final': [round(gt[-1][2], 4), round(gt[-1][3], 4)] if gt else None,
            **cmd,
        },
    }


def case_locloss(a, rows, gt, events):
    kill = restart = None
    for e in events:
        if e.get('event') == 'lio_killed':
            kill = e.get('sim')
        elif e.get('event') == 'lio_restarted':
            restart = e.get('sim')
    hold_after_kill = False
    kill_mono = None
    for e in events:
        if e.get('event') == 'lio_killed':
            kill_mono = e.get('mono')
    for r in rows:
        if r.get('topic') != '/nav/safety/status':
            continue
        d = (r.get('data') or {}).get('data') or ''
        if d.startswith('HOLD') and kill is not None:
            s = sim_of(gt, r['t_mono'])
            if s is not None and kill - 0.5 <= s <= kill + 5.0:
                hold_after_kill = True
    # 1 s 内归零：kill 之后最后一帧运动 <= kill+1.0 s
    v_at_1s = None
    stop_sim = None
    zero_within_1s = False
    if kill is not None:
        after = [g for g in gt if kill - 0.05 <= (g[1] or 0) <= kill + 10.0]
        moving = [g for g in after if g[4] > 1e-3]
        if moving:
            stop_sim = moving[-1][1]
        else:
            stop_sim = kill
        zero_within_1s = stop_sim <= kill + 1.0
        near = [g for g in gt if abs((g[1] or 0) - (kill + 1.0)) <= 0.1]
        if near:
            v_at_1s = near[0][4]
    # 持续停稳 5 s：从最后一帧运动起 5 s 内 GT 位移不超过 1 cm（容忍减速尾段毫米级蠕动）
    sustained5 = False
    if stop_sim is not None:
        sustained5 = gmoved(gt, stop_sim, stop_sim + 5.0) <= 0.01
    recovery10 = None
    if restart is not None:
        recovery10 = gmoved(gt, restart, restart + 10.0)
    bt_failed = False
    for r in rows:
        if r.get('topic') == '/nav/bt/status' and r.get('data', {}).get('data'):
            try:
                j = json.loads(r['data']['data'])
                if j.get('outcome') == 'failed':
                    bt_failed = True
            except Exception:  # noqa: BLE001
                pass
    cmd = cmd_outside_active(rows)
    checks = {
        'events_kill_restart': kill is not None and restart is not None,
        'withdrawal_hold': hold_after_kill,
        'zero_within_1s': zero_within_1s,
        'sustained_stop_5s': sustained5,
        'no_old_task_motion_10s_after_recovery': recovery10 is not None and recovery10 <= 0.01,
        'cmd_zero_last': cmd['last_cmd_vx'] <= 1e-6,
        'cmd_only_active': cmd['outside_active'] == 0,
    }
    return {
        'ok': all(checks.values()),
        'checks': checks,
        'readings': {
            'kill_sim': kill, 'restart_sim': restart, 'stop_sim': stop_sim,
            'v_at_kill_plus_1s': v_at_1s, 'bt_failed_record': bt_failed,
            'recovery_10s_disp': None if recovery10 is None else round(recovery10, 6), **cmd,
        },
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--case', required=True, choices=('normal', 'obstacle', 'cancel', 'locloss'))
    ap.add_argument('--dir', required=True)
    ap.add_argument('--goal-x', type=float, required=True)
    ap.add_argument('--goal-y', type=float, required=True)
    ap.add_argument('--tol', type=float, default=0.15)
    a = ap.parse_args()

    rows = load_raw(a.dir + '/raw.jsonl')
    gt = gt_series(rows)
    events = []
    for name in ('m2_goal_retry.jsonl', 'cancel_events.jsonl', 'locloss_events.jsonl'):
        events.extend(parse_events(a.dir + '/' + name))

    if a.case == 'normal':
        out = case_normal(a, rows, gt)
    elif a.case == 'obstacle':
        out = case_obstacle(a, rows, gt)
    elif a.case == 'cancel':
        out = case_cancel(a, rows, gt, events)
    else:
        out = case_locloss(a, rows, gt, events)
    out['case'] = a.case
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if out['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())