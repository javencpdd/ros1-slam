"""Headless MuJoCo terrain benchmark for the terrain capability table.

The runner is imported by non-MuJoCo unit tests, so numpy/mujoco/onnxruntime
are imported lazily inside run_benchmark().  Assets stay outside the repo under
LITE3_DEMO_ROOT (default ~/.cache/lite3-policy-staging-20261109).

Terrain blocks (4.0 m each):
  flat       flat floor
  slope      12.5 deg ramp (10-15 deg range)
  irregular  deterministic 1-3 cm bumps over 4 m
  steps      3 x 12.5 cm steps (10-15 cm range)

A trial is a failure when it falls (base below local terrain + 0.12 m or tilt
over 60 deg), becomes unstable (non-finite state/action), gets stuck (5.0 s
with < 0.1 m forward progress) or times out.  A successful crossing records
the time when base x reaches 4.0 m.
"""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import random
import re
import shutil
import sys
import tempfile
import time
import traceback
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'apps/sim_console'))
import capability

FALL_REL_HEIGHT_M = 0.12
TILT_LIMIT_COS = 0.5  # 60 degrees
STUCK_SECONDS = 5.0
STUCK_DISTANCE_M = 0.1
TERRAIN_WIDTH_M = 3.0
INITIAL_Z_M = 0.40
RUN_ID_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$')
ASSET_NAME_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]*$')
DEFAULT_POLICY = 'lite3_walk_policy.onnx'
DEFAULT_XML = 'Lite3.xml'
DEFAULT_SLOPE_DEG = 12.5
STEP_HEIGHT_M = 0.125
STEP_COUNT = 3
STEP_DEPTH_M = 0.5
STEP_FRONT_M = 1.0
MAX_BENCH_TRIALS_PER_CELL = 500


class RunnerError(ValueError):
    """Rejected benchmark options or missing assets."""


def default_asset_root():
    return Path(os.environ.get('LITE3_DEMO_ROOT')
                or (Path.home() / '.cache' / 'lite3-policy-staging-20261109')).expanduser()


def default_python():
    return os.environ.get('LITE3_DEMO_PY') or str(
        Path.home() / '.cache' / 'mujoco-demo-venv' / 'bin' / 'python')


def asset_info():
    root = default_asset_root()
    policies = []
    policy_dir = root / 'policies'
    if policy_dir.is_dir():
        try:
            policies = sorted(path.name for path in policy_dir.glob('*.onnx') if path.is_file())
        except OSError:
            policies = []
    python_path = default_python()
    return {
        'ok': True,
        'root': str(root),
        'root_exists': root.is_dir(),
        'policies': policies,
        'default_policy': DEFAULT_POLICY,
        'xml': str(root / 'mjcf' / DEFAULT_XML),
        'xml_exists': (root / 'mjcf' / DEFAULT_XML).is_file(),
        'python': python_path,
        'python_exists': Path(python_path).is_file(),
    }


def _asset_path(subdir, name, suffix, require_assets=False):
    if not isinstance(name, str) or not ASSET_NAME_RE.match(name) or not name.endswith(suffix):
        raise RunnerError('invalid asset name: %s' % name)
    base = (default_asset_root() / subdir).resolve()
    path = (base / name).resolve()
    try:
        path.relative_to(base)
    except ValueError as error:
        raise RunnerError('asset escapes asset directory') from error
    if require_assets and not path.is_file():
        raise RunnerError('asset not found: %s' % path)
    return path


