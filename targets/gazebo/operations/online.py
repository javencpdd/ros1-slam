"""Observe the bounded Gazebo execution in its own ROS process and master."""
import hashlib
import json
import os
import queue
import sys
import tempfile
import time
from pathlib import Path

from nav_observation.projector import Projector

ROOT = Path(__file__).resolve().parents[3]
TTL = 1.5


def route_matches(bt, local, route, source_ms):
    """Only report tracking for a live reference to this exact published route."""
    identity = route.get('identity') or {}
    validity = route.get('validity') or {}
    ref = local.get('reference') or {}
    goal = bt['current_seq']
    revision = route.get('revision')
    return (type(goal) is int and goal > 0 and goal == identity.get('goal_seq') == local.get('mission_id')
            and bool(bt.get('task_session')) and bt['task_session'] == identity.get('session_id')
            and bool(bt.get('task_mission')) and bt['task_mission'] == identity.get('mission_id')
            and ref.get('identity') == identity
            and bool(route.get('route_id')) and route['route_id'] == ref.get('route_id')
            and type(revision) is int and revision == ref.get('revision') == ref.get('path_revision')
            and validity.get('valid_from', float('inf')) <= source_ms / 1000. < validity.get('valid_until', 0))


def axes(bt, local, mux, carrier, locked, route, source_ms):
    """Keep BT intent separate from local feedback and mux output."""
    running = {n['name'] for n in bt['nodes'] if n['status'] == 'RUNNING'}
    planning = bool(running & {'request_path', 'wait_path'})
    path = bt['path_state']
    if planning and path != 'failed':
        path = 'planning'
    reference = local.get('reference') or {}
    same = route_matches(bt, local, route, source_ms)
    why = local.get('reason', 'unknown') if same else 'unknown'
    tracking = (same and path == 'ready' and why == 'track' and local.get('stop') is False
                and not local.get('latched') and bt['leg_active'])
    safety = mux.get('reason', 'unknown')
    if locked is False:
        stage = 'localization_lost'
    elif bt['cancel_requested']:
        stage = 'stop_pending'
    elif bt.get('terminal_stop_latch'):
        stage = 'failed'
    elif same and why == 'E_LOCAL_CANCELLED':
        stage = 'stop_pending'
    elif same and why == 'hold' and local.get('hold_branch') == 'waiting_target_time':
        stage = 'waiting_target_time'
    elif same and local.get('latched') and local.get('stop') and why != 'E_LOCAL_ROUTE_COMPLETE':
        stage = 'blocked'
    elif 'dwell_at_goal' in running:
        stage = 'dwell'
    elif 'recovery_on_failure' in running:
        stage = 'replanning'
    elif planning:
        stage = 'planning'
    elif 'wait_arrival' in running:
        stage = 'following' if tracking and safety == 'track' else 'waiting_local'
    elif bt['outcome'] == 'reached' and bt['outcome_seq'] == bt['current_seq']:
        stage = 'reached'
    else:
        stage = 'standby'
    return dict(stage=stage, local=why, tracking='following' if tracking else 'unknown',
                path_version=reference.get('revision') if same else None,
                route_id=reference.get('route_id') if same else None,
                local_stop=local.get('stop') if same else None,
                safety=safety, localization={True: 'truth', False: 'lost'}.get(locked, 'unknown'),
                pose=carrier.get('position'), velocity=carrier.get('velocity'),
                **{'global': path})


def atomic_snapshot(path, data):
    with tempfile.NamedTemporaryFile('w', dir=path.parent, delete=False) as out:
        json.dump(data, out, ensure_ascii=False, allow_nan=False)
    os.replace(out.name, path)


