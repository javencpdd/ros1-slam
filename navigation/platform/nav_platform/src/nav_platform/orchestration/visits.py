"""Execute one ordered mission through the native patrol tree, with trusted feedback."""
import math
import uuid

from nav_platform.orchestration.recording import append, save


def require(condition, message):
    if not condition:
        raise ValueError(message)


def vector(value, count):
    return (isinstance(value, list) and len(value) == count and
            all(type(x) in (int, float) and math.isfinite(x) for x in value))


def near(a, b):
    return (math.dist(a[:3], b[:3]) <= .2 and abs(a[2]-b[2]) <= .02
            and abs(math.atan2(math.sin(a[3]-b[3]), math.cos(a[3]-b[3]))) <= .2)


def plan(target, start, end, layer=None):
    import support_planner
    result = support_planner.plan(target.mapping, start[:3], end['pose'][:3],
                                  start_surface_id=layer, goal_surface_id=end['layer'],
                                  **target.params)
    require(result['ok'] and len(result['path']) >= 2, 'no global path')
    return result['path']


class Visits:
    """Only the adapter can supply feedback. No receipt is an operator intent."""
    running = finished = False
    stop = None
    dispatch = None
    deadline = 0
    last_sample = -1
    last_receipt = -1
    fresh_sample = False
    stopped = arrived = False
    pending = None
    reason = 'ready'

    def __init__(self, record, target, port, lease_ms, reference_points):
        self.reference_points = reference_points
        self.record, self.target, self.port = record, target, port
        self.clock, self.emit, self.state = record.clock, record.emit, record.state
        self.lease_ms = lease_ms
        self.stops = []

    def sample(self, sample):
        if sample is None:
            return
        now = self.clock()
        stamp, source = sample['time_ms'], sample['source_ms']
        require(type(stamp) is int and type(source) is int and
                0 <= now-stamp < 1000 and stamp >= self.last_sample, 'input_expired')
        previous = self.state['source_ms']
        require(previous is None or source >= previous, 'clock_reversed')
        require(sample['session'] == self.record.session and
                sample['map_sha256'] == self.state['map_sha256'], 'input_identity')
        require(sample['converged'] is True and vector(sample['pose'], 4), 'localization_lost')
        if previous is not None and source == previous:
            return  # frozen simulation clock cannot extend the watchdog
        self.last_sample, self.deadline = stamp, stamp+1000
        self.state.update(source_ms=source, localization='valid', pose=list(sample['pose']),
                          measured_ms=stamp)
        append(self.record.path / 'trace.jsonl', sample)
        return True

    def check(self, execute=False):
        require(self.state['localization'] == 'valid' and self.clock() < self.deadline,
                'input_expired')
        if execute:
            require(self.clock() < self.lease_ms and self.port.permit(self.record.session) is True,
                    'permission_lost')

    def begin(self, visits, laps):
        self.check(True)
        self.points, self.width = visits*laps, len(visits)
        self.running = True
        self.emit('accepted', stage='accepted', goals_total=len(self.points))
        self._next(0)

    def _next(self, index, retry=False):
        self.goal = self.points[index]
        self.dispatch, self.stop = None, None
        self.stopped = self.arrived = False
        self.pending = None
        self.reason = 'replan' if retry else 'next_goal'
        self.emit(self.reason, goal_index=index+1, point=index % self.width + 1,
                  lap=index // self.width + 1, attempt=self.state['attempt']+1 if retry else 1,
                  path_version=self.state['path_version']+1, stage='planning',
                  path_state='requested', stop_id=None, stop_reason=None, dwell_until_ms=None,
                  safety='inhibited', tracking='idle',
                  **{'global': 'replanning' if retry else 'planning', 'local': 'idle'})
        self._tick(True)

    def _identity(self):
        return {k: self.state[k] for k in ('domain', 'task_session', 'task_mission', 'revision',
                                           'map_sha256', 'goal_index', 'attempt', 'path_version')}

    def _leaf(self, name):
        s = self.state
        if name == 'Cancelled':
            return 'SUCCESS' if self.pending else 'FAILURE'
        if name == 'Localized':
            self.check(True)
        elif name == 'Plan':
            try:
                self.path = plan(self.target, s['pose'], self.goal)
            except Exception:
                self.emit('global_failed', path_state='failed', **{'global': 'failed'})
                raise
            self.emit('global_ready', path_state='ready', stage='local_planning',
                      **{'global': 'ready', 'local': 'planning'})
        elif name == 'Follow':
            # This port replays task sequencing without a running ROS planner.
            # Label only the SCAN input reference, never a computed local trajectory.
            try:
                valid_until = self.clock()/1000. + 1.
                reference = self.reference_points(self.path, s['pose'][:3], self.path[-1][:3])
                require(len(reference) >= 2 and all(vector(list(p), 3) for p in reference),
                        'invalid_scan_reference')
            except Exception:
                self.emit('local_failed', **{'local': 'failed'})
                raise
            self.emit('reference_ready', **{'local': 'reference_only'})
            self.dispatch = dict(self._identity(), dispatch_id=uuid.uuid4().hex)
            command = dict(identity=self.dispatch, path=self.path, goal=self.goal,
                           reference=reference, valid_until=valid_until)
            self.check(True)
            require(self.clock()/1000. < valid_until, 'stale_reference')
            self.sent_at = self.clock()
            self.port.dispatch(command)
            append(self.record.path / 'route.jsonl', command)
            self.leg_deadline = self.clock()+60000
            self.emit('dispatched', stage='executing', safety='permitted', tracking='waiting')
        elif name == 'Arrival':
            if not self.arrived:
                return 'RUNNING'
        elif name == 'Stop':
            if not self.stop:
                self._brake('arrival')
            if not self.stopped:
                return 'RUNNING'
            # A sample at brake request time may still be within the watchdog
            # window when the stop ack arrives. It cannot authorize a retry.
            if self.pending == 'replan' and not self._measured_since(self.confirmed_at):
                return 'RUNNING'
        elif name == 'Dwell':
            if not self._measured_since(self.dwell_until):
                return 'RUNNING'
            require(near(s['pose'], self.goal['pose']), 'moved_during_dwell')
        else:
            raise ValueError('unrecognized leaf')
        return 'SUCCESS'

    def _measured_since(self, boundary):
        return self.fresh_sample and self.last_sample >= boundary and self.last_sample > self.stop_at

    def _tick(self, reset=False):
        result = self.record.tree.tick(self._leaf,
            lambda change: self.emit(self.reason, node=change), reset)
        if result == 'FAILURE':
            raise ValueError('tree_failure')
        if result != 'SUCCESS':
            return
        require(self.stopped, 'unconfirmed stop')
        index = self.state['goal_index']-1
        if self.pending == 'replan':
            self._next(index, True)
        elif self.pending:
            self._finish(self.pending)
        elif index+1 == len(self.points):
            self._finish('completed')
        else:
            self._next(index+1)

    def _brake(self, reason):
        self.stop = dict(self._identity(), stop_id=uuid.uuid4().hex)
        self.stop_at, self.stopped = self.clock(), False
        self.state.update(stop_id=self.stop['stop_id'], safety='stop_pending',
                          stage='stopping', stop_reason=reason, tracking='braking')
        self.port.stop(dict(self.stop))
        self.emit(reason, **{'local': 'braking'})

    def interrupt(self, reason, outcome='aborted'):
        if not self.running or self.pending in ('aborted', 'cancelled'):
            return
        self.reason, self.pending = reason, outcome
        if outcome != 'replan':
            self.state['cancel_latched'] = True
        try:
            self._brake(reason)
            self._tick(True)
        except Exception as error:
            self._finish('stop_unconfirmed', str(error))

    def _receipt(self, receipt):
        if not receipt:
            return
        ident = self.stop or self.dispatch
        stamp = receipt.get('time_ms')
        if (not ident or receipt.get('identity') != ident or type(stamp) is not int
                or not 0 <= self.clock()-stamp < 1000 or stamp <= self.last_receipt
                or stamp < (self.stop_at if self.stop else self.sent_at)):
            self.emit('ignored_receipt')
            return
        self.last_receipt = stamp
        kind = receipt['kind']
        if self.stop:
            if (kind == 'stopped' and not self.stopped and receipt.get('cancel_ack') is True
                    and vector(receipt.get('velocity'), 3)
                    and max(map(abs, receipt['velocity'])) <= .001):
                self.stopped = True
                self.stops.append(receipt)
                self.confirmed_at = self.clock()
                self.dwell_until = self.confirmed_at + round(self.goal['dwell_s']*1000)
                self.emit('stop_confirmed', safety='stopped', tracking='stopped',
                          cancel_ack=self.state['cancel_latched'], **{'local': 'stopped'})
                if not self.pending:
                    self.emit('dwell', stage='dwell', dwell_until_ms=self.dwell_until)
        elif kind == 'tracking':
            self.emit('tracking', tracking='active', **{'local': 'following'})
        elif kind == 'blocked':
            if self.state['attempt'] >= 2:
                self.interrupt('retry_exhausted')
            else:
                self.interrupt('blocked', 'replan')
        elif kind == 'arrived' and near(self.state['pose'], self.goal['pose']):
            self.arrived = True
            self.emit('arrived', stage='arrived')

    def poll(self):
        if self.finished:
            return
        try:
            if self.pending not in ('aborted', 'cancelled'):
                self.check(self.running)
                self.fresh_sample = bool(self.sample(self.port.sample()))
                self.check(self.running)
            if self.running:
                if self.stop and not self.stopped and self.clock()-self.stop_at >= 2000:
                    return self._finish('stop_unconfirmed')
                if not self.stop and self.clock() >= self.leg_deadline:
                    self.interrupt('arrival_timeout')
                self._receipt(self.port.receipt())
                if self.running:
                    self.reason = 'feedback'
                    self._tick()
        except Exception as error:
            if self.pending in ('aborted', 'cancelled'):
                self._finish('stop_unconfirmed', str(error))
            else:
                if str(error) != 'permission_lost':
                    self.state['localization'] = 'lost'
                self.interrupt(str(error))

    def _finish(self, outcome, error=None):
        self.running, self.finished = False, True
        if outcome == 'stop_unconfirmed':
            self.state.update(safety=outcome, cancel_latched=True)
        self.emit(error or outcome, full=True, stage=outcome)
        save(self.record.path / 'stop.json', dict(receipts=self.stops, last_request=self.stop,
                                                  confirmed=self.stopped))
        save(self.record.path / 'result.json', self.record.snapshot())
