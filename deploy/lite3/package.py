#!/usr/bin/env python3
"""Export a committed, native Lite3 source tree. Does not contact the robot."""
import argparse
import json
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[2]
# The field mapper is a standalone CLI, not a Catkin package. Ship only
# production code, never the captures, diagnostics, or acceptance fixtures.
MAP_FILES = ('navigation/maps/geometry/pointcloud.py', 'navigation/maps/geometry/surfaces.py',
             'targets/lite3/maps/build.py', 'targets/lite3/maps/bundle.py',
             'targets/lite3/maps/localization_prior.py')
FIELD_FILES = ('targets/lite3/paths.py', 'targets/lite3/migrate.py', 'targets/lite3/maps/site.py',
               'targets/lite3/maps/import_site.py', 'targets/lite3/operations/patrol.py',
               'targets/lite3/operations/preview.py', 'targets/lite3/operations/service.py',
               'targets/lite3/operations/admission.py', 'targets/lite3/operations/execution_adapter.py')
EDITOR = Path('apps/lite3_console')
PLATFORM = Path('navigation/platform/nav_platform')
BUILDER = 'tooling/build/target_workspace.py'
TOOLS = (BUILDER, 'tooling/build/profiles.json', 'scripts/env.sh',
         'scripts/ros1_slam.env', 'LICENSE', 'deploy/profiles/lite3.json',
         'apps/lite3_console/server.py', 'apps/lite3_console/ui/index.html') + MAP_FILES + FIELD_FILES
EXCLUDE = re.compile(
    r'(?:^|/)(?:\.github|\.gitlab|doc|docs|test|tests|testing|verify|verification|smokes|'
    r'regression|scenarios|bench|benchmarks?|demos?|examples?|gtest|__pycache__)(?:/|$)'
    r'|(?:docker|gazebo|mujoco|simulator|runtest|gtest|pytest|regression_scenes|failtest)'
    r'|/fast_gicp/thirdparty/|/navigation_safety/tools/|/kinematic3d_node.py|/manifest_carrier3d.json'
    r'|(?:^|[/_.-])(?:sim|simulation|smoke|test|tests|rostest|unit_test|x86_sim|demo)(?:[/_.-]|$)'
    r'|\.bak(?:[.-]|$)|\.(?:bag|pcd|onnx|pyc)$', re.I)


def keep(path, packages):
    if str(path) in TOOLS:
        return True
    if not any(parent in packages for parent in path.parents):
        return path.name in ('LICENSE', 'LICENSE.txt', 'COPYING', 'PROVENANCE.md')
    if EXCLUDE.search(str(path)):
        return False
    if 'framework/fixtures/' in str(path):
        return 'manifests' in path.parts or path.name == 'package_index.json'
    if 'contracts/fixtures/' in str(path) or path.name == 'map_from_pcd.py':
        return False
    # The perception wheel uses elevation.py only. Its other Python package
    # (semantic) is separately included. Do not copy unrelated Catkin trees.
    perception = Path('navigation/algorithms/perception')
    if perception in path.parents and path.parent != perception:
        return (perception / 'semantic') in path.parents
    return True


def plan(root):
    env = dict(os.environ, ROS1_SLAM_EXTERNAL_ROOTS='')
    raw = subprocess.check_output([sys.executable, '-B', BUILDER, 'plan', '--target', 'robot'],
                                  cwd=root, env=env, text=True)
    return json.loads(raw)


def manifest_source(entry):
    """Resolve only legacy manifest aliases inside the committed archive."""
    path = Path(entry.name)
    root = PLATFORM
    if (path.parent not in (root / 'framework/fixtures/manifests', root / 'registry/data/manifests')
            or not re.fullmatch(r'manifest_[a-z0-9_]+\.json', path.name)
            or Path(entry.linkname).is_absolute()):
        raise ValueError('unsupported archive link: ' + entry.name)
    target = Path(os.path.normpath(path.parent / entry.linkname))
    if (Path('navigation/algorithms') not in target.parents or target.parent.name != 'components'
            or target.name != path.name or EXCLUDE.search(str(target))):
        raise ValueError('invalid component alias: ' + entry.name)
    return target


