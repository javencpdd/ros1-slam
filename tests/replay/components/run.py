"""Run paired offline probes against one clean install. Exit 1 FAIL, 2 INVALID."""
import argparse
import json
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import traceback
import uuid

from nav_platform.assembly.catalog import INTERFACES, catalog, check_result, digest, lock_replay
from cases import make_case, plan


def now_ms():
    return time.monotonic_ns() // 1000000


def interrupt(signum, frame):
    raise TimeoutError('replay deadline or interrupt')


def worker(prefix, key, output):
    from isolated_ros import private_master, estimate, scan_plan
    row = catalog(prefix)[key]
    meta = row['component']
    package = Path(row['path']).parts[1]
    case = make_case(prefix, meta['role'])
    start = now_ms()
    lock = lock_replay(prefix, [key], session=uuid.uuid4().hex,
                       input_sha256=digest(case), issued_ms=start)
    result = dict(id=key, lock_sha256=lock['lock_sha256'], valid_until_ms=lock['expires_ms'],
                  status='INVALID', reason=None, quality={}, artifacts={}, enabled=False)
    signal.signal(signal.SIGALRM, interrupt)
    signal.signal(signal.SIGTERM, interrupt)
    signal.alarm((meta['budget_ms'] + 999) // 1000)
    try:
        if meta['role'] in ('mapping', 'global_localization'):
            with private_master():
                quality, reason = estimate(prefix, package, row, case, result['artifacts'])
        else:
            if package == 'scan_planner':
                with private_master():
                    quality = scan_plan(prefix, meta, case)
            else:
                quality = plan(prefix, package, case)
            reason = None
            if quality['end_error_m'] > case['mapping']['resolution'] or quality['length_m'] <= 0:
                reason = 'path misses goal cell or has zero length'
        result.update(status='FAIL' if reason else 'PASS', quality=quality, reason=reason)
        result['measured_ms'] = now_ms()
        if not reason:
            check_result(lock, result, now_ms())
    except Exception as exc:
        traceback.print_exc()
        result.update(status='INVALID' if isinstance(exc, (ImportError, OSError)) and
                      not isinstance(exc, TimeoutError) else 'FAIL',
                      reason='%s: %s' % (type(exc).__name__, exc))
    finally:
        signal.alarm(0)
    result.update(elapsed_ms=now_ms() - start, lock=lock)
    output.write_text(json.dumps(result, allow_nan=False))


def trial(prefix, row, directory, case):
    key = row['id']
    output = directory / (key + '.json')
    log = directory / (key + '.log')
    result = dict(id=key, status='INVALID', reason=', '.join(row['replay_blockers']),
                  enabled=False, quality={}, elapsed_ms=0)
    if not result['reason']:
        with tempfile.TemporaryDirectory(dir=directory) as work, log.open('w') as stream:
            proc = subprocess.run([sys.executable, '-B', str(Path(__file__).resolve()), str(prefix),
                                   '--worker', key, '--output', str(output)],
                                  cwd=work, stdout=stream, stderr=subprocess.STDOUT)
        if proc.returncode or not output.is_file():
            result.update(status='FAIL', reason='worker exited %s, see %s' % (proc.returncode, log.name))
        else:
            result = json.loads(output.read_text())
            if result['lock']['input_sha256'] != digest(case):
                result.update(status='FAIL', reason='input changed during trial')
            if result['status'] == 'PASS':
                try:
                    check_result(result['lock'], result, now_ms())
                except ValueError as exc:
                    result.update(status='FAIL', reason=str(exc))
    print(key, result['status'], result['elapsed_ms'], 'ms', result['quality'],
          result['reason'] or '', flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('prefix', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--role', choices=INTERFACES)
    parser.add_argument('--worker', help=argparse.SUPPRESS)
    args = parser.parse_args()
    prefix = args.prefix.resolve()
    output = args.output.resolve()
    if Path(sys.modules[catalog.__module__].__file__).resolve().parents[5] != prefix:
        raise SystemExit('source the requested install/setup.bash first')
    if args.worker:
        worker(prefix, args.worker, output)
        return 0
    output.mkdir(parents=True, exist_ok=False)
    providers = catalog(prefix)
    report = dict(schema='navigation.replay/1', mode='offline_replay', inputs={}, results=[])
    for role in ([args.role] if args.role else INTERFACES):
        rows = sorted((row for row in providers.values() if row['component']['role'] == role),
                      key=lambda row: row['component']['preference'])
        if role == 'local_planner':
            if [(r['id'], r['component']['preference']) for r in rows] != [('nav.fw.scan_local', 1)]:
                raise SystemExit('local replay requires SCAN as the sole provider')
        elif [r['component']['preference'] for r in rows][:2] != [1, 2]:
            raise SystemExit('missing preferred or comparison candidate: ' + role)
        case = make_case(prefix, role)
        report['inputs'][role] = dict(sha256=digest(case), case=case)
        for row in rows:
            report['results'].append(trial(prefix, row, output, case))
            (output / 'report.json').write_text(json.dumps(report, indent=2, allow_nan=False) + '\n')
    statuses = {r['status'] for r in report['results']}
    return 1 if 'FAIL' in statuses else 2 if 'INVALID' in statuses else 0


if __name__ == '__main__':
    sys.exit(main())