def validate_options(payload, check_assets=False):
    if not isinstance(payload, dict):
        raise RunnerError('bench request must be an object')
    try:
        robot_id = capability.validate_robot_id(payload.get('robot_id') or 'lite3')
    except capability.CapabilityError as error:
        raise RunnerError(str(error)) from error
    policy = payload.get('policy') or DEFAULT_POLICY
    xml = payload.get('xml') or DEFAULT_XML
    policy_path = _asset_path('policies', policy, '.onnx', require_assets=check_assets)
    xml_path = _asset_path('mjcf', xml, '.xml', require_assets=check_assets)
    raw_speeds = payload.get('speeds')
    if raw_speeds is None:
        raw_speeds = list(capability.DEFAULT_SPEEDS)
    if not isinstance(raw_speeds, list) or not (1 <= len(raw_speeds) <= 6):
        raise RunnerError('speeds must be a list of 1..6 speeds')
    speeds = []
    for value in raw_speeds:
        try:
            speed = capability.validate_speed(value)
        except capability.CapabilityError as error:
            raise RunnerError(str(error)) from error
        if speed not in speeds:
            speeds.append(speed)
    raw_terrains = payload.get('terrains')
    if raw_terrains is None:
        raw_terrains = [item['id'] for item in capability.TERRAINS]
    if not isinstance(raw_terrains, list) or not (1 <= len(raw_terrains) <= 4):
        raise RunnerError('terrains must be a list of 1..4 terrain ids')
    terrains = []
    for value in raw_terrains:
        try:
            terrain = capability.validate_terrain(value)
        except capability.CapabilityError as error:
            raise RunnerError(str(error)) from error
        if terrain not in terrains:
            terrains.append(terrain)
    trials = payload.get('trials_per_cell', capability.DEFAULT_TRIALS_PER_CELL)
    if isinstance(trials, bool) or not isinstance(trials, int) \
            or not 1 <= trials <= MAX_BENCH_TRIALS_PER_CELL:
        raise RunnerError('trials_per_cell must be an integer in 1..%d'
                          % MAX_BENCH_TRIALS_PER_CELL)
    heading_hold = payload.get('heading_hold', True)
    if not isinstance(heading_hold, bool):
        raise RunnerError('heading_hold must be boolean')
    max_seconds = payload.get('max_seconds')
    if max_seconds is not None:
        if isinstance(max_seconds, bool) or not isinstance(max_seconds, (int, float)) \
                or not math.isfinite(max_seconds) or max_seconds <= 0.:
            raise RunnerError('max_seconds must be finite and > 0')
        max_seconds = float(max_seconds)
    seed_base = payload.get('seed_base', 0)
    if isinstance(seed_base, bool) or not isinstance(seed_base, int):
        raise RunnerError('seed_base must be an integer')
    return {
        'robot_id': robot_id,
        'policy': policy,
        'policy_path': str(policy_path),
        'xml': xml,
        'xml_path': str(xml_path),
        'speeds': speeds,
        'terrains': terrains,
        'trials_per_cell': trials,
        'heading_hold': heading_hold,
        'max_seconds': max_seconds,
        'seed_base': seed_base,
    }


def missing_assets(options):
    missing = []
    if not Path(options['policy_path']).is_file():
        missing.append('policy not found: %s' % options['policy_path'])
    if not Path(options['xml_path']).is_file():
        missing.append('xml not found: %s' % options['xml_path'])
    return missing


def build_argv(python_path, options, base_dir=None, run_id=None):
    argv = [
        python_path, str(Path(__file__).resolve()),
        '--robot', options['robot_id'],
        '--policy', options['policy'],
        '--xml', options['xml'],
        '--trials', str(options['trials_per_cell']),
        '--speeds', ','.join(str(value) for value in options['speeds']),
        '--terrains', ','.join(options['terrains']),
        '--base-dir', str(capability.data_dir(base_dir)),
        '--seed-base', str(options['seed_base']),
    ]
    if run_id:
        argv += ['--run-id', run_id]
    if options['heading_hold']:
        argv.append('--heading-hold')
    else:
        argv.append('--no-heading-hold')
    if options['max_seconds'] is not None:
        argv += ['--max-seconds', repr(options['max_seconds'])]
    return argv


# ---------------------------------------------------------------- terrain geometry
def _irregular_bumps():
    rng = random.Random(20261216)
    bumps = []
    x = 0.12
    while x < 4.0:
        width = rng.uniform(0.26, 0.42)
        x0, x1 = x, min(4.0, x + width)
        height = rng.uniform(0.012, 0.030)
        center = rng.uniform(-0.18, 0.18)
        half_w = rng.uniform(0.75, 1.10)
        bumps.append({'x0': x0, 'x1': x1, 'y0': center - half_w,
                      'y1': center + half_w, 'h': height})
        x = x1 + 0.04
    return bumps


IRREGULAR_BUMPS = _irregular_bumps()


