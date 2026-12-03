#!/usr/bin/env python3
"""Verify the signed design exports and their planning index. This is a document check."""
import argparse
import hashlib
import html
import json
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[2]
DESIGN_DIR = Path('note/计划书v9.1')
MANIFEST = DESIGN_DIR / '版本映射.json'
DESIGN_INDEX = DESIGN_DIR / '正式设计索引.md'
SERIES = ['top'] + ['%02d' % n for n in range(1, 14)] + ['plan']
PHASE_COUNTS = (5, 5, 6, 6, 7, 3)
BASELINE = 'ROS1-SLAM-v9.1-20261130'
SOURCE = 'https://app.notion.com/p/'
QUEUE = DESIGN_DIR / '23_v9.1任务队列.md'
LINK = re.compile(r'\[[^\]\n]*\]\(([^()\n]+)\)')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def render(row, pages):
    """Convert Notion presentation markup. Preserve paragraphs, tables and fenced bodies."""
    paths = {SOURCE + p['page_id']: Path(p['path']).name for p in pages}
    page = next(p for p in pages if p['key'] == row['key'])
    publication = page.get('publication_date_cst')
    if publication is not None:
        require(re.fullmatch(r'\d{4}-\d{2}-\d{2}', publication), '签发日期格式错误')
        header = ('> 最新更新时间：%s CST · 正式设计基线 `%s`。'
                  '本页包含经批准的实施修订，原审查及验收记录按其时点解读。' % (publication, BASELINE))
    else:
        header = ('> 最新更新时间：2026-11-30 CST · 正式设计基线 `%s`。'
                  '主理人已签发重构路线并认可 R0-01。原文的待签发、未同步及现场状态均按原审查时点解读。'
                  'R0-02 待明确施工授权，R0-05 仍按原五项裁定。' % BASELINE)

    def link(match):
        url, label = match.groups()
        # In a GFM table the full-width separator in page titles is ordinary text.
        return '[%s](%s)' % (label.strip(), paths.get(url, url))

    def filename(match):
        label, url = match.groups()
        auto_name = unquote(url[len('http://'):])
        if auto_name == label and re.search(r'\.(py|sh|md|json|yaml|yml|cpp|hpp|txt|xml|js|map|cloud|so)$', label, re.I):
            return label
        return match.group()

    body = row['body'].replace('\r\n', '\n')
    fragments = re.split(r'(^```[^\n]*\n[\s\S]*?^```[ \t]*(?=\n|$))', body, flags=re.M)
    for i in range(0, len(fragments), 2):
        part = fragments[i]
        part = re.sub(r'<(?:mention|page) url="([^"]+)">\s*([^<]*?)\s*</(?:mention|page)>', link, part)
        part = part.replace('<table-of-contents />', '')
        part = re.sub(r'<callout [^>]+>\n(.*?)\n</callout>',
                      lambda m: '\n'.join('> ' + line if line else '>' for line in m[1].splitlines()),
                      part, flags=re.S)
        part = re.sub(r'<b>([^\n]+?)</b>', r'**\1**', part)
        part = re.sub(r'<code>([^<]*?)</code>', lambda m: '`' + html.unescape(m[1]) + '`', part)
        part = re.sub(r'\[([^\]\n]+)\]\((http://[^)\n]+)\)', filename, part)
        if row['key'] == 'plan':
            part = re.sub(r'^### (R[0-5])｜', lambda m: '<a id="phase-%s"></a>\n\n### %s｜' %
                          (m[1].lower(), m[1]), part, flags=re.M)
        fragments[i] = part
    body = ''.join(fragments).strip('\n')
    return ('# %s\n\n%s\n>\n'
            '> [Notion 原页](%s%s) · [逐页版本映射](版本映射.json) · [正式计划书](../../note/计划书v9.1/README.md)\n\n%s\n'
            % (row['title'], header, SOURCE, row['page_id'], body)).encode('utf-8')


def work_rows(plan):
    pattern = r'^\| (R[0-5]-\d{2}) ([^|\n]+?) \| ([^|\n]+?) \| (.+?) \| (.+?) \|$'
    rows = re.findall(pattern, plan, re.M)
    expected = ['R%d-%02d' % (phase, n) for phase, count in enumerate(PHASE_COUNTS)
                for n in range(1, count + 1)]
    require([r[0] for r in rows] == expected, '施工计划缺包、重复或原编号/顺序变动')
    return rows


