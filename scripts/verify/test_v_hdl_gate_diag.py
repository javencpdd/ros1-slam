#!/usr/bin/env python3
"""test_v_hdl_gate_diag.py — v_hdl_gate_diag 纯函数单测（不需 ROS）。"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from v_hdl_gate_diag import port_free, ramp_ok, sha256_file, summarize


class HelperTest(unittest.TestCase):
    def test_summarize_counts_and_hz(self):
        times = [0.0, 0.1, 0.2, 0.3, 0.4]
        out = summarize(times, [0.1, 0.11, 0.12, 0.13, 0.14])
        self.assertEqual(5, out['count'])
        self.assertAlmostEqual(10.0, out['hz'], places=1)
        self.assertAlmostEqual(0.1, out['vmin'])
        self.assertAlmostEqual(0.14, out['vmax'])

    def test_summarize_empty(self):
        self.assertEqual({'count': 0}, summarize([]))

    def test_ramp_ok_bounds_and_order(self):
        self.assertTrue(ramp_ok([0.1, 0.2, 0.3], 0.0, 1.0))
        self.assertFalse(ramp_ok([0.1, 0.2, 0.3], 0.15, 1.0))   # 越下界
        self.assertFalse(ramp_ok([0.1, 0.3, 0.2], 0.0, 1.0))    # 非递增
        self.assertFalse(ramp_ok([0.1], 0.0, 1.0))              # 单点不算

    def test_sha256_file(self):
        fd, path = tempfile.mkstemp()
        os.write(fd, b'abc')
        os.close(fd)
        self.assertEqual(
            'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad',
            sha256_file(path))
        os.unlink(path)

    def test_port_free_detects_listener(self):
        import socket
        s = socket.socket()
        s.bind(('127.0.0.1', 0))
        s.listen(1)
        port = s.getsockname()[1]
        self.assertFalse(port_free(port))
        s.close()
        self.assertTrue(port_free(port))


if __name__ == '__main__':
    unittest.main()
