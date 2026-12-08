#!/usr/bin/env python3
"""test_scan_cancel_trace.py — 旁路记录器单测（不需 ROS）。

覆盖：JSONL 行格式、from_env 开关、以及“判据阈值自接线以来未被记录器改动”的守护。
"""
import ast
import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from scan_cancel_trace import TraceRecorder, from_env

PROBE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'scan_cancel_probe.py')


class TraceRecorderTest(unittest.TestCase):
    def test_jsonl_rows(self):
        fd, path = tempfile.mkstemp(suffix='.jsonl')
        os.close(fd)
        rec = TraceRecorder(path)
        rec.record('/cmd_vel', t_ros=1.5, stamp=1.4, vx=0.1)
        rec.record('/sim/odom_gt', t_ros=1.6, x=1.0, y=2.0)
        rec.record('verdict', data='FAIL')
        rec.close()
        rows = [json.loads(line) for line in io.open(path, encoding='utf-8')]
        os.unlink(path)
        self.assertEqual(3, len(rows))
        self.assertEqual('/cmd_vel', rows[0]['topic'])
        self.assertAlmostEqual(0.1, rows[0]['vx'])
        self.assertAlmostEqual(1.4, rows[0]['stamp'])
        self.assertEqual('FAIL', rows[2]['data'])
        for row in rows:
            self.assertIn('wall', row)

    def test_record_after_close_is_noop(self):
        fd, path = tempfile.mkstemp(suffix='.jsonl')
        os.close(fd)
        rec = TraceRecorder(path)
        rec.record('/cmd_vel', vx=0.1)
        rec.close()
        rec.record('/sim/odom_gt', x=1.0, y=2.0)
        self.assertEqual(1, len(io.open(path, encoding='utf-8').readlines()))
        os.unlink(path)

    def test_from_env_off_by_default(self):
        self.assertIsNone(from_env({}))
        self.assertIsNone(from_env(None))

    def test_from_env_opens_file(self):
        fd, path = tempfile.mkstemp(suffix='.jsonl')
        os.close(fd)
        rec = from_env({'SCAN_CANCEL_TRACE': path})
        self.assertIsNotNone(rec)
        rec.record('/cmd_vel', vx=0.0)
        rec.close()
        self.assertEqual(1, len(io.open(path, encoding='utf-8').readlines()))
        os.unlink(path)


class ProbeThresholdsTest(unittest.TestCase):
    """记录器接入不得改动判据阈值；这里直接从源码 AST 取常量。"""

    def test_thresholds_unchanged(self):
        tree = ast.parse(io.open(PROBE, encoding='utf-8').read())
        consts = {}
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 \
                    and isinstance(node.targets[0], ast.Name):
                try:
                    consts[node.targets[0].id] = ast.literal_eval(node.value)
                except ValueError:
                    pass
        self.assertEqual(0.25, consts['MOVE_MIN'])
        self.assertEqual(5.0, consts['STOP_DEADLINE'])
        self.assertEqual(5.0, consts['STILL_WINDOW'])
        self.assertEqual(0.01, consts['STILL_TOL'])
        self.assertEqual(1e-3, consts['V_EPS'])


if __name__ == '__main__':
    unittest.main()