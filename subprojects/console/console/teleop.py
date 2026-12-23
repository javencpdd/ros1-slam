"""Backend-mediated teleoperation bridge for manual free mapping.

The browser talks only to the console agent over HTTP; the agent owns the
deadman/estop state and publishes geometry_msgs/Twist to the safety mux input
topics through rosbridge.  Direct browser ROS writes stay disabled.
"""
from __future__ import annotations

import base64
import json
import math
import os
import socket
import struct
import threading
import time
import urllib.parse

APP_TOPIC = '/robot/teleop/app_cmd_vel'
ESTOP_TOPIC = '/robot/safety/estop_cmd_vel'
MAX_LINEAR_MPS = 1.0
MAX_ANGULAR_RPS = 1.0
DEADMAN_S = 0.5
ESTOP_KEEPALIVE_S = 0.1


class TeleopError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


def twist_message(linear, angular):
    return {
        'linear': {'x': float(linear), 'y': 0.0, 'z': 0.0},
        'angular': {'x': 0.0, 'y': 0.0, 'z': float(angular)},
    }


class RosbridgePublisher:
    """Minimal stdlib WebSocket client that only advertises/publishes Twist."""

    def __init__(self, url=None, connect_timeout=1.0):
        self.url = url or os.environ.get(
            'ROS1_SLAM_CONSOLE_ROSBRIDGE_WS', 'ws://127.0.0.1:9090')
        parsed = urllib.parse.urlparse(self.url)
        if parsed.scheme != 'ws' or not parsed.hostname:
            raise ValueError('rosbridge URL must be ws://host:port')
        self._host = parsed.hostname
        self._port = parsed.port or 80
        self._path = parsed.path or '/'
        self._connect_timeout = float(connect_timeout)
        self._lock = threading.RLock()
        self._sock = None
        self._reader = None
        self._advertised = set()
        self.last_error = ''

    def close(self):
        with self._lock:
            self._drop_locked(self._sock)

    def _drop_locked(self, sock, error=None):
        if error:
            self.last_error = str(error)
        if sock is None or self._sock is not sock:
            return
        self._sock = None
        self._advertised = set()
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            sock.close()
        except OSError:
            pass

    def _connect_locked(self):
        sock = socket.create_connection(
            (self._host, self._port), timeout=self._connect_timeout)
        try:
            key = base64.b64encode(os.urandom(16)).decode('ascii')
            request = (
                'GET %s HTTP/1.1\r\n'
                'Host: %s:%d\r\n'
                'Upgrade: websocket\r\n'
                'Connection: Upgrade\r\n'
                'Sec-WebSocket-Key: %s\r\n'
                'Sec-WebSocket-Version: 13\r\n\r\n' % (
                    self._path, self._host, self._port, key))
            sock.sendall(request.encode('ascii'))
            buffer = b''
            while b'\r\n\r\n' not in buffer:
                chunk = sock.recv(4096)
                if not chunk:
                    raise OSError('rosbridge closed during handshake')
                buffer += chunk
                if len(buffer) > 65536:
                    raise OSError('rosbridge handshake response too large')
            head, rest = buffer.split(b'\r\n\r\n', 1)
            status = head.split(b'\r\n', 1)[0].decode('latin1', 'replace')
            if ' 101 ' not in status:
                raise OSError('rosbridge websocket handshake failed: %s' % status)
            sock.settimeout(1.0)
        except OSError:
            try:
                sock.close()
            except OSError:
                pass
            raise
        self._sock = sock
        self._advertised = set()
        self.last_error = ''
        self._reader = threading.Thread(
            target=self._reader_loop, args=(sock, rest), daemon=True)
        self._reader.start()

    def _send_frame_locked(self, sock, opcode, payload):
        mask = os.urandom(4)
        header = bytearray([0x80 | opcode])
        length = len(payload)
        if length < 126:
            header.append(0x80 | length)
        elif length <= 0xFFFF:
            header.append(0x80 | 126)
            header.extend(struct.pack('!H', length))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack('!Q', length))
        masked = bytes(byte ^ mask[index % 4]
                       for index, byte in enumerate(payload))
        sock.sendall(bytes(header) + mask + masked)

    def _send_json_locked(self, sock, payload):
        data = json.dumps(payload, separators=(',', ':')).encode('utf-8')
        self._send_frame_locked(sock, 0x1, data)

    def _reader_loop(self, sock, initial):
        buffer = initial

        def recvn(count):
            nonlocal buffer
            while len(buffer) < count:
                try:
                    chunk = sock.recv(4096)
                except socket.timeout:
                    continue
                if not chunk:
                    raise EOFError
                buffer += chunk
            data, buffer = buffer[:count], buffer[count:]
            return data

        try:
            while True:
                header = recvn(2)
                opcode = header[0] & 0x0F
                masked = bool(header[1] & 0x80)
                length = header[1] & 0x7F
                if length == 126:
                    length = struct.unpack('!H', recvn(2))[0]
                elif length == 127:
                    length = struct.unpack('!Q', recvn(8))[0]
                if length > 1024 * 1024:
                    raise OSError('rosbridge frame too large')
                mask_key = recvn(4) if masked else b''
                payload = recvn(length)
                if masked:
                    payload = bytes(byte ^ mask_key[index % 4]
                                    for index, byte in enumerate(payload))
                if opcode == 0x9:
                    with self._lock:
                        if self._sock is sock:
                            self._send_frame_locked(sock, 0xA, payload)
                elif opcode == 0x8:
                    break
        except (EOFError, OSError, socket.timeout):
            pass
        finally:
            with self._lock:
                if self._sock is sock:
                    self._drop_locked(sock, 'rosbridge connection closed')

    def publish(self, topic, twist):
        payload = {
            'op': 'publish',
            'topic': topic,
            'msg': twist,
        }
        with self._lock:
            try:
                if self._sock is None:
                    self._connect_locked()
                sock = self._sock
                if sock is None:
                    raise OSError('rosbridge not connected')
                if not self._advertised:
                    for name in (APP_TOPIC, ESTOP_TOPIC):
                        self._send_json_locked(sock, {
                            'op': 'advertise',
                            'topic': name,
                            'type': 'geometry_msgs/Twist',
                        })
                        self._advertised.add(name)
                self._send_json_locked(sock, payload)
            except (OSError, socket.timeout) as error:
                self._drop_locked(self._sock, error)
                raise TeleopError(
                    503, 'rosbridge publish failed: %s' % self.last_error) from error


