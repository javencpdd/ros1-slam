"""One-way offline import of registered Gazebo captures into an empty store."""
import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from targets.gazebo.maps import collections as maps


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, indent=2, allow_nan=False, ensure_ascii=False)
        stream.write('\n')


def copy_capture(root, stage, ref):
    src = maps._resolve_collection_map(root, ref, 'data/maps/collections')
    world = maps.world_spec(src['world_file'])
    maps.capture_metadata(src, world)
    if not maps.local(root, world['path']).is_file():
        raise ValueError('missing registered world')
    dest = stage / maps.COLLECTIONS_REL / ref
    dest.mkdir(parents=True)
    (dest / 'info.json').write_bytes(src['info_bytes'])
    shutil.copyfile(src['pcd'], dest / src['pcd_name'])
    if maps.file_sha256(dest / src['pcd_name']) != src['info']['sha256']:
        shutil.rmtree(dest)
        raise ValueError('capture digest mismatch')


def copy_entry(root, stage, entry):
    mid, version = entry['map_id'], entry['version']
    world = maps.world_spec(entry['world'])
    if (not maps.MAP_ID_RE.fullmatch(mid) or type(version) is not int or version < 1
            or entry['world_path'] != world['path'] or entry['frame'] != 'map'):
        raise ValueError('wrong simulation identity')
    stem = '%s_v%d' % (mid, version)
    for key, suffix in [('path', '.json'), ('task', '_task.json'), ('bt_app', '_bt_app.yaml')]:
        if entry[key] != 'data/maps/generated/' + stem + suffix:
            raise ValueError('unexpected legacy path')
    app = json.loads(maps.local(root, entry['bt_app']).read_bytes())
    legacy = maps._bt_app(root, mid, version, world, entry['task'])
    legacy['map_registry'] = 'data/maps/registry.json'
    legacy['carrier']['model_path'] = 'data/maps/worlds'
    if app != legacy:
        raise ValueError('unknown legacy app')
    new = dict(entry, path=maps.GENERATED_REL + '/' + stem + '.json',
               task=maps.TASKS_REL + '/' + stem + '_task.json',
               bt_app=maps.GENERATED_REL + '/' + stem + '_bt_app.yaml')
    # Verify the candidate in isolation. A rejected map must leave no task behind.
    with tempfile.TemporaryDirectory(dir=stage) as directory:
        temp = Path(directory)
        for key in ('path', 'task'):
            shutil.copyfile(maps.local(root, entry[key]), temp / key)
        write(temp / 'bt_app', maps._bt_app(root, mid, version, world, new['task']))
        new.update(task_sha256=maps.file_sha256(temp / 'task'), app_sha256=maps.file_sha256(temp / 'bt_app'))
        if maps.file_sha256(temp / 'path') != new['sha256']:
            raise ValueError('wrong map digest')
        source = maps._resolve_collection_map(stage, new['capture']['id'])
        capture = maps.capture_metadata(source, world)
        if capture != new['capture']:
            raise ValueError('wrong capture')
        maps.verify_generated(new, *[json.loads((temp / k).read_bytes()) for k in ('path', 'task', 'bt_app')],
                              capture, maps.file_sha256(source['info_path']))
        for key in ('path', 'task', 'bt_app'):
            (temp / key).rename(stage / new[key])
    maps.verified_files(stage, new)
    return new


def migrate(root):
    root = Path(root).resolve()
    dest = maps.local(root, 'data/gazebo')
    if dest.exists():
        raise FileExistsError('refusing to replace an existing Gazebo store')
    registry = json.loads(maps.local(root, 'data/maps/registry.json').read_bytes())
    if registry['schema'] != 'map_registry/v1' or not isinstance(registry['maps'], list):
        raise ValueError('wrong registry')
    report = {'captures': [], 'maps': [], 'excluded': []}
    entries = []
    archive = maps.local(root, 'data/maps/collections')
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix='.gazebo-import-') as temporary:
        stage = Path(temporary)
        for folder in ('collections', 'generated', 'tasks', 'runs', 'bags'):
            (stage / 'data/gazebo' / folder).mkdir(parents=True)
        for path in sorted(archive.glob('*/*')):
            ref = path.relative_to(archive).as_posix()
            try:
                copy_capture(root, stage, ref)
                report['captures'].append(ref)
            except (TypeError, KeyError, ValueError, FileNotFoundError) as error:
                report['excluded'].append([ref, str(error)])
        for item in registry['maps']:
            name = item.get('map_id', '') if isinstance(item, dict) else ''
            try:
                if not isinstance(item, dict) or item.get('selfbuilt') is not True:
                    raise ValueError('not a registered simulation capture')
                if any((e['map_id'], e['version']) == (name, item['version']) for e in entries):
                    raise ValueError('duplicate map')
                entries.append(copy_entry(root, stage, item))
                report['maps'].append(name)
            except (TypeError, KeyError, AttributeError, ValueError, FileNotFoundError) as error:
                report['excluded'].append([name, str(error)])
        write(stage / maps.REGISTRY_REL, dict(schema='map_registry/v1', maps=entries))
        write(stage / 'data/gazebo/import.json', report)
        if not report['captures']:
            raise ValueError('no valid Gazebo captures, store unchanged')
        if dest.exists() or dest.is_symlink():
            raise FileExistsError(dest)
        (stage / 'data/gazebo').rename(dest)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    print(json.dumps(migrate(parser.parse_args().root), indent=2, ensure_ascii=False))
