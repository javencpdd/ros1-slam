#!/usr/bin/env python3
"""静态站点服务器：根目录＝仓库根，仅放行文档面。

直接 `python3 -m http.server` 也能起，但 Markdown 会被当 Latin-1 显示成乱码；
本脚本做三件事：根指到仓库根、文本补 charset、只允许文档面路径（web/、docker/、
tooling/、README.md，以及 ws/src 与 subprojects/simulation/ws/src 下的 .md）。
note/、代码、数据、任务台一律 404。

拒绝 `..`/编码穿越与路径链上的任何符号链接；目录无 index.html 不列目录。

任务台不在本服务：console UI 由 subprojects/console/console/agent.py 在 :8780 独立提供。

用法（仓库根目录）：
    python3 web/serve.py            # http://127.0.0.1:8000/web/
    python3 web/serve.py --root web/dist   # 只服务 build.py 产物
    python3 web/serve.py --port 8080 --bind 0.0.0.0
"""
import argparse
import functools
import http.server
import pathlib
import socketserver
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parent.parent
TEXT_SUFFIX = {'.md', '.txt', '.html', '.css', '.js', '.json', '.yaml', '.yml', '.xml', '.pgm', '.log'}
ALLOW_PREFIXES = ('web/', 'docker/', 'tooling/')
ALLOW_FILES = ('README.md',)
DOC_ROOTS = ('subprojects/simulation/ws/src/',)


def resolve_rel(path, root=ROOT):
    """把请求路径规约为根相对路径；拒绝 ..、绝对路径与任意符号链接分量。"""
    rel = urllib.parse.unquote(path.split('?')[0]).lstrip('/')
    if not rel:
        return None
    pure = pathlib.PurePosixPath(rel)
    if pure.is_absolute() or any(part in ('', '.', '..') for part in pure.parts):
        return None
    try:
        root = pathlib.Path(root).resolve()
        cur = root
        for part in pure.parts:
            cur = cur / part
            if cur.is_symlink():
                return None
        target = cur.resolve()
        target.relative_to(root)
    except (ValueError, OSError):
        return None
    return rel


def allowed(path, root=ROOT):
    """Docs-only surface: web/, docker/, tooling/, README.md, ws/src/**/*.md,
    subprojects/simulation/ws/src/**/*.md（2026-11-14 仿真分仓后的文档面）。"""
    rel = resolve_rel(path, root)
    if rel is None:
        return None
    if rel in ALLOW_FILES:
        return rel
    if rel.endswith('.md') and (rel.startswith('ws/src/') or rel.startswith(DOC_ROOTS)):
        return rel
    if any(rel.startswith(prefix) for prefix in ALLOW_PREFIXES):
        return rel
    return None


class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        '.md': 'text/markdown; charset=utf-8',
        '.txt': 'text/plain; charset=utf-8',
        '.html': 'text/html; charset=utf-8',
        '.css': 'text/css; charset=utf-8',
        '.js': 'application/javascript; charset=utf-8',
        '.json': 'application/json; charset=utf-8',
        '.yaml': 'text/yaml; charset=utf-8',
        '.yml': 'text/yaml; charset=utf-8',
        '.xml': 'application/xml; charset=utf-8',
    }

    def end_headers(self):
        if self.path.lower().split('?')[0].endswith(tuple(TEXT_SUFFIX)):
            self.send_header('Cache-Control', 'no-cache')
        super().end_headers()

    def _redirect_root(self):
        if self.path in ('', '/', '/index.html'):
            self.send_response(302)
            self.send_header('Location', '/web/')
            self.end_headers()
            return True
        return False

    def _gate(self):
        root = pathlib.Path(self.directory).resolve()
        rel = allowed(self.path, root)
        if rel is None:
            self.send_error(404)
            return None
        target = root / rel
        if target.is_dir():
            if not (target / 'index.html').is_file():
                self.send_error(404)
                return None
            return rel + '/'
        if not target.is_file():
            self.send_error(404)
            return None
        return rel

    def do_GET(self):
        if self._redirect_root():
            return
        if self._gate() is None:
            return
        super().do_GET()

    def do_HEAD(self):
        if self._redirect_root():
            return
        if self._gate() is None:
            return
        super().do_HEAD()


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main():
    parser = argparse.ArgumentParser(description='ros1-slam 静态站点服务器（文档面）')
    parser.add_argument('--port', type=int, default=8000)
    parser.add_argument('--bind', default='127.0.0.1')
    parser.add_argument('--root', default=str(ROOT),
                        help='站点根目录（默认仓库根；--root web/dist 只服务构建产物）')
    args = parser.parse_args()
    root = pathlib.Path(args.root).resolve()
    handler = functools.partial(Handler, directory=str(root))
    with Server((args.bind, args.port), handler) as httpd:
        print('serving %s (docs-only surface)' % root)
        print('open    http://%s:%d/web/' % (args.bind, args.port))
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()