class TeleopController:
    def __init__(self, publisher, active_run=None, clock=None,
                 max_linear=MAX_LINEAR_MPS, max_angular=MAX_ANGULAR_RPS,
                 deadman_s=DEADMAN_S):
        self._publisher = publisher
        self._active_run = active_run or (lambda _run_id: False)
        self._clock = clock or time.monotonic
        self._max_linear = float(max_linear)
        self._max_angular = float(max_angular)
        self._deadman_s = float(deadman_s)
        self._lock = threading.RLock()
        self._estop_latched = False
        self._estop_run_id = None
        self._last_command_at = None
        self._last_command_mono = None
        self._last_linear = 0.0
        self._last_angular = 0.0
        self._last_nonzero = False
        self._last_seq = None
        self._last_error = ''
        self._dirty = False

    def _publish(self, topic, linear, angular):
        try:
            self._publisher.publish(topic, twist_message(linear, angular))
            self._last_error = ''
        except TeleopError as error:
            self._last_error = error.message
            raise
        except Exception as error:  # noqa: BLE001
            self._last_error = str(error)
            raise TeleopError(503, 'teleop publish failed: %s' % error) from error

    def _require_active(self, run_id):
        if not isinstance(run_id, str) or not run_id:
            raise TeleopError(400, 'run_id is required')
        try:
            active = bool(self._active_run(run_id))
        except Exception:  # noqa: BLE001
            active = False
        if not active:
            raise TeleopError(409, 'active manual free mapping run required')
        return run_id

    @staticmethod
    def _number(value, label):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TeleopError(400, '%s must be a number' % label)
        number = float(value)
        if not math.isfinite(number):
            raise TeleopError(400, '%s must be finite' % label)
        return number

    def command(self, run_id, linear, angular, seq=None):
        self._require_active(run_id)
        linear = self._number(linear, 'linear')
        angular = self._number(angular, 'angular')
        if abs(linear) > self._max_linear + 1e-9:
            raise TeleopError(400, 'linear exceeds limit %.2f m/s' % self._max_linear)
        if abs(angular) > self._max_angular + 1e-9:
            raise TeleopError(400, 'angular exceeds limit %.2f rad/s' % self._max_angular)
        if seq is not None:
            if isinstance(seq, bool) or not isinstance(seq, int) or seq < 0:
                raise TeleopError(400, 'seq must be a non-negative integer')
        with self._lock:
            if self._estop_latched and (linear != 0.0 or angular != 0.0):
                raise TeleopError(409, 'estop latched')
            if seq is not None and self._last_seq is not None and seq <= self._last_seq:
                return {'ok': True, 'ignored': True, 'stale_seq': True,
                        'run_id': run_id, 'last_seq': self._last_seq,
                        'estop_latched': self._estop_latched}
            self._publish(APP_TOPIC, linear, angular)
            if seq is not None:
                self._last_seq = seq
            self._last_linear = linear
            self._last_angular = angular
            self._last_command_at = time.time()
            self._last_command_mono = self._clock()
            self._last_nonzero = bool(linear or angular)
            self._dirty = True
            return {'ok': True, 'ignored': False, 'run_id': run_id,
                    'linear': linear, 'angular': angular,
                    'estop_latched': self._estop_latched}

    def estop(self, run_id, on):
        self._require_active(run_id)
        if not isinstance(on, bool):
            raise TeleopError(400, 'on must be a boolean')
        with self._lock:
            if on:
                self._estop_latched = True
                self._estop_run_id = run_id
                self._last_nonzero = False
                self._last_linear = 0.0
                self._last_angular = 0.0
                self._publish(ESTOP_TOPIC, 0.0, 0.0)
                self._publish(APP_TOPIC, 0.0, 0.0)
            else:
                self._estop_latched = False
                self._estop_run_id = None
                self._publish(ESTOP_TOPIC, 0.0, 0.0)
                self._publish(APP_TOPIC, 0.0, 0.0)
            return {'ok': True, 'run_id': run_id,
                    'estop_latched': self._estop_latched}

    def tick(self):
        publish = []
        with self._lock:
            if self._estop_latched:
                publish.append((ESTOP_TOPIC, 0.0, 0.0))
                app_zero = self._last_nonzero
                self._last_nonzero = False
                self._last_linear = 0.0
                self._last_angular = 0.0
                if app_zero:
                    publish.append((APP_TOPIC, 0.0, 0.0))
            elif (self._last_nonzero and self._last_command_mono is not None
                  and self._clock() - self._last_command_mono > self._deadman_s):
                publish.append((APP_TOPIC, 0.0, 0.0))
                self._last_nonzero = False
                self._last_linear = 0.0
                self._last_angular = 0.0
        for topic, linear, angular in publish:
            try:
                self._publisher.publish(topic, twist_message(linear, angular))
            except Exception as error:  # noqa: BLE001
                self._last_error = str(error)

    def reset(self, run_id=None):
        publish = []
        with self._lock:
            was_latched = self._estop_latched
            if run_id is not None and self._estop_run_id not in (None, run_id):
                return
            self._estop_latched = False
            self._estop_run_id = None
            self._last_seq = None
            self._last_nonzero = False
            self._last_linear = 0.0
            self._last_angular = 0.0
            self._last_command_mono = None
            if self._dirty or was_latched:
                publish.append((APP_TOPIC, 0.0, 0.0))
                if was_latched:
                    publish.append((ESTOP_TOPIC, 0.0, 0.0))
            self._dirty = False
        for topic, linear, angular in publish:
            try:
                self._publisher.publish(topic, twist_message(linear, angular))
            except Exception as error:  # noqa: BLE001
                self._last_error = str(error)

    def status(self):
        with self._lock:
            return {
                'estop_latched': self._estop_latched,
                'last_linear': self._last_linear,
                'last_angular': self._last_angular,
                'last_command_at': self._last_command_at,
                'last_seq': self._last_seq,
                'last_error': self._last_error,
            }