def terrain_height(terrain_id, x, y):
    if terrain_id == 'flat':
        return 0.
    if terrain_id == 'slope':
        angle = math.radians(DEFAULT_SLOPE_DEG)
        top = capability.TERRAIN_LENGTH_M * math.tan(angle)
        if x <= 0.:
            return 0.
        if x < capability.TERRAIN_LENGTH_M:
            return top * x / capability.TERRAIN_LENGTH_M
        return top if x <= 5.0 else 0.
    if terrain_id == 'irregular':
        height = 0.
        for bump in IRREGULAR_BUMPS:
            if bump['x0'] <= x <= bump['x1'] and bump['y0'] <= y <= bump['y1']:
                height = max(height, bump['h'])
        return height
    if terrain_id == 'steps':
        front = STEP_FRONT_M
        if x < front:
            return 0.
        for index in range(STEP_COUNT):
            if x < front + STEP_DEPTH_M * (index + 1):
                return STEP_HEIGHT_M * (index + 1)
        return STEP_HEIGHT_M * STEP_COUNT if x <= 4.3 else 0.
    raise RunnerError('unknown terrain: %s' % terrain_id)


def terrain_geoms(terrain_id):
    width = TERRAIN_WIDTH_M
    attrs = 'friction="1.01 0.01 0.01" rgba="0.36 0.68 0.48 1"'
    if terrain_id == 'flat':
        return []
    if terrain_id == 'slope':
        length = capability.TERRAIN_LENGTH_M
        angle = math.radians(DEFAULT_SLOPE_DEG)
        top = length * math.tan(angle)
        thickness = 0.05
        half_len = length / math.cos(angle) / 2.
        cx = length / 2. + thickness * math.sin(angle)
        cz = top / 2. - thickness * math.cos(angle)
        qw, qy = math.cos(angle / 2.), -math.sin(angle / 2.)
        platform = [
            '<geom name="terrain_platform" type="box" size="0.5 %g 0.05" pos="%g 0 %g" %s/>'
            % (width / 2., length + 0.5, top - 0.05, attrs)
        ]
        ramp = [
            '<geom name="terrain_ramp" type="box" size="%.6f %g %.4f" '
            'pos="%.6f 0 %.6f" quat="%.9f 0 %.9f 0" %s/>'
            % (half_len, width / 2., thickness, cx, cz, qw, qy, attrs)
        ]
        return ramp + platform
    if terrain_id == 'irregular':
        geoms = []
        for index, bump in enumerate(IRREGULAR_BUMPS):
            hx = (bump['x1'] - bump['x0']) / 2.
            hy = (bump['y1'] - bump['y0']) / 2.
            geoms.append(
                '<geom name="terrain_bump%d" type="box" size="%.5f %.5f %.5f" '
                'pos="%.5f %.5f %.5f" %s/>'
                % (index, hx, hy, bump['h'] / 2., (bump['x0'] + bump['x1']) / 2.,
                   (bump['y0'] + bump['y1']) / 2., bump['h'] / 2., attrs))
        return geoms
    if terrain_id == 'steps':
        geoms = []
        for index in range(STEP_COUNT):
            top = STEP_HEIGHT_M * (index + 1)
            x_center = STEP_FRONT_M + STEP_DEPTH_M * index + STEP_DEPTH_M / 2.
            geoms.append(
                '<geom name="terrain_step%d" type="box" size="%g %g %g" '
                'pos="%.5f 0 %.5f" %s/>'
                % (index + 1, STEP_DEPTH_M / 2., width / 2., top / 2.,
                   x_center, top / 2., attrs))
        top = STEP_HEIGHT_M * STEP_COUNT
        landing_start = STEP_FRONT_M + STEP_DEPTH_M * STEP_COUNT
        landing_end = 4.2
        geoms.append(
            '<geom name="terrain_landing" type="box" size="%.4f %g %.4f" '
            'pos="%.4f 0 %.4f" %s/>'
            % ((landing_end - landing_start) / 2., width / 2., top / 2.,
               (landing_start + landing_end) / 2., top / 2., attrs))
        return geoms
    raise RunnerError('unknown terrain: %s' % terrain_id)


