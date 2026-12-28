"""Developer-only tests. Synthetic geometry is never bundled for the robot."""
import hashlib
from http.client import HTTPConnection
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import field
import serve
from support_map import build_support_map


def point(x, y=0):
    return dict(layer='floor', cell=[x, y], yaw_deg=0, dwell_s=0)


class FieldTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        base = self.root / 'data/maps/real_lab'
        base.mkdir(parents=True)
        self.archive = base
        mapping = build_support_map('lab', .25, [-2, -2, 0], [
            dict(surface_id='floor', z_reference=0., data_uri='elevation://floor',
                 footprint=dict(min_x=-2, min_y=-2, max_x=2, max_y=2),
                 cells={(x, y) for x in range(-8, 8) for y in range(-8, 8) if (x, y) != (1, 4)})],
            [], dict(uri='pcd://lab.pcd', sha256='0'*64),
            obstacles=[dict(obstacle_id='crate', min=[1., .7, .1], max=[1.5, 1., .5])])
        path = base / 'scan.json'
        path.write_text(json.dumps(mapping))
        self.entry = dict(map_id='lab', version=1, path=str(path.relative_to(self.root)),
                          sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        self.register()
        self.site = self.read()
        self.path = self.root / 'lab.site.json'
        serve.write_new(self.path, self.site)
        self.survey = field.Survey(self.path)
        self.task = dict(schema=field.PATROL, name='测试', site_sha256=self.survey.digest,
                         start=point(-4), stops=[point(-1), dict(point(4), dwell_s=3)], laps=2)

    def read(self):
        return field.read_site_archive(self.archive, 'lab', 1, 'lab', root=self.root)

    def register(self):
        (self.archive / 'registry.json').write_text(json.dumps(
            dict(schema='map_registry/v1', maps=[self.entry])))

    def test_loop_checks_last_to_first(self):
        result = self.survey.preview(self.task)
        self.assertEqual((result['visits'], result['dwell_s']), (4, 6))
        self.assertEqual(len(result['paths']), 3)
        self.task['stops'].append(point(-1))
        with self.assertRaisesRegex(ValueError, '过近'):
            self.survey.preview(self.task)

    def test_reject_wrong_site_invalid_fields_and_overflow(self):
        for change in (dict(schema='navigation_task/v1'), dict(site_sha256='0'*64),
                       dict(world='open.world'), dict(laps=True), dict(laps=9),
                       dict(stops=[point(0)]), dict(start=dict(point(-4), yaw_deg=float('nan')))):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.survey.preview(dict(self.task, **change))
        self.path.write_text('{}')
        with self.assertRaisesRegex(ValueError, '地图已更新'):
            self.survey.preview(self.task)

    def test_reject_unknown_obstacle_and_outside(self):
        for stop in (point(1, 4), point(4, 3), point(24)):
            with self.subTest(stop=stop), self.assertRaisesRegex(ValueError, '第 2 段'):
                self.survey.preview(dict(self.task, stops=[point(0), stop]))

    def test_reject_foreign_sources(self):
        with self.assertRaises(ValueError):
            field.read_site_archive(self.root/'data/maps', 'lab', 1, 'test', root=self.root)
        self.entry.update(world='open.world')
        self.register()
        with self.assertRaises(ValueError):
            self.read()
        with self.assertRaises(ValueError):
            field.planner_map(dict(self.site, schema='map_registry/v1'))

    def test_historical_http_rejects_drafts(self):
        drafts = self.root / 'drafts'
        with serve.server(self.survey, drafts, 0, read_only=True) as http:
            thread = threading.Thread(target=http.serve_forever, daemon=True)
            thread.start()
            conn = HTTPConnection(*http.server_address, timeout=4)
            try:
                conn.request('GET', '/site')
                site = json.loads(conn.getresponse().read())
                self.assertTrue(site['read_only'])
                conn.request('POST', '/drafts', json.dumps(self.task), {'X-Lite3-Editor': site['token']})
                self.assertEqual(conn.getresponse().status, 403)
                self.assertFalse(drafts.exists())
            finally:
                conn.close()
                http.shutdown()
                thread.join()

    def test_editor_http_only_writes_new_drafts(self):
        drafts = self.root / 'drafts'
        http = serve.server(self.survey, drafts, 0)
        self.addCleanup(http.server_close)
        self.assertEqual(http.server_address[0], '127.0.0.1')
        thread = threading.Thread(target=http.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(http.shutdown)

        def request(path, value=None, **headers):
            conn = HTTPConnection(*http.server_address, timeout=4)
            try:
                conn.request('GET' if value is None else 'POST', path,
                             None if value is None else json.dumps(value), headers)
                res = conn.getresponse()
                return res.status, json.loads(res.read())
            finally:
                conn.close()

        headers = {'X-Lite3-Editor': request('/site')[1]['token']}
        self.assertEqual(request('/site', Host='other.invalid')[0], 403)
        self.assertEqual(request('/drafts', self.task)[0], 403)
        self.assertEqual(request('/drafts', self.task, Origin='https://other.invalid', **headers)[0], 403)
        self.assertEqual(request('/run', self.task, **headers)[0], 404)
        self.assertEqual(request('/preview', self.task, **headers)[0], 200)
        self.assertEqual(request('/drafts', dict(self.task, laps=0), **headers)[0], 400)
        self.assertFalse(drafts.exists())
        for _ in range(2):
            self.assertEqual(request('/drafts', self.task, **headers)[0], 200)
        corrupt = dict(self.task)
        del corrupt['stops']
        serve.write_new(drafts / 'corrupt.patrol.json', corrupt)
        serve.write_new(drafts / 'other.patrol.json', dict(self.task, site_sha256='0'*64))
        self.assertEqual(request('/drafts')[1], [self.task, self.task])


if __name__ == '__main__':
    unittest.main()
