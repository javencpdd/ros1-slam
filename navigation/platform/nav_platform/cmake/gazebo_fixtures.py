"""Filter legacy launch declarations inside the freshly installed Gazebo package."""
import json
from pathlib import Path
import sys

import yaml


def filter_fixtures(share):
    if share.parts[-2:] != ('share', 'nav_platform') or share.resolve() != share:
        raise ValueError('expected the installed nav_platform share directory')
    fixtures = share / 'framework/fixtures'
    for asset in (fixtures / 'graphs', fixtures / 'package_index.json',
                  fixtures / 'manifests', share / 'registry/data/manifests'):
        if asset.resolve() != asset or not asset.exists():
            raise ValueError('missing or linked installation asset: ' + str(asset))
    excluded = set()
    for folder in (fixtures, share / 'registry/data'):
        for manifest in (folder / 'manifests').glob('manifest_*.json'):
            component = json.loads(manifest.read_bytes())
            execution = component.get('execution', {})
            if execution.get('modes') == ['real_robot'] or execution.get('robot_id') == 'robot':
                excluded.add(component['id'])
                manifest.unlink()

    for path in (fixtures / 'graphs').glob('*.yaml'):
        graph = yaml.safe_load(path.read_bytes())
        if any(node.get('component') in excluded for node in graph.get('instances', [])):
            path.unlink()

    index = fixtures / 'package_index.json'
    payload = json.loads(index.read_bytes())
    packages = payload['packages']
    packages.pop('message_transformer', None)
    for package, names in [('drivers', {'launch/01_sensors.launch'}),
                           ('bringup', {'launch/lio_mapping.launch', 'launch/mode_mapping.launch'})]:
        packages[package]['launches'] = [name for name in packages[package]['launches'] if name not in names]
    index.write_text(json.dumps(payload, indent=1, ensure_ascii=False) + '\n')


if __name__ == '__main__':
    filter_fixtures(Path(sys.argv[1]))
