#!/usr/bin/env python3
"""离线静态站点构建：白名单收集→sha256 manifest→原子切换。

零外部依赖（纯标准库），不读 ROS/Docker/Gazebo/Console；同一输入重复构建
manifest 逐字节一致。构建失败不触碰既有产物；成功后旧版保留为 <out>.prev
供回滚。--verify 对既有产物做 manifest 全量核对（缺文件/多余文件/hash 不符
均非零退出）。

用法（仓库根）：
    python3 web/build.py                    # 产物到 web/dist
    python3 web/build.py --out /tmp/site
    python3 web/build.py --verify web/dist
"""
import argparse
import fnmatch
import hashlib
import json
import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIG = ROOT / 'web' / 'release_whitelist.json'
DESIGN_CHECK = 'scripts/ops/verify_design_baseline.py'


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for block in iter(lambda: handle.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def load_config(path):
    with open(path, encoding='utf-8') as handle:
        cfg = json.load(handle)
    for key in ('include', 'exclude', 'deny', 'required'):
        cfg.setdefault(key, [])
    for pattern in cfg['include'] + cfg['exclude'] + cfg['deny']:
        pure = pathlib.PurePosixPath(pattern)
        if pure.is_absolute() or '..' in pure.parts:
            raise SystemExit('配置含越界模式: %s' % pattern)
    return cfg


def check_accessibility(html_text, label):
    import html.parser

    class Audit(html.parser.HTMLParser):
        def __init__(self):
            super().__init__()
            self.lang = None
            self.h1 = 0
            self.img_missing_alt = 0
            self.nav_missing_label = 0
            self.empty_links = 0
            self._in_link = False
            self._link_text = ''
            self._link_aria = False
            self._link_img_alt = False

        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if tag == 'html':
                self.lang = (attrs.get('lang') or '').strip() or None
            elif tag == 'h1':
                self.h1 += 1
            elif tag == 'img':
                if 'alt' not in attrs:
                    self.img_missing_alt += 1
                elif self._in_link and (attrs.get('alt') or '').strip():
                    self._link_img_alt = True
            elif tag == 'nav' and not (attrs.get('aria-label') or '').strip():
                self.nav_missing_label += 1
            elif tag == 'a' and attrs.get('href') is not None:
                self._in_link = True
                self._link_text = ''
                self._link_aria = bool((attrs.get('aria-label') or '').strip())

        def handle_data(self, data):
            if self._in_link:
                self._link_text += data

        def handle_endtag(self, tag):
            if tag == 'a' and self._in_link:
                if not self._link_text.strip() and not self._link_aria and not self._link_img_alt:
                    self.empty_links += 1
                self._in_link = False

    audit = Audit()
    audit.feed(html_text)
    problems = []
    if not audit.lang:
        problems.append('html 缺 lang')
    if audit.h1 != 1:
        problems.append('h1 数量 %d != 1' % audit.h1)
    if audit.img_missing_alt:
        problems.append('%d 个 img 缺 alt' % audit.img_missing_alt)
    if audit.nav_missing_label:
        problems.append('%d 个 nav 缺 aria-label' % audit.nav_missing_label)
    if audit.empty_links:
        problems.append('%d 个链接无文本/aria-label' % audit.empty_links)
    if problems:
        raise SystemExit('可访问性校验失败(%s): %s' % (label, '; '.join(problems)))
    return 'ok'


def design_check(root):
    script = pathlib.Path(root) / DESIGN_CHECK
    if not script.is_file():
        raise SystemExit('设计核验脚本缺失（%s），拒绝构建' % DESIGN_CHECK)
    proc = subprocess.run([sys.executable, str(script)], cwd=str(root), text=True,
                          capture_output=True)
    if proc.returncode != 0:
        raise SystemExit('设计基线核验失败，拒绝构建：%s' % (proc.stderr.strip() or proc.stdout.strip()))
    return 'ok'


def match_any(rel, patterns):
    return any(fnmatch.fnmatchcase(rel, pat) for pat in patterns)


def collect(root, cfg):
    chosen = {}
    for pattern in cfg['include']:
        for path in sorted(root.glob(pattern)):
            if path.is_dir():
                continue
            rel = path.relative_to(root).as_posix()
            if match_any(rel, cfg['exclude']) or match_any(rel, cfg['deny']):
                continue
            cur = root
            for part in pathlib.PurePosixPath(rel).parts:
                cur = cur / part
                if cur.is_symlink():
                    raise SystemExit('拒绝符号链接: %s' % rel)
            try:
                path.resolve().relative_to(root.resolve())
            except ValueError:
                raise SystemExit('路径逃逸: %s' % rel)
            if not path.is_file():
                raise SystemExit('非普通文件: %s' % rel)
            chosen[rel] = path
    missing = [req for req in cfg['required'] if req not in chosen]
    if missing:
        raise SystemExit('缺少必需条目: %s' % ', '.join(missing))
    return dict(sorted(chosen.items()))


def git_provenance(root, files):
    try:
        commit = subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD'],
                                         text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        return None, None
    scope = sorted(files) + ['web/build.py', 'web/release_whitelist.json']
    try:
        status = subprocess.check_output(['git', '-C', str(root), 'status', '--porcelain',
                                          '--untracked-files=all', '--'] + scope,
                                         text=True, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.CalledProcessError):
        return commit, None
    return commit, bool(status.strip())


def build(root, cfg, out):
    files = collect(root, cfg)
    check_accessibility((root / 'web/index.html').read_text(encoding='utf-8'), 'web/index.html')
    config_bytes = json.dumps(cfg, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()
    commit, dirty = git_provenance(root, files)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.parent / (out.name + '.tmp')
    if tmp.exists():
        shutil.rmtree(tmp)
    manifest = {'format': 1, 'source_commit': commit, 'source_dirty': dirty,
                'whitelist_sha256': hashlib.sha256(config_bytes).hexdigest(), 'files': []}
    try:
        for rel, src in files.items():
            dest = tmp / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)
            manifest['files'].append({'path': rel, 'size': dest.stat().st_size,
                                      'sha256': sha256_file(dest)})
        manifest['files'].sort(key=lambda item: item['path'])
        manifest['count'] = len(manifest['files'])
        with open(tmp / 'manifest.json', 'w', encoding='utf-8') as handle:
            json.dump(manifest, handle, ensure_ascii=False, sort_keys=True, indent=1)
        verify(tmp)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    prev = out.parent / (out.name + '.prev')
    if prev.exists():
        shutil.rmtree(prev)
    if out.exists():
        out.rename(prev)
    try:
        tmp.rename(out)
    except OSError:
        if prev.exists() and not out.exists():
            prev.rename(out)
        raise
    return manifest


def verify(root):
    root = pathlib.Path(root)
    with open(root / 'manifest.json', encoding='utf-8') as handle:
        manifest = json.load(handle)
    listed = {item['path'] for item in manifest['files']}
    for item in manifest['files']:
        path = root / item['path']
        if not path.is_file():
            raise SystemExit('缺文件: %s' % item['path'])
        if path.stat().st_size != item['size'] or sha256_file(path) != item['sha256']:
            raise SystemExit('hash/size 不符: %s' % item['path'])
    on_disk = {p.relative_to(root).as_posix() for p in root.rglob('*')
               if p.is_file() and p.name != 'manifest.json'}
    extra = on_disk - listed
    if extra:
        raise SystemExit('未登记文件: %s' % ', '.join(sorted(extra)))
    return manifest


def main():
    parser = argparse.ArgumentParser(description='离线静态站点构建（白名单+manifest+原子切换）')
    parser.add_argument('--root', type=pathlib.Path, default=ROOT)
    parser.add_argument('--config', type=pathlib.Path, default=CONFIG)
    parser.add_argument('--out', type=pathlib.Path, default=ROOT / 'web' / 'dist')
    parser.add_argument('--verify', type=pathlib.Path, default=None)
    parser.add_argument('--no-design-check', action='store_true',
                        help='跳过设计基线漂移门禁（仅离线调试；正式构建不得使用）')
    args = parser.parse_args()
    if args.verify:
        manifest = verify(args.verify)
        print(json.dumps({'mode': 'verify', 'dir': str(args.verify),
                          'count': manifest['count'], 'ok': True}, ensure_ascii=False))
        return 0
    if not args.no_design_check:
        design_check(args.root.resolve())
    cfg = load_config(args.config)
    manifest = build(args.root.resolve(), cfg, args.out.resolve())
    print(json.dumps({'mode': 'build', 'out': str(args.out), 'count': manifest['count'],
                      'source_commit': manifest['source_commit'],
                      'source_dirty': manifest['source_dirty'],
                      'whitelist_sha256': manifest['whitelist_sha256']}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())