"""R5-01 gate/matrix discovery and whitelist task builders (host-only console)."""
from __future__ import annotations

import json
import os
import re
import shlex
import time
from pathlib import Path

DEFAULT_WORKSPACE = '/data/ros1-slam/ws'
EXIT_DOC_REL = 'note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/R5-01_EXIT_ASSESSMENT.md'
MATRIX_DOC_REL = 'note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/R5-01_RESULT_MATRIX.md'
RUN_ID_RE = re.compile(r'^r5-[A-Za-z0-9-]{8,64}$')


class R5Error(RuntimeError):
    pass


def default_workspace():
    raw = os.environ.get('R5_WORKSPACE') or DEFAULT_WORKSPACE
    return Path(raw).expanduser()


def runs_dir(data_dir):
    return Path(data_dir) / 'r5_runs'


def _read_text(path):
    try:
        return Path(path).read_text(encoding='utf-8', errors='replace')
    except OSError:
        return ''


def _read_verdict(exit_text):
    if not exit_text:
        return '出口文档缺失'
    if re.search(r'R5-01\s*未达正式出口|正式出口仍「未达」|出口判定仍为「未达」', exit_text):
        return '未达正式出口'
    if re.search(r'R5-01\s*(?:已)?达到正式出口', exit_text):
        return '达到正式出口'
    return '未识别（请查看原文）'


def _matrix_plans(root):
    text = _read_text(Path(root) / 'scripts/verify/r5_install_matrix.sh')
    match = re.search(r'^PLANS="([^"]+)"', text, flags=re.M)
    return match.group(1).split() if match else []


def fixed_workspace_status(workspace_root=None):
    ws = Path(workspace_root) if workspace_root is not None else default_workspace()
    profile = ws / '.profiles/x86_sim'
    install = ws / 'install'
    ready = profile / 'install.ready.json'
    identity_path = profile / 'identity.json'
    present = ws.is_dir()
    detail = {
        'workspace': str(ws),
        'workspace_present': present,
        'workspace_ready': False,
        'install_prefix': str(install),
        'identity_sha256': '',
        'identity_short': '',
        'updated_at': '',
    }
    if not present:
        return detail
    if not (identity_path.is_file() and ready.is_file() and (install / 'setup.bash').is_file()):
        return detail
    try:
        ready_payload = json.loads(ready.read_text(encoding='utf-8'))
        identity_sha = str(ready_payload.get('identity_sha256') or '')
        mtime = ready.stat().st_mtime
    except (OSError, ValueError, AttributeError):
        return detail
    detail.update(
        workspace_ready=True,
        identity_sha256=identity_sha,
        identity_short=identity_sha[:12],
        updated_at=time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(mtime)),
    )
    return detail


def summary(root, workspace_root=None):
    root = Path(root).resolve()
    exit_text = _read_text(root / EXIT_DOC_REL)
    matrix_text = _read_text(root / MATRIX_DOC_REL)
    matrix_sections = re.findall(r'^##\s+(\d+)\.\s+(.+?)\s*$', matrix_text, flags=re.M)
    exit_sections = re.findall(r'^###\s+(2b\.\d+)\s+(.+?)\s*$', exit_text, flags=re.M)
    updated_match = re.search(r'^>\s*最新更新时间：(.+)$', exit_text, flags=re.M)
    ws = Path(workspace_root) if workspace_root is not None else default_workspace()
    status = fixed_workspace_status(ws)
    return {
        'ok': True,
        'exit_doc': EXIT_DOC_REL,
        'exit_doc_present': bool(exit_text),
        'exit_verdict': _read_verdict(exit_text),
        'exit_updated': updated_match.group(1).strip() if updated_match else '',
        'exit_latest_section': ('%s %s' % exit_sections[-1]) if exit_sections else '',
        'exit_section_count': len(exit_sections),
        'matrix_doc': MATRIX_DOC_REL,
        'matrix_doc_present': bool(matrix_text),
        'matrix_latest_section': ('%s. %s' % matrix_sections[-1]) if matrix_sections else '',
        'matrix_section_count': len(matrix_sections),
        'matrix_plans': _matrix_plans(root),
        **status,
    }


def validate_workspace(workspace_root=None):
    ws = (Path(workspace_root) if workspace_root is not None else default_workspace()).resolve()
    status = fixed_workspace_status(ws)
    if not status['workspace_present']:
        raise R5Error('fixed workspace not found: %s' % ws)
    if not status['workspace_ready']:
        raise R5Error('fixed workspace not ready (identity/install.ready/install/setup.bash): %s'
                      % (ws / '.profiles/x86_sim'))
    return ws


def _run_paths(data_dir, run_id):
    if not isinstance(run_id, str) or not RUN_ID_RE.fullmatch(run_id):
        raise R5Error('bad R5 run id')
    data = Path(data_dir).resolve()
    runs = runs_dir(data)
    return {
        'host_dir': str(runs / run_id),
        'state_path': str(runs / (run_id + '.json')),
        'log_path': str(runs / (run_id + '.log')),
    }


def build_gate_plan(root, data_dir, run_id):
    root = Path(root).resolve()
    script = root / 'scripts/dev/dev.py'
    if not script.is_file():
        raise R5Error('gate entry missing: scripts/dev/dev.py')
    paths = _run_paths(data_dir, run_id)
    argv = ['python3', '-B', str(script), 'gate']
    return {
        'task': 'gate', 'argv': argv, 'cwd': str(root),
        'preview': shlex.join(argv), 'output_path': '',
        'evidence_dir': '', 'workspace': '', 'workspace_path': '',
        'host_dir': paths['host_dir'], 'state_path': paths['state_path'],
        'log_path': paths['log_path'],
    }


def build_matrix_plan(root, data_dir, run_id, workspace_root=None):
    root = Path(root).resolve()
    script = root / 'scripts/verify/r5_install_matrix.sh'
    if not script.is_file():
        raise R5Error('matrix entry missing: scripts/verify/r5_install_matrix.sh')
    ws_path = validate_workspace(workspace_root)
    paths = _run_paths(data_dir, run_id)
    evidence = Path(paths['host_dir']) / 'matrix'
    argv = ['bash', str(script), '--workspace', str(ws_path),
            '--evidence', str(evidence)]
    return {
        'task': 'matrix', 'argv': argv, 'cwd': str(root),
        'preview': shlex.join(argv), 'output_path': str(evidence),
        'evidence_dir': str(evidence), 'workspace': str(ws_path),
        'workspace_path': str(ws_path),
        'host_dir': paths['host_dir'], 'state_path': paths['state_path'],
        'log_path': paths['log_path'],
    }
