"""Terrain capability trials: schema, persistence and Beta posteriors.

Trials are keyed by robot x terrain x speed.  Failure is recorded explicitly;
a Terrain block is only compared with the same terrain definition, never merged.
The posterior for a cell is Beta(successes + 1, failures + 1); the conservative
success estimate used by route planning is posterior mean minus one std.
"""
from __future__ import annotations

import fcntl
import json
import math
import os
from pathlib import Path
import re
import time
import uuid

import paths

TERRAIN_LENGTH_M = 4.0
TERRAINS = (
    {'id': 'flat', 'label': '平地', 'length_m': TERRAIN_LENGTH_M,
     'slope_deg': 0.0, 'step_height_m': 0.0, 'description': '4 m 平地，无附加坡度/台阶'},
    {'id': 'slope', 'label': '10–15° 坡', 'length_m': TERRAIN_LENGTH_M,
     'slope_deg': 12.5, 'step_height_m': 0.0, 'description': '4 m 长 12.5° 上坡（10–15° 中值）'},
    {'id': 'irregular', 'label': '不规则地面', 'length_m': TERRAIN_LENGTH_M,
     'slope_deg': 0.0, 'step_height_m': 0.0,
     'description': '4 m 长确定性粗糙块（起伏 1–3 cm）'},
    {'id': 'steps', 'label': '10–15 cm 台阶', 'length_m': TERRAIN_LENGTH_M,
     'slope_deg': 0.0, 'step_height_m': 0.125,
     'description': '4 m 内 3 级 × 12.5 cm 台阶（10–15 cm 中值）'},
)
TERRAIN_BY_ID = {item['id']: item for item in TERRAINS}
TERRAIN_ORDER = {item['id']: index for index, item in enumerate(TERRAINS)}
DEFAULT_SPEEDS = (0.2, 0.3, 0.4)
DEFAULT_TRIALS_PER_CELL = 30
MAX_SPEED_MPS = 5.0
FAILURE_REASONS = ('fell', 'stuck', 'timeout', 'unstable', 'other')

FAILURE_CRITERIA = (
    {'id': 'fell', 'label': '摔倒',
     'rule': '机体高度低于局部地形 0.12 m 或姿态倾角超过 60°'},
    {'id': 'stuck', 'label': '卡住',
     'rule': '连续 5.0 s 沿前进方向位移 < 0.1 m'},
    {'id': 'timeout', 'label': '超时未通过',
     'rule': '未在限时内到达 4 m 块终点'},
    {'id': 'unstable', 'label': '状态异常',
     'rule': '策略输出/仿真状态非有限'},
)

_ROBOT_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$')


class CapabilityError(ValueError):
    """Rejected trial or query input."""


def data_dir(base_dir=None):
    value = base_dir if base_dir is not None else (
        os.environ.get('ROS1_SLAM_MUJOCO_DATA') or paths.REPO_ROOT / 'data/mujoco/experiments')
    directory = Path(value).absolute()
    if (directory.resolve() != directory or (directory / 'trials.jsonl').is_symlink()
            or (directory / 'runs').is_symlink() or any(
                p.parent.name == 'data' and p.name in ('lite3', 'gazebo')
                for p in (directory, *directory.parents))):
        raise CapabilityError('invalid or linked MuJoCo experiment directory')
    return directory


def trials_path(base_dir=None):
    return data_dir(base_dir) / 'trials.jsonl'


def runs_dir(base_dir=None):
    return data_dir(base_dir) / 'runs'


def validate_robot_id(value):
    if not isinstance(value, str) or not _ROBOT_RE.match(value.strip()):
        raise CapabilityError('robot_id must be 1..64 safe characters')
    return value.strip()


