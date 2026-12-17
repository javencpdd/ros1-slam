#!/usr/bin/env python3
import hashlib
import os
from pathlib import Path
import shlex
import stat
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
LEGACY_SHA = 'a10717d8657f9216d4b983f5d6b5628dcdcfc402fd371b64acf06a6d5cd0ea10'
CMAKE_SHA = '64a1cd98637364e4690d5b6f3eb20c7e328b29711cb55782a0aa2dcfbb8c698c'
# 2026-11-21（真人勾选⑥）：costmap 插件包移出 40_navigation、移入 30_perception；
# 政策层恢复「零源码」，插件契约改在新层校验（包名/导出/CMake 快照不变）。
# 2026-12-05（R3-06F）：lite3_navigation 随 2D 栈退役、scan 已迁入
# navigation/algorithms/planning/local/spatial/scan ⇒ 旧 40_navigation 归零。
# 2026-12-15（T-20261215-11 重基 canonical）：冻结载体重基到单一路径后的布局/包名：
#   - 旧 ws/src/40_navigation 政策层映射到 navigation/algorithms/planning（4 个壳包、零算法源码）；
#   - 插件活跃位置映射到 navigation/algorithms/perception/lite3_costmap_layers，归档路径不变；
#   - 旧 ws/src 布局一律拒绝（不再接受旧 40_navigation/30_perception 路径）。
PLANNING_REL = 'navigation/algorithms/planning'
PLUGIN_LIVE_REL = 'navigation/algorithms/perception/lite3_costmap_layers'
PLUGIN_ARCHIVE_REL = 'archive/2026-11-22_lite3_costmap_layers'
LEGACY_PLANNING_REL = 'ws/src/40_navigation'
LEGACY_PLUGIN_LIVE_REL = 'ws/src/30_perception/lite3_costmap_layers'
PACKAGES = {'global_planning', 'global_far', 'global_pct', 'far_planner',
            'visibility_graph_msg', 'local_planning', 'scan',
            'bspline_opt', 'path_searching', 'plan_env', 'scan_planner', 'traj_utils'}
SOURCES = set()
# T-20261216-05：FAR 上游核心（BSD）内迁到 planning/global/spatial 后，
# 仅该第三方算法目录可含 .cpp/.h；其它 planning 壳包仍零源码。
# T-20261217-05：SCAN 上游五包内迁到 planning/local/spatial/scan_planner（49 件基线全等）。
THIRD_PARTY_SOURCES = ('global/spatial/far_planner/', 'local/spatial/scan_planner/')
SUFFIXES = {'.c', '.cc', '.cpp', '.cxx', '.c++', '.CPP', '.h', '.hh', '.hpp', '.hxx', '.C', '.H'}
PLUGIN_NAME = 'lite3_costmap_layers'


def check_plugin_contents(plugin):
    """校验一份插件包目录的契约（在位与归档两条分支共用同一套断言）。"""
    if sha((plugin / 'CMakeLists.txt').read_bytes()) != CMAKE_SHA:
        raise ValueError('plugin CMake declaration differs from inspected snapshot')
    package = ET.parse(plugin / 'package.xml').getroot()
    if package.tag != 'package' or package.findtext('name') != PLUGIN_NAME:
        raise ValueError('plugin package identity mismatch')
    exports = package.findall('export')
    if (len(exports) != 1 or len(exports[0]) != 1 or exports[0][0].tag != 'costmap_2d'
            or exports[0][0].attrib != {'plugin': '${prefix}/plugins.xml'}):
        raise ValueError('plugin export mismatch')
    library = ET.parse(plugin / 'plugins.xml').getroot()
    if (library.tag != 'library' or library.attrib != {'path': 'lib/liblite3_costmap_layers'}
            or len(library) != 1 or library[0].tag != 'class'
            or library[0].attrib != {'type': 'lite3_costmap_layers::ElevationMergedLayer',
                                     'base_class_type': 'costmap_2d::Layer'}
            or any(child.tag != 'description' for child in library[0])):
        raise ValueError('plugin class or library mismatch')