def package(target):
    sha = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True, cwd=ROOT).strip()
    with tempfile.TemporaryDirectory(prefix='lite3-export-') as tmp:
        base = Path(tmp)
        src = base / 'source'
        src.mkdir()
        # git archive only sees committed files. No per-host .local.app.yaml,
        # survey, credentials, untracked overlays or workspace products.
        archive = base / 'source.tar'
        subprocess.run(['git', 'archive', '-o', str(archive), sha, 'navigation', *TOOLS],
                       cwd=ROOT, check=True)
        aliases = {}
        with tarfile.open(archive) as tar:
            for entry in tar:
                if entry.isdir():
                    continue
                path = Path(entry.name)
                if PLATFORM / 'patrol_console' in path.parents:
                    continue  # obsolete forwarding paths are never deployed
                if entry.issym():
                    aliases[path] = manifest_source(entry)
                    continue
                if not entry.isfile() or path.is_absolute() or '..' in path.parts:
                    raise ValueError('unsupported archive member: ' + entry.name)
                dest = src / path
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(tar.extractfile(entry).read())
                dest.chmod(entry.mode & 0o755)
        before = plan(src)
        packages = {Path(p['path']).relative_to(src) for p in before['packages']}
        packages.update(Path(p).relative_to(src) for p in before['python_packages'].values())
        # No links are ever created. Read only regular files extracted above.
        for alias, declaration in aliases.items():
            if declaration.parent.parent not in packages or not (src / declaration).is_file():
                raise ValueError('component outside robot closure: ' + str(declaration))
            dest = src / alias
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes((src / declaration).read_bytes())
        files = []
        for file in sorted(src.rglob('*')):
            if file.is_file():
                path = file.relative_to(src)
                if keep(path, packages):
                    files.append(path)
                else:
                    file.unlink()
        for directory in sorted(src.rglob('*'), reverse=True):
            if directory.is_dir() and not any(directory.iterdir()):
                directory.rmdir()
        if before != plan(src) or before['tests_enabled']:
            raise ValueError('changed robot plan')
        for filename in TOOLS:
            if Path(filename) not in files:
                raise ValueError('missing field mapping module: ' + filename)
        for item in ('server.py', 'ui/index.html'):
            if EDITOR / item not in files:
                raise ValueError('missing Lite3 patrol console: ' + item)
        if any('patrol_console/tests' in str(path) or EXCLUDE.search(str(path)) for path in files):
            raise ValueError('unexpected development asset')
        meta = dict(schema='lite3.source/1', domain='lite3', commit=sha, target='robot',
                    entry='apps/lite3_console/server.py', data_root='data/lite3',
                    install='ws/.profiles/robot/install', arm64_verified=False,
                    files={str(path): hashlib.sha256((src / path).read_bytes()).hexdigest()
                           for path in files}, packages=[p['name'] for p in before['packages']],
                    python_packages=sorted(before['python_packages']),
                    external_dependencies=before['external_dependencies'],
                    external_dependency_status=before['external_dependency_status'])
        marker = Path('lite3-source.json')
        (src / marker).write_text(json.dumps(meta, indent=2) + '\n', encoding='utf-8')
        # Never overwrite a previous export.
        with tarfile.open(target, 'x:gz') as tar:
            for path in files + [marker]:
                tar.add(src / path, arcname=str(path), recursive=False)
        print('%s · %s · %d files · %d ROS / %d Python · %.2f MiB' %
              (target, sha[:8], len(files)+1, len(before['packages']),
               len(before['python_packages']), target.stat().st_size / 2**20))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, help='new .tar.gz archive')
    package(parser.parse_args().output)
