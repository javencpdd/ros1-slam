#!/usr/bin/env python3
"""Backend-mediated teleop tests (offline fake rosbridge + in-process agent)."""
import json
import math
import socket
import struct
import sys
import tempfile
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import agent  # noqa: E402
import teleop  # noqa: E402
from console_http_test_support import request  # noqa: E402


class FakeRosbridgeServer:
    def __init__(self):
        self.messages = []
        self._lock = threading.Lock()
        self._stop = False
        self._sock = socket.socket()
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._sock.bind(('127.0.0.1', 0))
        self._sock.listen(1)
        self.port = self._sock.getsockname()[1]
        self._conn = None
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _record(self, item):
        with self._lock:
            self.messages.append(item)

    def _run(self):
        try:
            conn, _ = self._sock.accept()
            self._conn = conn
            conn.settimeout(1.0)
            buffer = b''
            while b'\r\n\r\n' not in buffer:
                chunk = conn.recv(4096)
                if not chunk:
                    return
                buffer += chunk
            _, buffer = buffer.split(b'\r\n\r\n', 1)
            conn.sendall(b'HTTP/1.1 101 Switching Protocols\r\n'
                         b'Upgrade: websocket\r\nConnection: Upgrade\r\n\r\n')

            def recvn(count):
                nonlocal buffer
                while len(buffer) < count:
                    try:
                        chunk = conn.recv(4096)
                    except socket.timeout:
                        if self._stop:
                            raise EOFError
                        continue
                    if not chunk:
                        raise EOFError
                    buffer += chunk
                data, buffer = buffer[:count], buffer[count:]
                return data

            while not self._stop:
                try:
                    header = recvn(2)
                except (EOFError, OSError):
                    break
                opcode = header[0] & 0x0F
                masked = bool(header[1] & 0x80)
                length = header[1] & 0x7F
                if length == 126:
                    length = struct.unpack('!H', recvn(2))[0]
                elif length == 127:
                    length = struct.unpack('!Q', recvn(8))[0]
                mask_key = recvn(4) if masked else b''
                payload = recvn(length)
                if masked:
                    payload = bytes(byte ^ mask_key[index % 4]
                                    for index, byte in enumerate(payload))
                if opcode == 0x1:
                    try:
                        self._record(json.loads(payload.decode('utf-8')))
                    except ValueError:
                        pass
                elif opcode == 0x8:
                    break
                elif opcode == 0x9:
                    conn.sendall(bytes([0x8A, len(payload)]) + payload)
        except OSError:
            pass

    def publishes(self, topic):
        with self._lock:
            return [item['msg'] for item in self.messages
                    if item.get('op') == 'publish' and item.get('topic') == topic]

    def wait_for(self, predicate, timeout=3.0):
        deadline = time.time() + timeout
        while time.time() < deadline:
            with self._lock:
                snapshot = list(self.messages)
            if predicate(snapshot):
                return snapshot
            time.sleep(0.02)
        with self._lock:
            snapshot = list(self.messages)
        self.fail_snapshot = snapshot
        return snapshot

    def close(self):
        self._stop = True
        for sock in (self._conn, self._sock):
            if sock is None:
                continue
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                sock.close()
            except OSError:
                pass


class FakePublisher:
    def __init__(self):
        self.events = []

    def publish(self, topic, twist):
        self.events.append({
            'topic': topic,
            'linear': twist['linear']['x'],
            'angular': twist['angular']['z'],
        })