def check_plugin_placement(root):
    """插件包的位置与内容必须落在四种状态之一；返回一条给人看的状态说明。"""
    live = root / PLUGIN_LIVE_REL
    archived = root / PLUGIN_ARCHIVE_REL
    live_here = os.path.lexists(str(live))
    archived_here = os.path.lexists(str(archived))
    if live_here and archived_here:
        raise ValueError('plugin present both in live tree and archive; refusing a silent duplicate')
    if live_here:
        if not live.is_dir() or live.is_symlink():
            raise ValueError('moved costmap plugin package is not a plain directory')
        check_plugin_contents(live)
        return 'moved to navigation/algorithms/perception'
    if archived_here:
        if not archived.is_dir() or archived.is_symlink():
            raise ValueError('archived costmap plugin package is not a plain directory')
        check_plugin_contents(archived)
        return 'retired to archive/2026-11-22_lite3_costmap_layers'
    raise ValueError('moved costmap plugin package missing from both canonical live path and archive')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check_navigation(root):
    root = Path(root).resolve(strict=True)
    legacy = [root / LEGACY_PLANNING_REL, root / LEGACY_PLUGIN_LIVE_REL]
    if any(os.path.lexists(str(path)) for path in legacy):
        raise ValueError('legacy ws/src layout present; canonical layout required')
    nav = root / PLANNING_REL
    if not os.path.lexists(str(nav)):
        raise ValueError('canonical planning root missing: ' + str(nav))
    if not nav.is_dir() or nav.is_symlink() or nav.resolve() != nav:
        raise ValueError('planning root missing or symlinked')
    found_sources, found_packages = set(), []
    for parent, dirs, files in os.walk(nav, onerror=lambda error: (_ for _ in ()).throw(error)):
        for name in dirs + files:
            p = Path(parent) / name
            mode = p.lstat().st_mode
            if not (stat.S_ISDIR(mode) or stat.S_ISREG(mode)):
                raise ValueError('nonregular navigation entry: ' + str(p))
            if p.suffix in SUFFIXES:
                if not stat.S_ISREG(mode) or p.stat().st_size == 0:
                    raise ValueError('empty or nonregular source: ' + str(p))
                found_sources.add(p.relative_to(nav).as_posix())
            if name == 'package.xml':
                package = ET.parse(p).getroot()
                names = package.findall('name')
                if (package.tag != 'package' or len(names) != 1 or not names[0].text):
                    raise ValueError('unapproved package identity: ' + str(p))
                expected = names[0].text
                if expected not in PACKAGES:
                    raise ValueError('unapproved package identity: ' + str(p))
                found_packages.append(expected)
    if len(found_packages) != len(set(found_packages)):
        raise ValueError('duplicate package identity: ' + repr(sorted(found_packages)))
    if set(found_packages) != PACKAGES:
        raise ValueError('package set mismatch: ' + repr(sorted(set(found_packages))))
    unexpected = {rel for rel in found_sources
                  if not rel.startswith(THIRD_PARTY_SOURCES)}
    if unexpected != SOURCES:
        raise ValueError('source set mismatch: ' + repr(sorted(unexpected)))
    plugin_state = check_plugin_placement(root)
    print('[9-v8] approved packages=%d sources=%d; plugin %s'
          % (len(PACKAGES), len(SOURCES), plugin_state), flush=True)


def derive_legacy(raw):
    if sha(raw) != LEGACY_SHA:
        raise ValueError('legacy ISO hash mismatch; refusing a different base')
    text = raw.decode('utf-8')
    begin = text.index('say "[9] ')
    end = text.index('say "[10] ', begin)
    replacement = (
        'say "[9] canonical shell/source/plugin boundary (T-20261215-11)"\n'
        'ISO_ROOT="${ISO_ROOT:-/opt/ros1-slam}"\n'
        'if [ -e "$ISO_ROOT/ws/src/40_navigation" ] || [ -e "$ISO_ROOT/ws/src/30_perception/lite3_costmap_layers" ]; then\n'
        '  echo "[9-layout] legacy ws/src layout present; canonical layout required"; FAIL=1\n'
        'else\n'
        + shlex.quote(sys.executable) + ' -B ' + shlex.quote(str(HERE / 'nav_isolation.py'))
        + ' --navigation "$ISO_ROOT" || FAIL=1\nfi\n')
    return text[:begin] + replacement + text[end:]


def main(args):
    try:
        if args[:1] == ['--navigation'] and len(args) == 2:
            check_navigation(args[1])
            return 0
        if args:
            print('usage: nav_isolation.sh (full check); tests: python3 -B test_nav_isolation.py')
            return 9
        raw = (HERE / 'v3_isolation.sh').read_bytes()
        derived = derive_legacy(raw)
        env = os.environ.copy()
        env.setdefault('ISO_ROOT', str(HERE.parent.parent))
        with tempfile.TemporaryDirectory(prefix='nav_iso_') as temporary:
            script = Path(temporary) / 'isolation.sh'
            script.write_text(derived)
            print('v8-isolation legacy_sha=' + sha(raw) + ' derived_sha=' + sha(derived.encode())
                  + ' checker_sha=' + sha(Path(__file__).read_bytes()), flush=True)
            return subprocess.run(['bash', str(script)], env=env).returncode
    except (OSError, ValueError, ET.ParseError) as error:
        print('[v8-isolation] rejected: ' + str(error), file=sys.stderr, flush=True)
        return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
