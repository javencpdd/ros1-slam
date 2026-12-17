#!/usr/bin/env python3
"""Tracked-source composition and cross-file clone report for ros1-slam.

Counts only git-tracked active source. Duplication is the union coverage of
cross-file token clones after identifier/literal normalization (k=20,
minimum run=60 tokens), reported as both token and token-bearing-line rates.
"""
import argparse
import io
import json
import keyword
import re
import subprocess
import tokenize
from collections import defaultdict
from pathlib import Path

CODE_EXTS = {'.py', '.sh', '.bash', '.cpp', '.cc', '.c', '.h', '.hpp', '.inl',
             '.js', '.html', '.css', '.ts', '.tsx', '.jsx'}
BACKEND_EXTS = {'.py', '.cpp', '.cc', '.c', '.h', '.hpp', '.inl'}

EXCLUDE_PREFIXES = (
    'note/', 'data/', 'logs/', 'archive/', 'third_party/', 'thirdparty/',
    'opt/', '.git/', '.ai/', '.qoder/', '.workbuddy/', '.vscode/', '.github/',
    'subprojects/simulation/ws/build/', 'subprojects/simulation/ws/devel/',
    'subprojects/simulation/ws/install/', 'tooling/far_overlay/build/',
    'tooling/far_overlay/devel/', 'tooling/skill/',
)
GENERATED_HINTS = ('__pycache__', '.pytest_cache', '/dist/', '/ui/assets/data/')

VENDOR_PREFIXES = (
    'navigation/algorithms/localization/mcl_3dl/',
    'navigation/algorithms/localization/mcl_3dl_msgs/',
    'navigation/algorithms/mapping/faster_lio/',
    'navigation/algorithms/mapping/super_lio/',
    'navigation/algorithms/planning/global/spatial/far_planner/',
    'navigation/algorithms/planning/global/spatial/visibility_graph_msg/',
    'navigation/algorithms/planning/local/spatial/scan_planner/',
    'navigation/robots/drivers/drivers/',
    'subprojects/simulation/ws/src/local_sensing/',
    'subprojects/simulation/ws/src/Mid360_simulation_plugin/',
    'subprojects/simulation/ws/src/mockamap/',
    'subprojects/simulation/ws/src/map_generator/',
    'subprojects/simulation/ws/src/description/',
)

TEST_DIR_PARTS = {'test', 'tests', 'test_results', 'verify', 'smokes', 'regression'}
TEST_FILE_RE = re.compile(r'(^|/)(test_[^/]+|[^/]+_test\.(py|sh|cpp|cc|h|hpp))$')
SMOKE_RE = re.compile(r'(^|/)[^/]*(_smoke|smoke_)\.(py|sh)$')
TEST_SUPPORT_RE = re.compile(r'(^|/)[^/]*test_support[^/]*\.(py|sh)$')

DEPLOY_PREFIXES = (
    'docker/', 'scripts/', 'tooling/', 'web/serve.py', 'web/build.py', 'web/publish.sh',
    'subprojects/console/scripts/', 'subprojects/simulation/scripts/',
    'subprojects/simulation/tools/',
)
CORE_PREFIXES = (
    'navigation/', 'subprojects/console/console/', 'subprojects/visualization/',
    'subprojects/locomotion_lab/', 'subprojects/simulation/ws/src/gazebo_sim/',
    'subprojects/simulation/ws/src/simulation/', 'web/',
)
BACKEND_PREFIXES = (
    'navigation/platform/', 'navigation/robots/', 'navigation/maps/',
    'navigation/interfaces/', 'navigation/verification/', 'navigation/algorithms/',
    'subprojects/console/console/', 'subprojects/visualization/',
    'subprojects/simulation/ws/src/gazebo_sim/', 'subprojects/simulation/ws/src/simulation/',
    'web/serve.py', 'web/build.py',
    'scripts/agent/', 'scripts/ops/', 'scripts/build/', 'scripts/sim/',
)
COMMON_PREFIXES = (
    'navigation/algorithms/common/', 'navigation/interfaces/',
    'navigation/robots/capability/',
    'navigation/platform/nav_platform/src/nav_platform/',
    'subprojects/console/console/ops/',
)


def git_files(root):
    out = subprocess.run(['git', 'ls-files', '-z'], cwd=root,
                         capture_output=True, text=True, check=True).stdout
    return [item for item in out.split('\0') if item]