class TeleopControllerTest(unittest.TestCase):
    def setUp(self):
        self.now = [100.0]
        self.events = FakePublisher()
        self.active = {'run-ok'}
        self.controller = teleop.TeleopController(
            self.events, active_run=lambda run_id: run_id in self.active,
            clock=lambda: self.now[0])

    def test_command_validation_seq_and_limits(self):
        with self.assertRaises(teleop.TeleopError) as caught:
            self.controller.command('run-other', 0.1, 0.0, seq=1)
        self.assertEqual(caught.exception.status, 409)
        self.assertEqual(self.events.events, [])
        result = self.controller.command(
            'run-ok', 0.3, -0.4, seq=1)
        self.assertTrue(result['ok'])
        self.assertFalse(result['ignored'])
        self.assertEqual(self.events.events, [
            {'topic': teleop.APP_TOPIC, 'linear': 0.3, 'angular': -0.4}])
        stale = self.controller.command('run-ok', 0.9, 0.0, seq=1)
        self.assertTrue(stale['ignored'])
        self.assertTrue(stale['stale_seq'])
        self.assertEqual(stale['last_seq'], 1)
        self.assertEqual(self.controller.status()['last_seq'], 1)
        self.assertEqual(len(self.events.events), 1)
        self.controller.command('run-ok', 0.0, 0.0, seq=2)
        self.assertEqual(self.events.events[-1]['topic'], teleop.APP_TOPIC)
        for bad in (
            {'linear': True, 'angular': 0.0},
            {'linear': math.nan, 'angular': 0.0},
            {'linear': 0.0, 'angular': math.inf},
            {'linear': 1.01, 'angular': 0.0},
            {'linear': 0.0, 'angular': -1.01},
        ):
            before = len(self.events.events)
            with self.assertRaises(teleop.TeleopError) as caught:
                self.controller.command('run-ok', bad['linear'], bad['angular'], seq=3)
            self.assertEqual(caught.exception.status, 400, bad)
            self.assertEqual(len(self.events.events), before)
        for bad_seq in (-1, True, '3', 1.5):
            with self.assertRaises(teleop.TeleopError) as caught:
                self.controller.command('run-ok', 0.0, 0.0, seq=bad_seq)
            self.assertEqual(caught.exception.status, 400, bad_seq)
        with self.assertRaises(teleop.TeleopError) as caught:
            self.controller.command('', 0.0, 0.0, seq=4)
        self.assertEqual(caught.exception.status, 400)

    def test_deadman_estop_and_reset(self):
        self.controller.command('run-ok', 0.3, 0.0, seq=1)
        self.now[0] += 0.4
        self.controller.tick()
        self.assertEqual(len(self.events.events), 1)
        self.now[0] += 0.2
        self.controller.tick()
        self.assertEqual(self.events.events[-1],
                         {'topic': teleop.APP_TOPIC, 'linear': 0.0, 'angular': 0.0})
        count = len(self.events.events)
        self.controller.tick()
        self.assertEqual(len(self.events.events), count)
        self.controller.estop('run-ok', True)
        self.assertTrue(self.controller.status()['estop_latched'])
        self.assertEqual(self.events.events[-2:], [
            {'topic': teleop.ESTOP_TOPIC, 'linear': 0.0, 'angular': 0.0},
            {'topic': teleop.APP_TOPIC, 'linear': 0.0, 'angular': 0.0},
        ])
        with self.assertRaises(teleop.TeleopError) as caught:
            self.controller.command('run-ok', 0.2, 0.0, seq=2)
        self.assertEqual(caught.exception.status, 409)
        before = len(self.events.events)
        self.controller.tick()
        self.assertGreater(len(self.events.events), before)
        self.assertEqual(self.events.events[-1]['topic'], teleop.ESTOP_TOPIC)
        self.controller.estop('run-ok', False)
        self.assertFalse(self.controller.status()['estop_latched'])
        self.controller.command('run-ok', 0.2, 0.0, seq=3)
        count = len(self.events.events)
        self.controller.reset('run-ok')
        self.assertEqual(self.events.events[count:], [
            {'topic': teleop.APP_TOPIC, 'linear': 0.0, 'angular': 0.0}])
        self.active.clear()
        with self.assertRaises(teleop.TeleopError) as caught:
            self.controller.command('run-ok', 0.2, 0.0, seq=4)
        self.assertEqual(caught.exception.status, 409)

    def test_reset_without_activity_is_silent(self):
        self.controller.reset('run-ok')
        self.assertEqual(self.events.events, [])


