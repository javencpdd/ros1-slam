"""Run in the x86 Noetic build environment, with fresh A4_OUTPUT and installed A4_PREFIX."""
from contextlib import closing
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest

from fixture import message, open_session, prepare
from nav_observation.projector import Projector, replay
from nav_platform.orchestration.endpoint import call, serve


class Services(unittest.TestCase):
    def open(self, *args, **kwargs):
        s = open_session(*args, **kwargs)
        self.addCleanup(s.close)
        print(self.id(), s.target.domain, s.record.path, flush=True)
        return s

    def start(self, **kwargs):
        s = self.open(**kwargs)
        start = prepare(s)
        s.request(start)
        self.assertEqual(len(s.port.commands), 1)
        return s, start

    def feedback(self, s, kind, **kwargs):
        s.port.feedback(kind, **kwargs)
        s.poll()

    def test_two_domains(self):
        projections = []
        for domain in ('gazebo', 'lite3'):
            with self.subTest(domain=domain):
                s, start = self.start(domain=domain)
                port = s.port
                first = port.commands[0]['identity']
                self.feedback(s, 'blocked')
                self.assertEqual(s.state['safety'], 'stop_pending')
                self.assertEqual(len(port.commands), 1)
                self.feedback(s, 'stopped')
                self.assertEqual(s.state['attempt'], 2)
                self.assertEqual(len(port.commands), 2)
                self.feedback(s, 'blocked', identity=first)
                self.assertEqual(s.state['stage'], 'executing')
                for i in range(4):
                    self.assertEqual(s.state['goal_index'], i+1)
                    self.assertEqual(s.state['lap'], 1+i//2)
                    self.assertEqual(s.state['tracking'], 'waiting')
                    self.feedback(s, 'tracking')
                    self.assertEqual(s.state['tracking'], 'active')
                    self.feedback(s, 'arrived')
                    self.assertEqual(s.state['stage'], 'executing')
                    # Isolated transport follows the SCAN reference. Gazebo tests the real spline.
                    self.assertNotIn('trajectory', port.commands[-1])
                    for p in port.commands[-1]['reference'][1:]:
                        port.pose = list(p[:3])+[0.]
                        port.now += 5
                        s.poll()
                    self.feedback(s, 'arrived')
                    self.assertEqual(s.state['stage'], 'stopping')
                    self.feedback(s, 'stopped', identity=port.stops[0])
                    self.feedback(s, 'stopped', velocity=[.1, 0, 0])
                    self.feedback(s, 'stopped', cancel_ack=False)
                    self.assertEqual(s.state['safety'], 'stop_pending')
                    self.feedback(s, 'stopped')
                    self.assertEqual(s.state['stage'], 'dwell')
                    for ms in (500, 499):
                        port.now += ms
                        s.poll()
                        self.assertEqual(len(port.commands), i+2)
                    port.now += 1
                    s.poll()
                self.assertEqual(s.state['stage'], 'completed')
                self.assertEqual(s.request(start)['snapshot']['stage'], 'completed')
                self.assertEqual((len(port.commands), len(port.stops)), (5, 5))
                run = s.record.path
                events = list(map(json.loads, (run/'events.jsonl').read_text().splitlines()))
                self.assertEqual(len((run/'route.jsonl').read_text().splitlines()), 5)
                self.assertEqual(len(json.loads((run/'stop.json').read_text())['receipts']), 5)
                self.assertEqual([e['seq'] for e in events], list(range(1, len(events)+1)))
                frames = list(replay(events))
                self.assertEqual(frames[-1], json.loads((run/'result.json').read_text()))
                self.assertEqual(frames[-1], s.read('snapshot'))
                self.assertTrue(any(f['global'] == 'planning' and f['local'] == 'idle' for f in frames))
                self.assertTrue(any(f['global'] == 'ready' and f['local'] == 'following' for f in frames))
                self.assertTrue(any(f['global'] == 'replanning' for f in frames))
                self.assertTrue(any('node' in f and f['node']['after'] == 'SUCCESS' for f in frames))
                nodes = [n for n in frames[0]['nodes'] if n['name'] == 'stop']
                self.assertEqual(len({n['id'] for n in nodes}), 2)
                self.assertEqual(len({n['parent'] for n in nodes}), 2)
                projections.append([(f['stage'], f['global'], f['local'], f['tracking'], f['safety'],
                                     f.get('node'), f['goal_index'], f['path_version'])
                                    for f in frames if f['reason'] != 'heartbeat'])
        self.assertEqual(len(projections), 2)
        self.assertEqual(*projections)

    def test_cancel_and_idempotency(self):
        s, start = self.start()
        s.request(start)
        for bad in (dict(start, session='old'), dict(start, domain='lite3'),
                    dict(start, body={}), dict(start, key='second'),
                    message(s, 'maps.activate', dict(map=s.ref))):
            with self.assertRaises(ValueError):
                s.request(bad)
        self.feedback(s, 'tracking')
        cancel = message(s, 'patrol.cancel', start['body'])
        s.request(cancel)
        s.request(cancel)
        s.request(dict(cancel, key='cancel-again'))
        self.assertTrue(s.state['cancel_latched'])
        self.feedback(s, 'arrived')
        self.assertFalse(s.state['cancel_ack'])
        self.feedback(s, 'stopped')
        self.assertTrue(s.state['cancel_ack'])
        self.assertEqual(s.request(start)['snapshot']['stage'], 'cancelled')
        self.assertEqual(len(s.port.commands), 1)
        self.assertEqual(len(s.port.stops), 1)
        s.close()
        fresh = self.open()
        with self.assertRaises(ValueError):
            fresh.request(start)
        self.assertFalse(fresh.port.commands)

    def test_time_and_input_faults(self):
        for fault in ('reverse', 'freeze', 'break', 'lost', 'permit', 'lease'):
            lease = 900 if fault == 'lease' else 300000
            with self.subTest(fault=fault), closing(self.start(lease_ms=lease)[0]) as s:
                p = s.port
                if fault == 'reverse':
                    p.jump = -5
                elif fault == 'freeze':
                    p.jump = -1000
                    p.now += 1000
                elif fault == 'break':
                    p.online = False
                    p.now += 1000
                elif fault == 'lost':
                    p.healthy = False
                elif fault == 'permit':
                    p.allowed = False
                else:
                    p.now += 901
                s.poll()
                self.assertTrue(s.state['cancel_latched'])
                self.feedback(s, 'stopped')
                self.assertEqual(s.state['stage'], 'aborted')
                self.assertEqual(len(p.commands), 1)

    def test_unconfirmed(self):
        s, start = self.start()
        s.request(message(s, 'patrol.cancel', start['body']))
        s.port.now += 2000
        s.poll()
        self.feedback(s, 'stopped')
        self.assertEqual(s.state['stage'], 'stop_unconfirmed')
        self.assertFalse(s.state['cancel_ack'])
        self.assertEqual(len(s.port.commands), 1)

    def test_admission(self):
        s = self.open()
        with self.assertRaises(BlockingIOError):
            self.open()
        start = prepare(s)
        for bad in (dict(start['body'], revision=2), dict(start['body'], map_sha256='stale'),
                    dict(start['body'], preview_sha256='stale')):
            with self.assertRaises(ValueError):
                s.request(message(s, 'patrol.start', bad))
        s.port.allowed = False
        with self.assertRaises(ValueError):
            s.request(start)
        s.port.allowed = True
        s.port.pose[0] += 1
        s.port.now += 1
        with self.assertRaises(ValueError):
            s.request(dict(start, key='displaced'))
        with self.assertRaises(ValueError):
            s.request(message(s, 'draft.save', dict(schema='lite3.patrol/v1')))
        self.assertFalse(s.port.commands)

    def test_interrupt_at_dwell_boundary(self):
        s, _ = self.start()
        s.port.pose = s.port.commands[-1]['goal']['pose']
        self.feedback(s, 'arrived')
        self.feedback(s, 'stopped')
        s.port.now += 999
        s.poll()
        s.port.online = False
        s.port.now += 1
        s.poll()
        self.assertEqual(s.state['stage'], 'dwell')
        s.port.now += 1000
        s.poll()
        self.feedback(s, 'stopped')
        self.assertEqual(s.state['stage'], 'aborted')
        self.assertEqual(len(s.port.commands), 1)

    def test_cancel_preempts_replan(self):
        s, start = self.start()
        self.feedback(s, 'blocked')
        old = s.port.stops[-1]
        s.request(message(s, 'patrol.cancel', start['body']))
        self.feedback(s, 'stopped', identity=old)
        self.assertFalse(s.state['cancel_ack'])
        self.feedback(s, 'stopped')
        self.assertEqual(s.state['stage'], 'cancelled')
        self.assertEqual(len(s.port.commands), 1)

    def test_replan_requires_new_measurement_after_brake(self):
        for fault in ('break', 'freeze'):
            with self.subTest(fault=fault), closing(self.start()[0]) as s:
                p = s.port
                self.feedback(s, 'blocked')
                self.assertEqual(s.visits.last_sample, s.visits.stop_at)
                if fault == 'break':
                    p.online = False
                else:
                    p.jump = -10  # same source timestamp on the ack poll
                self.feedback(s, 'stopped')
                self.assertEqual(s.state['safety'], 'stopped')
                self.assertEqual(len(p.commands), 1)
                self.assertEqual(s.state['attempt'], 1)
                p.now += 990
                s.poll()
                self.assertTrue(s.state['cancel_latched'])
                self.feedback(s, 'stopped')
                self.assertEqual(s.state['stage'], 'aborted')
                self.assertEqual(s.state['stop_reason'], 'input_expired')
                self.assertEqual(len(p.commands), 1)

    def test_replan_waits_for_measurement_when_stop_ack_is_early(self):
        s, _ = self.start()
        p = s.port
        self.feedback(s, 'blocked')
        p.online = False
        self.feedback(s, 'stopped')
        self.assertEqual(len(p.commands), 1)
        p.online = True
        p.now += 1
        s.poll()
        self.assertEqual(len(p.commands), 2)
        self.assertEqual(s.state['attempt'], 2)
        self.feedback(s, 'blocked')
        self.feedback(s, 'stopped')
        self.assertEqual(s.state['stage'], 'aborted')
        self.assertEqual(s.state['stop_reason'], 'retry_exhausted')

    def test_projection(self):
        s, _ = self.start()
        p = Projector()
        self.assertEqual(p.snapshot(0)['observation'], 'unconnected')
        events = s.read('events')
        p.apply(events[0])
        with self.assertRaises(ValueError):
            p.apply(events[2])
        self.assertEqual(p.snapshot(10000)['observation'], 'conflict')
        s.port.now += 500
        s.poll()
        p.apply(s.read('events', len(events))[-1])
        self.assertEqual(p.snapshot(10500), s.read('snapshot'))
        self.assertEqual(p.snapshot(12000)['local'], 'unknown')
        self.assertEqual(p.snapshot(12000)['nodes'][0]['status'], 'unknown')

    def test_kill_client(self):
        s = self.open(live=True)
        start = prepare(s)
        done = threading.Event()
        with tempfile.TemporaryDirectory() as root:
            endpoint = Path(root)/'host'
            thread = threading.Thread(target=serve, args=(s, endpoint, done))
            thread.start()
            try:
                for _ in range(100):
                    if (endpoint/'control').exists():
                        break
                    time.sleep(.01)
                with self.assertRaises(ValueError):
                    call(endpoint, start)
                with self.assertRaises(ValueError):
                    call(endpoint, start, 'old-grant')
                self.assertFalse(s.port.commands)
                # An independent client exits by SIGKILL immediately after dispatch.
                code = """import json, sys, time
from nav_platform.orchestration.endpoint import call
start, grant = json.load(sys.stdin)
print(call(sys.argv[1], start, grant)['snapshot']['stage'], flush=True)
time.sleep(10)"""
                with subprocess.Popen([sys.executable, '-B', '-c', code, endpoint],
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as ui:
                    ui.stdin.write(json.dumps([start, s.grant]))
                    ui.stdin.close()
                    try:
                        self.assertEqual(ui.stdout.readline().strip(), 'executing')
                    finally:
                        ui.kill()
                        ui.wait()
                    self.assertEqual(ui.returncode, -9)
                self.assertEqual(call(endpoint, start, s.grant)['snapshot']['stage'], 'executing')
                s.port.online = False
                time.sleep(1.2)
                self.assertEqual(call(endpoint, dict(op='snapshot'))['stage'], 'stopping')
                s.port.feedback('stopped')
                time.sleep(.15)
                self.assertEqual(call(endpoint, dict(op='snapshot'))['stage'], 'aborted')
                self.assertEqual(len(s.port.commands), 1)
            finally:
                done.set()
                thread.join(3)
            self.assertFalse(thread.is_alive())


if __name__ == '__main__':
    unittest.main(verbosity=2)
