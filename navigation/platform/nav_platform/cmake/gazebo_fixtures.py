"""Filter legacy launch declarations in the installed platform package."""
import json
from pathlib import Path
import sys

import yaml


def filter_fixtures(share, simulation=True):
    if share.parts[-2:] != ('share', 'nav_platform') or share.resolve() != share:
        raise ValueError('expected the installed nav_platform share directory')
    fixtures = share / 'framework/fixtures'
    for asset in (fixtures / 'graphs', fixtures / 'package_index.json',
                  fixtures / 'manifests', share / 'registry/data/manifests'):
        if asset.resolve() != asset or not asset.exists():
            raise ValueError('missing or linked installation asset: ' + str(asset))
    retired = {'nav.fw.local_native', 'nav.fw.local_native_raw'}
    excluded = set(retired)
    for folder in (fixtures, share / 'registry/data'):
        for manifest in (folder / 'manifests').glob('manifest_*.json'):
            component = json.loads(manifest.read_bytes())
            execution = component.get('execution', {})
            robot_only = execution.get('modes') == ['real_robot'] or execution.get('robot_id') == 'robot'
            if component['id'] in retired or (simulation and robot_only):
                excluded.add(component['id'])
                manifest.unlink()

    for path in (fixtures / 'graphs').glob('*.yaml'):
        graph = yaml.safe_load(path.read_bytes())
        if any(node.get('component') in excluded for node in graph.get('instances', [])):
            path.unlink()

    index = fixtures / 'package_index.json'
    payload = json.loads(index.read_bytes())
    packages = payload['packages']
    packages['local_planning']['executables'] = ['path_goal_node.py', 'path_goal.py']
    if not simulation:
        index.write_text(json.dumps(payload, indent=1, ensure_ascii=False) + '\n')
        return
    packages.pop('message_transformer', None)
    for package, names in [('drivers', {'launch/01_sensors.launch'}),
                           ('bringup', {'launch/lio_mapping.launch', 'launch/mode_mapping.launch'})]:
        packages[package]['launches'] = [name for name in packages[package]['launches'] if name not in names]
    index.write_text(json.dumps(payload, indent=1, ensure_ascii=False) + '\n')


if __name__ == '__main__':
    filter_fixtures(Path(sys.argv[1]), len(sys.argv) < 3 or sys.argv[2].upper() in ('1', 'ON', 'TRUE', 'YES'))
