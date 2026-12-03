#!/usr/bin/env python3
"""Read-only audit: registry entries vs real map assets.

判据（不修改 registry、不刷新哈希）：
  E_MAP_FILE        文件不存在
  E_MAP_JSON        文件不是合法 JSON
  E_MAP_SHA         实际 sha256 与 registry 登记不符
  E_MAP_ID_VERSION  文件内 map_id/map_version 与条目不符
  E_MAP_FRAME       文件缺 frame 或 frame != map
  W_MAP_LOCAL_ONLY  资产未被 git 跟踪（本机数据；不算错误，但不可跨机复现）
  W_MAP_SOURCE_NO_FRAME / W_MAP_SOURCE_PARTIAL  来源缺坐标声明/生成参数
  W_MAP_NO_CELLS    surface 无真实格集（bbox 冒充支撑）

有不一致时退出码 1；只读，不写任何文件。
"""
from nav_platform import resources
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path


def _git(root, *args):
    try:
        proc = subprocess.run(('git',) + args, cwd=str(root),
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    except OSError:
        return None
    return proc.returncode


def audit(registry_path, root):
    root = Path(root).resolve()
    reg_path = Path(registry_path)
    if not reg_path.is_absolute():
        reg_path = root / reg_path
    value = json.loads(reg_path.read_text(encoding='utf-8'))
    entries = []
    for entry in value.get('maps', []):
        row = {'map_id': entry.get('map_id'), 'version': entry.get('version'),
               'path': entry.get('path'), 'ok': True, 'codes': [], 'warnings': []}
        path = (root / str(entry.get('path'))).resolve()
        row['absolute'] = str(path)
        if not path.is_file():
            row['codes'].append('E_MAP_FILE')
        else:
            actual = hashlib.sha256(path.read_bytes()).hexdigest()
            row['sha256_actual'] = actual
            if actual != entry.get('sha256'):
                row['codes'].append('E_MAP_SHA')
            try:
                payload = json.loads(path.read_text(encoding='utf-8'))
            except ValueError:
                payload = {}
                row['codes'].append('E_MAP_JSON')
            if payload.get('map_id') != entry.get('map_id') or \
                    int(payload.get('map_version', -1)) != int(entry.get('version', -1)):
                row['codes'].append('E_MAP_ID_VERSION')
            if payload.get('frame') != 'map':
                row['codes'].append('E_MAP_FRAME')
            uri = str((payload.get('source') or {}).get('uri', ''))
            if 'frame=' not in uri:
                # 旧资产多缺坐标声明/生成参数：不判失败，但明确标"来源不完整、不可严格复现"。
                row['warnings'].append('W_MAP_SOURCE_NO_FRAME')
            if not all(token in uri for token in ('voxel=', 'horizontal=')):
                row['warnings'].append('W_MAP_SOURCE_PARTIAL')
            surfaces = payload.get('surfaces') or []
            if surfaces and any(not surface.get('cells') for surface in surfaces):
                # 无真实格集＝bbox 冒充支撑，覆盖率与"空角"判据都不可信。
                row['warnings'].append('W_MAP_NO_CELLS')
            try:
                relative = str(path.relative_to(root))
            except ValueError:
                relative = str(path)
            tracked = _git(root, 'ls-files', '--error-unmatch', relative)
            row['git_tracked'] = None if tracked is None else (tracked == 0)
            if tracked not in (0, None):
                # data/maps 是设计上的本机数据：未入库不算错误，但要标出来，
                # 提醒跨机/交接时该资产不可复现。
                row['warnings'].append('W_MAP_LOCAL_ONLY')
        row['ok'] = not row['codes']
        entries.append(row)
    failed = [row for row in entries if not row['ok']]
    return {'registry': str(reg_path), 'ok': not failed,
            'summary': {'total': len(entries), 'ok': len(entries) - len(failed),
                        'failed': len(failed)},
            'entries': entries}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--registry', default='data/maps/registry.json')
    parser.add_argument('--root',
                        default=str(resources.repo_root()))
    parser.add_argument('--out', default='')
    args = parser.parse_args()
    report = audit(args.registry, args.root)
    text = json.dumps(report, ensure_ascii=False, indent=1, sort_keys=True)
    if args.out:
        Path(args.out).write_text(text + '\n', encoding='utf-8')
    print(text)
    return 0 if report['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
