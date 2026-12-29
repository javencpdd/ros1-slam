#!/usr/bin/env python3
"""Assemble the offline x86 console against a verified, fixed Catkin prefix."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
PROFILE = 'deploy/profiles/gazebo.json'
EXCLUDED = {'calibration', 'message_transformer', 'task_tools', 'ros2qnx', 'nx2app',
            'robot_extrinsics.json', '01_sensors.launch', 'bt_console_real.yaml.template',
            'manifest_robot.json', 'patrol_console', 'lite3_console', 'lite3-source.json'}
FILES = [PROFILE, 'navigation/platform/nav_observation/views/timeline.html',
         'navigation/maps/geometry/pointcloud.py', 'deploy/profiles/mujoco.json', 'scripts/sim/two_floor_nav.py',
         'scripts/verify/_window_receipt.tsv', 'scripts/verify/p4_regression.sh',
         'targets/mujoco/experiments/capability_runner.py']


def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def verify(workspace):
    prefix = workspace / 'install'
    profile = workspace / '.profiles/x86_sim'
    identity = profile / 'identity.json'
    info = json.loads(identity.read_bytes())
    ready = json.loads((profile / 'install.ready.json').read_bytes())
    combined = sha(ROOT / 'tooling/build/profiles.json') + sha(ROOT / PROFILE)
    if (info['target'] != 'x86_sim' or info['workspace'] != str(workspace)
            or info['profiles_sha256'] != hashlib.sha256(combined.encode()).hexdigest()
            or ready['identity_sha256'] != sha(identity) or prefix.resolve() != prefix
            or ready['install_prefix'] != str(prefix)
            or ready['setup_sha256'] != sha(prefix / 'setup.bash')
            or ready['python_inventory_sha256'] != sha(prefix / 'python_packages.sha256')):
        raise ValueError('wrong x86 installation or profile')
    packages = {p['name'] for p in info['packages']}
    if packages & EXCLUDED or not set(json.loads((ROOT / PROFILE).read_bytes())['roots']) <= packages:
        raise ValueError('invalid Gazebo package closure')
    for path in prefix.rglob('*'):
        rel = path.relative_to(prefix)
        if (path.name in EXCLUDED or rel.as_posix() in (
                'share/bringup/config/mapping/super_lio.yaml', 'share/nav_platform/configs/robot')
                or path.name.endswith(('.site.json', '.patrol.json'))
                or (path.is_symlink() and prefix not in path.resolve().parents)):
            raise ValueError('foreign asset in installed tree: ' + str(rel))
        if path.match('*/manifests/manifest_*.json'):
            component = json.loads(path.read_bytes())
            execution = component.get('execution', {})
            if (execution.get('modes') == ['real_robot'] or execution.get('robot_id') == 'robot'
                    or component.get('launch', {}).get('package') == 'message_transformer'):
                raise ValueError('hardware declaration in Gazebo: ' + str(rel))
        if rel.as_posix() == 'share/nav_platform/framework/fixtures/package_index.json':
            index = json.loads(path.read_bytes())['packages']
            if 'message_transformer' in index or 'launch/01_sensors.launch' in index['drivers']['launches']:
                raise ValueError('hardware entry in Gazebo package index')
    return prefix, ready, sorted(packages)


def assemble(root, prefix):
    ignore = shutil.ignore_patterns('__pycache__', '*.pyc', 'test_*.py', 'tests', 'migrate.py')
    for folder in ('apps/sim_console', 'targets/gazebo'):
        shutil.copytree(ROOT / folder, root / folder, symlinks=True, ignore=ignore)
    # The old public import name test_tasks.py is production code.
    (root / 'apps/sim_console/test_tasks.py').symlink_to('catalog/tasks.py')
    for name in FILES:
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, root / name)
    # Preserve scene-relative references while reading resources from install only.
    for package, dest in [('gazebo_sim', 'subprojects/simulation/ws/src/gazebo_sim'),
                          ('simulation', 'subprojects/simulation/ws/src/simulation'),
                          ('nav_bt', 'navigation/platform/nav_bt'),
                          ('nav_platform', 'navigation/platform/nav_platform')]:
        shutil.copytree(prefix / 'share' / package, root / dest, ignore=ignore)
    for path in root.rglob('*'):
        if path.is_symlink() and (not path.is_file() or root not in path.resolve().parents):
            raise ValueError('broken or external alias: ' + str(path))
    (root / 'install').symlink_to(prefix, target_is_directory=True)


def probe(root, prefix):
    env = dict(PATH='/usr/bin:/bin', HOME=os.environ['HOME'], LANG='C.UTF-8',
               ROS1_SLAM_ROOT=str(root), PYTHONDONTWRITEBYTECODE='1',
               ROS_PACKAGE_PATH=str(prefix / 'share') + ':/opt/ros/noetic/share',
               CMAKE_PREFIX_PATH=str(prefix) + ':/opt/ros/noetic')
    python = [prefix / 'lib' / rel for rel in ('python3/dist-packages', 'global_planning',
                                                'global_pct', 'local_planning')]
    env['PYTHONPATH'] = os.pathsep.join(map(str, python + [Path('/opt/ros/noetic/lib/python3/dist-packages')]))

    def run(*args):
        return subprocess.check_output([sys.executable, '-B', *args], cwd=root, env=env, text=True)

    controls = json.loads(run('-c', """