def make_terrain_xml(flat_xml, terrain_id):
    """Create a temporary wrapper XML; returns (xml_path, work_dir)."""
    flat = Path(flat_xml).resolve()
    if not flat.is_file():
        raise RunnerError('xml not found: %s' % flat)
    work = Path(tempfile.mkdtemp(prefix='lite3_capability_'))
    shutil.copy2(flat, work / flat.name)
    for entry in flat.parent.iterdir():
        if entry == flat:
            continue
        target = work / entry.name
        if target.exists():
            continue
        try:
            os.symlink(entry, target, target_is_directory=entry.is_dir())
        except OSError:
            if entry.is_dir():
                shutil.copytree(entry, target)
            else:
                shutil.copy2(entry, target)
    geoms = terrain_geoms(terrain_id)
    xml = ('<mujoco model="Lite3_capability_%s">\n'
           '  <compiler meshdir="%s"/>\n'
           '  <include file="%s"/>\n'
           '  <worldbody>\n%s\n  </worldbody>\n'
           '</mujoco>\n' % (terrain_id, work, flat.name, '\n'.join(
               '    ' + geom for geom in geoms)))
    path = work / ('terrain_%s.xml' % terrain_id)
    path.write_text(xml, encoding='utf-8')
    return str(path), str(work)


def max_seconds_for(speed, override=None):
    if override is not None:
        return float(override)
    return max(15.0, 2.25 * capability.TERRAIN_LENGTH_M / float(speed))


def _run_trial(np, mujoco, walk_mod, model, session, input_name, terrain_id,
               speed, seed, heading_hold, max_seconds):
    default_pose = np.asarray(walk_mod.DEFAULT_POSE, dtype=float)
    data = mujoco.MjData(model)
    perturb = walk_mod.sample_initial(seed, True)
    start_x = perturb['dx']
    start_y = perturb['dy']
    start_z = INITIAL_Z_M + perturb['dz'] + terrain_height(terrain_id, start_x, start_y)
    data.qpos[:3] = [start_x, start_y, start_z]
    data.qpos[3:7] = [np.cos(perturb['dyaw'] / 2.), 0., 0., np.sin(perturb['dyaw'] / 2.)]
    data.qpos[7:19] = default_pose
    mujoco.mj_forward(model, data)
    start_xyz = [round(float(v), 4) for v in data.qpos[:3]]
    dt = model.opt.timestep
    stride = max(1, int(round(.02 / dt)))
    history = [np.zeros(walk_mod.OBS_DIM, dtype=np.float32) for _ in range(walk_mod.HISTORY)]
    last_action = np.zeros(12, dtype=np.float32)
    target = default_pose.copy()
    command = np.array([speed, 0., 0.], dtype=np.float32)
    max_steps = int(max_seconds / dt)
    progress_x = float(data.qpos[0])
    progress_t = 0.
    min_rel_z = float(data.qpos[2]) - terrain_height(terrain_id, float(data.qpos[0]),
                                                      float(data.qpos[1]))
    min_tilt_cos = 1.
    reason = ''
    success = False
    for step in range(max_steps):
        if step % stride == 0:
            if heading_hold and speed:
                command = walk_mod.heading_command(
                    speed, walk_mod.yaw_of(data.qpos[3:7]), float(data.qpos[1]))
            obs = walk_mod.observation(data.qpos, data.qvel, command, last_action, default_pose)
            state = walk_mod.state_vector(obs, history, newest_first=True)
            action = session.run(None, {input_name: state.reshape(1, -1)})[0].reshape(-1)
            target = walk_mod.joint_target(action, default_pose)
            if not np.all(np.isfinite(action)) or not np.all(np.isfinite(target)):
                reason = 'unstable'
                break
            last_action = action.astype(np.float32)
            history = history[1:] + [obs]
        tau = np.clip(
            25.0 * (target - data.qpos[7:19]) - 0.5 * data.qvel[6:18],
            -walk_mod.TORQUE_LIMIT, walk_mod.TORQUE_LIMIT)
        data.qfrc_applied[6:18] = tau
        mujoco.mj_step(model, data)
        if not np.all(np.isfinite(data.qpos)) or not np.all(np.isfinite(data.qvel)):
            reason = 'unstable'
            break
        x, y, z = float(data.qpos[0]), float(data.qpos[1]), float(data.qpos[2])
        rel_z = z - terrain_height(terrain_id, x, y)
        min_rel_z = min(min_rel_z, rel_z)
        tilt_cos = float(walk_mod.rot(data.qpos[3:7])[2, 2])
        min_tilt_cos = min(min_tilt_cos, tilt_cos)
        if rel_z < FALL_REL_HEIGHT_M or tilt_cos < TILT_LIMIT_COS:
            reason = 'fell'
            break
        if x - progress_x >= STUCK_DISTANCE_M:
            progress_x = x
            progress_t = float(data.time)
        elif float(data.time) - progress_t >= STUCK_SECONDS:
            reason = 'stuck'
            break
        if x >= capability.TERRAIN_LENGTH_M:
            success = True
            reason = ''
            break
    if not success and not reason:
        reason = 'timeout'
    elapsed = max(0., float(data.time))
    return {
        'success': bool(success),
        'time_s': round(elapsed, 4) if success else (round(elapsed, 4) if elapsed > 0 else None),
        'failure_reason': reason,
        'seed': int(seed),
        'start_xyz': start_xyz,
        'final_xyz': [round(float(data.qpos[0]), 4), round(float(data.qpos[1]), 4),
                      round(float(data.qpos[2]), 4)],
        'max_x': round(float(data.qpos[0]), 4),
        'min_rel_z': round(float(min_rel_z), 4),
        'min_tilt_cos': round(float(min_tilt_cos), 4),
        'sim_time_s': round(elapsed, 4),
    }