class Run:
    def __init__(self, directory, graph, fixture, mapping, crossing=False, disconnect_bt=False):
        import rospy
        from std_msgs.msg import Bool, String
        self.directory = directory
        self.crossing = None
        self.fixture = fixture if crossing else None
        self.disconnect_bt = disconnect_bt
        if (crossing or disconnect_bt) and (fixture is None or mapping['map_id'] != 'two_floor_nav'):
            raise ValueError('fault injection requires the two_floor simulation fixture')
        self.map_ref = dict(map_id=mapping['map_id'], map_version=mapping['map_version'],
                            source_sha256=mapping['source'].get('sha256'))
        params = graph['instances']['bt']['params']
        self.tree = hashlib.sha256(Path(params['tree_file']).read_bytes()).hexdigest()
        self.width = 1
        patrol = directory / 'patrol.json'
        if patrol.is_file():
            self.width = len(json.loads(patrol.read_text())['route']['waypoints'])
        self.stream = (directory / 'events.jsonl').open('x')
        self.projector = Projector()
        self.messages = queue.SimpleQueue()
        self.samples = {}
        self.packet = None
        self.seq = 0
        self.last = time.monotonic()
        self.cancel_at = None
        self.failure = ''
        self.subs = []
        for key, topic, kind in (
                ('bt', '/nav/bt/events', String),
                ('route', '/nav/local/route', String),
                ('local', '/nav/local/status', String),
                ('mux', '/nav/3d/mux/status', String),
                ('carrier', '/nav/3d/carrier/status', String),
                ('lock', params['localization_topic'], Bool)):
            def receive(msg, name=key):
                self.messages.put((name, time.monotonic(), msg.data))
            sub = rospy.Subscriber(topic, kind, receive, queue_size=100)
            self.subs.append(sub)
            if key == 'bt':
                self.bt_subscription = sub
        self.cancel = rospy.Publisher(params['cancel_input_topic'], String, queue_size=1, latch=True)

    def sample(self, key, now, default=None):
        at, value = self.samples.get(key, (0, default))
        return value if 0 <= now - at < TTL else default

    def drain(self):
        while True:
            try:
                key, at, payload = self.messages.get_nowait()
            except queue.Empty:
                return
            if key != 'lock':
                payload = json.loads(payload)
            if key == 'bt':
                if self.packet and payload['seq'] != self.packet['seq'] + 1:
                    self.failure = 'bt_stream_gap'
                self.packet, self.last = payload, at
                self.record(at, payload['status']['event'], changes=payload['changes'])
            else:
                self.samples[key] = (at, payload)

    def record(self, now, reason, changes=(), terminal=None):
        packet = self.packet
        bt = packet['status']
        # Routes are published on change, not at the status heartbeat.
        # Use their ROS clock validity and match the fresh consumer's revision.
        route = self.samples.get('route', (0, {}))[1]
        axes_now = axes(bt, self.sample('local', now, {}), self.sample('mux', now, {}),
                        self.sample('carrier', now, {}), self.sample('lock', now),
                        route, packet['source_ms'])
        index = bt['goal_index']
        stamp = int((time.time() - (time.monotonic() - now)) * 1000)
        self.seq += 1
        frame = dict(domain='gazebo', task_session=self.directory.name, task_mission=bt['task_mission'],
                     bt_session=bt['task_session'], revision=bt['task_revision'], seq=self.seq, tree_sha256=self.tree,
                     source_ms=packet['source_ms'], tree=bt['tree'], bt_seq=packet['seq'], time_ms=stamp,
                     expires_ms=stamp + int(TTL * 1000), nodes=bt['nodes'], changes=changes,
                     goal_index=index, goals_total=bt['goals_total'] or 1,
                     lap=(index-1)//self.width + 1 if index else 0,
                     point=(index-1)%self.width + 1 if index else 0,
                     attempt=bt['attempts'] + 1, current_seq=bt['current_seq'],
                     path_state=bt['path_state'], path_points=bt['path_points'],
                     cancel_ack=bt['cancel_ack'], cancel_latched=self.cancel_at is not None,
                     reason=reason, stop_reason='', **axes_now)
        if (self.disconnect_bt and not terminal and frame['stage'] == 'following'
                and any(abs(v) > .05 for v in frame['velocity'] or ())):
            # Disconnect only our observer's TCPROS subscriber. Keep the
            # independent hold and carrier feedback channels intact.
            self.bt_subscription.unregister()
            self.subs.remove(self.bt_subscription)
            self.disconnect_bt = False
            frame['reason'] = 'bt_link_disconnected'
        if self.fixture and not self.crossing and not terminal and frame['stage'] == 'following':
            if frame['pose'] and frame['velocity'] and frame['velocity'][0] < -.05:
                # Moving box crosses the first free-route leg (upper level).
                # One fixture heartbeat remains the sole obstacle publisher.
                x, y, z = frame['pose']
                self.crossing = dict(id='crossing', map=self.map_ref, stamp=packet['source_ms']/1000.,
                                     min=[x-1.4, y-.45, z], max=[x-1.2, y-.25, z+.5],
                                     velocity=[0., .45, 0.])
                self.fixture.obstacle_json = json.dumps([self.crossing])
                frame['reason'] = 'obstacle_injected'
        if self.crossing:
            frame['crossing'] = self.crossing
        if terminal:
            frame.update(terminal)
            if now - self.last >= TTL:
                frame['nodes'] = [dict(n, status='unknown') for n in bt['nodes']]
                frame.update(local='unknown', tracking='unknown', path_version=None, route_id=None,
                             **{'global': 'unknown'})
        self.projector.apply(frame)
        self.stream.write(json.dumps(frame, ensure_ascii=False, allow_nan=False) + '\n')
        self.stream.flush()
        atomic_snapshot(self.directory / 'projection.json', self.projector.snapshot(stamp))

    def before_dispatch(self):
        deadline = time.monotonic() + TTL
        self.drain()
        while not self.packet and time.monotonic() < deadline:
            time.sleep(.03)
            self.drain()
        if not self.packet or time.monotonic() - self.last >= TTL:
            raise RuntimeError('no fresh BT observation before dispatch')
        if self.failure:
            raise RuntimeError(self.failure)
        if (self.directory / 'cancel.request').is_file():
            self.failure = 'cancelled_before_dispatch'
            raise RuntimeError(self.failure)

    def poll(self):
        self.drain()
        now = time.monotonic()
        if now - self.last >= TTL:
            self.failure = 'bt_stream_lost'
        local = self.sample('local', now, {})
        if (local.get('stop') and local.get('latched')
                and local.get('reason') in ('E_LOCAL_COLLISION', 'E_TRAV_VIEW_BLOCKED')):
            self.failure = 'local planner refused: ' + local['reason']
        if not self.cancel_at and (self.directory / 'cancel.request').is_file():
            self.cancel_at = now
            self.cancel.publish('1:all:console')
        if self.cancel_at and not self.failure:
            bt = self.packet['status'] if self.packet else {}
            if bt.get('cancel_origin') == 'operator' and bt.get('cancel_ack') == 'cancelled':
                self.failure = 'cancelled'
            elif now - self.cancel_at > 3:
                self.failure = 'cancel_unacknowledged'
        return bool(self.failure)

    def arrival_confirmed(self):
        if self.failure or self.cancel_at or not self.packet or time.monotonic() - self.last >= TTL:
            return False
        bt = self.packet['status']
        return (bt['outcome'] == 'reached' and bt['current_seq'] == bt['outcome_seq']
                and not bt['leg_active'] and not bt['queue_depth'])

    def finish(self, arrived, error):
        from app_runner_execute import carrier_velocity_stopped
        start = time.monotonic()
        confirmed = False
        try:
            while time.monotonic() - start < 2:
                self.drain()
                now = time.monotonic()
                mux = self.sample('mux', now, {})
                carrier = self.sample('carrier', now, {})
                if (self.packet and self.samples.get('mux', (0,))[0] > start
                        and self.samples.get('carrier', (0,))[0] > start
                        and mux.get('hold') is True and carrier.get('ok') is True
                        and carrier_velocity_stopped(carrier)):
                    confirmed = True
                    break
                time.sleep(.03)
            reason = self.failure or error or ('arrived' if arrived else 'timeout')
            if self.packet:
                stage = 'arrived' if arrived and not error else 'failed'
                if reason in ('cancelled', 'cancelled_before_dispatch'):
                    stage = 'cancelled'
                self.record(now, reason, terminal=dict(
                    stage=stage if confirmed else 'stop_unconfirmed',
                    safety='stopped' if confirmed else 'stop_unconfirmed',
                    stop_reason=reason, terminal=True, confirmed=confirmed))
            return dict(confirmed=confirmed, reason=reason, frames=self.seq,
                        carrier=carrier, mux=mux, tree_sha256=self.tree)
        finally:
            for sub in self.subs:
                sub.unregister()
            self.stream.close()


if __name__ == '__main__':
    sys.path.insert(0, str(ROOT / 'navigation/platform/nav_platform/framework/nodes'))
    from app_runner_execute import main
    from functools import partial
    import argparse
    parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    faults = parser.add_mutually_exclusive_group()
    faults.add_argument('--crossing', action='store_true')
    faults.add_argument('--disconnect-bt', action='store_true')
    options, remaining = parser.parse_known_args()
    sys.argv[1:] = remaining
    sys.exit(main(observer_factory=partial(Run, **vars(options))))
