#!/usr/bin/env python3
"""Exercise the real Support A* on tracked map assets without ROS or motion."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
PLANNER = ROOT / 'navigation/algorithms/planning/global/lite3_global_planning'
MAPS = ROOT / 'data/maps/generated'
RAMP = ROOT / 'subprojects/simulation/ws/src/lite3_gazebo_sim/scenarios/ramp_nav'
sys.path.insert(0, str(PLANNER))
import support_planner


def read_map(path):
    body = path.read_bytes()
    return json.loads(body), hashlib.sha256(body).hexdigest()


def route(value, start, goal, **policy):
    result = support_planner.plan(value, start, goal, **policy)
    path = result['path']
    assert path[0][:3] == start and path[-1][:3] == goal, path
    surfaces = {surface['surface_id']: surface for surface in value['surfaces']}
    masks = {sid: support_planner.rep.surface_cells(s) for sid, s in surfaces.items()}
    for x, y, z, sid in path:
        assert z == surfaces[sid]['z_reference'], (x, y, z, sid)
        assert support_planner.rep.contains_xy(surfaces[sid], value['resolution'], x, y,
                                               cells=masks[sid]), (x, y, z, sid)
    links = {(sid, edge['to']) for sid, s in surfaces.items() for edge in s['edges']}
    links.update((edge['to'], sid) for sid, s in surfaces.items() for edge in s['edges']
                 if edge['bidirectional'])
    assert all((item['from'], item['to']) in links for item in result['transitions'])
    return {'start': start, 'goal': goal, 'inputs': policy, 'result': result}


def rejected(value, start, goal, code, **policy):
    try:
        support_planner.plan(value, start, goal, **policy)
    except support_planner.PlannerError as error:
        assert error.code == code, (code, error.code)
        return {'start': start, 'goal': goal, 'inputs': policy, 'error': error.code,
                'detail': error.detail}
    raise AssertionError('expected ' + code)


def main():
    nist_path = MAPS / 'nist_mapped_v1.json'
    nist, nist_digest = read_map(nist_path)
    start, goal = (-0.85, -0.35, 0.116308), (-0.85, -0.35, 0.513317)
    same_xy = route(nist, start, goal, min_clearance_m=0.05,
                    start_surface_id='m1', goal_surface_id='m5')
    assert same_xy['result']['path'][0][3] == 'm1'
    assert same_xy['result']['path'][-1][3] == 'm5'
    assert same_xy['result']['transitions']
    perturbed_goal = (-0.85, -0.35, 0.513310)
    unhinted = support_planner.plan(nist, start, perturbed_goal, min_clearance_m=0.05)
    assert unhinted['path'][-1] == (*goal, 'm5')
    wrong_layer = rejected(nist, (0.05, -0.95, 0.116308), (0.05, -0.95, 0.513317),
                           'E_PLAN_GOAL_INVALID', min_clearance_m=0.05)
    wrong_resolution = rejected(nist, start, goal, 'E_PLAN_INPUT', resolution=0.2)

    ramp_path = RAMP / 'maps/ramp.json'
    ramp, ramp_digest = read_map(ramp_path)
    manifest = json.loads((RAMP / 'scene_manifest.json').read_bytes())
    for name, digest in manifest['sha256'].items():
        assert hashlib.sha256((RAMP / name).read_bytes()).hexdigest() == digest, name
    geometry = json.loads((RAMP / 'geometry/ramp.json').read_bytes())
    envelope = geometry['planning_envelope']
    assert ramp['source']['sha256'] == manifest['sha256']['geometry/ramp.json']
    ramp_result = route(ramp, (-2.0, 1.0, 0.0), (6.0, 1.0, 0.6),
                        min_clearance_m=envelope['clearance_m'],
                        robot_radius_m=envelope['radius_m'], robot_height_m=envelope['height_m'])
    assert [s['surface'] for s in ramp_result['result']['segments']] == (
        ['ground'] + ['ramp%02d' % i for i in range(1, 11)] + ['platform'])
    first_riser = next(box for box in geometry['boxes'] if box['name'] == 'ramp01')
    ground_under_solid = [point for point in ramp_result['result']['path']
                          if point[3] == 'ground'
                          and all(lo < x < hi for x, lo, hi in zip(point[:2], first_riser['min'], first_riser['max']))
                          and first_riser['min'][2] <= point[2] < first_riser['max'][2]]
    assert ground_under_solid, 'the legacy fixture overlap must be recorded with this asset'

    scan_path = MAPS / 'ramp_scan10_v1.json'
    scan, scan_digest = read_map(scan_path)
    scan_path_result = route(scan, (1.55, -0.05, -0.049209),
                             (1.45, 1.45, -0.049209))
    assert len(scan['surfaces']) == 1 and not scan_path_result['result']['transitions']
    report = {
        'command': 'python3 -B scripts/verify/r3_support_routes.py',
        'revision': subprocess.check_output(['git', 'rev-parse', 'HEAD'],
                                           cwd=ROOT, text=True).strip(),
        'planner_sha256': hashlib.sha256((PLANNER / 'support_planner.py').read_bytes()).hexdigest(),
        'same_xy_registered_map': {'asset': str(nist_path.relative_to(ROOT)),
                                   'sha256': nist_digest, **same_xy},
        'unhinted_nearest_layer': {'requested_goal': perturbed_goal, 'actual': unhinted['path'][-1]},
        'wrong_layer': wrong_layer,
        'measured_mask_resampling': wrong_resolution,
        'declared_gazebo_ramp_topology': {
            'asset': str(ramp_path.relative_to(ROOT)), 'sha256': ramp_digest,
            **ramp_result, 'geometry_clearance_verified': False,
            'known_solid_overlap': {'box': first_riser, 'route_points': ground_under_solid},
        },
        'diagnostic_scan_flat_patch_only': {'asset': str(scan_path.relative_to(ROOT)),
                                            'sha256': scan_digest, **scan_path_result},
    }
    print(json.dumps(report, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
