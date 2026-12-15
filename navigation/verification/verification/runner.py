"""Execute verification suites on the host and record raw results."""
import os
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, Iterable, Optional, Tuple

from .catalog import REPO_ROOT, SUITE_BY_ID, select_suites
from .models import RunRecord, RunSpec, Suite

_TAIL = 4000
_INSTALL_GUARD = REPO_ROOT / 'scripts/verify/install_guard'
_INSTALL_SOURCE_ONLY = {'integration.build_entrypoints'}


def _package_name(cwd: Path) -> str:
    for parent in (cwd, *cwd.parents):
        manifest = parent / 'package.xml'
        if manifest.is_file():
            try:
                return ET.parse(str(manifest)).getroot().findtext('name') or ''
            except ET.ParseError:
                return ''
    return ''


def _python_dirs(root: Path, depth: int = 3):
    if not root.is_dir():
        return []
    found = []
    for path in sorted(root.rglob('*')):
        if not path.is_dir():
            continue
        rel = path.relative_to(root)
        if len(rel.parts) > depth:
            continue
        if any(path.glob('*.py')):
            found.append(str(path))
    return found


def _install_ok(prefix: str) -> bool:
    verifier = REPO_ROOT / 'docker/verify_install.py'
    proc = subprocess.run(
        [sys.executable, str(verifier), prefix],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return proc.returncode == 0


def _env(suite: Suite, install_prefix: str = '',
         import_dir: str = '') -> Dict[str, str]:
    env = dict(os.environ)
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    if install_prefix:
        prefix = Path(install_prefix).resolve()
        parts = [str(_INSTALL_GUARD),
                 str(prefix / 'lib/python3/dist-packages'),
                 '/opt/ros/noetic/lib/python3/dist-packages']
        extra = []
        lib = prefix / 'lib'
        owner = _package_name((REPO_ROOT / suite.cwd).resolve())
        if lib.is_dir():
            own = lib / owner if owner else None
            if own and own.is_dir() and any(own.glob('*.py')):
                extra.append(str(own))
            for child in sorted(lib.iterdir()):
                if (own is not None and child == own) or not child.is_dir():
                    continue
                if any(child.glob('*.py')):
                    extra.append(str(child))
        share = prefix / 'share' / owner if owner else None
        if share and share.is_dir():
            extra.extend(_python_dirs(share, depth=3))
        parts.extend(extra)
        for entry in suite.pythonpath:
            source = (REPO_ROOT / entry).resolve()
            if 'tests' in source.parts:
                parts.append(str(source))
        env['PYTHONPATH'] = os.pathsep.join(parts)
        env['ROS_PACKAGE_PATH'] = os.pathsep.join(
            [str(prefix / 'share'), '/opt/ros/noetic/share'])
        env['NAV_INSTALL_PREFIX'] = str(prefix)
        env['NAV_INSTALL_EXTRA_PATHS'] = os.pathsep.join(extra)
        env['NAV_REPO_ROOT'] = str(REPO_ROOT)
        env['ROS1_SLAM_ROOT'] = str(REPO_ROOT)
        if import_dir:
            env['NAV_INSTALL_IMPORT_LOG'] = str(
                Path(import_dir) / ('%s.imports.json' % suite.suite_id))
        return env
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


def run_suite(suite: Suite, timeout: float = 600.0,
              install_prefix: str = '', import_dir: str = '') -> RunRecord:
    cwd = str((REPO_ROOT / suite.cwd).resolve())
    cmd = _command(suite)
    container = os.environ.get('V8_VERIFY_CONTAINER') == '1'
    runnable = suite.environment == 'host' and not suite.not_run_reason
    if suite.environment == 'container' and container:
        runnable = True
    if install_prefix and suite.suite_id in _INSTALL_SOURCE_ONLY:
        return RunRecord(
            suite_id=suite.suite_id, command=cmd, cwd=cwd, rc=None,
            expected_rc=suite.expected_rc, status='NOT_RUN',
            known_red=suite.known_red,
            reason='source build-entrypoint suite; not an installed-tree case')
    if install_prefix and not _install_ok(install_prefix):
        return RunRecord(
            suite_id=suite.suite_id, command=cmd, cwd=cwd, rc=None,
            expected_rc=suite.expected_rc, status='INVALID',
            known_red=suite.known_red,
            reason='install prefix rejected: %s' % install_prefix)
    if not runnable or not cmd:
        return RunRecord(
            suite_id=suite.suite_id, command=cmd, cwd=cwd, rc=None,
            expected_rc=suite.expected_rc, status='NOT_RUN',
            known_red=suite.known_red,
            reason=suite.not_run_reason or 'environment=%s' % suite.environment)
    if install_prefix:
        import_dir = import_dir or tempfile.mkdtemp(prefix='nav_install_')
    start = time.monotonic()
    try:
        proc = subprocess.run(
            cmd, cwd=cwd, env=_env(suite, install_prefix, import_dir),
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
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
               timeout: float = 600.0,
               install_prefix: str = '',
               import_dir: str = '') -> Tuple[RunRecord, ...]:
    return tuple(run_suite(SUITE_BY_ID[sid], timeout=timeout,
                           install_prefix=install_prefix,
                           import_dir=import_dir)
                 for sid in suite_ids)


def run_spec(spec: RunSpec, import_dir: str = '') -> Tuple[RunRecord, ...]:
    return run_suites(spec.suite_ids, timeout=spec.timeout_s,
                      install_prefix=spec.install_prefix,
                      import_dir=import_dir)