def validate_speed(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise CapabilityError('speed_mps must be a finite number')
    number = float(value)
    if not math.isfinite(number) or number <= 0. or number > MAX_SPEED_MPS:
        raise CapabilityError('speed_mps must be in (0, %g]' % MAX_SPEED_MPS)
    return round(number, 3)


def validate_terrain(value):
    if value not in TERRAIN_BY_ID:
        raise CapabilityError('unknown terrain: %s' % value)
    return value


def validate_record(payload):
    if not isinstance(payload, dict):
        raise CapabilityError('trial must be an object')
    robot_id = validate_robot_id(payload.get('robot_id'))
    terrain = validate_terrain(payload.get('terrain'))
    speed = validate_speed(payload.get('speed_mps'))
    success = payload.get('success')
    if not isinstance(success, bool):
        raise CapabilityError('success must be boolean')
    elapsed = payload.get('time_s')
    if success:
        if isinstance(elapsed, bool) or not isinstance(elapsed, (int, float)):
            raise CapabilityError('successful trial needs numeric time_s')
        elapsed = float(elapsed)
        if not math.isfinite(elapsed) or elapsed <= 0.:
            raise CapabilityError('time_s must be finite and > 0')
    else:
        if elapsed is not None:
            if isinstance(elapsed, bool) or not isinstance(elapsed, (int, float)):
                raise CapabilityError('time_s must be numeric or null')
            elapsed = float(elapsed)
            if not math.isfinite(elapsed) or elapsed < 0.:
                raise CapabilityError('time_s must be finite and >= 0')
    reason = payload.get('failure_reason') or ''
    if not isinstance(reason, str):
        raise CapabilityError('failure_reason must be text')
    reason = reason.strip()
    if success:
        reason = ''
    elif reason not in FAILURE_REASONS:
        raise CapabilityError('failure_reason must be one of %s' % ','.join(FAILURE_REASONS))
    trial = payload.get('trial')
    if trial is not None:
        if isinstance(trial, bool) or not isinstance(trial, int) or trial < 1:
            raise CapabilityError('trial must be a positive integer')
    record = {
        'record_id': str(payload.get('record_id') or uuid.uuid4().hex),
        'robot_id': robot_id,
        'terrain': terrain,
        'speed_mps': speed,
        'trial': trial,
        'success': success,
        'time_s': elapsed,
        'failure_reason': reason,
        'source': str(payload.get('source') or 'manual')[:120],
        'run_id': str(payload.get('run_id') or '')[:120],
        'seed': payload.get('seed'),
        'note': str(payload.get('note') or '')[:300],
        'ts': str(payload.get('ts') or time.strftime('%Y-%m-%dT%H:%M:%S')),
    }
    return record


def append_trial(payload, base_dir=None, lock=True):
    record = validate_record(payload)
    path = trials_path(base_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(record, ensure_ascii=False) + '\n'
    with open(path, 'a', encoding='utf-8') as handle:
        if lock:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            handle.write(line)
            handle.flush()
        finally:
            if lock:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    try:
        os.chmod(str(path), 0o600)
    except OSError:
        pass
    return record


def load_trials(base_dir=None):
    path = trials_path(base_dir)
    if not path.exists():
        return [], 0
    records, invalid = [], 0
    try:
        lines = path.read_text(encoding='utf-8').splitlines()
    except OSError:
        return [], 1
    for line in lines:
        if not line.strip():
            continue
        try:
            record = validate_record(json.loads(line))
        except (ValueError, CapabilityError):
            invalid += 1
            continue
        records.append(record)
    return records, invalid


# ---------------------------------------------------------------- Beta posterior
def _betacf(a, b, x):
    """Continued fraction for the incomplete beta (Numerical Recipes 6.4)."""
    tiny = 1e-300
    qab, qap, qam = a + b, a + 1., a - 1.
    c = 1.
    d = 1. - qab * x / qap
    if abs(d) < tiny:
        d = tiny
    d = 1. / d
    h = d
    for m in range(1, 201):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1. + aa * d
        if abs(d) < tiny:
            d = tiny
        c = 1. + aa / c
        if abs(c) < tiny:
            c = tiny
        d = 1. / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1. + aa * d
        if abs(d) < tiny:
            d = tiny
        c = 1. + aa / c
        if abs(c) < tiny:
            c = tiny
        d = 1. / d
        delta = d * c
        h *= delta
        if abs(delta - 1.) < 3e-14:
            break
    return h


def beta_cdf(x, alpha, beta):
    if x <= 0.:
        return 0.
    if x >= 1.:
        return 1.
    log_bt = (math.lgamma(alpha + beta) - math.lgamma(alpha) - math.lgamma(beta)
              + alpha * math.log(x) + beta * math.log(1. - x))
    bt = math.exp(log_bt)
    if x < (alpha + 1.) / (alpha + beta + 2.):
        return bt * _betacf(alpha, beta, x) / alpha
    return 1. - bt * _betacf(beta, alpha, 1. - x) / beta


def beta_quantile(probability, alpha, beta):
    if not 0. <= probability <= 1.:
        raise CapabilityError('quantile probability must be in [0, 1]')
    if probability == 0.:
        return 0.
    if probability == 1.:
        return 1.
    lo, hi = 0., 1.
    for _ in range(80):
        mid = (lo + hi) / 2.
        if beta_cdf(mid, alpha, beta) < probability:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.


def beta_stats(successes, failures):
    alpha = successes + 1
    beta = failures + 1
    total = alpha + beta
    mean = alpha / total
    variance = alpha * beta / (total * total * (total + 1.))
    std = math.sqrt(variance)
    return {
        'alpha': alpha,
        'beta': beta,
        'posterior_mean': mean,
        'posterior_std': std,
        'conservative_p': max(0., mean - std),
        'ci95_low': beta_quantile(.025, alpha, beta),
        'ci95_high': beta_quantile(.975, alpha, beta),
    }


def summarize(records, robot_id=None):
    groups = {}
    for record in records:
        if robot_id is not None and record['robot_id'] != robot_id:
            continue
        key = (record['robot_id'], record['terrain'], record['speed_mps'])
        groups.setdefault(key, []).append(record)
    rows = []
    for (robot, terrain, speed), items in groups.items():
        successes = [item for item in items if item['success']]
        failures = [item for item in items if not item['success']]
        stats = beta_stats(len(successes), len(failures))
        pass_times = [float(item['time_s']) for item in successes
                      if item.get('time_s') is not None]
        failure_breakdown = {}
        for item in failures:
            reason = item.get('failure_reason') or 'other'
            failure_breakdown[reason] = failure_breakdown.get(reason, 0) + 1
        meta = TERRAIN_BY_ID.get(terrain, {})
        rows.append({
            'robot_id': robot,
            'terrain': terrain,
            'terrain_label': meta.get('label', terrain),
            'terrain_length_m': meta.get('length_m', TERRAIN_LENGTH_M),
            'speed_mps': speed,
            'n': len(items),
            'success_count': len(successes),
            'failure_count': len(failures),
            'failure_breakdown': failure_breakdown,
            'mean_pass_time_s': (sum(pass_times) / len(pass_times)) if pass_times else None,
            'pass_time_n': len(pass_times),
            'beta_alpha': stats['alpha'],
            'beta_beta': stats['beta'],
            'posterior_mean': stats['posterior_mean'],
            'posterior_std': stats['posterior_std'],
            'conservative_p': stats['conservative_p'],
            'ci95_low': stats['ci95_low'],
            'ci95_high': stats['ci95_high'],
            'small_sample': len(items) < DEFAULT_TRIALS_PER_CELL,
        })
    rows.sort(key=lambda row: (row['robot_id'], TERRAIN_ORDER.get(row['terrain'], 99),
                               row['speed_mps']))
    return rows


def summary_payload(base_dir=None, robot_id=None):
    records, invalid = load_trials(base_dir)
    rows = summarize(records, robot_id=robot_id)
    return {
        'ok': True,
        'generated_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
        'terrains': list(TERRAINS),
        'default_speeds': list(DEFAULT_SPEEDS),
        'trials_per_cell': DEFAULT_TRIALS_PER_CELL,
        'failure_criteria': list(FAILURE_CRITERIA),
        'total_trials': len(records),
        'invalid_lines': invalid,
        'robots': sorted({row['robot_id'] for row in rows}),
        'rows': rows,
    }


def write_json_atomic(path, payload):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp.' + uuid.uuid4().hex[:8])
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    os.chmod(str(tmp), 0o600)
    os.replace(tmp, path)
