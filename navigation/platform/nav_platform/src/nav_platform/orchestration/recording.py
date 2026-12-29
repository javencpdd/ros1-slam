"""One append-only event stream and immutable artifacts per operation session."""
from copy import deepcopy
import json
import os
from pathlib import Path
import uuid

from nav_observation.projector import Projector
from nav_platform.assembly.catalog import digest


def save(path, value):
    data = json.dumps(value, allow_nan=False, ensure_ascii=False, sort_keys=True)
    with path.open('x') as stream:
        stream.write(data + '\n')
        stream.flush()
        os.fsync(stream.fileno())


def append(path, value):
    with path.open('a') as stream:
        stream.write(json.dumps(value, allow_nan=False, ensure_ascii=False) + '\n')


class Recording:
    def __init__(self, target, tree, clock, resolved):
        self.clock, self.tree = clock, tree
        self.session = uuid.uuid4().hex
        self.path = target.store / 'runs' / self.session
        if self.path.resolve() != self.path:
            raise ValueError('linked run directory')
        self.path.mkdir(mode=0o700, parents=True, exist_ok=False)
        self.events = []
        self.view = Projector()
        self.state = dict(domain=target.domain, task_session=self.session, task_mission=None,
                          revision=0, map_sha256=None, tree_sha256=tree.digest,
                          assembly_sha256=digest(resolved), lap=0, point=0, goal_index=0,
                          goals_total=0, attempt=0, path_version=0, path_state='none',
                          cancel_ack=False, cancel_latched=False, localization='uninitialized',
                          pose=None, stage='standby', tracking='idle', safety='inhibited',
                          stop_reason=None, stop_id=None, source_ms=None, **{'global': 'idle',
                                                                           'local': 'idle'})
        save(self.path / 'resolved.json', dict(**resolved, **self.state, nodes=list(tree.nodes.values())))
        self.last_full = 0
        self.emit('opened', full=True)

    def emit(self, reason, node=None, full=False, **changes):
        self.state.update(changes)
        now = self.clock()
        event = dict(self.state, seq=len(self.events)+1, reason=reason,
                     time_ms=now, expires_ms=now+1500)
        if node:
            event['node'] = node
        if full:
            event['nodes'] = deepcopy(list(self.tree.nodes.values()))
            self.last_full = now
        self.view.apply(event)
        append(self.path / 'events.jsonl', event)
        self.events.append(event)

    def heartbeat(self):
        if self.clock() - self.last_full >= 500:
            self.emit('heartbeat', full=True)

    def snapshot(self):
        return self.view.snapshot(self.clock())