def queue_index(rows):
    lines = ['| 原工作包 | 全部前置条件（原文） |', '| --- | --- |']
    for number, name, deps, _, _ in rows:
        lines.append('| [%s %s](施工计划.md#phase-%s) | %s |'
                     % (number, name, number[:2].lower(), deps))
    return '\n'.join(lines)


def verify(root, snapshot):
    manifest = json.loads((root / MANIFEST).read_text(encoding='utf-8'))
    pages = manifest['pages']
    require(manifest['design_baseline_id'] == BASELINE, 'design_baseline_id 不符')
    require([p['key'] for p in pages] == SERIES, '源名册须为总体、01～13、施工计划')
    for field in ('page_id', 'path'):
        require(len({p[field] for p in pages}) == len(SERIES), field + ' 重复')
    sources = None
    if snapshot is not None:
        items = json.loads(snapshot.read_text(encoding='utf-8'))
        sources = {r['key']: r for r in items}
        require(len(items) == len(sources) == len(SERIES) and set(sources) == set(SERIES), '快照名册错误')
    texts = {}
    for p in pages:
        rel = Path(p['path'])
        require(rel.parent == MANIFEST.parent and rel.suffix == '.md', '设计路径错误 ' + str(rel))
        require(re.fullmatch(r'[0-9a-f]{32}', p['page_id']) and p['url'] == SOURCE + p['page_id'], '页面标识错误')
        path = root / rel
        require(not path.is_symlink() and root.resolve() in path.resolve().parents, '设计路径越界')
        data = path.read_bytes()
        require(digest(data) == p['content_sha256'], 'Git 正文漂移 ' + str(rel))
        if sources is not None:
            row = sources[p['key']]
            require(row['page_id'] == p['page_id'] and row['title'] == p['title'], 'Notion 身份或标题变化 ' + str(rel))
            require(digest(row['body'].encode()) == p['source_sha256'], 'Notion 原文漂移 ' + str(rel))
            require(data == render(row, pages), '全文转换不一致 ' + str(rel))
        body = data.decode('utf-8')
        texts[p['key']] = body
        for target in LINK.findall(body):
            if urlsplit(target).scheme or target.startswith('#'):
                continue
            dest = (path.parent / unquote(target.split('#')[0])).resolve()
            require(dest.is_file() and root.resolve() in dest.parents, '断链 %s → %s' % (rel, target))
    for prefix, size in [('AR', 11), ('X', 14), ('OPN', 9)]:
        ids = re.findall(r'^\| (' + prefix + r'-\d\d)(?= [|/])', texts['13'], re.M)
        require(ids == ['%s-%02d' % (prefix, n) for n in range(1, size + 1)], prefix + ' 名册错误')
    rows = work_rows(texts['plan'])
    queue = (root / QUEUE).read_text(encoding='utf-8')
    indexed_rows = re.findall(r'^\| \[(R[0-5]-\d\d) ', queue, re.M)
    require(indexed_rows == [row[0] for row in rows] and queue_index(rows) in queue,
            '23 号与正式工作包或依赖不一致')
    directory = (root / DESIGN_INDEX).read_text(encoding='utf-8')
    indexed_files = LINK.findall(directory)
    for page in pages:
        require(indexed_files.count(Path(page['path']).name) == 1, '设计索引缺件或重复：' + page['title'])
    readme = root / QUEUE.parent / 'README.md'
    indexed_files = LINK.findall(readme.read_text(encoding='utf-8'))
    for number in range(21, 26):
        files = list(readme.parent.glob('%d_*.md' % number))
        require(len(files) == 1 and indexed_files.count(files[0].name) == 1,
                '计划书导读缺件或重复：%d' % number)
    print('通过：15 页全文与链接 / 32 原包及 AND 前置 / AR 11、X 14、OPN 9'
          + (' / 逐页复算 Notion 原文和 Markdown' if sources is not None else ' / Git 基线摘要'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--notion-snapshot', type=Path,
                        help='15 页 Notion JSON 数组，字段 key、page_id、title、body（不含签发回执块）')
    args = parser.parse_args()
    try:
        verify(args.root.resolve(), args.notion_snapshot)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print('设计核验失败：%s' % exc, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
