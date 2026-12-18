"""R5-01 gate/matrix discovery and whitelist task builders (host-only console)."""
from __future__ import annotations

import json
import os
import re
import shlex
import time
from pathlib import Path

DEFAULT_WORKSPACES_ROOT = '/data/ros1-slam/workspaces/navigation/x86_sim/x86_64'
EXIT_DOC_REL = 'note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/R5-01_EXIT_ASSESSMENT.md'
MATRIX_DOC_REL = 'note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/R5-01_RESULT_MATRIX.md'
GEN_RE = re.compile(r'^[0-9a-f]{64}$')
RUN_ID_RE = re.compile(r'^r5-[A-Za-z0-9-]{8,64}$')


class R5Error(RuntimeError):
    pass


def workspaces_root():
    raw = os.environ.get('V8_R5_WORKSPACES_ROOT') or DEFAULT_WORKSPACES_ROOT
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


def list_generations(workspace_root=None, limit=30):
    ws = Path(workspace_root) if workspace_root is not None else workspaces_root()
    if not ws.is_dir():
        return []
    items = []
    try:
        candidates = list(ws.iterdir())
    except OSError:
        return []
    for path in candidates:
        if not path.is_dir() or not GEN_RE.fullmatch(path.name):
            continue
        if not (path / 'identity.json').is_file() or not (path / 'install/setup.bash').is_file():
            continue
        identity = ''
        ready = path / 'install.ready.json'
        if ready.is_file():
            try:
                payload = json.loads(ready.read_text(encoding='utf-8'))
                if isinstance(payload, dict):
                    identity = str(payload.get('identity_sha256') or '')
            except (OSError, ValueError):
                identity = ''
        stamp_file = ready if ready.is_file() else path / 'identity.json'
        try:
            mtime = stamp_file.stat().st_mtime
            updated_at = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(mtime))
        except OSError:
            mtime = 0.0
            updated_at = ''
        items.append({
            'id': path.name,
            'short': path.name[:12],
            'identity_sha256': identity,
            'identity_short': identity[:12],
            'updated_at': updated_at,
            '_mtime': mtime,
        })
    items.sort(key=lambda item: (item['_mtime'], item['id']), reverse=True)
    for item in items:
        item.pop('_mtime', None)
    return items[:limit]


def summary(root, workspace_root=None):
    root = Path(root).resolve()
    exit_text = _read_text(root / EXIT_DOC_REL)
    matrix_text = _read_text(root / MATRIX_DOC_REL)
    matrix_sections = re.findall(r'^##\s+(\d+)\.\s+(.+?)\s*$', matrix_text, flags=re.M)
    exit_sections = re.findall(r'^###\s+(2b\.\d+)\s+(.+?)\s*$', exit_text, flags=re.M)
    updated_match = re.search(r'^>\s*最新更新时间：(.+)$', exit_text, flags=re.M)
    ws = Path(workspace_root) if workspace_root is not None else workspaces_root()
    generations = list_generations(ws)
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
        'workspaces_root': str(ws),
        'workspace_present': ws.is_dir(),
        'generations': generations,
        'default_generation': generations[0]['id'] if generations else '',
    }


def validate_generation(generation, workspace_root=None):
    if not isinstance(generation, str) or not GEN_RE.fullmatch(generation):
        raise R5Error('generation must be a 64-char lowercase hex id')
    base = (Path(workspace_root) if workspace_root is not None else workspaces_root()).resolve()
    candidate = (base / generation).resolve()
    try:
        candidate.relative_to(base)
    except ValueError as error:
        raise R5Error('generation path escapes workspaces root') from error
    if candidate.parent != base or not candidate.is_dir():
        raise R5Error('generation not found: %s' % generation[:16])
    if not (candidate / 'identity.json').is_file():
        raise R5Error('generation missing identity.json')
    if not (candidate / 'install/setup.bash').is_file():
        raise R5Error('generation missing install/setup.bash')
    return candidate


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
        'evidence_dir': '', 'generation': '', 'generation_path': '',
        'host_dir': paths['host_dir'], 'state_path': paths['state_path'],
        'log_path': paths['log_path'],
    }


def build_matrix_plan(root, data_dir, run_id, generation, workspace_root=None):
    root = Path(root).resolve()
    script = root / 'scripts/verify/r5_install_matrix.sh'
    if not script.is_file():
        raise R5Error('matrix entry missing: scripts/verify/r5_install_matrix.sh')
    gen_path = validate_generation(generation, workspace_root=workspace_root)
    paths = _run_paths(data_dir, run_id)
    evidence = Path(paths['host_dir']) / 'matrix'
    argv = ['bash', str(script), '--generation', str(gen_path),
            '--evidence', str(evidence)]
    return {
        'task': 'matrix', 'argv': argv, 'cwd': str(root),
        'preview': shlex.join(argv), 'output_path': str(evidence),
        'evidence_dir': str(evidence), 'generation': generation,
        'generation_path': str(gen_path),
        'host_dir': paths['host_dir'], 'state_path': paths['state_path'],
        'log_path': paths['log_path'],
    }
