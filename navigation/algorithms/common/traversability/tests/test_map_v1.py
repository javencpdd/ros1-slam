import copy
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from navigation_traversability import map_v1
from navigation_traversability.pcd_geometry import extract_observation, read_pcd
from navigation_traversability.live import evaluate_live, live_route_check

ROOT = Path(__file__).resolve().parents[5]
PROFILE = ROOT / 'navigation/platform/nav_platform/configs/robot/lite3_robot_v2.json'
POLICY = ROOT / 'navigation/platform/nav_platform/configs/robot/lite3_x86_sim_policy.json'


def support_map(step=0.11, with_low=True, with_high=True, with_unknown=False):
    cells = {'encoding': 'rle', 'runs': [[0, 0, 1]]} if not with_unknown else {'encoding': 'rle', 'runs': [[0, 0, 2]]}
    footprint = {'min_x': 0.0, 'min_y': 0.0, 'max_x': 0.2 if with_unknown else 0.1, 'max_y': 0.1}
    surfaces = []
    if with_low:
        surfaces.append({'surface_id': 'low', 'z_reference': 0.0,
                         'traversability': 'supported', 'footprint': footprint,
                         'cells': copy.deepcopy(cells),
                         'edges': [{'to': 'high', 'kind': 'step',
                                    'max_step_height_m': max(step, 0.0),
                                    'bidirectional': True}] if with_high else []})
    if with_high:
        surfaces.append({'surface_id': 'high', 'z_reference': step,
                         'traversability': 'supported', 'footprint': footprint,
                         'cells': copy.deepcopy(cells),
                         'edges': [{'to': 'low', 'kind': 'step',
                                    'max_step_height_m': max(step, 0.0),
                                    'bidirectional': True}]})
    return {'kind': 'support_map', 'schema_version': 3, 'map_id': 'trav_fixture',
            'map_version': 1, 'frame': 'map', 'resolution': 0.1,
            'extent': {'width': 2, 'height': 1}, 'surfaces': surfaces,
            'obstacles': [], 'source': {'uri': 'fixture://trav'}, 'metrics': {}}


def cell(sid, ix=0, iy=0, z=0.0, step=0.0, slope=0.0, roughness=0.0,
         clearance=1.0, width=1.0, covered=True, unknown=False, **extra):
    value = {
        'surface_id': sid, 'ix': ix, 'iy': iy, 'covered': covered,
        'unknown': unknown, 'z_mean': z, 'z_min': z, 'z_max': z,
        'step_height_m': step, 'slope_deg': slope, 'roughness_m': roughness,
        'overhead_clearance_m': clearance, 'support_width_m': width,
    }
    value.update(extra)
    return value


def observation(cells, now=1000.0, map_id='trav_fixture', map_version=1, frame='map',
                validity=None):
    return {
        'observation_id': 'obs-fixture', 'source': 'fixture', 'frame': frame,
        'map_id': map_id, 'map_version': map_version, 'stamp': now - 1.0,
        'coverage': {'resolution_m': 0.1}, 'unknown_policy': 'keep_unknown',
        'validity': validity or {'max_age_s': 10.0}, 'cells': cells,
    }


def compile_direct(support=None, obs=None, **kwargs):
    support = support or support_map()
    if obs is None:
        obs = observation([
            cell('low', z=0.0), cell('high', z=kwargs.pop('high_z', 0.11)),
        ])
    return map_v1.compile_view(support, obs, PROFILE, POLICY,
                               scenario='x86_sim_fixture', now=1000.0, **kwargs)


