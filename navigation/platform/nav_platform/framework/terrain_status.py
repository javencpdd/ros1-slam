"""`v9.terrain_status/1` 的纯构造逻辑（无 ROS 依赖，便于离线评价与单测）。

与节点分开的理由同 `localization_contract`：事实的**构造**要能被离线复算，
ROS 只负责取输入、发布和计时。本模块不读参数、不发布、不看时钟，`now_wall` 由调用方给。

哨兵约定（与 schema 一致）：未观测的数值一律 -1，字符串一律空串，方向为 `none`；
`state` 三态：`ok` / `unknown`（有输入但不成立）/ `stale`（输入超龄）。
"""
import math

import stair_ahead as steps

TYPE_ID = 'v9.terrain_status/1'


def surface_at(surfaces, x, y, z, z_tol=0.30):
    for surface in surfaces:
        box = surface['footprint']
        if not (box['min_x'] <= x <= box['max_x'] and box['min_y'] <= y <= box['max_y']):
            continue
        if abs(z - surface['z_reference']) <= z_tol:
            return surface
    return None


def clearance_above(surfaces, x, y, z):
    """该 XY 列上方向最近面的净空；None 表示没有顶棚。"""
    above = [s['z_reference'] - z for s in surfaces
             if s['z_reference'] > z + 1e-9
             and s['footprint']['min_x'] <= x <= s['footprint']['max_x']
             and s['footprint']['min_y'] <= y <= s['footprint']['max_y']]
    return round(min(above), 4) if above else None


def build(map_value, pose, now_wall, ttl_s, lookahead_m,
          pose_age_s, map_age_s, max_age_s, source_id='terrain', heading_rad=None):
    surfaces = [s for s in map_value['surfaces'] if s.get('traversability') == 'supported']
    x, y, z = pose
    surface = surface_at(surfaces, x, y, z)
    status = {
        'type_id': TYPE_ID,
        'schema_version': 1,
        'source_id': source_id,
        'map_id': map_value['map_id'],
        'map_version': int(map_value['map_version']),
        'observed_wall': round(float(now_wall), 6),
        'ttl_s': float(ttl_s),
        'state': 'ok',
        'surface_id': surface['surface_id'] if surface else '',
        'surface_z': round(surface['z_reference'], 6) if surface else 0.0,
        'step_direction': 'none',
        'step_distance_m': -1.0,
        'step_height_m': -1.0,
        'step_to_surface': '',
        'slope_deg': -1.0,
        'clearance_m': -1.0,
        'reasons': [],
    }
    if pose_age_s > max_age_s or map_age_s > max_age_s:
        status['state'] = 'stale'
        status['reasons'] = ['E_TERRAIN_INPUT_STALE']
        return status
    if surface is None:
        status['state'] = 'unknown'
        status['reasons'] = ['E_TERRAIN_POSE_OFF_SUPPORT']
        return status
    clearance = clearance_above(surfaces, x, y, z)
    if clearance is not None:
        status['clearance_m'] = clearance
    else:
        status['reasons'].append('E_TERRAIN_NO_CEILING')
    if heading_rad is None or not math.isfinite(heading_rad):
        # 没有朝向就没有"前方"：不猜台阶，明确报未观测。
        status['reasons'].append('E_TERRAIN_NO_HEADING')
        status['slope_deg'] = -1.0
        return status
    path = [(x, y, z),
            (x + math.cos(heading_rad) * lookahead_m,
             y + math.sin(heading_rad) * lookahead_m, z)]
    try:
        ahead = steps.stair_ahead(map_value, pose, path, lookahead_m=lookahead_m)
    except (ValueError, KeyError, TypeError):
        status['state'] = 'unknown'
        status['reasons'].append('E_TERRAIN_MAP_INVALID')
        return status
    if ahead.get('ahead'):
        status.update(step_direction=ahead['direction'],
                      step_distance_m=float(ahead['distance_m']),
                      step_height_m=float(ahead['step_m']),
                      step_to_surface=ahead['to_surface'])
        if ahead['distance_m'] > 1e-6:
            grade = math.degrees(math.atan2(ahead['step_m'], ahead['distance_m']))
            status['slope_deg'] = round(min(grade, 90.0), 3)
    else:
        status['reasons'].append('E_TERRAIN_NO_STEP_WITHIN_LOOKAHEAD')
        status['slope_deg'] = 0.0
    return status


def not_ready(now_wall, ttl_s, reason='E_TERRAIN_NOT_READY', source_id='terrain'):
    return {'type_id': TYPE_ID, 'schema_version': 1, 'source_id': source_id,
            'map_id': 'unknown', 'map_version': 0,
            'observed_wall': round(float(now_wall), 6), 'ttl_s': float(ttl_s),
            'state': 'unknown', 'reasons': [reason],
            'surface_id': '', 'surface_z': 0.0, 'step_direction': 'none',
            'step_distance_m': -1.0, 'step_height_m': -1.0,
            'step_to_surface': '', 'slope_deg': -1.0, 'clearance_m': -1.0}
