"""Offline export controls for bounded Gazebo recordings and A4 snapshots."""
import json
from pathlib import Path
import tempfile
import unittest

from report import render


class ReportTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.source = Path(directory.name)/'events.jsonl'
        self.first = dict(domain='gazebo', task_session='test', seq=1,
                          tree_sha256='a'*64, nodes=[dict(id=1)], time_ms=5, expires_ms=10)

    def export(self, *rows):
        self.source.write_text('\n'.join(map(json.dumps, rows)))
        return render(self.source)

    def test_bounded_native_stream(self):
        start = dict(self.first, bt_seq=5)
        last = dict(start, seq=2, bt_seq=5, terminal=True)
        self.assertIn('巡航回放', self.export(start, last))
        for rows in ((start,), (start, dict(last, tree_sha256='b'*64)),
                     (start, dict(last, task_session='other')), (dict(start, terminal=True), last),
                     (start, dict(last, seq=3)), (self.first, last)):
            with self.assertRaises(ValueError):
                self.export(*rows)

    def test_service_snapshots_still_export_without_bt_terminal(self):
        for domain in ('lite3', 'gazebo'):
            self.assertIn('巡航回放', self.export(dict(self.first, domain=domain)))
