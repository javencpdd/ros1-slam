#!/usr/bin/env python3
"""Blank-contract self-test for gait_param_contract.yaml.template.

Zero third-party dependency on purpose: parses literal lines instead of a YAML
object, so it also runs on hosts without PyYAML. The contract is that every
leaf in the parameter region stays ``null`` -- a filled value means real-robot
backfill has happened and L2 authorization is required before it is used.

Self-test triad: main check, injection validity (a fake value must be
rejected), and reverse control (removing it must pass again). An empty
parameter region is refused outright rather than reported as green.
"""
import ast
import io
import re
import sys
import tempfile
import tokenize
from pathlib import Path

HERE = Path(__file__).resolve().parent
TPL = HERE / 'gait_param_contract.yaml.template'
MD = HERE / 'GAIT_PARAM_CONTRACT.md'
SELF = Path(__file__).name
ROOT = next((p for p in (HERE, *HERE.parents) if (p / '.git').exists()), HERE.parents[4])
SCAN_ROOTS = ('navigation', 'scripts', 'subprojects/simulation/ws/src')
EXCLUDED_DIRS = {'build', 'devel', 'install', '__pycache__', '.git'}
GROUPS = ('envelope', 'tracking', 'latency_jitter', 'failure')
LEAF = re.compile(r'^\s+([a-z][a-z0-9_]*):\s*(.*)$')


def block(lines, start, end):
    i = next(k for k, l in enumerate(lines) if l.startswith(start + ':'))
    j = next(k for k, l in enumerate(lines) if k > i and l.startswith(end + ':'))
    return lines[i + 1:j]


def parse_gaits(lines):
    out, gait, group = {}, None, None
    for raw in lines:
        code = raw.split('#', 1)[0].rstrip()
        if not code.strip():
            continue
        ind = len(code) - len(code.lstrip(' '))
        s = code.strip()
        if ind == 2 and s.endswith(':'):
            gait, group = s[:-1], None
            out[gait] = {}
        elif ind == 4 and s.endswith(':') and gait:
            group = s[:-1]
            out[gait][group] = {}
        elif ind == 6 and ':' in s and gait and group:
            key, val = s.split(':', 1)
            out[gait][group][key.strip()] = val.strip()
    return out


def filled(leaf_map):
    return {k: v for k, v in leaf_map.items() if v not in ('null', '')}


def check(text):
    assert TPL.name.endswith('.yaml.template'), '后缀必须保住 .template'
    assert 'status: TEMPLATE_ONLY' in text, 'status 被改'
    assert 'effective: false' in text, 'effective 被改'
    lines = text.splitlines()

    reg = block(lines, 'gait_registry', 'condition_axes')
    registry = set()
    for raw in reg:
        m = re.match(r'^  ([a-z_]+):', raw)
        if m:
            registry.add(m.group(1))
    assert len(registry) == 7, ('步态名全集异常', len(registry))

    gaits = parse_gaits(block(lines, 'gaits', 'injection_map'))
    assert set(gaits) <= registry, ('出现未注册步态名', sorted(set(gaits) - registry))
    assert set(gaits) == {'flat_mid', 'high_step'}, ('在册范围被改', sorted(gaits))

    param_leaves, nulls = {}, 0
    for gait, groups in gaits.items():
        assert set(groups) == set(GROUPS), ('字段组不齐', gait, sorted(groups))
        for g in GROUPS:
            for k, v in groups[g].items():
                param_leaves['%s.%s.%s' % (gait, g, k)] = v
                nulls += (v == 'null')
    assert len(param_leaves) == 60, ('参数叶子数异常，判据可能空转', len(param_leaves))
    assert nulls == 60, ('参数区存在已填数值', list(filled(param_leaves).items())[:5])
    bad = filled(param_leaves)
    assert not bad, ('存在已填数值，模板不再空白', list(bad.items())[:5])

    prov_lines = block(lines, 'measurement_provenance', 'split')
    prov = {}
    for raw in prov_lines:
        code = raw.split('#', 1)[0].rstrip()
        m = LEAF.match(code)
        if m:
            prov[m.group(1)] = m.group(2).strip()
    assert len(prov) == 12, ('元信息叶子数异常', len(prov))
    assert not filled(prov), ('元信息区存在已填数值', list(filled(prov).items())[:5])
    return gaits, nulls + len(prov)


text = TPL.read_text(encoding='utf-8')
gaits, null_count = check(text)
print('主测 OK：模板空白（%d 个 null 叶子）、状态 TEMPLATE_ONLY、步态名在册' % null_count)

