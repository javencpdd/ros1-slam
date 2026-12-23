#!/usr/bin/env python3
"""web/serve.py 白名单与穿越负控（WEB-T06 本地部分）。"""
import functools
import http.client
import os
import pathlib
import sys
import threading
import unittest

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE.parent))

import serve  # noqa: E402


class ServeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        handler = functools.partial(serve.Handler, directory=str(ROOT))
        cls.httpd = serve.Server(('127.0.0.1', 0), handler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def status(self, target, method='GET'):
        conn = http.client.HTTPConnection('127.0.0.1', self.port, timeout=5)
        conn.request(method, target)
        resp = conn.getresponse()
        ctype = resp.getheader('Content-Type', '')
        body = resp.read()
        conn.close()
        return resp.status, ctype, body

    def assertStatus(self, target, expected, method='GET'):
        status, _, _ = self.status(target, method)
        self.assertEqual(status, expected, '%s %s -> %d' % (method, target, status))

    def test_positive_surface(self):
        self.assertStatus('/', 302)
        self.assertStatus('/web/', 200)
        self.assertStatus('/web/index.html', 200)
        self.assertStatus('/web/README.md', 200)
        self.assertStatus('/README.md', 200)
        _, ctype, _ = self.status('/web/README.md')
        self.assertIn('charset=utf-8', ctype)

    def test_generated_reports_page(self):
        status, ctype, body = self.status('/web/reports/')
        self.assertEqual(status, 200)
        self.assertIn('text/html', ctype)
        self.assertIn('charset=utf-8', ctype)
        text = body.decode('utf-8')
        self.assertIn('验收报告', text)
        self.assertIn('LOCAL_EXIT', text)
        self.assertIn('NOT_RUN', text)
        self.assertEqual(self.status('/web/reports')[0], 200)
        self.assertEqual(self.status('/web/reports/index.html')[0], 200)
        self.assertEqual(self.status('/web/reports/', 'HEAD')[0], 200)

    def test_note_and_source_404(self):
        self.assertStatus('/note/%E8%BF%9B%E5%BA%A6/README.md', 404)
        self.assertStatus('/navigation/', 404)
        self.assertStatus('/scripts/ops/compile_notes.py', 404)
        self.assertStatus('/.git/config', 404)

    def test_traversal_404(self):
        for target in (
            '/web/../note/%E8%BF%9B%E5%BA%A6/README.md',
            '/web/%2e%2e/note/%E8%BF%9B%E5%BA%A6/README.md',
            '/web/..%2fnote%2f%E8%BF%9B%E5%BA%A6%2fREADME.md',
            '/web/./../README.md',
            '/%2e%2e/%2e%2e/etc/passwd',
            '/web/assets/../../README.md',
            '/web/reports/../index.html',
        ):
            self.assertStatus(target, 404)

    def test_symlink_escape_404(self):
        link_dir = ROOT / 'web' / 'assets' / '.l1_escape_dir'
        link_file = ROOT / 'web' / 'assets' / '.l1_escape_file.md'
        try:
            if link_dir.exists() or link_dir.is_symlink():
                link_dir.unlink()
            if link_file.exists() or link_file.is_symlink():
                link_file.unlink()
            os.symlink(ROOT / 'note', link_dir)
            os.symlink(ROOT / 'README.md', link_file)
            self.assertStatus('/web/assets/.l1_escape_dir/README.md', 404)
            self.assertStatus('/web/assets/.l1_escape_file.md', 404)
        finally:
            for path in (link_dir, link_file):
                if path.is_symlink():
                    path.unlink()

    def test_directory_listing_disabled(self):
        self.assertFalse((ROOT / 'web' / 'assets' / 'index.html').exists())
        self.assertStatus('/web/assets/', 404)
        self.assertStatus('/web/assets', 404)

    def test_head_mirrors_get(self):
        self.assertStatus('/README.md', 200, 'HEAD')
        self.assertStatus('/note/%E8%BF%9B%E5%BA%A6/README.md', 404, 'HEAD')
        self.assertStatus('/web/../note/%E8%BF%9B%E5%BA%A6/README.md', 404, 'HEAD')


if __name__ == '__main__':
    unittest.main(verbosity=2)