import json, sys
from pathlib import Path
from nav_platform.assembly import catalog
from nav_observation import projector
import inspect
prefix = Path('install').resolve()
if prefix not in Path(projector.__file__).resolve().parents:
    raise ValueError('loaded source projector')
sys.path.insert(0, 'navigation/platform/nav_platform/framework/nodes')
import app_runner_execute
if 'observer_factory' not in inspect.signature(app_runner_execute.main).parameters:
    raise ValueError('rebuild x86 prefix with Gazebo observation support')
if '/*FRAMES*/[]' not in Path('navigation/platform/nav_observation/views/timeline.html').read_text():
    raise ValueError('missing timeline template')
if prefix not in Path(catalog.__file__).resolve().parents:
    raise ValueError('loaded source catalog')
rows = catalog.catalog(prefix)
expected = {'nav.odometry.super_lio', 'nav.odometry.faster_lio',
            'nav.fw.hdl_nodelet_group', 'nav.localization.mcl_3dl',
            'nav.fw.global3d_topic', 'nav.fw.global_pct', 'nav.fw.scan_local'}
if set(rows) != expected or any(r['replay_blockers'] or r['target'] != 'x86_sim' for r in rows.values()):
    raise ValueError('incomplete offline components')
sys.path.insert(0, 'apps/sim_console')
import server, algorithm_catalog, scenarios, test_tasks
from targets.gazebo.maps import world
algorithm_catalog.validate()
test_tasks.catalog()
print(json.dumps(dict(components=sorted(rows), world=world.resolve('.', {})[0],
                      scenarios=[s['id'] for s in scenarios.load_catalog()['scenarios']])))
"""))
    run('apps/sim_console/server.py', '--help')
    run('targets/gazebo/operations/online.py', '--help')
    controls['observer'] = True
    controls['offline_plan'] = [json.loads(run('scripts/sim/two_floor_nav.py', '--case', case))
                                for case in ('upstairs', 'downstairs', 'upper_detour')]
    # This stage is new and must not contain data. Never probe against an operator's library.
    data = root / 'data'
    data.mkdir()
    try:
        folder = data / 'gazebo/runs/probe'
        folder.mkdir(parents=True)
        run('-c', """
from targets.gazebo.operations.patrol import prepare_inputs
import sys
prepare_inputs('.', sys.argv[1], 'probe', dict(initial_pose=[-5.1, 1.1, 1.1, 0],
    patrol=dict(laps=2, waypoints=[dict(pose=[-7.1, 1.1, 1.1, 0], dwell_s=2),
                                  dict(pose=[-5.1, 1.1, 1.1, 0], dwell_s=1)])))
""", folder)
        controls['patrol_plan'] = json.loads(run('scripts/sim/two_floor_nav.py', '--app-path',
                                                 str(Path(folder) / 'app.yaml')))
        controls['visits'] = len(json.loads((Path(folder) / 'task.json').read_bytes())['goals'])
    finally:
        shutil.rmtree(data)
    return controls


def install(workspace, output):
    prefix, ready, packages = verify(Path(workspace).resolve())
    output = Path(output).parent.resolve() / Path(output).name
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent, prefix='.x86-') as temp:
        stage = Path(temp) / 'release'
        assemble(stage, prefix)
        checks = probe(stage, prefix)
        manifest = dict(schema='gazebo.install/v1', domain='gazebo', ready=ready,
                        packages=packages, checks=checks, data_root='data/gazebo',
                        entry='apps/sim_console/server.py',
                        files={str(p.relative_to(stage)): sha(p) for p in sorted(stage.rglob('*'))
                               if p.is_file()})
        (stage / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
        stage.rename(output)
    print(output / 'manifest.json')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    install(args.workspace, args.output)