class MapV1Tests(unittest.TestCase):
    def test_positive_simulation_compile_and_reload(self):
        view = compile_direct()
        self.assertEqual(view['schema'], 'traversability_map/v1')
        self.assertFalse(view['grants_motion'])
        self.assertEqual(view['capability']['limits']['max_step_height_m'], 0.12)
        self.assertEqual(view['capability']['limits']['max_slope_deg'], 15.0)
        self.assertEqual(view['capability']['limits']['max_roughness_m'], 0.03)
        self.assertEqual(view['summary']['cells']['passable'], 2)
        self.assertTrue(all(e['passable'] for e in view['edges']))
        self.assertTrue(map_v1.validate_view(view, PROFILE, POLICY,
                                             scenario='x86_sim_fixture'))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'view.json'
            path.write_bytes(map_v1.canonical_bytes(view))
            loaded = map_v1.load_view(path, profile_path=PROFILE, policy_path=POLICY,
                                      scenario='x86_sim_fixture', now=1000.0)
            self.assertEqual(loaded['view_id'], view['view_id'])
            self.assertEqual(loaded['content_sha256'], view['content_sha256'])

    def test_capability_values_have_single_source_in_profile(self):
        text = POLICY.read_text(encoding='utf-8')
        policy = json.loads(text)
        self.assertEqual(policy['profile']['sha256'], map_v1.digest_bytes(PROFILE.read_bytes()))
        self.assertNotIn('0.12', text)
        self.assertNotIn('15.0', text)
        self.assertNotIn('0.03', text)
        resolved = map_v1.resolve_capability(PROFILE, POLICY, 'x86_sim_fixture')
        self.assertEqual(resolved['limits']['max_step_height_m'], 0.12)
        self.assertEqual(resolved['limits']['max_slope_deg'], 15.0)
        self.assertEqual(resolved['limits']['max_roughness_m'], 0.03)

    def test_declared_prohibited_requires_explicit_policy_and_domain(self):
        policy = json.loads(POLICY.read_text(encoding='utf-8'))
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / 'policy.json'
            base.write_bytes(POLICY.read_bytes())
            # Remove the declared-accept allowlist: generic evaluator must reject.
            bad = copy.deepcopy(policy)
            bad['accept_declared_fields'] = []
            bad_path = Path(tmp) / 'bad_policy.json'
            bad_path.write_bytes(map_v1.canonical_bytes(bad))
            with self.assertRaises(map_v1.MapError) as caught:
                map_v1.resolve_capability(PROFILE, bad_path, 'x86_sim_fixture')
            self.assertEqual(caught.exception.code, 'E_TRAV_CAPABILITY_UNVERIFIED')
            # Real robot domain is always rejected even with a valid policy.
            with self.assertRaises(map_v1.MapError) as caught:
                map_v1.resolve_capability(PROFILE, base, 'x86_sim_fixture',
                                          execution_domain='real_robot')
            self.assertEqual(caught.exception.code, 'E_TRAV_DOMAIN')
            # Wrong profile digest.
            wrong = copy.deepcopy(policy)
            wrong['profile']['sha256'] = '0' * 64
            wrong_path = Path(tmp) / 'wrong_policy.json'
            wrong_path.write_bytes(map_v1.canonical_bytes(wrong))
            with self.assertRaises(map_v1.MapError) as caught:
                map_v1.resolve_capability(PROFILE, wrong_path, 'x86_sim_fixture')
            self.assertEqual(caught.exception.code, 'E_TRAV_POLICY_MISMATCH')

    def test_tested_prohibited_and_missing_brake_rejected(self):
        profile = json.loads(PROFILE.read_text(encoding='utf-8'))
        profile['capability']['max_step_height_m']['level'] = 'tested'
        policy = json.loads(POLICY.read_text(encoding='utf-8'))
        with tempfile.TemporaryDirectory() as tmp:
            profile_path = Path(tmp) / 'profile.json'
            profile_path.write_bytes(map_v1.canonical_bytes(profile))
            policy['profile']['sha256'] = map_v1.digest_bytes(profile_path.read_bytes())
            policy_path = Path(tmp) / 'policy.json'
            policy_path.write_bytes(map_v1.canonical_bytes(policy))
            with self.assertRaises(map_v1.MapError) as caught:
                map_v1.resolve_capability(profile_path, policy_path, 'x86_sim_fixture')
            self.assertEqual(caught.exception.code, 'E_TRAV_CAPABILITY_UNVERIFIED')
        bad = json.loads(PROFILE.read_text(encoding='utf-8'))
        bad['brake']['max_decel_mps2'] = 0.0
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'profile.json'; p.write_bytes(map_v1.canonical_bytes(bad))
            pol = json.loads(POLICY.read_text(encoding='utf-8'))
            pol['profile']['sha256'] = map_v1.digest_bytes(p.read_bytes())
            pp = Path(tmp) / 'policy.json'; pp.write_bytes(map_v1.canonical_bytes(pol))
            with self.assertRaises(map_v1.MapError) as caught:
                map_v1.resolve_capability(p, pp, 'x86_sim_fixture')
            self.assertEqual(caught.exception.code, 'E_TRAV_VIEW_INVALID')

    def test_capability_downgrade_changes_view_and_blocks_step(self):
        view12 = compile_direct(high_z=0.11)
        self.assertTrue(all(e['passable'] for e in view12['edges']))
        profile = json.loads(PROFILE.read_text(encoding='utf-8'))
        profile['capability']['max_step_height_m']['value'] = 0.10
        policy = json.loads(POLICY.read_text(encoding='utf-8'))
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'profile.json'; p.write_bytes(map_v1.canonical_bytes(profile))
            pol = copy.deepcopy(policy); pol['profile']['sha256'] = map_v1.digest_bytes(p.read_bytes())
            pp = Path(tmp) / 'policy.json'; pp.write_bytes(map_v1.canonical_bytes(pol))
            obs = observation([cell('low', z=0.0), cell('high', z=0.11)])
            view10 = map_v1.compile_view(support_map(), obs, p, pp,
                                         scenario='x86_sim_fixture', now=1000.0)
            self.assertFalse(all(e['passable'] for e in view10['edges']))
            self.assertNotEqual(view12['content_sha256'], view10['content_sha256'])
            self.assertNotEqual(view12['view_id'], view10['view_id'])

    def test_thresholds_and_static_unknown_impassable(self):
        # 0.12 exactly passes; 0.13 blocked; missing observation = unknown/not passable.
        obs = observation([
            cell('low', z=0.0, step=0.12), cell('high', z=0.12, step=0.12),
        ])
        view = compile_direct(obs=obs)
        self.assertTrue(all(c['passable'] for layer in view['layers'] for c in layer['cells']))
        obs_bad = observation([
            cell('low', z=0.0, step=0.13), cell('high', z=0.13, step=0.13),
        ])
        view_bad = compile_direct(obs=obs_bad)
        self.assertTrue(all(not c['passable'] for layer in view_bad['layers'] for c in layer['cells']))
        obs_missing = observation([cell('low', z=0.0)])
        support = support_map(with_unknown=True)
        # Add a missing second low cell and a high surface single cell observation.
        support['surfaces'][1]['cells'] = {'encoding': 'rle', 'runs': []}
        support['surfaces'][1]['edges'] = []
        support['surfaces'][0]['edges'] = []
        obs_missing = observation([cell('low', ix=0, iy=0, z=0.0)])
        view_missing = compile_direct(support=support, obs=obs_missing)
        cells = {(l['surface_id'], c['ix'], c['iy']): c
                 for l in view_missing['layers'] for c in l['cells']}
        self.assertEqual(cells[('low', 0, 0)]['class'], 'passable')
        self.assertFalse(cells[('low', 1, 0)]['passable'])
        self.assertEqual(cells[('low', 1, 0)]['class'], 'unknown')

    def test_threshold_matrix_step_slope_roughness(self):
        def one_cell(**geometry):
            support = support_map(with_high=False)
            support['surfaces'][0]['edges'] = []
            obs = observation([cell('low', z=0.0, **geometry)])
            view = compile_direct(support=support, obs=obs)
            return view['layers'][0]['cells'][0]['passable']

        # 11/12/13 cm step: equal to the 12 cm limit passes, 13 blocks.
        for step, expected in ((0.11, True), (0.12, True), (0.13, False)):
            self.assertEqual(one_cell(step_height_m=step), expected, ('step', step))
        # 14/15/16 deg continuous slope: 15 passes, 16 blocks.
        for slope, expected in ((14.0, True), (15.0, True), (16.0, False)):
            self.assertEqual(one_cell(slope_deg=slope), expected, ('slope', slope))
        # 2/3/4 cm roughness: 3 passes, 4 blocks.
        for rough, expected in ((0.02, True), (0.03, True), (0.04, False)):
            self.assertEqual(one_cell(roughness_m=rough), expected, ('rough', rough))

    def test_roughness_slope_clearance_width_limits(self):
        for field, value in (('roughness_m', 0.04), ('slope_deg', 16.0),
                             ('overhead_clearance_m', 0.5), ('support_width_m', 0.2)):
            obs = observation([cell('low', z=0.0, **{field: value})])
            support = support_map(with_high=False)
            support['surfaces'][0]['edges'] = []
            view = compile_direct(support=support, obs=obs)
            c = view['layers'][0]['cells'][0]
            self.assertFalse(c['passable'], field)
            self.assertEqual(c['class'], 'blocked', field)

    def test_bidirectional_edge_reverse_uses_target_cells(self):
        support = support_map()
        # Give low two cells (0,0),(1,0) and high only (1,0): pair differs by XY.
        support['surfaces'][0]['cells'] = {'encoding': 'rle', 'runs': [[0, 0, 2]]}
        support['surfaces'][1]['cells'] = {'encoding': 'rle', 'runs': [[0, 1, 1]]}
        support['surfaces'][0]['footprint'] = {'min_x': 0., 'max_x': .2,
                                               'min_y': 0., 'max_y': .1}
        support['surfaces'][1]['footprint'] = {'min_x': .1, 'max_x': .2,
                                               'min_y': 0., 'max_y': .1}
        obs = observation([cell('low', ix=0, iy=0, z=0.0),
                           cell('low', ix=1, iy=0, z=0.0),
                           cell('high', ix=1, iy=0, z=.11)])
        view = compile_direct(support=support, obs=obs)
        self.assertTrue(view['edges'])
        self.assertTrue(all(e['passable'] for e in view['edges']),
                        [(e['direction'], e['reason']) for e in view['edges']])
        self.assertTrue(any(e['direction'] == 'reverse' for e in view['edges']))

    def test_validate_rejects_digest_tamper_and_unknown_as_passable(self):
        view = compile_direct()
        tampered = copy.deepcopy(view)
        tampered['layers'][0]['cells'][0]['geometry']['step_height_m'] = 0.11
        with self.assertRaises(map_v1.MapError) as caught:
            map_v1.validate_view(tampered)
        self.assertEqual(caught.exception.code, 'E_TRAV_DIGEST')
        bad = compile_direct(obs=observation([cell('low', z=0.0, covered=False, unknown=True),
                                               cell('high', z=0.11)]))
        bad_cells = {(l['surface_id'], c['ix'], c['iy']): c
                     for l in bad['layers'] for c in l['cells']}
        self.assertFalse(bad_cells[('low', 0, 0)]['passable'])
        self.assertFalse(bad['static_unknown_passable'])