def is_excluded(rel):
    return (any(rel.startswith(prefix) for prefix in EXCLUDE_PREFIXES)
            or any(hint in rel for hint in GENERATED_HINTS))


def is_test(rel):
    if any(part in TEST_DIR_PARTS for part in rel.split('/')):
        return True
    return bool(TEST_FILE_RE.search(rel) or SMOKE_RE.search(rel)
                or TEST_SUPPORT_RE.search(rel))


def category(rel):
    if any(rel.startswith(prefix) for prefix in VENDOR_PREFIXES):
        return 'vendor'
    if is_test(rel):
        return 'tests'
    if any(rel.startswith(prefix) for prefix in DEPLOY_PREFIXES):
        return 'deploy'
    if any(rel.startswith(prefix) for prefix in CORE_PREFIXES):
        return 'core'
    return None


def is_backend(rel, cat):
    return (cat not in ('vendor', 'tests')
            and Path(rel).suffix.lower() in BACKEND_EXTS
            and '/ui/' not in '/' + rel
            and any(rel.startswith(prefix) for prefix in BACKEND_PREFIXES))


def is_common(rel, cat):
    return cat not in ('vendor', 'tests') and any(
        rel.startswith(prefix) for prefix in COMMON_PREFIXES)


def python_tokens(text):
    toks, lines = [], []
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            typ, value, start, _end, _line = tok
            if typ in (tokenize.ENCODING, tokenize.ENDMARKER, tokenize.COMMENT, tokenize.NL):
                continue
            if typ == tokenize.NEWLINE:
                val = '<NEWLINE>'
            elif typ == tokenize.INDENT:
                val = '<INDENT>'
            elif typ == tokenize.DEDENT:
                val = '<DEDENT>'
            elif typ == tokenize.NAME:
                val = value if keyword.iskeyword(value) or value in ('True', 'False', 'None') else 'ID'
            elif typ == tokenize.NUMBER:
                val = 'NUM'
            elif typ == tokenize.STRING:
                val = 'STR'
            else:
                val = value
            toks.append(val)
            lines.append(start[0])
    except (tokenize.TokenError, IndentationError):
        return [], []
    return toks, lines


def generic_tokens(text):
    text = re.sub(r'/\*.*?\*/', ' ', text, flags=re.S)
    text = re.sub(r'//[^\n]*', ' ', text)
    token_re = re.compile(
        r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|'
        r'[A-Za-z_][A-Za-z0-9_]*|\d+(?:\.\d+)?|'
        r'==|!=|<=|>=|&&|\|\||=>|::|->|\.\.|'
        r'[{}()\[\];,.:+\-*/%=<>!&|^~?@#]')
    keywords = {'if', 'else', 'for', 'while', 'return', 'def', 'class', 'import', 'from',
                'function', 'const', 'let', 'var', 'true', 'false', 'null', 'None', 'True',
                'False', 'echo', 'exit', 'set', 'local', 'fi', 'then', 'done', 'case', 'esac'}
    toks, lines = [], []
    for lineno, line in enumerate(text.splitlines(), 1):
        stripped = line.lstrip()
        if stripped.startswith('#'):
            continue
        if '#' in line and not re.search(r'["\']', line):
            line = line.split('#', 1)[0]
        for match in token_re.finditer(line):
            value = match.group(0)
            if value[0] in ('"', "'"):
                val = 'STR'
            elif re.match(r'^\d', value):
                val = 'NUM'
            elif re.match(r'^[A-Za-z_]', value):
                val = value if (keyword.iskeyword(value) or value in keywords) else 'ID'
            else:
                val = value
            toks.append(val)
            lines.append(lineno)
    return toks, lines


def tokens_for(rel, text):
    return python_tokens(text) if rel.endswith('.py') else generic_tokens(text)


