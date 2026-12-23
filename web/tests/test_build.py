#!/usr/bin/env python3
"""web/build.py 白名单/确定性/篡改/原子性/离线服务测试（WEB-T01/06/07/09 本地部分）。"""
import functools
import http.client
import json
import os
import pathlib
import sys
import tempfile
import threading
import unittest

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE.parent))

import build  # noqa: E402
import serve  # noqa: E402

MANIFEST = 'manifest.json'


class BuildTests(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix='r405b_'))
        self.out = self.tmp / 'dist'
        self.cfg = build.load_config(build.CONFIG)

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_build_and_manifest(self):
        manifest = build.build(ROOT, self.cfg, self.out)
        files = {item['path']: item for item in manifest['files']}
        self.assertIn('web/index.html', files)
        self.assertIn('README.md', files)
        self.assertEqual(manifest['count'], len(files))
        self.assertEqual(build.verify(self.out)['count'], manifest['count'])
        self.assertTrue(files['web/index.html']['sha256'])

    def test_deterministic(self):
        build.build(ROOT, self.cfg, self.out)
        first = (self.out / MANIFEST).read_bytes()
        build.build(ROOT, self.cfg, self.out)
        second = (self.out / MANIFEST).read_bytes()
        self.assertEqual(first, second)
        self.assertTrue((self.tmp / 'dist.prev' / MANIFEST).is_file())

    def test_bad_required_keeps_old_out(self):
        self.out.mkdir()
        sentinel = self.out / 'sentinel.txt'
        sentinel.write_text('keep')
        cfg = dict(self.cfg)
        cfg['required'] = ['nope.md']
        with self.assertRaises(SystemExit):
            build.build(ROOT, cfg, self.out)
        self.assertEqual(sentinel.read_text(), 'keep')
        self.assertFalse((self.out / MANIFEST).exists())

    def test_tamper_detected(self):
        build.build(ROOT, self.cfg, self.out)
        target = self.out / 'web' / 'README.md'
        target.write_bytes(target.read_bytes() + b'\ntamper\n')
        with self.assertRaises(SystemExit):
            build.verify(self.out)

    def test_symlink_rejected(self):
        link = ROOT / 'web' / 'assets' / 'l1_build_link'
        try:
            if link.is_symlink():
                link.unlink()
            os.symlink(ROOT / 'README.md', link)
            with self.assertRaises(SystemExit):
                build.build(ROOT, self.cfg, self.out)
            self.assertFalse(self.out.exists())
        finally:
            if link.is_symlink():
                link.unlink()

    def test_deny_skipped(self):
        denied = ROOT / 'web' / 'assets' / '.env'
        try:
            denied.write_text('SECRET=1\n')
            manifest = build.build(ROOT, self.cfg, self.out)
            paths = {item['path'] for item in manifest['files']}
            self.assertNotIn('web/assets/.env', paths)
            self.assertFalse((self.out / 'web/assets/.env').exists())
        finally:
            if denied.exists():
                denied.unlink()

    def test_config_escape_rejected(self):
        bad = self.tmp / 'bad.json'
        bad.write_text(json.dumps({'include': ['../etc/passwd'], 'required': []}))
        with self.assertRaises(SystemExit):
            build.load_config(bad)

    def test_reports_page_generated(self):
        manifest = build.build(ROOT, self.cfg, self.out)
        page = self.out / 'web' / 'reports' / 'index.html'
        text = page.read_text(encoding='utf-8')
        self.assertIn('NOT_RUN', text)
        self.assertIn('LOCAL_EXIT', text)
        self.assertIn('not_run', text)
        paths = {item['path'] for item in manifest['files']}
        self.assertIn('web/reports/index.html', paths)

    def test_report_forged_formal_rejected(self):
        ref = self.tmp / 'ref.md'
        ref.write_text('no commit here')
        bad = self.tmp / 'reports.json'
        bad.write_text(json.dumps({'schema': 1, 'reports': [{
            'id': 'X', 'title': 'x', 'scope': 'formal', 'status': 'PASS',
            'commit': '1234567', 'l1_ref': str(ref), 'summary': 's',
            'pass_items': [], 'not_run': [], 'denominators': {}}]}))
        with self.assertRaises(SystemExit):
            build.build(ROOT, self.cfg, self.out, reports_path=bad)
        self.assertFalse(self.out.exists())

    def test_report_local_missing_not_run_rejected(self):
        ref = self.tmp / 'ref.md'
        ref.write_text('commit 1234567')
        bad = self.tmp / 'reports.json'
        bad.write_text(json.dumps({'schema': 1, 'reports': [{
            'id': 'Y', 'title': 'y', 'scope': 'local', 'status': 'LOCAL_EXIT',
            'commit': '1234567', 'l1_ref': str(ref), 'summary': 's',
            'pass_items': [], 'not_run': [], 'denominators': {}}]}))
        with self.assertRaises(SystemExit):
            build.build(ROOT, self.cfg, self.out, reports_path=bad)

    def test_design_gate_failure_blocks(self):
        fake = self.tmp / 'fakeroot'
        script = fake / 'scripts' / 'ops' / 'verify_design_baseline.py'
        script.parent.mkdir(parents=True)
        script.write_text('import sys\nsys.exit(3)\n')
        with self.assertRaises(SystemExit):
            build.design_check(fake)
        empty = self.tmp / 'emptyroot'
        empty.mkdir()
        with self.assertRaises(SystemExit):
            build.design_check(empty)
        self.assertEqual(build.design_check(ROOT), 'ok')

    def test_index_progress_sync(self):
        text = (ROOT / 'web' / 'index.html').read_text(encoding='utf-8')
        for snippet in ('2026-12-23', 'T-20261223-06～09', 'mapping_mux',
                        'sim_mapping_auto', '/api/teleop/*', '停止按钮',
                        'E_LOCAL_NO_ROUTE', 'upper_detour'):
            self.assertIn(snippet, text)
        self.assertNotIn('--case blocked', text)
        self.assertNotIn('四用例', text)

    def test_serve_built_dist(self):
        build.build(ROOT, self.cfg, self.out)
        handler = functools.partial(serve.Handler, directory=str(self.out))
        httpd = serve.Server(('127.0.0.1', 0), handler)
        port = httpd.server_address[1]
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        try:
            def status(target):
                conn = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
                conn.request('GET', target)
                code = conn.getresponse().status
                conn.close()
                return code
            self.assertEqual(status('/web/'), 200)
            self.assertEqual(status('/web/index.html'), 200)
            self.assertEqual(status('/note/%E8%BF%9B%E5%BA%A6/README.md'), 404)
            self.assertEqual(status('/manifest.json'), 404)
        finally:
            httpd.shutdown()
            httpd.server_close()


class A11yTests(unittest.TestCase):
    def test_index_and_reports_pass(self):
        import build
        self.assertEqual(build.check_accessibility(
            (ROOT / 'web/index.html').read_text(encoding='utf-8'), 'index'), 'ok')
        data = build.load_reports(ROOT)
        self.assertEqual(build.check_accessibility(build.render_reports(data), 'reports'), 'ok')

    def test_negative_missing_lang_alt_nav(self):
        import build
        bad = '<html><body><nav><a href="x"></a></nav><img src="a.png"><h1>t</h1></body></html>'
        with self.assertRaises(SystemExit):
            build.check_accessibility(bad, 'bad')

if __name__ == '__main__':
    unittest.main(verbosity=2)