class PcdGeometryTests(unittest.TestCase):
    @staticmethod
    def pcd_ascii(path, rows, cols, zfn, ceiling=False):
        lines = ['# .PCD v0.7', 'VERSION 0.7', 'FIELDS x y z', 'SIZE 4 4 4',
                 'TYPE F F F', 'COUNT 1 1 1']
        pts = []
        for j in range(rows):
            for i in range(cols):
                x, y = 1.025 + i * 0.05, 1.025 + j * 0.05
                pts.append((x, y, zfn(x, y)))
        if ceiling:
            for j in range(rows):
                for i in range(cols):
                    pts.append((1.025 + i * 0.05, 1.025 + j * 0.05, 2.0))
        lines.append('WIDTH %d' % len(pts))
        lines.append('HEIGHT 1')
        lines.append('POINTS %d' % len(pts))
        lines.append('DATA ascii')
        lines.extend('%.6f %.6f %.6f' % p for p in pts)
        Path(path).write_text('\n'.join(lines) + '\n', encoding='utf-8')

    def test_raw_pcd_detail_preserved_in_observation_and_view(self):
        with tempfile.TemporaryDirectory() as tmp:
            a = Path(tmp) / 'a.pcd'; b = Path(tmp) / 'b.pcd'
            self.pcd_ascii(a, 20, 40, lambda x, y: 0.0 if x < 2.0 else 0.04)
            self.pcd_ascii(b, 20, 40, lambda x, y: 0.02)
            pts_a, pts_b = read_pcd(a), read_pcd(b)
            self.assertEqual(len(pts_a), 800); self.assertEqual(len(pts_b), 800)
            support = support_map(with_high=False)
            support['surfaces'][0].update({
                'z_reference': 0.02,
                'cells': {'encoding': 'rle', 'runs': [[j, 10, 20] for j in range(10, 20)]},
                'footprint': {'min_x': 1.0, 'min_y': 1.0, 'max_x': 3.0, 'max_y': 2.0},
                'edges': []})
            support['extent'] = {'width': 30, 'height': 20}
            obs_a = extract_observation(pts_a, support, observation_id='obs-a')
            obs_b = extract_observation(pts_b, support, observation_id='obs-b')
            self.assertNotEqual(map_v1.digest_value(obs_a), map_v1.digest_value(obs_b))
            means_a = {round(c['z_mean'], 3) for c in obs_a['cells'] if c.get('covered')}
            means_b = {round(c['z_mean'], 3) for c in obs_b['cells'] if c.get('covered')}
            self.assertIn(0.0, means_a); self.assertIn(0.04, means_a)
            self.assertEqual(means_b, {0.02})
            va = map_v1.compile_view(support, obs_a, PROFILE, POLICY,
                                     scenario='x86_sim_fixture', now=1000.0)
            vb = map_v1.compile_view(support, obs_b, PROFILE, POLICY,
                                     scenario='x86_sim_fixture', now=1000.0)
            self.assertNotEqual(va['content_sha256'], vb['content_sha256'])
            self.assertNotEqual(va['layers'][0]['cells'][0].get('z_mean'),
                                vb['layers'][0]['cells'][0].get('z_mean'))

    def test_pcd_stair_split_preserves_step_and_not_slope(self):
        import tempfile as _tempfile
        with _tempfile.TemporaryDirectory() as tmp:
            pcd = Path(tmp) / 'step11.pcd'
            # 10x10 cells at 0.1 m with ceiling; right half raised 11 cm.
            lines = ['VERSION 0.7', 'FIELDS x y z', 'SIZE 4 4 4',
                     'TYPE F F F', 'COUNT 1 1 1']
            pts = []
            for j in range(10):
                for i in range(10):
                    x, y = 1.0 + (i + .5) * .1, 1.0 + (j + .5) * .1
                    z = .11 if i >= 5 else 0.0
                    pts.append((x, y, z))
                    pts.append((x, y, 2.0))
            lines += ['WIDTH %d' % len(pts), 'HEIGHT 1',
                      'POINTS %d' % len(pts), 'DATA ascii']
            lines += ['%.4f %.4f %.4f' % p for p in pts]
            pcd.write_text('\n'.join(lines) + '\n', encoding='utf-8')
            support = support_map(with_high=False)
            support['surfaces'][0].update({
                'z_reference': 0.0,
                'cells': {'encoding': 'rle', 'runs': [[j, 10, 10] for j in range(10, 20)]},
                'footprint': {'min_x': 1.0, 'min_y': 1.0, 'max_x': 2.0, 'max_y': 2.0},
                'edges': []})
            support['extent'] = {'width': 20, 'height': 20}
            obs = extract_observation(read_pcd(pcd), support, observation_id='obs-step')
            by = {(c['surface_id'], c['ix'], c['iy']): c for c in obs['cells']}
            near_low = by[('low', 14, 12)]
            self.assertAlmostEqual(near_low['step_height_m'], .11, places=6)
            self.assertEqual(near_low['slope_deg'], 0.0)
            self.assertEqual(near_low.get('step_kind'), 'step')
            view = map_v1.compile_view(support, obs, PROFILE, POLICY,
                                       scenario='x86_sim_fixture', now=1000.0)
            cells = {(c['ix'], c['iy']): c for c in view['layers'][0]['cells']}
            self.assertTrue(cells[(14, 12)]['passable'])
            self.assertTrue(cells[(15, 12)]['passable'])

    def test_pcd_full_pipeline_reload_positive(self):
        with tempfile.TemporaryDirectory() as tmp:
            pcd = Path(tmp) / 'flat.pcd'
            self.pcd_ascii(pcd, 20, 20, lambda x, y: 0.0, ceiling=True)
            support = support_map(with_high=False)
            support['surfaces'][0].update({
                'z_reference': 0.0,
                'cells': {'encoding': 'rle', 'runs': [[j, 10, 20] for j in range(0, 20)]},
                'footprint': {'min_x': 1.0, 'min_y': 1.0, 'max_x': 2.0, 'max_y': 2.0},
                'edges': []})
            support['extent'] = {'width': 20, 'height': 20}
            obs = extract_observation(read_pcd(pcd), support, observation_id='obs-c')
            # 20 cells wide => run width 20*0.1=2.0 m, overhead clearance 2.0 m.
            self.assertTrue(any(c.get('covered') for c in obs['cells']))
            view = map_v1.compile_view(support, obs, PROFILE, POLICY,
                                       scenario='x86_sim_fixture', now=1000.0)
            self.assertGreater(view['summary']['cells']['passable'], 0)
            path = Path(tmp) / 'view.json'; path.write_bytes(map_v1.canonical_bytes(view))
            loaded = map_v1.load_view(path, profile_path=PROFILE, policy_path=POLICY,
                                      scenario='x86_sim_fixture', now=1000.0)
            self.assertEqual(loaded['content_sha256'], view['content_sha256'])


    def test_builder_cli_deterministic_and_atomic(self):
        from navigation_traversability import builder
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            pcd = tmp / 'flat.pcd'
            self.pcd_ascii(pcd, 20, 20, lambda x, y: 0.0, ceiling=True)
            support = support_map(with_high=False)
            support['surfaces'][0].update({
                'z_reference': 0.0,
                'cells': {'encoding': 'rle', 'runs': [[j, 10, 20] for j in range(0, 20)]},
                'footprint': {'min_x': 1.0, 'min_y': 1.0, 'max_x': 2.0, 'max_y': 2.0},
                'edges': []})
            support['extent'] = {'width': 20, 'height': 20}
            map_path = tmp / 'map.json'
            map_path.write_bytes(map_v1.canonical_bytes(support))
            before = map_path.read_bytes()
            out1, out2 = tmp / 'v1.json', tmp / 'v2.json'
            obs1 = tmp / 'o1.json'
            args = ['--support-map', str(map_path), '--pcd', str(pcd),
                    '--profile', str(PROFILE), '--policy', str(POLICY),
                    '--scenario', 'x86_sim_fixture', '--stamp', '999',
                    '--max-age-s', '10']
            self.assertEqual(builder.main(args + ['--out', str(out1),
                                                  '--observation-out', str(obs1)]), 0)
            self.assertEqual(builder.main(args + ['--out', str(out2)]), 0)
            self.assertEqual(out1.read_bytes(), out2.read_bytes())
            self.assertEqual(map_path.read_bytes(), before)
            loaded = map_v1.load_view(out1, profile_path=PROFILE, policy_path=POLICY,
                                      scenario='x86_sim_fixture', now=1000.0)
            self.assertEqual(loaded['schema'], 'traversability_map/v1')
            self.assertTrue(obs1.is_file())