class TeleopHttpTest(unittest.TestCase):
    RUN_ID = 'run-manual-teleop-01'

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ros = FakeRosbridgeServer()
        self.server = None
        self.server_thread = None
        self.data_patcher = mock.patch.object(
            agent.paths, 'DATA_DIR', Path(self.tmp.name))
        self.data_patcher.start()
        self.runs_patcher = mock.patch.object(agent, 'TOOL_RUNS', {self.RUN_ID: True})
        self.runs_patcher.start()
        self.events_patcher = mock.patch.object(
            agent, 'TOOL_STOP_EVENTS', {self.RUN_ID: threading.Event()})
        self.events_patcher.start()
        self.publisher = teleop.RosbridgePublisher(
            url='ws://127.0.0.1:%d/' % self.ros.port, connect_timeout=1.0)
        self.controller = teleop.TeleopController(
            self.publisher,
            active_run=lambda run_id: agent.active_manual_mapping_run(run_id) == run_id)
        self.teleop_patcher = mock.patch.object(agent, 'TELEOP', self.controller)
        self.teleop_patcher.start()
        runs_dir = Path(self.tmp.name) / 'scenario_runs'
        runs_dir.mkdir(parents=True, exist_ok=True)
        self.state_path = runs_dir / (self.RUN_ID + '.json')
        self._write_state(status='running')
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), agent.Handler)
        self.port = self.server.server_address[1]
        self.base = 'http://127.0.0.1:%d' % self.port
        self.server_thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.server_thread.start()

    def tearDown(self):
        self.publisher.close()
        self.teleop_patcher.stop()
        if self.server is not None:
            self.server.shutdown()
            self.server.server_close()
        self.runs_patcher.stop()
        self.events_patcher.stop()
        self.data_patcher.stop()
        self.ros.close()
        if self.server_thread is not None:
            self.server_thread.join(timeout=2)
        self.tmp.cleanup()

    def _write_state(self, **updates):
        state = {
            'ok': True, 'run_id': self.RUN_ID, 'status': 'running',
            'scenario': 'sim_tool', 'tool': 'mapping_save', 'manual': True,
            'task_kind': 'free_mapping', 'task_id': 'free_mapping_mapping_save',
            'world': 'm1_world.world',
        }
        state.update(updates)
        self.state_path.write_text(json.dumps(state), encoding='utf-8')

    def _cmd(self, linear, angular, seq, run_id=None):
        return request('POST', self.base + '/api/teleop/cmd', {
            'run_id': self.RUN_ID if run_id is None else run_id,
            'linear': linear, 'angular': angular, 'seq': seq,
        })

    def test_http_teleop_flow_estop_and_stop_reset(self):
        code, payload = request('GET', self.base + '/api/teleop/status')
        self.assertEqual(code, 200)
        self.assertTrue(payload['active'])
        self.assertEqual(payload['run_id'], self.RUN_ID)
        self.assertFalse(payload['estop_latched'])
        code, payload = self._cmd(0.25, -0.1, 1)
        self.assertEqual(code, 200, payload)
        messages = self.ros.wait_for(
            lambda items: any(item.get('op') == 'publish'
                              and item.get('topic') == teleop.APP_TOPIC for item in items))
        advertised = {item.get('topic') for item in messages if item.get('op') == 'advertise'}
        self.assertEqual(advertised, {teleop.APP_TOPIC, teleop.ESTOP_TOPIC})
        publishes = self.ros.publishes(teleop.APP_TOPIC)
        self.assertEqual(len(publishes), 1)
        self.assertEqual(publishes[0]['linear']['x'], 0.25)
        self.assertEqual(publishes[0]['angular']['z'], -0.1)
        code, payload = self._cmd(0.9, 0.0, 1)
        self.assertEqual(code, 200, payload)
        self.assertTrue(payload['ignored'])
        self.assertTrue(payload['stale_seq'])
        self.assertEqual(payload['last_seq'], 1)
        time.sleep(0.05)
        self.assertEqual(len(self.ros.publishes(teleop.APP_TOPIC)), 1)
        code, payload = self._cmd(1.5, 0.0, 2)
        self.assertEqual(code, 400, payload)
        code, payload = request('POST', self.base + '/api/teleop/estop', {
            'run_id': self.RUN_ID, 'on': True})
        self.assertEqual(code, 200, payload)
        self.assertTrue(payload['estop_latched'])
        self.ros.wait_for(lambda items: len([
            item for item in items if item.get('op') == 'publish'
            and item.get('topic') == teleop.ESTOP_TOPIC]) >= 1)
        code, payload = self._cmd(0.2, 0.0, 3)
        self.assertEqual(code, 409, payload)
        self.assertIn('estop', payload['error'])
        before = len(self.ros.publishes(teleop.ESTOP_TOPIC))
        self.controller.tick()
        self.ros.wait_for(lambda items: len([
            item for item in items if item.get('op') == 'publish'
            and item.get('topic') == teleop.ESTOP_TOPIC]) >= before + 1)
        code, payload = request('POST', self.base + '/api/teleop/estop', {
            'run_id': self.RUN_ID, 'on': False})
        self.assertEqual(code, 200, payload)
        self.assertFalse(payload['estop_latched'])
        code, payload = self._cmd(0.2, 0.0, 4)
        self.assertEqual(code, 200, payload)
        self.ros.wait_for(lambda items: any(
            item.get('op') == 'publish' and item.get('topic') == teleop.APP_TOPIC
            and item['msg']['linear']['x'] == 0.2 for item in items))
        code, payload = request('POST', self.base + '/api/teleop/estop', {
            'run_id': self.RUN_ID, 'on': True})
        self.assertEqual(code, 200, payload)
        code, payload = request(
            'POST', self.base + '/api/tasks/runs/' + self.RUN_ID + '/stop', {})
        self.assertEqual(code, 202, payload)
        self.assertTrue(agent.TOOL_STOP_EVENTS[self.RUN_ID].is_set())
        self.assertTrue(json.loads(self.state_path.read_text(encoding='utf-8'))['stop_requested'])
        code, status = request('GET', self.base + '/api/teleop/status')
        self.assertEqual(code, 200)
        self.assertFalse(status['active'])
        self.assertIsNone(status['run_id'])
        self.assertFalse(status['estop_latched'])
        code, payload = self._cmd(0.2, 0.0, 5)
        self.assertEqual(code, 409, payload)

    def test_http_teleop_reloaded_page_high_seq_accepted(self):
        code, payload = self._cmd(0.1, 0.0, 1)
        self.assertEqual(code, 200, payload)
        reload_seq = 1798015000 * 1000 + 1
        code, payload = self._cmd(0.2, 0.0, reload_seq)
        self.assertEqual(code, 200, payload)
        self.assertFalse(payload['ignored'])
        code, payload = self._cmd(0.3, 0.0, 1)
        self.assertEqual(code, 200, payload)
        self.assertTrue(payload['ignored'])
        self.assertEqual(payload['last_seq'], reload_seq)

    def test_http_teleop_rejects_inactive_and_bad_requests(self):
        code, payload = self._cmd(0.2, 0.0, 1, run_id='run-missing-0001')
        self.assertEqual(code, 409, payload)
        code, payload = request('POST', self.base + '/api/teleop/estop', {
            'run_id': 'run-missing-0001', 'on': True})
        self.assertEqual(code, 409, payload)
        self.assertFalse(self.controller.status()['estop_latched'])
        code, payload = request('POST', self.base + '/api/teleop/cmd', {
            'run_id': self.RUN_ID, 'linear': 0.2, 'angular': 0.0, 'seq': 1,
        }, headers={'Origin': 'http://evil.example'})
        self.assertEqual(code, 403, payload)
        code, payload = request('POST', self.base + '/api/teleop/cmd', raw=b'{}',
                                headers={'Content-Type': 'text/plain'})
        self.assertEqual(code, 415, payload)
        code, payload = self._cmd(True, 0.0, 1)
        self.assertEqual(code, 400, payload)
        self.assertEqual(self.ros.publishes(teleop.APP_TOPIC), [])
        code, payload = request('POST', self.base + '/api/teleop/unknown', {})
        self.assertEqual(code, 404, payload)
        self._write_state(status='done')
        code, payload = self._cmd(0.0, 0.0, 1)
        self.assertEqual(code, 409, payload)


if __name__ == '__main__':
    unittest.main(verbosity=2)
