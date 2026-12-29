"""The only isolated chassis port. Never shipped in either runtime."""
from copy import deepcopy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[3]
PREFIX = Path(os.environ['A4_PREFIX']).resolve()
OUT = Path(os.environ['A4_OUTPUT']).resolve()
sys.path.insert(0, str(ROOT))
from nav_platform.orchestration.operations import monotonic_ms
from targets.gazebo.maps import world
from targets.gazebo.operations import service as sim
from targets.lite3.maps import bundle
from targets.lite3.operations import service as field


class Port:
    mode = 'isolated_replay'
    allowed = healthy = online = True
    jump = 0
    pending = None

    def __init__(self, identity, live):
        self.identity = identity
        self.now = 10000
        self.clock = monotonic_ms if live else lambda: self.now
        self.commands, self.stops = [], []

    def start_capture(self, directory, capture_id):
        self.capture_id = capture_id

    def finish_capture(self, directory, capture_id):
        if capture_id != self.capture_id:
            raise ValueError('wrong capture')
        self.sensor(directory)
        return dict(schema=bundle.CAPTURE, capture_id=capture_id, units='m',
                    source_frame='camera_init', floor_hint_m=-.6,
                    bounds_ij=[-12, -12, 12, 12], calibration_sha256=None,
                    raw_sha256=bundle.digest((directory / 'raw.pcd').read_bytes()))

    def sensor(self, directory, *args):
        with (directory/'sensor.log').open('w') as log:
            subprocess.run([sys.executable, '-B', Path(__file__).with_name('sensors.py'),
                            PREFIX, *args], cwd=directory, check=True, stdout=log,
                           stderr=subprocess.STDOUT, timeout=45)
        return json.loads((directory / 'quality.json').read_bytes())

    def localize(self, session, sha, prior, seed):
        self.session, self.sha = session, sha
        if isinstance(prior, Path):
            directory = OUT / ('hdl-' + session)
            directory.mkdir()
            quality = self.sensor(directory, prior, json.dumps(seed))
            self.pose = quality['pose']
        else:
            # This is a labeled simulated pose source for a declared scene.
            self.pose = [-5.1, 1.1, 1.1, 0]
        return self.sample()

    def sample(self):
        if self.online:
            return dict(session=self.session, map_sha256=self.sha, source_ms=self.clock()+self.jump,
                        time_ms=self.clock(), pose=list(self.pose), converged=self.healthy)

    def receipt(self):
        item, self.pending = self.pending, None
        return item

    def permit(self, session):
        return self.allowed and session == self.session

    def dispatch(self, command):
        assert self.permit(command['identity']['task_session'])
        self.commands.append(deepcopy(command))

    def stop(self, identity):
        self.stops.append(identity)

    def feedback(self, kind, identity=None, **fields):
        self.now += 10
        if kind == 'stopped':
            identity = identity or self.stops[-1]
            fields = dict({'velocity': [0, 0, 0], 'cancel_ack': True}, **fields)
        self.pending = dict(kind=kind, identity=identity or self.commands[-1]['identity'],
                            time_ms=self.clock(), **fields)


def open_session(domain='gazebo', live=False, **options):
    if domain == 'gazebo':
        root = OUT / 'scene'
        if not (root / world.SCENE).exists():
            shutil.copytree(ROOT / world.SCENE, root / world.SCENE)
        port = Port(world.resolve(root, {})[0], live)
        return sim.open_session(PREFIX, port, root=root, selection={}, clock=port.clock, **options)
    port = Port(dict(device='fixture', calibration_sha256=None), live)
    return field.open_session(PREFIX, port, store=OUT/'field/data/lite3', device='fixture',
                              calibration=None, site_id='lab', version=1, clock=port.clock, **options)


def message(service, op, body=None, key=None):
    return dict(domain=service.target.domain, session=service.session,
                op=op, key=key or uuid.uuid4().hex, body=body or {})


def prepare(service):
    def request(op, body=None):
        return service.request(message(service, op, body))['result']

    capture = request('mapping.start')
    request('mapping.finish', capture)
    ref = request('maps.build', capture)['map']
    bound = request('maps.activate', dict(map=ref))
    request('localization.start', bound)
    if service.target.domain == 'gazebo':
        initial = [-5.1, 1.1, 1.1, 0]
        points = [dict(pose=p, dwell_s=1) for p in ([-7.1, 1.1, 1.1, 0], initial)]
        task = dict(schema='gazebo.patrol/v1', name='test', world=ref, initial_pose=initial,
                    route=dict(waypoints=points, laps=2))
    else:
        initial = [0, 0, .6, 0]

        def point(i, dwell=1):
            return dict(cell=[i, 0], layer='m0', yaw_deg=0, dwell_s=dwell)

        task = dict(schema='lite3.patrol/v1', name='现场回放', site_sha256=ref['site_sha256'],
                    start=point(0, 0), stops=[point(5), point(-4)], laps=2)
    seed = dict(frame='map', time_ms=service.clock(), pose=initial, variance=[.1]*6)
    request('localization.seed', seed)
    binding = request('draft.save', task)
    preview = request('patrol.preview', binding)
    assert len(preview['paths']) == 4
    return message(service, 'patrol.start', preview['binding'])
