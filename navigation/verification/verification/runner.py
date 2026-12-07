"""Execute verification suites on the host and record raw results."""
import os
import subprocess
import sys
import time
from typing import Dict, Iterable, Optional, Tuple

from .catalog import REPO_ROOT, SUITE_BY_ID, select_suites
from .models import RunRecord, RunSpec, Suite

_TAIL = 4000


def _env(suite: Suite) -> Dict[str, str]:
    env = dict(os.environ)
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    parts = [str((REPO_ROOT / p).resolve()) for p in suite.pythonpath]
    if env.get('PYTHONPATH'):
        parts.append(env['PYTHONPATH'])
    if parts:
        env['PYTHONPATH'] = os.pathsep.join(parts)
    return env


def _command(suite: Suite) -> Tuple[str, ...]:
    cmd = list(suite.command)
    if cmd and cmd[0] == 'python3':
        cmd[0] = sys.executable
    return tuple(cmd)


def run_suite(suite: Suite, timeout: float = 600.0) -> RunRecord:
    cwd = str((REPO_ROOT / suite.cwd).resolve())
    cmd = _command(suite)
    container = os.environ.get('V8_VERIFY_CONTAINER') == '1'
    runnable = suite.environment == 'host' and not suite.not_run_reason
    if suite.environment == 'container' and container:
        runnable = True
    if not runnable or not cmd:
        return RunRecord(
            suite_id=suite.suite_id, command=cmd, cwd=cwd, rc=None,
            expected_rc=suite.expected_rc, status='NOT_RUN',
            known_red=suite.known_red,
            reason=suite.not_run_reason or 'environment=%s' % suite.environment)
    start = time.monotonic()
    try:
        proc = subprocess.run(
            cmd, cwd=cwd, env=_env(suite), stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, timeout=timeout)
        rc: Optional[int] = proc.returncode
        out = proc.stdout.decode('utf-8', 'replace')
        err = proc.stderr.decode('utf-8', 'replace')
        reason = ''
    except subprocess.TimeoutExpired as exc:
        rc = None
        out = (exc.stdout or b'').decode('utf-8', 'replace')
        err = (exc.stderr or b'').decode('utf-8', 'replace')
        reason = 'timeout after %.0fs' % timeout
    duration = time.monotonic() - start
    if rc is None:
        status = 'INVALID'
    elif rc == suite.expected_rc and not suite.known_red:
        status = 'PASS'
    else:
        status = 'FAIL'
        if suite.known_red:
            reason = reason or suite.description or \
                'known red preserved (expected rc=%d)' % suite.expected_rc
        elif rc != suite.expected_rc:
            reason = reason or 'rc=%d expected %d' % (rc, suite.expected_rc)
    return RunRecord(
        suite_id=suite.suite_id, command=cmd, cwd=cwd, rc=rc,
        expected_rc=suite.expected_rc, status=status, duration_s=duration,
        stdout_tail=out[-_TAIL:], stderr_tail=err[-_TAIL:],
        known_red=suite.known_red, reason=reason)


def run_plan(plan_id: str, quick: bool = False,
             only: Iterable[str] = (),
             timeout: float = 600.0) -> Tuple[RunRecord, ...]:
    suites = select_suites(plan_id, quick=quick, only=tuple(only))
    return tuple(run_suite(s, timeout=timeout) for s in suites)


def run_suites(suite_ids: Iterable[str],
               timeout: float = 600.0) -> Tuple[RunRecord, ...]:
    return tuple(run_suite(SUITE_BY_ID[sid], timeout=timeout)
                 for sid in suite_ids)


def run_spec(spec: RunSpec) -> Tuple[RunRecord, ...]:
    return run_suites(spec.suite_ids, timeout=spec.timeout_s)
