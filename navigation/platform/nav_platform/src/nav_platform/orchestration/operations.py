"""Single-writer headless operation session. Drivers are bound by the host, never by JSON."""
from copy import deepcopy
import fcntl
import json
import math
import os
from pathlib import Path
import secrets
import shutil
import time
import uuid

from nav_platform.assembly.catalog import digest, lock_replay
from nav_platform.orchestration.behavior import PatrolTree
from nav_platform.orchestration.recording import Recording, save
from nav_platform.orchestration.visits import Visits, near, plan, require, vector

READ = ('describe', 'snapshot', 'events')
WRITE = ('mapping.start', 'mapping.finish', 'maps.build', 'maps.activate',
         'localization.start', 'localization.seed', 'draft.save', 'patrol.preview',
         'patrol.start', 'patrol.cancel')


def monotonic_ms():
    return time.monotonic_ns() // 1000000


class Operations:
    def __init__(self, target, prefix, port, *, clock=monotonic_ms, lease_ms=300000):
        require(port.mode == 'isolated_replay' and port.identity == target.identity,
                'isolated, identity-bound adapter required')
        self.target, self.clock, self.port = target, clock, port
        self.grant = secrets.token_urlsafe(32)
        self.expires = clock()+lease_ms
        prefix = Path(prefix).resolve()
        # Mapping and prior localization own overlapping odometry resources.
        # Resolve separately, start the second phase only after sealing the first.
        phases = {}
        selections = dict(target.estimators, planning=['nav.fw.global3d_topic', 'nav.fw.scan_local'])
        for phase, selection in selections.items():
            lock = lock_replay(prefix, selection, session=phase, issued_ms=clock(),
                               input_sha256=digest(target.identity))
            phases[phase] = lock['providers']
        # Only load the SCAN reference adapter from the verified, locked install.
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            'scan_local_bridge', prefix / 'lib/scan_planner/scan_local_bridge.py')
        bridge = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(bridge)
        resolved = dict(identity=target.identity, phases=phases, sources=target.sources,
                        clock='monotonic_ms',
                        input_timeout_ms=1000, stop_timeout_ms=2000, mode=port.mode,
                        lease_until_ms=self.expires, hardware_enabled=False)
        target.store.mkdir(parents=True, exist_ok=True)
        self._owner = os.open(target.store, os.O_DIRECTORY | os.O_NOFOLLOW)
        tree = None
        try:
            fcntl.flock(self._owner, fcntl.LOCK_EX | fcntl.LOCK_NB)
            tree = PatrolTree(prefix)
            self.record = Recording(target, tree, clock, resolved)
        except Exception:
            os.close(self._owner)
            if tree:
                tree.close()
            raise
        self.visits = Visits(self.record, target, port, self.expires, bridge.reference_points)
        self.session, self.state = self.record.session, self.record.state
        self.requests = {}
        self.preview = self.ref = self.draft = self.capture = None
        self.closed = False

    def close(self):
        if self.closed:
            return
        try:
            if self.visits.running:
                self.visits.interrupt('service_shutdown')
                if self.visits.running:
                    self.visits._finish('stop_unconfirmed')
        finally:
            self.closed = True
            self.record.tree.close()
            os.close(self._owner)

    def poll(self):
        if not self.closed and not self.visits.finished:
            if self.visits.running or self.state['localization'] == 'valid':
                self.visits.poll()
                if (not self.visits.running and not self.visits.finished
                        and self.state['localization'] == 'lost'):
                    self.preview = None
                    self.record.emit('localization_lost', stage='localizing')
            if not self.visits.finished:
                self.record.heartbeat()

    def read(self, op, after=0):
        if op == 'describe':
            return dict(domain=self.target.domain, session=self.session, identity=deepcopy(self.target.identity),
                        mode=self.port.mode, hardware_enabled=False, operations=READ+WRITE)
        if op == 'snapshot':
            return self.record.snapshot()
        require(op == 'events' and type(after) is int and 0 <= after <= len(self.record.events),
                'read-only endpoint or invalid cursor')
        return deepcopy(self.record.events[after:after+128])

    def request(self, message):
        require(not self.closed and isinstance(message, dict) and set(message) ==
                {'op', 'domain', 'session', 'key', 'body'}, 'invalid request')
        op, key, body = message['op'], message['key'], deepcopy(message['body'])
        require(message['domain'] == self.target.domain and message['session'] == self.session,
                'wrong domain or session')
        require(op in WRITE and isinstance(key, str) and 0 < len(key) <= 128
                and isinstance(body, dict), 'invalid operation')
        fingerprint = digest(message)
        if key in self.requests:
            old, result = self.requests[key]
            require(old == fingerprint, 'key conflict')
            require(result is not None, 'previous request rejected')
        else:
            require(op == 'patrol.cancel' or self.clock() < self.expires, 'lease expired')
            self.requests[key] = fingerprint, None
            result = self._execute(op, body)
            self.requests[key] = fingerprint, deepcopy(result)
        return dict(result=deepcopy(result), snapshot=self.record.snapshot())

    def _execute(self, op, body):
        record, visits, target = self.record, self.visits, self.target
        stage = self.state['stage']
        if op == 'patrol.cancel':
            require(self.preview and digest(body) == digest(self.preview)
                    and (visits.running or visits.finished),
                    'mission mismatch')
            visits.interrupt('operator_cancel', 'cancelled')
            return body
        require(not visits.running and not visits.finished, 'mission locked')
        if op == 'mapping.start':
            require(not body and stage == 'standby', 'capture conflict')
            require(shutil.disk_usage(record.path).free >= 32*1024**2, 'insufficient space')
            self.capture = uuid.uuid4().hex
            self.folder = target.store / 'captures' / self.capture
            require(self.folder.resolve() == self.folder, 'linked capture')
            self.folder.mkdir(mode=0o700, parents=True)
            save(self.folder / 'incomplete.json', dict(start_ms=self.clock()))
            self.port.start_capture(self.folder, self.capture)
            record.emit(op, stage='mapping', capture_id=self.capture)
            return dict(capture_id=self.capture)
        if op in ('mapping.finish', 'maps.build'):
            require(self.capture and body == dict(capture_id=self.capture), 'wrong capture')
            if op == 'mapping.finish':
                require(stage == 'mapping', 'capture inactive')
                info = target.capture(self.folder, self.capture, self.port)
                save(self.folder / 'manifest.json', info)
                self.capture_sha = digest(info)
                (self.folder / 'incomplete.json').unlink()
                record.emit(op, stage='sealed', capture_sha256=self.capture_sha)
                return dict(body, raw_sha256=info['raw_sha256'])
            require(stage == 'sealed' and digest(json.loads(
                (self.folder/'manifest.json').read_bytes())) == self.capture_sha, 'seal mismatch')
            ref = target.build(self.folder)
            record.emit(op, stage='built', built_sha256=digest(ref))
            return dict(map=ref, job_id=digest([self.capture, ref]))
        if op == 'maps.activate':
            require(stage != 'mapping' and set(body) == {'map'}, 'capture active or invalid map')
            target.activate(body['map'])
            self.ref = body['map']
            self.draft = self.preview = None
            visits.last_sample = -1
            record.emit(op, stage='mapped', map_sha256=digest(self.ref), task_mission=None,
                        source_ms=None, localization='uninitialized', pose=None)
            return dict(map_sha256=self.state['map_sha256'])
        require(self.ref is not None, 'map required')
        if op == 'localization.start':
            require(body == dict(map_sha256=self.state['map_sha256']), 'wrong map')
            target.activate(self.ref)
            self.preview = None
            record.emit(op, stage='localizing', localization='initializing', pose=None,
                        source_ms=None)
            return body
        if op == 'localization.seed':
            require(stage == 'localizing' and set(body) == {'frame', 'time_ms', 'pose', 'variance'}
                    and body['frame'] == 'map' and type(body['time_ms']) is int
                    and 0 <= self.clock()-body['time_ms'] < 1000 and vector(body['pose'], 4)
                    and vector(body['variance'], 6) and min(body['variance']) > 0, 'invalid seed')
            target.activate(self.ref)
            sample = self.port.localize(self.session, self.state['map_sha256'], target.prior, body)
            visits.sample(sample)
            visits.check()
            record.emit(op, stage='localized', seed_sha256=digest(body))
            return dict(pose=sample['pose'])
        target.activate(self.ref)
        if op == 'draft.save':
            target.visits(body)
            revision = self.state['revision']+1
            library = target.store / target.drafts
            require(library.resolve() == library, 'linked task library')
            library.mkdir(mode=0o700, exist_ok=True)
            save(library / ('%s-%d.patrol.json' % (self.session, revision)), body)
            self.draft, self.preview = body, None
            record.emit(op, stage='draft', revision=revision, task_mission=digest(body))
            return self._binding()
        require(self.draft and digest(self.draft) == self.state['task_mission'], 'draft required')
        self.poll()
        visits.check()
        start, points, laps = target.visits(self.draft)
        require(near(self.state['pose'], start['pose']), 'start mismatch')
        if op == 'patrol.preview':
            require(body == self._binding(), 'draft mismatch')
            self.preview = None
            record.emit(op, stage='previewing', **{'global': 'planning'})
            try:
                previous = dict(start, pose=self.state['pose'])
                paths = []
                for goal in points*laps:
                    require(math.dist(previous['pose'][:3], goal['pose'][:3]) > .2,
                            'consecutive visits too close')
                    paths.append(plan(target, previous['pose'], goal, previous['layer']))
                    previous = goal
                visits.check()
            except Exception:
                record.emit('preview_failed', stage='draft', **{'global': 'failed'})
                raise
            self.preview = dict(body, preview_sha256=digest([self.session, body, paths]))
            record.emit('preview_ready', stage='previewed', **{'global': 'ready'})
            return dict(binding=self.preview, paths=paths)
        require(op == 'patrol.start' and self.preview and digest(body) == digest(self.preview)
                and all(body[k] == v for k, v in self._binding().items()), 'preview mismatch')
        visits.check(True)
        save(record.path / 'mission.json', dict(binding=body, map=self.ref, draft=self.draft,
                                               params=target.params, start=self.state['pose']))
        try:
            visits.begin(points, laps)
        except Exception as error:
            if not visits.running:
                raise
            visits.interrupt(str(error))
        return body

    def _binding(self):
        return dict(revision=self.state['revision'], task_sha256=self.state['task_mission'],
                    map_sha256=self.state['map_sha256'], params_sha256=digest(self.target.params),
                    assembly_sha256=self.state['assembly_sha256'])
