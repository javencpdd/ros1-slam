"""Resolve and verify immutable support-map assets by identity and version."""
import hashlib
import json
import os
from pathlib import Path


class RegistryError(Exception):
    def __init__(self, code, detail):
        super().__init__(code + ': ' + detail)
        self.code = code
        self.detail = detail


def _asset_root():
    override = os.environ.get('NAV_ASSET_ROOT') or os.environ.get('ROS1_SLAM_ROOT')
    if override:
        return Path(override).resolve()
    for parent in Path(__file__).resolve().parents:
        if (parent / 'data/maps').is_dir() and (parent / 'navigation').is_dir():
            return parent
    return None


def asset_path(value, root=None):
    path = Path(value)
    if path.is_absolute():
        return path.resolve()
    sim_root = os.environ.get('V8_SIM_ROOT')
    if sim_root and path.parts[:1] == ('sim_ws',):
        return (Path(sim_root) / 'ws' / Path(*path.parts[1:])).resolve()
    root = Path(root) if root is not None else _asset_root()
    if root is None:
        raise FileNotFoundError('map asset root not configured for %s' % value)
    return (root / path).resolve()


def resolve_map_path(value, root=None):
    path = asset_path(str(value or ''), root)
    if not path.is_file():
        raise FileNotFoundError('map_json not found: %s' % path)
    return str(path)


def load_registry(path=None, root=None):
    explicit = path or os.environ.get('NAV_MAP_REGISTRY_PATH')
    try:
        path = Path(explicit) if explicit else asset_path('data/maps/registry.json', root)
    except FileNotFoundError as error:
        raise RegistryError('E_MAP_REGISTRY', str(error)) from error
    if not path.is_file():
        raise RegistryError('E_MAP_REGISTRY', 'registry missing: %s' % path)
    value = json.loads(path.read_text(encoding='utf-8'))
    if value.get('schema') != 'map_registry/v1' or not isinstance(value.get('maps'), list):
        raise RegistryError('E_MAP_REGISTRY_SCHEMA', str(path))
    ids = set()
    for entry in value['maps']:
        for key in ('map_id', 'version', 'path', 'sha256'):
            if key not in entry:
                raise RegistryError('E_MAP_REGISTRY_ENTRY', '%s missing %s' % (entry, key))
        key = (entry['map_id'], int(entry['version']))
        if key in ids:
            raise RegistryError('E_MAP_REGISTRY_DUP', '%s@%s' % key)
        ids.add(key)
    return value


def resolve_entry(registry, map_id, version=None):
    matches = [entry for entry in registry['maps'] if entry['map_id'] == map_id]
    if version is not None:
        matches = [entry for entry in matches if int(entry['version']) == int(version)]
    if not matches:
        raise RegistryError('E_MAP_NOT_FOUND', '%s@%s' % (map_id, version))
    return sorted(matches, key=lambda item: int(item['version']))[-1]


def load_map(entry, root=None):
    try:
        path = asset_path(entry['path'], root)
    except FileNotFoundError as error:
        raise RegistryError('E_MAP_FILE', str(error)) from error
    if not path.is_file():
        raise RegistryError('E_MAP_FILE', str(path))
    value = json.loads(path.read_text(encoding='utf-8'))
    if value.get('map_id') != entry['map_id'] or int(value.get('map_version')) != int(entry['version']):
        raise RegistryError('E_MAP_ID_VERSION',
                            'registry %s@%s != file %s@%s'
                            % (entry['map_id'], entry['version'],
                               value.get('map_id'), value.get('map_version')))
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    if entry.get('sha256') and sha != entry['sha256']:
        raise RegistryError('E_MAP_SHA', '%s sha256 mismatch' % entry['map_id'])
    # ★坐标系是资产身份的一部分★：文件必须声明 map 系，条目若写了 frame 也必须一致。
    frame = value.get('frame')
    if frame != 'map':
        raise RegistryError('E_MAP_FRAME',
                            '%s frame=%r (expect map)' % (entry['map_id'], frame))
    if entry.get('frame') and entry.get('frame') != frame:
        raise RegistryError('E_MAP_FRAME_ENTRY',
                            '%s registry frame=%r != file frame=%r'
                            % (entry['map_id'], entry.get('frame'), frame))
    return value, path, sha


def get_map(map_id, version=None, registry_path=None, root=None):
    registry = load_registry(registry_path, root=root)
    entry = resolve_entry(registry, map_id, version)
    value, path, sha = load_map(entry, root)
    return dict(entry), value, path, sha
