"""Only the declared world and verified Gazebo collections are addressable."""
import json
from pathlib import Path

from nav_platform.assembly.catalog import digest
from targets.gazebo.maps import world
from targets.gazebo.maps.collections import local
from targets.gazebo.operations.patrol import _surface, normalize, validate_document


class Scenario:
    domain = 'gazebo'
    drafts = 'tasks'
    sources = dict(mapping='declared_geometry', localization='isolated_pose')
    estimators = {}

    def __init__(self, root, selection):
        self.root = Path(root).resolve()
        self.store = local(self.root, Path('data/gazebo'))
        self.identity = world.resolve(self.root, selection)[0]

    def capture(self, directory, capture_id, inputs):
        # A declared world is already a geometry source. Archive the exact input.
        ref, support, _, _ = world.resolve(self.root, self.identity['selection'])
        if ref != self.identity:
            raise ValueError('world changed')
        path = directory / 'geometry.json'
        path.write_text(json.dumps(support, allow_nan=False))
        return dict(capture_id=capture_id, world=ref, raw_sha256=digest(support))

    def build(self, directory):
        meta = json.loads((directory / 'manifest.json').read_bytes())
        support = json.loads((directory / 'geometry.json').read_bytes())
        if (meta['world'] != self.identity or meta['raw_sha256'] != digest(support)
                or support != world.resolve(self.root, self.identity['selection'])[1]):
            raise ValueError('invalid world geometry')
        return self.identity

    def activate(self, ref):
        world.validate(self.root, ref)
        if ref != self.identity:
            raise ValueError('different world')
        _, support, _, app = world.resolve(self.root, ref['selection'])
        graph = json.loads((self.root / app['graph']).read_bytes())
        config = next(n['params'] for n in graph['instances'] if n['id'] == 'global')
        self.params = {k: config[k] for k in
                       ('budget', 'robot_radius_m', 'robot_height_m', 'min_clearance_m')}
        self.mapping = support
        self.prior = ref

    def visits(self, task):
        validate_document(self.root, task)
        if task['world'] != self.identity:
            raise ValueError('wrong world')
        route = normalize(task['route'])

        def point(pose, dwell_s=0):
            return dict(pose=pose, layer=_surface(self.mapping, pose, '巡航点'), dwell_s=dwell_s)

        return (point(task['initial_pose']), [point(**p) for p in route['waypoints']], route['laps'])
