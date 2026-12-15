#!/usr/bin/env python3
"""E0 tests for replay_jsonl (run inside the ROS container)."""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPLAY = os.path.join(os.path.dirname(HERE), 'replay', 'replay_jsonl.py')


def run_dry(input_path):
    return subprocess.run([sys.executable, REPLAY, '--input', input_path, '--dry-run'],
                          capture_output=True, text=True)


def sample_records():
    rows = [
        {'t_wall': 1.0, 't_mono': 1.0, 'topic': '/nav/local/pose',
         'data': {'frame': 'map', 'stamp': 10.5, 'xyz': [1.0, 2.0, 0.1], 'yaw': 0.3}},
        {'t_wall': 1.1, 't_mono': 1.1, 'topic': '/nav/3d/global/path',
         'data': {'frame': 'map', 'stamp': 10.6, 'n': 2, 'poses': [
             {'xyz': [0, 0, 0], 'yaw': 0.0}, {'xyz': [1, 1, 0], 'yaw': 0.2}]}},
        {'t_wall': 1.2, 't_mono': 1.2, 'topic': '/nav/bt/goal_task',
         'data': {'frame': None, 'stamp': None, 'data': '{"mission":9}'}},
        {'t_wall': 1.3, 't_mono': 1.3, 'topic': '/cmd_vel',
         'data': {'frame': None, 'stamp': None, 'vx': 0.2, 'vy': 0.0, 'vz': 0.0, 'wz': 0.1}},
    ]
    return rows


def test_dry_run_counts_and_stamps():
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, 'raw.jsonl')
        with open(path, 'w', encoding='utf-8') as handle:
            for row in sample_records():
                handle.write(json.dumps(row) + '\n')
            handle.write('not json\n')
        proc = run_dry(path)
        assert proc.returncode == 0, proc.stderr
        payload = json.loads(proc.stdout.strip().splitlines()[-1])
        assert payload['records_total'] == 4
        assert payload['topics']['/nav/local/pose'] == 1
        assert payload['topics']['/cmd_vel'] == 1
        assert payload['stamps'][0] == 10.5


def test_empty_input_fails():
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, 'empty.jsonl')
        open(path, 'w').close()
        proc = run_dry(path)
        assert proc.returncode == 2


def test_gzip_input_supported():
    import gzip
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, 'raw.jsonl.gz')
        with gzip.open(path, 'wt', encoding='utf-8') as handle:
            for row in sample_records():
                handle.write(json.dumps(row) + '\n')
        proc = run_dry(path)
        assert proc.returncode == 0, proc.stderr
        payload = json.loads(proc.stdout.strip().splitlines()[-1])
        assert payload['records_total'] == 4


if __name__ == '__main__':
    try:
        import pytest
    except ImportError:
        tests = [v for k, v in sorted(globals().items()) if k.startswith('test_') and callable(v)]
        for test in tests:
            test()
        print('OK %d tests (direct runner, pytest absent)' % len(tests))
        sys.exit(0)
    sys.exit(pytest.main([__file__, '-q']))