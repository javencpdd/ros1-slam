"""Tracking duty: execute an accepted local segment and emit 3D velocity.

Moved from the legacy local_planner engine (R3-02 slice). The tracker owns
feedback-based segment execution, stop/hold decisions and the fail-closed
command accessor; planning search remains in the planning package.
"""
import math
from dataclasses import replace

import support_map as rep
from local_motion import contact_egress as contact_geometry
from local_motion.base import (
    Config, LocalError, _distance, _planned_contact, _support_at,
    _support_contains_segment, _xyz, associate, body_collision)


def _on_step_segment(value, start, end, observed, predicted, source, target, edge,
                     surfaces, cells, config):
    """Recognise only the interior of the accepted straight step on convex footprints.

    This is a motion check, not a support association. Cell maps (holes),
    ambiguous contacts and out-of-segment feedback must fail closed.
    """
    if edge.get('kind') != 'step' or any(cells[s['surface_id']] is not None for s in (source, target)):
        return False
    delta = [end[i] - start[i] for i in range(3)]
    if not 0. < abs(delta[2]) <= min(config.max_step_m, edge['max_step_height_m']) + 1e-9:
        return False
    for point, owner in ((start, source), (end, target)):
        if _support_at(value, point, config, surfaces, cells) is not owner:
            return False
    # The convex footprints must overlap on this segment. Intersect its
    # parameter interval with each axis of the common rectangle.
    lo, hi = 0., 1.
    for i, axis in enumerate(('x', 'y')):
        left = max(s['footprint']['min_' + axis] for s in (source, target))
        right = min(s['footprint']['max_' + axis] for s in (source, target))
        if left > right:
            return False
        if abs(delta[i]) < 1e-15:
            if not left <= start[i] <= right:
                return False
            continue
        a, b = sorted(((left - start[i]) / delta[i], (right - start[i]) / delta[i]))
        lo, hi = max(lo, a), min(hi, b)
    if lo > hi:
        return False
    norm = sum(v*v for v in delta)
    for point in (observed, predicted):
        fraction = sum((point[i] - start[i]) * delta[i] for i in range(3)) / norm
        if not 0. <= fraction <= 1.:
            return False
        if math.sqrt(sum((point[i] - start[i] - fraction*delta[i])**2
                         for i in range(3))) > config.support_tol_m:
            return False
    return True