def find_clones(files, k=20, min_tokens=60):
    grams = defaultdict(list)
    for fi, item in enumerate(files):
        toks = item['toks']
        for pos in range(max(0, len(toks) - k + 1)):
            grams[tuple(toks[pos:pos + k])].append((fi, pos))
    visited = set()
    matches = []
    for positions in grams.values():
        if len(positions) < 2:
            continue
        by_file = defaultdict(list)
        for fi, pos in positions:
            by_file[fi].append(pos)
        file_ids = sorted(by_file)
        if len(file_ids) < 2:
            continue
        for ia, fi in enumerate(file_ids):
            for fj in file_ids[ia + 1:]:
                for i in by_file[fi]:
                    for j in by_file[fj]:
                        key = (fi, i, fj, j)
                        if key in visited:
                            continue
                        li, lj, ri, rj = i, j, i + k, j + k
                        ta, tb = files[fi]['toks'], files[fj]['toks']
                        while li > 0 and lj > 0 and ta[li - 1] == tb[lj - 1]:
                            li -= 1
                            lj -= 1
                        while ri < len(ta) and rj < len(tb) and ta[ri] == tb[rj]:
                            ri += 1
                            rj += 1
                        if ri - li < min_tokens:
                            continue
                        for off in range(ri - li - k + 1):
                            visited.add((fi, i + off, fj, j + off))
                        matches.append(((fi, li, ri), (fj, lj, rj)))
    return matches


def summarize(label, items, cov_tokens, cov_lines):
    tokens = sum(len(item['toks']) for item in items)
    raw_lines = sum(item['raw_lines'] for item in items)
    lines = sum(len(item['token_lines']) for item in items)
    dup_tokens = sum(len(cov_tokens[item['rel']]) for item in items)
    dup_lines = sum(len(cov_lines[item['rel']]) for item in items)
    return {
        'label': label,
        'files': len(items),
        'raw_lines': raw_lines,
        'lines': lines,
        'tokens': tokens,
        'dup_tokens': dup_tokens,
        'token_dup_rate': round(100.0 * dup_tokens / tokens, 2) if tokens else 0.0,
        'dup_lines': dup_lines,
        'line_dup_rate': round(100.0 * dup_lines / lines, 2) if lines else 0.0,
    }


def collect(root):
    files = []
    zero_token_skipped = 0
    unclassified = []
    for rel in git_files(root):
        if Path(rel).suffix.lower() not in CODE_EXTS or is_excluded(rel):
            continue
        cat = category(rel)
        if cat is None:
            unclassified.append(rel)
            continue
        path = root / rel
        if not path.exists():
            continue
        try:
            raw = path.read_bytes()
            text = raw.decode('utf-8', errors='replace')
        except OSError:
            continue
        toks, tok_lines = tokens_for(rel, text)
        if not toks:
            zero_token_skipped += 1
            continue
        files.append({
            'rel': rel, 'cat': cat, 'toks': toks, 'tok_lines': tok_lines,
            'token_lines': set(tok_lines), 'bytes': raw,
            'raw_lines': len(text.splitlines()),
            'backend': is_backend(rel, cat), 'common': is_common(rel, cat),
        })
    files.sort(key=lambda item: item['rel'])
    return files, zero_token_skipped, sorted(unclassified)