class RuntimeBrakeTests(unittest.TestCase):
    def test_runtime_speed_rechecks_stopping_margin(self):
        view = compile_direct()
        self.assertAlmostEqual(map_v1.check_runtime_speed(view, 0.4), 0.12, places=6)
        with self.assertRaises(map_v1.MapError) as raised:
            map_v1.check_runtime_speed(view, 0.7)
        self.assertEqual(raised.exception.code, 'E_TRAV_BRAKE_BOUNDARY')
        with self.assertRaises(map_v1.MapError) as raised:
            map_v1.check_runtime_speed(view, -0.1)
        self.assertEqual(raised.exception.code, 'E_TRAV_BRAKE_BOUNDARY')


class LiveEvaluationTests(unittest.TestCase):
    def make_view(self):
        support = support_map(with_unknown=True)
        # low has cells (0,0) and (1,0); make high empty (avoid extra cells)
        support['surfaces'][0]['edges'] = []
        support['surfaces'][1]['cells'] = {'encoding': 'rle', 'runs': []}
        support['surfaces'][1]['edges'] = []
        obs = observation([cell('low', ix=0, iy=0, z=0.0)])
        return compile_direct(support=support, obs=obs), support

    def obs_for(self, cells, now=1000.0, **kw):
        return observation(cells, now=now, **kw)

    def test_static_unknown_never_passable_and_missing_live_blocks(self):
        view, _ = self.make_view()
        eval1 = evaluate_live(view, self.obs_for([
            cell('low', ix=0, iy=0, z=0.0), cell('low', ix=1, iy=0, z=0.0)
        ]), now=1000.0)
        self.assertEqual(eval1['status'], 'ready')
        self.assertTrue(eval1['cells'][('low', 0, 0)]['passable'])
        # Static unknown cell (low,1,0) stays unknown/nonpassable even with live passable data.
        self.assertFalse(eval1['cells'][('low', 1, 0)]['passable'])
        self.assertEqual(eval1['cells'][('low', 1, 0)]['transition'], 'static_unknown_locked')
        # Missing live observation for static passable cell => not passable.
        eval2 = evaluate_live(view, self.obs_for([cell('low', ix=1, iy=0, z=0.0)]), now=1000.0)
        self.assertFalse(eval2['cells'][('low', 0, 0)]['passable'])
        self.assertEqual(eval2['cells'][('low', 0, 0)]['transition'], 'live_missing')
        # Fresh complete evidence recovers the static passable cell.
        eval3 = evaluate_live(view, self.obs_for([cell('low', ix=0, iy=0, z=0.0)]), now=1000.0)
        self.assertTrue(eval3['cells'][('low', 0, 0)]['passable'])

    def test_live_step_boundary_and_stale_hold(self):
        view, _ = self.make_view()
        blocked = evaluate_live(view, self.obs_for([
            cell('low', ix=0, iy=0, z=0.0, step=0.13)]), now=1000.0)
        self.assertFalse(blocked['cells'][('low', 0, 0)]['passable'])
        self.assertEqual(blocked['cells'][('low', 0, 0)]['class'], 'blocked')
        passed = evaluate_live(view, self.obs_for([
            cell('low', ix=0, iy=0, z=0.0, step=0.11)]), now=1000.0)
        self.assertTrue(passed['cells'][('low', 0, 0)]['passable'])
        stale = evaluate_live(view, self.obs_for([
            cell('low', ix=0, iy=0, z=0.0)], now=1000.0), now=1015.0)
        self.assertEqual(stale['status'], 'hold')
        self.assertFalse(stale['cells'][('low', 0, 0)]['passable'])
        check = live_route_check(view, stale, [('low', 0, 0)])
        self.assertFalse(check['ok'])


if __name__ == '__main__':
    unittest.main()