tampered = re.sub(r'(^\s+v_max_mps:) null', r'\1 1.2', text, count=1, flags=re.M)
assert tampered != text, '注入失败：没改到任何字段'
try:
    check(tampered)
    print('注入有效性 FAIL：填了值却没报红')
    sys.exit(1)
except AssertionError:
    print('注入有效性 OK：填入一个假值即被拦下')

check(text)
print('反控 OK：撤掉假值后恢复通过')

for g in GROUPS:
    assert set(gaits['flat_mid'][g]) == set(gaits['high_step'][g]), ('步态字段不齐', g)
fields = set()
for g in GROUPS:
    fields |= set(gaits['flat_mid'][g])
md = MD.read_text(encoding='utf-8')
sec3 = md.split('## 3. 字段字典')[1].split('## 4.')[0]
md_fields = set(re.findall(r'^\| `([a-z][a-z0-9_]*)` \|', sec3, re.M))
assert fields == md_fields, ('文档与骨架字段漂移',
                             sorted(fields - md_fields), sorted(md_fields - fields))
print('字段一致性 OK：%d 个字段，模板与文档零漂移' % len(fields))

inj = []
for raw in block(text.splitlines(), 'injection_map', 'acceptance'):
    m = re.match(r"^\s+- '([^']+)'", raw)
    if m:
        rel = m.group(1).split(',')[0].split(':')[0]
        assert (ROOT / rel).exists(), ('注入点文件不存在', rel)
        inj.append(rel)
assert len(inj) == 7, ('注入点条数异常', len(inj))
print('注入点存在性 OK：%d 条引用全部命中真实文件' % len(inj))

def scan_files(root, suffixes):
    files = []
    for rel in SCAN_ROOTS:
        base = root / rel
        if not base.is_dir():
            continue
        for path in base.rglob('*'):
            if not path.is_file() or path.suffix not in suffixes:
                continue
            if any(part in EXCLUDED_DIRS for part in path.relative_to(root).parts):
                continue
            files.append(path)
    return files


config_files = scan_files(ROOT, ('.yaml', '.launch'))
assert config_files, '接线扫描面为空：当前源码根下未找到 YAML/launch'
for p in config_files:
    assert 'gait_param_contract' not in p.read_text(encoding='utf-8', errors='ignore'), \
        ('模板已被配置加载', str(p.relative_to(ROOT)))


def byte_column_to_character(line_text, byte_column):
    """Convert AST's UTF-8 byte column offset to tokenize's character offset."""
    return len(line_text.encode('utf-8')[:byte_column].decode('utf-8'))


def docstring_ranges(src, tree):
    """Return exact (start, end) token positions for module/class/function docstrings."""
    source_lines = src.splitlines(keepends=True)
    ranges = []
    scopes = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
    for node in ast.walk(tree):
        if not isinstance(node, scopes) or not node.body:
            continue
        first = node.body[0]
        value = getattr(first, 'value', None)
        if (isinstance(first, ast.Expr)
                and isinstance(value, ast.Constant)
                and isinstance(value.value, str)):
            start_line = first.lineno
            end_line = getattr(first, 'end_lineno', start_line)
            start_col = byte_column_to_character(
                source_lines[start_line - 1], first.col_offset)
            end_col = byte_column_to_character(
                source_lines[end_line - 1], getattr(first, 'end_col_offset', first.col_offset))
            ranges.append(((start_line, start_col), (end_line, end_col)))
    return ranges


def in_ranges(span, ranges):
    return any(start <= span[0] and span[1] <= end for start, end in ranges)


