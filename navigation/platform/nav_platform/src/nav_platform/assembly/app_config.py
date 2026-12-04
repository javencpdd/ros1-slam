"""Navigation app config: graph + registry map + navigation_task + algorithm configs."""
import json
import os
from pathlib import Path


from nav_maps import registry as map_registry
import sys
from nav_platform.assembly import paths
from nav_platform.assembly import surface_resolver
from nav_platform.assembly import execution

ROOT = paths.repo_root(__file__, allow_git=False)
APP_SCHEMA = 'navigation_app/v1'
INSTALLED_PACKAGES = {
    ('navigation', 'platform', 'nav_platform'): 'nav_platform',
    ('navigation', 'platform', 'nav_bt'): 'nav_bt',
    ('subprojects', 'simulation', 'ws', 'src', 'v8_simulation'): 'v8_simulation',
}
LOCALIZATION_SOURCES = ('carrier', 'sim_gt', 'faster_lio', 'ndt')
CARRIER_BACKENDS = ('gazebo', 'kinematic', 'lite3')


class AppError(Exception):
    def __init__(self, code, detail):
        super().__init__(code + ': ' + detail)
        self.code = code
        self.detail = detail


def _path(value, root):
    text = str(value)
    if text.startswith('$(find '):
        return value          # roslaunch 宏，交给 launch 解析；不能当相对路径拼接
    path = Path(value)
    if path.is_absolute():
        return path
    prefix = os.environ.get('NAV_INSTALL_PREFIX')
    if prefix:
        for source, package in INSTALLED_PACKAGES.items():
            if path.parts[:len(source)] == source:
                suffix = path.parts[len(source):]
                if '..' in suffix:
                    raise AppError('E_APP_PATH', text)
                return Path(prefix) / 'share' / package / Path(*suffix)
    sim_root = os.environ.get('V8_SIM_ROOT')
    if sim_root and path.parts[:1] == ('sim_ws',):
        return Path(sim_root) / 'ws' / Path(*path.parts[1:])
    return root / path


def load_app(path, root=None):
    root = Path(root or ROOT)
    path = Path(path)
    if not path.is_file():
        raise AppError('E_APP_MISSING', str(path))
    from nav_platform.assembly.config import load_yaml
    app, _ = load_yaml(path)
    if not isinstance(app, dict) or app.get('schema') != APP_SCHEMA:
        raise AppError('E_APP_SCHEMA', str(path))
    execution.context(app)
    for key in ('name', 'graph', 'map', 'task', 'localization', 'carrier'):
        if key not in app:
            raise AppError('E_APP_FIELD', 'missing ' + key)
    source = app['localization'].get('source')
    if source not in LOCALIZATION_SOURCES:
        raise AppError('E_APP_LOCALIZATION', repr(source))
    backend = app['carrier'].get('backend')
    if backend not in CARRIER_BACKENDS:
        raise AppError('E_APP_CARRIER', repr(backend))
    map_spec = app['map']
    asset_root = Path(os.environ.get('NAV_ASSET_ROOT') or root)
    entry, map_value, map_path, map_sha = map_registry.get_map(
        map_spec.get('id') or map_spec.get('map_id'), map_spec.get('version'),
        registry_path=_path(app['map_registry'], root) if app.get('map_registry') else None,
        root=asset_root)
    task_path = _path(app['task'], root)
    task = json.loads(task_path.read_text(encoding='utf-8'))
    task_map = task.get('map') or {}
    if task_map.get('map_id') != entry['map_id'] or int(task_map.get('map_version')) != int(entry['version']):
        raise AppError('E_APP_TASK_MAP', 'task map does not match app map')
    resolved_task, meta = surface_resolver.resolve_task(task, map_value)
    graph_path = _path(app['graph'], root)
    if not graph_path.is_file():
        raise AppError('E_APP_GRAPH', str(graph_path))
    loc_graph = app['localization'].get('graph')
    loc_graph_path = _path(loc_graph, root) if loc_graph else None
    if source != 'carrier' and loc_graph_path is not None and not loc_graph_path.is_file():
        raise AppError('E_APP_LOC_GRAPH', str(loc_graph_path))
    return {
        'app': app, 'app_path': path, 'root': root,
        'map_entry': entry, 'map_value': map_value, 'map_path': map_path, 'map_sha256': map_sha,
        'task': task, 'task_resolved': resolved_task, 'task_meta': meta, 'task_path': task_path,
        'graph_path': graph_path if source == 'carrier' or loc_graph_path is None else loc_graph_path,
        'carrier_graph_path': graph_path, 'localization_graph_path': loc_graph_path,
    }