def _validate_session(session):
    shape = list(session.get_inputs()[0].shape)
    if len(shape) != 2 or shape[-1] not in (270, '270', -1):
        raise RunnerError('policy input shape %s is not a 270-value state vector' % shape)


def run_benchmark(options, base_dir=None, run_id=None, stream=None):
    missing = missing_assets(options)
    if missing:
        raise RunnerError('; '.join(missing))
    run_id = run_id or (time.strftime('%Y%m%d-%H%M%S-') + uuid.uuid4().hex[:6])
    if not RUN_ID_RE.match(run_id):
        raise RunnerError('invalid run_id')
    state_path = capability.runs_dir(base_dir) / (run_id + '.json')
    details_path = capability.runs_dir(base_dir) / (run_id + '.details.jsonl')
    total_trials = len(options['terrains']) * len(options['speeds']) * options['trials_per_cell']
    state = {
        'ok': True,
        'run_id': run_id,
        'status': 'running',
        'started_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
        'updated_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
        'finished_at': None,
        'robot_id': options['robot_id'],
        'policy': options['policy'],
        'policy_path': options['policy_path'],
        'xml': options['xml'],
        'speeds': options['speeds'],
        'terrains': options['terrains'],
        'trials_per_cell': options['trials_per_cell'],
        'heading_hold': options['heading_hold'],
        'max_seconds_override': options['max_seconds'],
        'seed_base': options['seed_base'],
        'total_trials': total_trials,
        'completed_trials': 0,
        'passed': 0,
        'failed': 0,
        'current': {},
        'error': '',
        'failure_criteria': {
            'fall_height_m': FALL_REL_HEIGHT_M,
            'tilt_limit_cos': TILT_LIMIT_COS,
            'stuck_seconds': STUCK_SECONDS,
            'stuck_distance_m': STUCK_DISTANCE_M,
            'terrain_length_m': capability.TERRAIN_LENGTH_M,
        },
    }
    capability.write_json_atomic(state_path, state)
    workdirs = []
    index = 0
    try:
        import numpy as np
        import mujoco
        import onnxruntime as ort

        repo = Path(__file__).resolve().parents[3]
        dynamics = repo / 'subprojects' / 'locomotion_lab' / 'dynamics'
        if str(dynamics) not in sys.path:
            sys.path.insert(0, str(dynamics))
        import mj_dreamwaq_walk as walk_mod

        session = ort.InferenceSession(options['policy_path'],
                                       providers=['CPUExecutionProvider'])
        _validate_session(session)
        input_name = session.get_inputs()[0].name
        for terrain_id in options['terrains']:
            xml_path, workdir = make_terrain_xml(options['xml_path'], terrain_id)
            workdirs.append(workdir)
            model = mujoco.MjModel.from_xml_path(xml_path)
            for speed in options['speeds']:
                limit_s = max_seconds_for(speed, options['max_seconds'])
                for trial in range(1, options['trials_per_cell'] + 1):
                    seed = options['seed_base'] + index
                    result = _run_trial(np, mujoco, walk_mod, model, session, input_name,
                                        terrain_id, speed, seed,
                                        options['heading_hold'], limit_s)
                    record = {
                        'robot_id': options['robot_id'],
                        'terrain': terrain_id,
                        'speed_mps': speed,
                        'trial': trial,
                        'success': result['success'],
                        'time_s': result['time_s'] if result['success'] else result['sim_time_s'],
                        'failure_reason': result['failure_reason'],
                        'source': 'mujoco_bench',
                        'run_id': run_id,
                        'seed': seed,
                    }
                    saved = capability.append_trial(record, base_dir=base_dir)
                    detail = dict(saved, **result)
                    with open(details_path, 'a', encoding='utf-8') as handle:
                        handle.write(json.dumps(detail, ensure_ascii=False) + '\n')
                    try:
                        os.chmod(str(details_path), 0o600)
                    except OSError:
                        pass
                    index += 1
                    state['completed_trials'] = index
                    state['passed'] += int(result['success'])
                    state['failed'] += int(not result['success'])
                    state['current'] = {
                        'terrain': terrain_id, 'speed_mps': speed, 'trial': trial,
                        'last_success': result['success'],
                        'last_reason': result['failure_reason'],
                        'max_seconds': limit_s,
                    }
                    state['updated_at'] = time.strftime('%Y-%m-%dT%H:%M:%S')
                    capability.write_json_atomic(state_path, state)
                    if stream:
                        stream.write('%s %s %.3f trial %d/%d: %s %s\n' % (
                            terrain_id, speed, trial, trial, options['trials_per_cell'],
                            'PASS' if result['success'] else 'FAIL',
                            result['failure_reason'] or ('%.3fs' % (result['time_s'] or 0.))))
                        stream.flush()
        state['status'] = 'done'
        state['current'] = {}
    except Exception as error:  # noqa: BLE001
        state['status'] = 'failed'
        state['error'] = '%s: %s' % (type(error).__name__, error)
        state['error_detail'] = traceback.format_exc()[-2000:]
        raise
    finally:
        state['finished_at'] = time.strftime('%Y-%m-%dT%H:%M:%S')
        state['updated_at'] = state['finished_at']
        capability.write_json_atomic(state_path, state)
        for workdir in workdirs:
            shutil.rmtree(workdir, ignore_errors=True)
    return state