def py_wiring_refs(root, needle='gait_param_contract'):
    """Detect real code references to the template, ignoring comments/docstrings.

    Scope = token stream after parsing candidate files to identify the exact
    module, class and function docstring spans. A comment or docstring that
    merely names the schema source is NOT a load site: gait_gates.py documents
    where its field paths come from, but the node reads a rosparam dict instead.
    Scanning raw file text used to turn such a mention into a false red (pit 88
    family: the verdict watched a proxy that never takes effect). Actual
    open()/import calls and other string expressions outside docstrings remain
    in scope. Comments are removed before AST parsing so legacy Python-2 files
    with comment-only mentions stay non-candidates; a non-comment candidate
    that cannot be parsed fails closed. Empty scan sets are refused.
    """
    files = [p for p in scan_files(root, ('.py',)) if p.name != SELF]
    assert files, '接线扫描面为空：当前源码根下未找到可扫描的 Python 文件'
    refs = []
    for p in files:
        src = p.read_text(encoding='utf-8', errors='ignore')
        # A literal needle can only be a token in a file whose raw text has it.
        if needle not in src:
            continue
        try:
            candidates = []
            for tok in tokenize.generate_tokens(io.StringIO(src).readline):
                if tok.type in (tokenize.COMMENT, tokenize.ENCODING,
                                tokenize.NL, tokenize.NEWLINE,
                                tokenize.INDENT, tokenize.DEDENT,
                                tokenize.ENDMARKER):
                    continue
                if needle in tok.string:
                    candidates.append(tok)
            if not candidates:
                continue
            tree = ast.parse(src, filename=str(p))
            doc_ranges = docstring_ranges(src, tree)
            for tok in candidates:
                if in_ranges((tok.start, tok.end), doc_ranges):
                    continue
                refs.append((str(p.relative_to(root)), tok.start[0], tok.string))
        except (SyntaxError, tokenize.TokenError, IndentationError) as exc:
            raise AssertionError('scannable-python check failed: %s: %s' % (p, exc))
    return refs


py_refs = py_wiring_refs(ROOT)
assert not py_refs, ('模板已被代码接线', py_refs)
print('未生效性 OK：yaml/launch 零引用，py 生效层零接线（注释/文档提及不算）')

# 接线判据自身的三连：主测（上面）+ 注入有效性（真 open 必须被抓）+ 反控。
# 造变体而非动本体，且空集拒判：扫描文件数必须 >0 才允许断言。
with tempfile.TemporaryDirectory(prefix='gwiring-') as td:
    probe_root = Path(td)
    src_dir = probe_root / 'navigation'
    src_dir.mkdir(parents=True)
    probe = src_dir / 'probe.py'

    empty_root = probe_root / 'empty'
    empty_root.mkdir()
    try:
        py_wiring_refs(empty_root)
    except AssertionError as exc:
        assert 'Python' in str(exc), ('空根反控 FAIL：报错原因不符', str(exc))
    else:
        raise AssertionError('空根反控 FAIL：没有 Python 文件却未报错')
    print('接线判据空根拒判 OK：无 Python 文件直接失败')

    nested_root = probe_root / 'build' / 'repo'
    nested_src = nested_root / 'navigation'
    nested_src.mkdir(parents=True)
    (nested_src / 'nested_probe.py').write_text(
        "p = open('gait_param_contract.yaml.template')\n", encoding='utf-8')
    assert py_wiring_refs(nested_root), '路径过滤反控 FAIL：父路径含 build 时扫描被误清空'
    print('接线判据路径过滤反控 OK：父路径含 build 时仍能扫描')

    probe.write_text(
        '"""模块说明提及 gait_param_contract.yaml.template。"""\n'
        'def documented():\n'
        '    """函数说明也提及 gait_param_contract.yaml.template。"""\n'
        '    return 1\n', encoding='utf-8')
    assert not py_wiring_refs(probe_root), '文档串反控 FAIL：docstring 提及被误判为接线'
    print('接线判据文档串反控 OK：docstring 提及不算接线')

    probe.write_text("# 仅注释提及 gait_param_contract.yaml.template\n"
                     "print 'legacy python2 syntax'\n", encoding='utf-8')
    assert not py_wiring_refs(probe_root), '旧语法注释反控 FAIL：注释被误判为接线'
    print('接线判据旧语法注释反控 OK：注释候选不触发 AST 解析')

    probe.write_text(
        '"""文档提及 gait_param_contract.yaml.template。"""; '
        "p = open('gait_param_contract.yaml.template')\n", encoding='utf-8')
    same_line_hit = py_wiring_refs(probe_root)
    assert same_line_hit, '同一行阳性对照 FAIL：docstring 后的真实 open 被整行跳过'
    print('接线判据同一行阳性对照 OK：docstring 后的真实 open 仍被拦下')

    probe.write_text("p = open('gait_param_contract.yaml.template')\n",
                     encoding='utf-8')
    hit = py_wiring_refs(probe_root)
    assert hit, '注入有效性 FAIL：真实 open 接线没被抓到（判据成了空控）'
    print('接线判据注入有效性 OK：真 open 被拦下')
    probe.write_text("# 仅注释提及 gait_param_contract.yaml.template\n"
                     "x = 1\n", encoding='utf-8')
    assert not py_wiring_refs(probe_root), '反控 FAIL：注释提及被误判为接线'
    print('接线判据反控 OK：撤掉真实接线后恢复放行')
