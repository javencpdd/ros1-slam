"""Offline deterministic builder for traversability_map/v1 views.

Usage:
  python3 -m navigation_traversability.builder \
      --support-map map.json --pcd cloud.pcd \
      --profile lite3_robot_v2.json --policy lite3_x86_sim_policy.json \
      --scenario two_floor_nav --out view.json
"""
import argparse
import json
import sys
from pathlib import Path

from .map_v1 import (MapError, canonical_bytes, compile_view, load_json_file,
                     static_obstacle_clearance, validate_view)
from .pcd_geometry import extract_observation, read_pcd


def observation_from_support_geometry(support_map, *, overhead_clearance_m,
                                      source='support_geometry', observation_id,
                                      stamp=0.0, validity=None):
    """Build an explicit geometry observation from a support map's real cells.

    Only cell membership and surface z_reference are used; overhead clearance
    must be supplied explicitly (absence is never defaulted to free space).
    """
    if isinstance(overhead_clearance_m, bool) \
            or not isinstance(overhead_clearance_m, (int, float)) \
            or not (overhead_clearance_m == overhead_clearance_m) \
            or overhead_clearance_m <= 0:
        raise MapError('E_TRAV_OBSERVATION_INVALID',
                       'explicit positive overhead_clearance_m is required')
    import math as _math
    from .map_v1 import surface_cells
    if support_map.get('kind') != 'support_map':
        raise MapError('E_TRAV_MAP_MISMATCH', 'support_map kind required')
    resolution = float(support_map.get('resolution') or 0.0)
    if not _math.isfinite(resolution) or resolution <= 0:
        raise MapError('E_TRAV_OBSERVATION_INVALID', 'support_map resolution invalid')
    cells_out = []
    for surface in support_map.get('surfaces') or []:
        if surface.get('traversability') != 'supported':
            continue
        sid = surface['surface_id']
        cell_set = surface_cells(surface)
        if cell_set is None:
            raise MapError('E_TRAV_OBSERVATION_INVALID',
                           'geometry observation requires explicit cells on %s' % sid)
        z_ref = float(surface.get('z_reference', 0.0))

        def width(ix, iy):
            rx = 1
            x = ix - 1
            while (x, iy) in cell_set:
                rx += 1
                x -= 1
            x = ix + 1
            while (x, iy) in cell_set:
                rx += 1
                x += 1
            ry = 1
            y = iy - 1
            while (ix, y) in cell_set:
                ry += 1
                y -= 1
            y = iy + 1
            while (ix, y) in cell_set:
                ry += 1
                y += 1
            return float(resolution * min(rx, ry))

        for ix, iy in sorted(cell_set):
            clearance = float(overhead_clearance_m)
            static_clearance, _static_ids = static_obstacle_clearance(
                support_map, surface, int(ix), int(iy), resolution)
            if static_clearance is not None:
                clearance = min(clearance, static_clearance)
            cells_out.append({
                'surface_id': sid, 'ix': int(ix), 'iy': int(iy),
                'covered': True, 'unknown': False,
                'z_min': z_ref, 'z_max': z_ref, 'z_mean': z_ref,
                'roughness_m': 0.0, 'step_height_m': 0.0, 'slope_deg': 0.0,
                'overhead_clearance_m': clearance,
                'support_width_m': round(width(ix, iy), 6),
                'confidence': 1.0, 'source': source,
                'method': 'declared_support_geometry',
            })
    return {
        'schema': 'terrain_observation/v1', 'observation_id': observation_id,
        'source': source, 'frame': support_map.get('frame', 'map'),
        'map_id': support_map.get('map_id'),
        'map_version': support_map.get('map_version'),
        'resolution': resolution, 'stamp': stamp,
        'coverage': {'resolution_m': resolution,
                     'total_cells': len(cells_out),
                     'covered_cells': len(cells_out),
                     'method': 'declared_support_geometry'},
        'unknown_policy': 'keep_unknown', 'validity': validity,
        'cells': cells_out,
    }