def _parse_list(raw):
    return [item.strip() for item in raw.split(',') if item.strip()]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--robot', default='lite3')
    parser.add_argument('--policy', default=DEFAULT_POLICY)
    parser.add_argument('--xml', default=DEFAULT_XML)
    parser.add_argument('--trials', type=int, default=capability.DEFAULT_TRIALS_PER_CELL)
    parser.add_argument('--speeds', default=','.join(str(v) for v in capability.DEFAULT_SPEEDS))
    parser.add_argument('--terrains', default=','.join(t['id'] for t in capability.TERRAINS))
    parser.add_argument('--base-dir')
    parser.add_argument('--run-id')
    parser.add_argument('--heading-hold', dest='heading_hold', action='store_true', default=True)
    parser.add_argument('--no-heading-hold', dest='heading_hold', action='store_false')
    parser.add_argument('--max-seconds', type=float)
    parser.add_argument('--seed-base', type=int, default=0)
    parser.add_argument('--quiet', action='store_true')
    args = parser.parse_args(argv)
    try:
        speeds = [float(item) for item in _parse_list(args.speeds)]
    except ValueError as error:
        parser.error('bad --speeds: %s' % error)
    options = validate_options({
        'robot_id': args.robot, 'policy': args.policy, 'xml': args.xml,
        'trials_per_cell': args.trials, 'speeds': speeds,
        'terrains': _parse_list(args.terrains), 'heading_hold': args.heading_hold,
        'max_seconds': args.max_seconds, 'seed_base': args.seed_base,
    }, check_assets=True)
    state = run_benchmark(options, base_dir=args.base_dir, run_id=args.run_id,
                          stream=None if args.quiet else sys.stdout)
    print(json.dumps(state, ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
