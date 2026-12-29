"""Read-only projection. Replay uses record time, live views use the session clock."""
from copy import deepcopy


class Projector:
    def __init__(self):
        self.frame = None
        self.conflict = False

    def apply(self, event):
        previous = self.frame
        full = 'nodes' in event
        if previous and (event['domain'], event['task_session']) != (
                previous['domain'], previous['task_session']):
            raise ValueError('foreign stream')
        if previous and event['seq'] <= previous['seq']:
            raise ValueError('stale event')
        if not full and (not previous or self.conflict or event['seq'] != previous['seq'] + 1
                         or event['tree_sha256'] != previous['tree_sha256']):
            self.conflict = True
            raise ValueError('snapshot required')
        frame = deepcopy(event)
        if full:
            nodes = frame['nodes']
            if len({n['id'] for n in nodes}) != len(nodes):
                self.conflict = True
                raise ValueError('duplicate node')
        else:
            frame['nodes'] = deepcopy(previous['nodes'])
            if 'node' in frame:
                delta = frame['node']
                item = next((n for n in frame['nodes'] if n['id'] == delta['id']), None)
                if not item or item['status'] != delta['before']:
                    self.conflict = True
                    raise ValueError('node conflict')
                item['status'] = delta['after']
        self.frame, self.conflict = frame, False

    def snapshot(self, now_ms):
        frame = deepcopy(self.frame)
        if not frame:
            return dict(observation='unconnected', nodes=[])
        if self.conflict or not frame['time_ms'] <= now_ms < frame['expires_ms']:
            frame['observation'] = 'conflict' if self.conflict else 'expired'
            for key in ('stage', 'global', 'local', 'tracking', 'safety', 'localization'):
                frame[key] = 'unknown'
            frame['pose'] = None
            for item in frame['nodes']:
                item['status'] = 'unknown'
        else:
            frame['observation'] = 'current'
        return frame


def replay(events):
    projection = Projector()
    for event in events:
        projection.apply(event)
        yield projection.snapshot(event['time_ms'])