def track_segment(map_value, result, pose, now, obstacles, config=None, control_period_s=.05,
                  feedback_pose=None, uncertainty_m=0., previous_velocity=None, contact_egress=None):
    """Execute one accepted local segment using actual position feedback.

    The node must finish/reject this segment before searching from a new pose.
    A late command never inherits collision safety from an earlier plan clock:
    the complete remaining movement is checked again at *now*.
    """
    config = config or Config()
    pose = _xyz(pose, 'feedback pose')
    zero = {'velocity': [0., 0., 0.], 'stop': True, 'complete': False}
    if not result or not result.get('ok'):
        return dict(zero, reason='E_LOCAL_NO_TRAJECTORY')
    if result['map_id'] != map_value['map_id'] or result['map_version'] != map_value['map_version']:
        return dict(zero, reason='E_LOCAL_MAP_STALE')
    if not math.isfinite(now) or now < result['created_at'] or now >= result['valid_until']:
        return dict(zero, reason='E_LOCAL_EXPIRED')
    points = result['trajectory']
    index = 0
    if contact_egress is not None:
        if (type(contact_egress) is not contact_geometry.ContactEgress
                or not contact_egress.valid_for(map_value, result, config)):
            return dict(zero, reason='E_LOCAL_INPUT')
        index = contact_egress.index
    a, target = points[index], points[index + 1]
    duration = target[3] - a[3]
    distance = _distance(pose, target)
    planned_distance = _distance(a, target)
    contacts = tuple(result['surfaces'][index:index + 2])
    observed = pose if feedback_pose is None else _xyz(feedback_pose, 'actual feedback pose')
    previous = _xyz(previous_velocity, 'previous velocity') if previous_velocity is not None else (0., 0., 0.)
    tail = config.command_latency_bound_s * math.sqrt(sum(v * v for v in previous))
    if isinstance(uncertainty_m, bool) or not isinstance(uncertainty_m, (int, float)):
        return dict(zero, reason='E_LOCAL_INPUT')
    try:
        uncertainty_m = float(uncertainty_m)
    except OverflowError:
        return dict(zero, reason='hold')
    if not math.isfinite(uncertainty_m) or uncertainty_m < 0.:
        return dict(zero, reason='E_LOCAL_INPUT')
    travel_bound = distance + tail
    motion_bound = travel_bound + config.radius_m + config.height_m + config.clearance_m
    if not math.isfinite(travel_bound) or uncertainty_m > motion_bound:
        return dict(zero, reason='hold')
    contact_window = None
    if contact_egress is not None:
        contact_window = contact_egress.window(observed, pose, previous, uncertainty_m,
                                               _support_contains_segment)
        if contact_window is None:
            return dict(zero, reason='hold')
    # observed / predicted 都是**估计量**，用关联容差；后续碰撞/净空/制动仍走几何判据
    # R3-02 L2-A1：严格关联失败时，只允许投影到**本段已声明的支撑**（contacts）。
    # 这样"跨层过渡中机体高度位于两层之间"可继续跟踪，但不能把漂移投影到任意面。
    surfaces = {s['surface_id']: s for s in map_value.get('surfaces', ())
                if s.get('traversability') == 'supported'}
    cell_sets = {sid: rep.surface_cells(surface) for sid, surface in surfaces.items()}
    association = associate(map_value, observed, config, surfaces=surfaces, cell_sets=cell_sets)
    support = surfaces[association['surface_id']] if association['valid'] else None
    observed_projection = None
    if support is None and not association['ambiguous'] and config.contact_projection_enabled:
        declared = {sid for sid in contacts if isinstance(sid, str)}
        observed_projection = _planned_contact(map_value, observed, config, surfaces, cell_sets,
                                               restrict_to=declared)
        if observed_projection is not None:
            support = surfaces[observed_projection['surface_id']]
    # 原始反馈已落在既有 5e-6 微修正带内时，先不要用严格支撑关联把它拒掉：
    # 该带本来就是唯一允许“用原始反馈决定微速修正方向”的窗口，且下方仍会
    # 重做预测/实际碰撞检查。target_supported 保持 False，所以这只允许继续
    # 跟踪，不允许认证到段/到达，支撑阈值一字未改。
    observed_distance = _distance(observed, target)
    micro_band = observed_distance <= 5e-6 and distance <= 5e-6
    # 显式 step/slope 过渡中，反馈高度天然位于两张支撑之间，严格 z 关联必然
    # 失败；只有同时满足「本段声明的源/目标面、真实边存在、观测 XY 同时在两面、
    # z 位于两面之间」才允许继续跟踪。它不把 support 置为任一单面，
    # target_supported 仍为 False，因此绝不认证到段/到达。
    declared_transfer = False
    transfer_overshoot = False
    if support is None and contacts[0] != contacts[1]:
        source_surface = surfaces.get(contacts[0])
        target_surface = surfaces.get(contacts[1])
        if source_surface is not None and target_surface is not None:
            edge = next((item for item in source_surface.get('edges', ())
                         if item.get('to') == contacts[1]), None)
            low, high = sorted((source_surface['z_reference'],
                                target_surface['z_reference']))
            declared_transfer = bool(
                edge is not None
                and low - 1e-9 <= observed[2] <= high + 1e-9
                and all(rep.contains_xy(item, map_value['resolution'],
                                        observed[0], observed[1],
                                        cells=cell_sets.get(item['surface_id']))
                        for item in (source_surface, target_surface)))
            if not declared_transfer and not association['ambiguous']:
                directed = edge or next((item for item in target_surface.get('edges', ())
                                         if item.get('bidirectional') and item['to'] == contacts[0]), None)
                if directed:
                    declared_transfer = _on_step_segment(
                        map_value, a, target, observed, pose, source_surface, target_surface,
                        directed, surfaces, cell_sets, config)
            # 过渡已越到目标面上方/下方、但只差一个既有传输窗内的量：允许继续
            # 跟踪并纠正回目标，不把 support 置为目标面、也不认证完成。
            # 窗口用既有 command_latency_bound_s * max_speed_mps，不新增常量。
            overshoot_band = config.max_speed_mps * config.command_latency_bound_s
            on_target = rep.contains_xy(target_surface, map_value['resolution'],
                                        observed[0], observed[1],
                                        cells=cell_sets.get(target_surface['surface_id']))
            target_z = target_surface['z_reference']
            source_z = source_surface['z_reference']
            if edge is not None and on_target and target_z > source_z:
                transfer_overshoot = target_z - 1e-9 <= observed[2] <= target_z + overshoot_band
            elif edge is not None and on_target and target_z < source_z:
                transfer_overshoot = target_z - overshoot_band <= observed[2] <= target_z + 1e-9
    # ★运动中失去支撑关联必须立即停车★（2026-11-27 实测出来的洞）：
    # 原来 support 只在"段末判定是否到段"处用到，跟踪过程中它可以是 None 而车照走。
    # 实测：把反馈位姿抬 0.5 m（完全脱离支撑面）后 track_segment 仍返回 stop=False。
    # 这里在**跟踪入口**就拒绝：关联不上就没有合法的接触语义，继续发速度等于盲走。
    if support is None and not (micro_band or declared_transfer or transfer_overshoot):
        return dict(zero, reason='E_LOCAL_SUPPORT')
    # ★投影只允许用于"继续运动中"，绝不允许用来**认证到达/到段**★：
    # 过冲或错高度的位姿若靠投影被判 target_supported，等于把真实偏差说成已到支撑面。
    target_supported = (support is not None and support['surface_id'] == contacts[1]
                        and observed_projection is None)
    # 预测位姿一律严格关联：投影只处理"当前反馈"的过渡态，不外推到下一秒。
    predicted_support = _support_at(map_value, pose, config, surfaces, cell_sets,
                                    tol=config.support_assoc_tol_m)
    predicted_target_supported = predicted_support is not None and predicted_support['surface_id'] == contacts[1]
    tail_end = tuple(pose[i] + previous[i] * config.command_latency_bound_s for i in range(3))
    target_cells = rep.surface_cells(support) if target_supported else None
    tail_supported = (target_supported and predicted_target_supported
                      # observed/pose 都是估计量 ⇒ 段判定用关联容差（几何判据不动）
                      and _support_contains_segment(support, map_value['resolution'], observed, pose,
                                                    config, cells=target_cells,
                                                    tol=config.support_assoc_tol_m)
                      and _support_contains_segment(support, map_value['resolution'], pose, tail_end,
                                                    config, cells=target_cells,
                                                    tol=config.support_assoc_tol_m))
    if planned_distance <= 1e-12:
        if now >= target[3]:
            if not target_supported:
                return dict(zero, reason='E_LOCAL_SUPPORT')
            return dict(zero, reason='segment_complete' if tail_supported else 'hold',
                        hold_branch='segment_not_reached', complete=bool(tail_supported))
        collision = body_collision(map_value, (*pose, now), (*pose, target[3]), obstacles, config, contacts, contact_window)
        return dict(zero, reason='E_LOCAL_COLLISION' if collision else 'hold',
                    hold_branch='waiting_target_time')
    # A low-speed legged carrier can overshoot a short committed step.  Chasing
    # that fixed waypoint backwards causes forward/backward oscillation; once
    # the observed pose is past the waypoint along the segment, advance. A
    # declared transfer instead keeps tracking until its target support holds.
    dx, dy = target[0] - a[0], target[1] - a[1]
    horizontal = math.hypot(dx, dy)
    overshot = (horizontal > 1e-9 and
                (observed[0] - target[0]) * dx + (observed[1] - target[1]) * dy > 1e-3 * horizontal)
    if overshot and not target_supported and contacts[0] == contacts[1]:
        return dict(zero, reason='E_LOCAL_SUPPORT')
    # A zero command still has the previous command's transport tail. Keep the
    # committed segment until that entire tail stays on its target support.
    if target_supported and not tail_supported:
        # 目标面已支撑但**旧指令的在途尾段**还没落到目标面：等尾段过去再走
        return dict(zero, reason='hold', hold_branch='tail_pending')
    if target_supported and (overshot or observed_distance + tail <= 1e-6):
        return dict(zero, reason='segment_complete', complete=True)
    # The geometric segment is committed; its actual-time collision check below
    # permits feedback tracking up to the existing experimental speed cap. This
    # leaves terminal settling time inside the original trajectory validity.
    speed = config.max_speed_mps
    remaining_time = max(control_period_s, distance / speed)
    collision_config = replace(config, radius_m=config.radius_m + uncertainty_m)
    collision = body_collision(map_value, (*pose, now), (*target[:3], now + remaining_time),
                               obstacles, collision_config, contacts, contact_window)
    if collision:
        return dict(zero, reason='E_LOCAL_COLLISION', collision=collision)
    # Prediction can already be across a cell boundary while raw feedback is
    # still outside the target support. Only inside the EXISTING creep band,
    # use raw feedback for the correction direction; retain the prediction's
    # collision check above and also check the actual correction sweep.
    if not target_supported and observed_distance <= 5e-6 and distance <= 5e-6:
        collision = body_collision(map_value, (*observed, now), (*target[:3], now + remaining_time),
                                   obstacles, collision_config, contacts, contact_window)
        if collision:
            return dict(zero, reason='E_LOCAL_COLLISION', collision=collision)
        pose, distance = observed, observed_distance
    # Reserve the old command's in-flight tail and this command's own travel
    # over one control period plus the transport bound. The final creep band
    # caps the terminal speed so the tail itself stays inside the 1e-6 band.
    if distance <= 1e-15:
        return dict(zero, reason='hold' if target_supported else 'E_LOCAL_SUPPORT',
                    hold_branch='zero_distance')
    if distance <= 5e-6:
        scale = min(speed / distance, 5e-5 / distance)
        if tail_supported:
            horizon = control_period_s + config.command_latency_bound_s
            end = tuple(pose[i] + (target[i] - pose[i]) * scale * horizon for i in range(3))
            # pose/end 都是估计量 ⇒ 与上面的 observed/pose 判定同口径，用关联容差；
            # 漏传 tol 会退回 1e-6 几何容差，LIO 的毫米级 z 噪声就把每段都判成
            # creep_support hold（R2-06 实测）。碰撞/净空判据不动。
            if not _support_contains_segment(support, map_value['resolution'], pose, end,
                                             config, cells=target_cells,
                                             tol=config.support_assoc_tol_m):
                # Reuse the existing travel/tail reserve only when the normal
                # creep would leave an already acquired support. Applying it
                # outside that support would strand correction short of a cell.
                scale = min(scale, max(0., distance - tail - 5e-8) / (horizon * distance))
                end = tuple(pose[i] + (target[i] - pose[i]) * scale * horizon for i in range(3))
                if not _support_contains_segment(support, map_value['resolution'], pose, end,
                                                 config, cells=target_cells,
                                                 tol=config.support_assoc_tol_m):
                    return dict(zero, reason='hold', hold_branch='creep_support')
    else:
        horizon = control_period_s + config.command_latency_bound_s
        scale = min(speed / distance, max(0., distance - tail - 5e-8) / (horizon * distance))
    if target_supported and uncertainty_m > 0.:
        direction = tuple((target[i] - pose[i]) / distance for i in range(3))
        uncertain_end = tuple(pose[i] + previous[i] * config.command_latency_bound_s +
                              (target[i] - pose[i]) * scale * horizon +
                              direction[i] * uncertainty_m for i in range(3))
        if not _support_contains_segment(support, map_value['resolution'], pose, uncertain_end,
                                         config, cells=target_cells,
                                         tol=config.support_assoc_tol_m):
            return dict(zero, reason='hold', hold_branch='uncertainty_band')
    velocity = [(target[i] - pose[i]) * scale for i in range(3)]
    if contact_window is not None and contact_window.allow_old:
        end = tuple(pose[i] + velocity[i] * (control_period_s + config.command_latency_bound_s)
                    for i in range(3))
        if not contact_egress.outward(pose, end, uncertainty_m):
            return dict(zero, reason='hold')
    output = {'velocity': velocity, 'stop': False, 'complete': False, 'reason': 'track',
              'segment_target': list(target[:3]), 'execution_checked_at': now}
    if observed_projection is not None:
        output.update(contact_projection=observed_projection,
                      assoc_delta_m=observed_projection['assoc_delta_m'])
    return output


def command(result, now, map_id, map_version, localization_ok=True):
    """Fail-closed 3D velocity; validity/map/localization are checked every tick."""
    zero = {'velocity': [0.0, 0.0, 0.0], 'stop': True}
    if not localization_ok:
        return dict(zero, reason='E_LOCAL_LOCALIZATION')
    if not result or not result.get('ok'):
        return dict(zero, reason='E_LOCAL_NO_TRAJECTORY')
    if result['map_id'] != map_id or result['map_version'] != map_version:
        return dict(zero, reason='E_LOCAL_MAP_STALE')
    if not math.isfinite(now) or now < result['created_at'] or now >= result['valid_until']:
        return dict(zero, reason='E_LOCAL_EXPIRED')
    points = result['trajectory']
    for a, b in zip(points, points[1:]):
        if a[3] <= now < b[3]:
            velocity = [(b[i] - a[i]) / (b[3] - a[3]) for i in range(3)]
            return {'velocity': velocity, 'stop': all(abs(v) < 1e-12 for v in velocity),
                    'reason': 'hold' if all(abs(v) < 1e-12 for v in velocity) else 'track'}
    return dict(zero, reason='E_LOCAL_EXPIRED')