def report(root, k=20, min_tokens=60, top=20):
    files, zero_token_skipped, unclassified = collect(root)
    matches = find_clones(files, k, min_tokens)
    cov_tokens = defaultdict(set)
    cov_lines = defaultdict(set)
    clone_rows = []
    seen_rows = set()
    for (fi, li, ri), (fj, lj, rj) in matches:
        a, b = files[fi], files[fj]
        cov_tokens[a['rel']].update(range(li, ri))
        cov_tokens[b['rel']].update(range(lj, rj))
        cov_lines[a['rel']].update(a['tok_lines'][li:ri])
        cov_lines[b['rel']].update(b['tok_lines'][lj:rj])
        row = {
            'tokens': ri - li,
            'a': a['rel'], 'a_lines': [a['tok_lines'][li], a['tok_lines'][ri - 1]],
            'b': b['rel'], 'b_lines': [b['tok_lines'][lj], b['tok_lines'][rj - 1]],
        }
        key = (row['tokens'], row['a'], tuple(row['a_lines']), row['b'], tuple(row['b_lines']))
        if key not in seen_rows:
            seen_rows.add(key)
            clone_rows.append(row)
    by_cat = defaultdict(list)
    for item in files:
        by_cat[item['cat']].append(item)
    rows = [
        summarize('all_effective_including_vendor', files, cov_tokens, cov_lines),
        summarize('all_effective_first_party', [f for f in files if f['cat'] != 'vendor'],
                  cov_tokens, cov_lines),
        summarize('core_business', by_cat['core'], cov_tokens, cov_lines),
        summarize('automated_tests', by_cat['tests'], cov_tokens, cov_lines),
        summarize('deploy_and_support', by_cat['deploy'], cov_tokens, cov_lines),
        summarize('vendor_internalized', by_cat['vendor'], cov_tokens, cov_lines),
        summarize('backend_programs', [f for f in files if f['backend']], cov_tokens, cov_lines),
        summarize('common_modules', [f for f in files if f['common']], cov_tokens, cov_lines),
    ]
    exact = defaultdict(list)
    for item in files:
        exact[item['bytes']].append(item)
    dup_groups = []
    for group in exact.values():
        if len(group) > 1:
            dup_groups.append({
                'files': [item['rel'] for item in group],
                'tokens': len(group[0]['toks']),
                'lines': len(group[0]['token_lines']),
            })
    dup_groups.sort(key=lambda item: (-item['tokens'], item['files'][0]))
    common_files = []
    for item in files:
        if item['common']:
            common_files.append({
                'rel': item['rel'],
                'lang': Path(item['rel']).suffix or '(none)',
                'lines': len(item['token_lines']),
                'tokens': len(item['toks']),
                'dup_tokens': len(cov_tokens[item['rel']]),
                'dup_rate': round(100.0 * len(cov_tokens[item['rel']]) / len(item['toks']), 2),
            })
    first_party = {f['rel'] for f in files if f['cat'] != 'vendor'}
    clones = [row for row in clone_rows if row['a'] in first_party and row['b'] in first_party]
    clones.sort(key=lambda item: (-item['tokens'], item['a'], item['b'],
                                  item['a_lines'][0], item['b_lines'][0]))
    result = {
        'root': str(root),
        'tracked_source_files': len(files),
        'zero_token_skipped': zero_token_skipped,
        'unclassified_code_files': unclassified,
        'clone_params': {'k': k, 'min_tokens': min_tokens},
        'summary': rows,
        'categories': {name: len(value) for name, value in sorted(by_cat.items())},
        'exact_duplicate_groups': dup_groups,
        'top_first_party_clones': clones[:top],
        'common_files': common_files,
    }
    return result


def emit_text(result):
    print('root:', result['root'])
    print('tracked_source_files:', result['tracked_source_files'],
          'zero_token_skipped:', result['zero_token_skipped'],
          'unclassified_code_files:', result['unclassified_code_files'])
    print('categories:', ' '.join('%s=%d' % item for item in result['categories'].items()))
    print('\nMETRIC SUMMARY (token/line clone coverage; normalized tokens k=%d min=%d)'
          % (result['clone_params']['k'], result['clone_params']['min_tokens']))
    print('%-36s %5s %8s %8s %9s %10s %8s %9s %8s' % (
        'category', 'files', 'raw_ln', 'code_ln', 'tokens', 'dup_tokens', 'tok_rate',
        'dup_lines', 'line_rate'))
    for row in result['summary']:
        print('%-36s %5d %8d %8d %9d %10d %7.2f%% %9d %7.2f%%' % (
            row['label'], row['files'], row['raw_lines'], row['lines'], row['tokens'],
            row['dup_tokens'], row['token_dup_rate'], row['dup_lines'], row['line_dup_rate']))
    print('\nEXACT DUPLICATE GROUPS:', len(result['exact_duplicate_groups']))
    for group in result['exact_duplicate_groups'][:20]:
        print('  %4d tokens %4d lines  %s' % (
            group['tokens'], group['lines'], ' == '.join(group['files'])))
    print('\nTOP FIRST-PARTY CLONES:', len(result['top_first_party_clones']))
    for row in result['top_first_party_clones']:
        print('%5d  %s:%d-%d  <->  %s:%d-%d' % (
            row['tokens'], row['a'], row['a_lines'][0], row['a_lines'][1],
            row['b'], row['b_lines'][0], row['b_lines'][1]))
    print('\nCOMMON MODULE FILES:', len(result['common_files']))
    for item in result['common_files']:
        print('  %5d tok %5d lines %6.2f%%  %s' % (
            item['tokens'], item['lines'], item['dup_rate'], item['rel']))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', default=str(Path(__file__).resolve().parents[2]))
    parser.add_argument('--k', type=int, default=20)
    parser.add_argument('--min-tokens', type=int, default=60)
    parser.add_argument('--top', type=int, default=20)
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    result = report(Path(args.root).resolve(), args.k, args.min_tokens, args.top)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        emit_text(result)


if __name__ == '__main__':
    main()