def build_view(*, profile_path, policy_path, scenario, support_map_path=None,
               support_map=None, observation=None, observation_path=None,
               pcd_path=None, execution_domain='simulation', target='x86_sim',
               now=None, description=None, observation_id='pcd-observation',
               stamp=0.0, validity=None, support_band_m=0.25,
               overhead_band_m=0.25, step_split_m=0.06, map_geometry=None):
    if support_map is None:
        if support_map_path is None:
            raise MapError('E_TRAV_MAP_MISMATCH', 'support_map or support_map_path required')
        support_map, _ = load_json_file(support_map_path)
    if observation is None:
        if observation_path is not None:
            observation, _ = load_json_file(observation_path)
        elif pcd_path is not None:
            observation = extract_observation(
                read_pcd(pcd_path), support_map, observation_id=observation_id,
                stamp=stamp, validity=validity, support_band_m=support_band_m,
                overhead_band_m=overhead_band_m, step_split_m=step_split_m)
        elif map_geometry:
            observation = observation_from_support_geometry(
                support_map, overhead_clearance_m=map_geometry['overhead_clearance_m'],
                source=map_geometry.get('source', 'support_geometry'),
                observation_id=observation_id, stamp=stamp, validity=validity)
        else:
            raise MapError('E_TRAV_OBSERVATION_INVALID',
                           'one of observation/observation_path/pcd_path is required')
    view = compile_view(support_map, observation, profile_path, policy_path,
                        scenario=scenario, execution_domain=execution_domain,
                        target=target, now=now, description=description)
    validate_view(view, profile_path=profile_path, policy_path=policy_path,
                  scenario=scenario, execution_domain=execution_domain,
                  target=target, now=now)
    return view, observation


def write_view(view, path):
    payload = canonical_bytes(view)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_bytes(payload)
    tmp.replace(path)
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--support-map', required=True)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--pcd')
    source.add_argument('--observation')
    source.add_argument('--from-map-geometry', action='store_true')
    parser.add_argument('--overhead-clearance-m', type=float)
    parser.add_argument('--geometry-source', default='support_geometry')
    parser.add_argument('--profile', required=True)
    parser.add_argument('--policy', required=True)
    parser.add_argument('--scenario', required=True)
    parser.add_argument('--out', required=True)
    parser.add_argument('--observation-out')
    parser.add_argument('--observation-id', default='pcd-observation')
    parser.add_argument('--stamp', type=float, default=0.0)
    parser.add_argument('--max-age-s', type=float, default=None)
    parser.add_argument('--support-band-m', type=float, default=0.25)
    parser.add_argument('--step-split-m', type=float, default=0.06)
    args = parser.parse_args(argv)
    try:
        validity = ({'max_age_s': args.max_age_s}
                    if args.max_age_s is not None else None)
        map_geometry = None
        if args.from_map_geometry:
            if args.overhead_clearance_m is None:
                parser.error('--from-map-geometry requires --overhead-clearance-m')
            map_geometry = {'overhead_clearance_m': args.overhead_clearance_m,
                            'source': args.geometry_source}
        view, observation = build_view(
            profile_path=args.profile, policy_path=args.policy,
            scenario=args.scenario, support_map_path=args.support_map,
            pcd_path=args.pcd, observation_path=args.observation,
            observation_id=args.observation_id, stamp=args.stamp,
            validity=validity, support_band_m=args.support_band_m,
            step_split_m=args.step_split_m, map_geometry=map_geometry)
        payload = write_view(view, args.out)
        if args.observation_out:
            obs_path = Path(args.observation_out)
            obs_path.parent.mkdir(parents=True, exist_ok=True)
            obs_path.write_bytes(canonical_bytes(observation))
        print(json.dumps({
            'ok': True, 'view_id': view['view_id'],
            'content_sha256': view['content_sha256'],
            'artifact_sha256': __import__('hashlib').sha256(payload).hexdigest(),
            'bytes': len(payload),
            'summary': view.get('summary'),
        }, ensure_ascii=False, sort_keys=True))
        return 0
    except (MapError, OSError, ValueError, KeyError) as error:
        sys.stderr.write('ERROR: %s\n' % getattr(error, 'code', error))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
