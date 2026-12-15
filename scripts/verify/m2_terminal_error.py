#!/usr/bin/env python3
"""Decompose the normal-case terminal error at the same stop instant.

Reads a m2_loop_record JSONL and reports, against the task goal:
  - GT final planar/signed error along the travel direction
  - LIO estimate at the stop (local status contract pose, and /nav/local/pose)
  - localization bias = GT - LIO at the stop
  - arrival-trigger remaining (LIO/goal) and GT-at-trigger error
  - post-trigger displacement (GT_final - GT_trigger)
so the dominant term (bias vs trigger margin vs coast) is attributable.
"""
import argparse
import json
import math


def vec(d):
    return (float(d[0]), float(d[1]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('raw')
    ap.add_argument('--goal-x', type=float, required=True)
    ap.add_argument('--goal-y', type=float, required=True)
    ap.add_argument('--start-x', type=float, default=None)
    ap.add_argument('--start-y', type=float, default=None)
    args = ap.parse_args()

    goal = (args.goal_x, args.goal_y)
    gts = []
    lio_status = []
    loc_poses = []
    bts = []
    for line in open(args.raw):
        try:
            e = json.loads(line)
        except Exception:
            continue
        t = e.get('t_mono')
        topic = e.get('topic')
        d = e.get('data') or {}
        if topic == '/sim/odom_gt' and 'xyz' in d:
            gts.append((t, vec(d['xyz'][:2])))
        elif topic == '/nav/local/status' and isinstance(d.get('data'), str):
            try:
                s = json.loads(d['data'])
            except Exception:
                continue
            pose = (s.get('contract') or {}).get('pose')
            if pose and len(pose) >= 2:
                lio_status.append((t, (float(pose[0]), float(pose[1])), s))
        elif topic == '/nav/local/pose' and 'xyz' in d:
            loc_poses.append((t, vec(d['xyz'][:2])))
        elif topic == '/nav/bt/status' and isinstance(d.get('data'), str):
            try:
                b = json.loads(d['data'])
            except Exception:
                continue
            bts.append((t, b))

    if not gts:
        raise SystemExit('no GT in %s' % args.raw)
    start = (args.start_x, args.start_y) if args.start_x is not None else gts[0][1]
    ux, uy = goal[0] - start[0], goal[1] - start[1]
    un = math.hypot(ux, uy) or 1.0
    u = (ux / un, uy / un)
    n = (-u[1], u[0])

    def proj(p):
        dx, dy = p[0] - goal[0], p[1] - goal[1]
        return dx * u[0] + dy * u[1], dx * n[0] + dy * n[1]

    def near(series, t):
        if not series:
            return None
        return min(series, key=lambda s: abs(s[0] - t))

    gt_final = gts[-1][1]
    t_final = gts[-1][0]
    # stationary check over the last 1 s
    base = [g for g in gts if t_final - g[0] <= 1.0]
    moved = math.hypot(gt_final[0] - base[0][1][0], gt_final[1] - base[0][1][1]) if base else None

    trigger = None
    for t, b in bts:
        if b.get('outcome') == 'reached' or b.get('arrival_signal') is True:
            trigger = (t, b)
            break

    lio_final = lio_status[-1] if lio_status else None
    loc_final = loc_poses[-1] if loc_poses else None
    out = {
        'goal': list(goal), 'start': list(start), 'travel_dir': list(u),
        'gt_final': list(gt_final), 'lio_status_final': lio_final[1] if lio_final else None,
        'loc_pose_final': loc_final[1] if loc_final else None,
        'gt_final_signed_along': round(proj(gt_final)[0], 4),
        'gt_final_signed_cross': round(proj(gt_final)[1], 4),
        'gt_final_planar': round(math.hypot(gt_final[0] - goal[0], gt_final[1] - goal[1]), 4),
        'gt_stationary_last_1s_m': None if moved is None else round(moved, 5),
    }
    if lio_final:
        bias = (gt_final[0] - lio_final[1][0], gt_final[1] - lio_final[1][1])
        out['bias_gt_minus_lio_final'] = [round(bias[0], 4), round(bias[1], 4)]
        out['bias_final_along'] = round(bias[0] * u[0] + bias[1] * u[1], 4)
        out['bias_final_planar'] = round(math.hypot(*bias), 4)
        out['lio_final_remaining_along'] = round(proj(lio_final[1])[0], 4)
    if trigger:
        t_tr, b_tr = trigger
        gt_tr = near([(t, p) for t, p in gts], t_tr)
        lio_tr = near(lio_status, t_tr)
        out['trigger_time'] = t_tr
        out['trigger_outcome'] = b_tr.get('outcome')
        if gt_tr:
            out['gt_at_trigger'] = list(gt_tr[1])
            out['gt_trigger_along'] = round(proj(gt_tr[1])[0], 4)
            out['gt_trigger_planar'] = round(math.hypot(gt_tr[1][0] - goal[0], gt_tr[1][1] - goal[1]), 4)
            out['post_trigger_along'] = round(proj(gt_final)[0] - proj(gt_tr[1])[0], 4)
            out['post_trigger_planar'] = round(math.hypot(gt_final[0] - gt_tr[1][0], gt_final[1] - gt_tr[1][1]), 4)
        if lio_tr:
            out['lio_at_trigger'] = list(lio_tr[1])
            out['lio_trigger_remaining_along'] = round(proj(lio_tr[1])[0], 4)
            out['lio_trigger_planar'] = round(math.hypot(lio_tr[1][0] - goal[0], lio_tr[1][1] - goal[1]), 4)
            if gt_tr:
                bias_tr = (gt_tr[1][0] - lio_tr[1][0], gt_tr[1][1] - lio_tr[1][1])
                out['bias_at_trigger_along'] = round(bias_tr[0] * u[0] + bias_tr[1] * u[1], 4)
                out['bias_at_trigger_planar'] = round(math.hypot(*bias_tr), 4)
    print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())