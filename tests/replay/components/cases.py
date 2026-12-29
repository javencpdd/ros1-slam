"""Deterministic inputs shared within a role. No bag, live sensor or simulator required."""
import hashlib
import json
import math


def make_case(prefix, role):
    if role in ('mapping', 'global_localization'):
        # A stationary 32-ring scanner in an asymmetric rectangular room.
        # Separate prior and measurement sampling lattices, both in the sensor frame at t0.
        case = dict(room=[-2., 4., -3., 2., -.6, 2.], rings=32, columns=180,
                    frames=40 if role == 'mapping' else 16, hz=10, imu_hz=200,
                    initial_xyz=[0., 0., 0.], acceleration=[0., 0., 9.81])
        case['scan_sha256'] = hashlib.sha256(points(case)).hexdigest()
        if role == 'global_localization':
            case['prior_sha256'] = hashlib.sha256(points(case, prior=True)).hexdigest()
        return case
    mapping = json.loads((prefix / 'share/nav_platform/contracts/fixtures/map_single_floor.json').read_text())
    return dict(mapping=mapping, start=[0., 0., 0.], goal=[1.5, 0., 0.], obstacles=[])


def points(case, prior=False):
    import numpy as np
    dtype = np.dtype(dict(names=['x', 'y', 'z', 'intensity', 'time', 'ring'],
                          formats=['<f4'] * 5 + ['<u2'], offsets=[0, 4, 8, 16, 20, 24], itemsize=32))
    n = case['columns']
    result = np.zeros(n * case['rings'], dtype=dtype)
    for col in range(n):
        theta = 2 * math.pi * (col + (0.5 if prior else 0)) / n
        for ring in range(case['rings']):
            direction = [math.cos(theta), math.sin(theta), math.tan(math.radians(ring - 15))]
            scale = min(case['room'][2 * i + int(v > 0)] / v
                        for i, v in enumerate(direction) if abs(v) > 1e-12)
            result[col * case['rings'] + ring] = (
                *(scale * v for v in direction), 100., col / n / case['hz'], ring)
    return result.tobytes()


def measure_path(samples, goal):
    xyz = [point[:3] for point in samples]
    if len(xyz) < 2 or not all(math.isfinite(v) for point in xyz for v in point):
        raise ValueError('empty or invalid path')
    return dict(samples=len(xyz), length_m=round(sum(math.dist(a, b) for a, b in zip(xyz, xyz[1:])), 6),
                end_error_m=round(math.dist(xyz[-1], goal), 6))


def plan(prefix, package, case):
    import sys
    sys.path.insert(0, str(prefix / 'lib' / package))
    if package == 'global_planning':
        import support_planner as engine
    elif package == 'global_pct':
        import pct_planner as engine
    else:
        raise ValueError('no offline planner binding')
    result = engine.plan(case['mapping'], case['start'], case['goal'])
    if not result['ok']:
        raise ValueError(result['reason'])
    stats = measure_path(result.get('path', result.get('trajectory')), case['goal'])
    stats['expansions'] = result['expansions']
    if package == 'global_pct':
        stats['tomogram'] = result['tomogram']
    return stats
