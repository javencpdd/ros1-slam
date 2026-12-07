#!/usr/bin/env python3
"""Pre-registered MuJoCo Lab confirmation matrix (OPN-07), pure Python.

45-input and 270-input policies are separate columns and never merged.
Cells are pre-registered before any run; missing assets or a missing hash leave
the cell NOT_RUN with a reason and keep it in the denominator. This module does
not execute policies or touch third-party assets (OPN-05: external by path).
"""
import hashlib
import json
import os

POLICIES = (
    {'policy_id': 'dreamwaq270', 'input_dim': 270,
     'runner': 'mj_dreamwaq_walk.py', 'xml_kind': 'flat_lite3'},
    {'policy_id': 'stop45', 'input_dim': 45,
     'runner': 'a5_v8x1_stop_bridge45.py', 'xml_kind': 'flat_lite3'},
)
TERRAINS = (
    {'terrain_id': 'flat', 'kind': 'flat', 'param': None},
    {'terrain_id': 'step_006', 'kind': 'step', 'param': 0.06},
    {'terrain_id': 'step_010', 'kind': 'step', 'param': 0.10},
    {'terrain_id': 'step_015', 'kind': 'step', 'param': 0.15},
    {'terrain_id': 'ramp', 'kind': 'ramp', 'param': None},
)
SEEDS = (0, 1, 2, 3, 4)


def build_cells():
    cells = []
    for policy in POLICIES:
        for terrain in TERRAINS:
            for seed in SEEDS:
                cells.append({
                    'cell_id': '%s/%s/seed%d' % (policy['policy_id'],
                                                 terrain['terrain_id'], seed),
                    'policy_id': policy['policy_id'],
                    'input_dim': policy['input_dim'],
                    'runner': policy['runner'],
                    'terrain_id': terrain['terrain_id'],
                    'terrain_kind': terrain['kind'],
                    'terrain_param': terrain['param'],
                    'seed': seed,
                    'criteria': 'judge_step' if terrain['kind'] == 'step' else (
                        'judge_ramp' if terrain['kind'] == 'ramp' else 'pose_trace'),
                })
    return cells


def matrix_digest(cells=None):
    body = json.dumps(cells or build_cells(), sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(body.encode('utf-8')).hexdigest()


def validate_matrix(cells):
    expected = {c['cell_id'] for c in build_cells()}
    seen = [c.get('cell_id') for c in cells]
    problems = []
    if len(seen) != len(set(seen)):
        problems.append('duplicate cell ids')
    missing = sorted(expected - set(seen))
    extra = sorted(set(seen) - expected)
    if missing:
        problems.append('missing: %s' % missing[:3])
    if extra:
        problems.append('extra: %s' % extra[:3])
    return problems


def _sha256(path):
    digest = hashlib.sha256()
    try:
        with open(path, 'rb') as handle:
            for block in iter(lambda: handle.read(1 << 20), b''):
                digest.update(block)
    except OSError:
        return None
    return digest.hexdigest()


def asset_state(assets, policy_id):
    entry = (assets or {}).get(policy_id)
    if not entry:
        return 'NOT_RUN', 'asset_not_provided'
    for key in ('xml', 'xml_sha256', 'policy', 'policy_sha256'):
        if not entry.get(key):
            return 'NOT_RUN', 'asset_field_missing:%s' % key
    for path_key, hash_key, label in (('xml', 'xml_sha256', 'xml'),
                                      ('policy', 'policy_sha256', 'policy')):
        if not os.path.isfile(entry[path_key]):
            return 'NOT_RUN', 'asset_missing:%s' % label
        actual = _sha256(entry[path_key])
        if actual != entry[hash_key].lower():
            return 'NOT_RUN', 'asset_hash_mismatch:%s' % label
    return 'RUNNABLE', None


def ledger(assets=None):
    cells = build_cells()
    states = {p['policy_id']: asset_state(assets, p['policy_id']) for p in POLICIES}
    rows = []
    counts = {}
    for cell in cells:
        state, reason = states[cell['policy_id']]
        row = dict(cell, status=state, reason=reason)
        rows.append(row)
        counts[state] = counts.get(state, 0) + 1
    return {
        'spec': {'matrix_digest': matrix_digest(cells), 'cells': len(cells),
                 'denominator': len(cells), 'policies': [p['policy_id'] for p in POLICIES],
                 'terrains': [t['terrain_id'] for t in TERRAINS],
                 'seeds': list(SEEDS)},
        'counts': counts, 'cells': rows,
    }


if __name__ == '__main__':
    print(json.dumps(ledger(), ensure_ascii=False, indent=1))
