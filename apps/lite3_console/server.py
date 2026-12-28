#!/usr/bin/env python3
"""Local-only Lite3 patrol editor. Explicit field import and offline drafts."""
import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import secrets
import sys
import threading

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from targets.lite3.paths import DATA
from targets.lite3.maps.site import check
from targets.lite3.maps.import_site import read_site_archive
from targets.lite3.operations.patrol import (PATROL, Survey, list_drafts, open_pair,
                                             save_draft, write_new)


def server(survey, drafts, port, read_only=False):
    token = secrets.token_urlsafe()
    lock = threading.Lock()
    page = (HERE / 'ui/index.html').read_bytes()

    class Editor(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(10)

        def send(self, status, data):
            html = isinstance(data, bytes)
            body = data if html else json.dumps(data, allow_nan=False).encode()
            self.send_response(status)
            self.send_header('Content-Type', ('text/html' if html else 'application/json') +
                             '; charset=utf-8')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Content-Security-Policy', "default-src 'none'; connect-src 'self'; "
                             "script-src 'unsafe-inline'; style-src 'unsafe-inline'; frame-ancestors 'none'")
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def local(self):
            host = self.headers.get('Host', '')
            origin = self.headers.get('Origin', 'http://' + host)
            return host.split(':')[0] in ('127.0.0.1', 'localhost') and origin == 'http://' + host

        def do_GET(self):
            if not self.local():
                return self.send(403, {})
            if self.path == '/':
                return self.send(200, page)
            if self.path == '/site':
                return self.send(200, dict(site=survey.site, digest=survey.digest, quality=survey.quality,
                                           schema=PATROL, read_only=read_only, height=survey.params['robot_height_m'], token=token))
            if self.path == '/drafts':
                return self.send(200, list_drafts(survey, drafts))
            self.send(404, {})

        def do_POST(self):
            if self.path not in ('/preview', '/drafts'):
                return self.send(404, {})
            if not self.local() or self.headers.get('X-Lite3-Editor') != token:
                return self.send(403, {})
            if read_only and self.path == '/drafts':
                return self.send(403, dict(error='历史现场图只读，请加载成对地图'))
            if not lock.acquire(blocking=False):
                return self.send(409, dict(error='正在规划，请稍后再试'))
            try:
                size = int(self.headers.get('Content-Length', 0))
                check(0 < size <= 16384, '无效的任务长度')
                task = json.loads(self.rfile.read(size))
                result = (save_draft(survey, drafts, task) if self.path == '/drafts'
                          else survey.preview(task))
                self.send(200, result)
            except (ValueError, OverflowError, TypeError, KeyError, RecursionError) as error:
                self.send(400, dict(error=str(error)))
            except OSError:
                self.send(500, dict(error='读写失败，请检查现场图与草稿目录'))
            finally:
                lock.release()

    return ThreadingHTTPServer(('127.0.0.1', port), Editor)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--store', type=Path, default=DATA)
    actions = parser.add_subparsers(dest='action', required=True)
    imp = actions.add_parser('import-site', help='从本机实采档案生成独立现场图')
    imp.add_argument('directory', type=Path)
    imp.add_argument('map_id')
    imp.add_argument('version', type=int)
    imp.add_argument('--name', required=True)
    run = actions.add_parser('serve', help='只读查看旧版现场图与草稿，可预览路径')
    run.add_argument('site', help='现场图文件名（不含 .site.json）')
    run.add_argument('--port', type=int, default=8791)
    pair = actions.add_parser('serve-pair', help='校验定位先验与导航草图，打开只读地图及巡航编辑台')
    pair.add_argument('site_id')
    pair.add_argument('version', type=int)
    pair.add_argument('--port', type=int, default=8791)
    args = parser.parse_args()
    args.store = args.store.absolute()
    check(args.store.resolve() == args.store, '请使用独立现场数据目录')
    sites = args.store / 'sites'
    check(not sites.is_symlink(), '请使用独立的现场图目录')
    if args.action == 'import-site':
        value = read_site_archive(args.directory, args.map_id, args.version, args.name)
        path = sites / ('%s_v%d.site.json' % (args.map_id, args.version))
        write_new(path, value)
        print(path)
        return
    if args.action == 'serve-pair':
        survey = open_pair(args.store, args.site_id, args.version)
    else:
        check(Path(args.site).name == args.site, '请提供现场图名称')
        path = sites / (args.site + '.site.json')
        check(not path.is_symlink(), '请使用独立的现场图文件')
        survey = Survey(path)
    with server(survey, args.store / 'patrols', args.port, read_only=args.action == 'serve') as http:
        print('Lite3 巡航规划 · http://127.0.0.1:%d/' % http.server_port, flush=True)
        http.serve_forever()


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as error:
        sys.exit('无法打开现场图 · %s' % error)
    except KeyboardInterrupt:
        pass
