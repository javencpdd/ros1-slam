"""Gazebo-only map identity. Resolve paths from trusted world definitions."""
import hashlib
import json
from pathlib import Path

from targets.gazebo.maps import collections as library

SCENE = Path(library.BT_APP_TEMPLATE).parents[1]


def _declared(root):
    def read(name):
        return json.loads((root / SCENE / name).read_bytes())

    app = read('apps/upstairs_bt.yaml')
    registry = read('registry.json')
    task = read('tasks/upstairs.json')
    raw = (root / SCENE / 'maps/open.json').read_bytes()
    support = json.loads(raw)
    ref = {'map_id': 'two_floor_nav', 'map_version': 1}
    if (registry['schema'] != 'map_registry/v1' or len(registry['maps']) != 1
            or registry['maps'][0]['sha256'] != hashlib.sha256(raw).hexdigest()
            or registry['maps'][0]['path'] != str(SCENE / 'maps/open.json')
            or registry['maps'][0]['map_id'] != ref['map_id'] or registry['maps'][0]['version'] != 1
            or support.get('kind') != 'support_map' or support['frame'] != 'map'
            or support['source']['uri'] != 'scene://two_floor_nav/geometry'
            or any(support[k] != v for k, v in ref.items())
            or app['execution_mode'] != 'simulation' or app['carrier']['backend'] != 'gazebo'
            or app['carrier']['world'] != library.world_spec('open.world')['path']
            or app['map'] != {'id': ref['map_id'], 'version': 1}
            or app['map_registry'] != str(SCENE / 'registry.json')
            or app['graph'] != str(SCENE / 'graphs/navigation_bt.yaml')
            or app['task'] != str(SCENE / 'tasks/upstairs.json') or task['map'] != ref):
        raise ValueError('two_floor_nav scene mismatch')
    return support, task, app


def resolve(root, request):
    root = Path(root).resolve()
    if not isinstance(request, dict) or any(k in request for k in
            ('schema', 'site_sha256', 'survey', 'source', 'layers', 'pair_id', 'site_id')):
        raise ValueError('需要 Gazebo 场景选择，不能直接使用地图或任务文档')
    if any(k in request for k in ('app', 'task', 'map_json')):
        support, task, app = library.selected_files(root, request)
        selection = {k: request[k] for k in ('app', 'task', 'map_json')}
    else:
        support, task, app = _declared(root)
        selection = {}
    world = root / app['carrier']['world']
    ref = dict(schema='gazebo.world/v1', world=world.name, map_id=support['map_id'],
               map_version=support['map_version'], world_sha256=library.file_sha256(world),
               selection=selection)
    for key in ('world', 'map_id', 'map_version'):
        if key in request and request[key] != ref[key]:
            raise ValueError('Gazebo world reference mismatch')
    # Bind the resolved inputs, never accept a user-supplied path as a scene.
    payload = json.dumps([support, task, app], sort_keys=True, allow_nan=False)
    ref['inputs_sha256'] = hashlib.sha256(payload.encode()).hexdigest()
    return ref, support, task, app


def validate(root, ref):
    if (not isinstance(ref, dict) or ref.get('schema') != 'gazebo.world/v1'
            or type(ref.get('map_version')) is not int or not isinstance(ref.get('selection'), dict)
            or ref != resolve(root, ref['selection'])[0]):
        raise ValueError('需要与 Gazebo 世界和地图版本一致的引用')
