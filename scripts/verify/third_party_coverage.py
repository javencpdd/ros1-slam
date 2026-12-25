#!/usr/bin/env python3
"""第三方完整性基线的**覆盖面**审计：哪些包未进历史基线、登记件是否与其一一对应。

历史判据曾把一组树的文件总数当完整条件，但该数会随新增可选包变化。现在只核对
未纳入历史基线的包集合是否与登记表双向一致；兼容共同父目录扫描，也可显式传多个
NAME=PATH 包路径。

用法：
  third_party_coverage.py \
      --package elevation_mapping=navigation/algorithms/perception/elevation_mapping \
      --package message_logger=navigation/algorithms/perception/message_logger \
      --baseline note/进度/v7/S1/SCAN集成/证据/scan_src_baseline_49.sha256 \
      --registry scripts/verify/third_party_unbaselined.tsv
  rc=0 对表一致；rc=5 不一致；rc=9 前置缺失
"""
import argparse
import os
import sys

HEADER_FIRST = '目录'


def covered_dirs(baseline_path):
    """基线里出现的顶层目录集合（sha256 文件第 2 列相对 SCAN 包组根；与当时包组顶层包名同集合）。"""
    out = set()
    with open(baseline_path, encoding='utf-8-sig', errors='ignore') as fh:
        for line in fh:
            parts = line.split()
            if len(parts) >= 2 and '/' in parts[1]:
                out.add(parts[1].split('/')[0])
    return out


def present_dirs(tree):
    return {d for d in os.listdir(tree) if os.path.isdir(os.path.join(tree, d))}


def present_packages(packages):
    missing = sorted(name for name, path in packages.items() if not os.path.isdir(path))
    if missing:
        raise FileNotFoundError(packages[missing[0]])
    return set(packages)


def registered_dirs(registry_path):
    out = set()
    if not os.path.isfile(registry_path):
        return out
    with open(registry_path, encoding='utf-8-sig', errors='ignore') as fh:
        for line in fh:
            s = line.strip()
            if not s or s.startswith('#'):
                continue
            first = line.split('\t')[0].strip()
            if first == HEADER_FIRST:
                continue
            if first:
                out.add(first)
    return out


def audit(tree, baseline, registry, packages=None):
    """返回 (ok, 明细 dict)。ok 只在"双向相等"时为真。"""
    if packages is None and not os.path.isdir(tree):
        raise FileNotFoundError(tree)
    if not os.path.isfile(baseline):
        raise FileNotFoundError(baseline)
    covered = covered_dirs(baseline)
    present = present_dirs(tree) if packages is None else present_packages(packages)
    unreg = sorted(present - covered)
    registered = registered_dirs(registry)
    extra = sorted(registered - set(unreg))
    ok = set(unreg) == registered
    return ok, {'未纳入': unreg, '登记': sorted(registered),
                '多登记': extra, '已覆盖': sorted(covered & present)}


def main():
    ap = argparse.ArgumentParser()
    source = ap.add_mutually_exclusive_group(required=True)
    source.add_argument('--tree', help='包含未入基线包的共同父目录')
    source.add_argument('--package', action='append', default=[], metavar='NAME=PATH',
                        help='显式登记一个包名和路径，可重复')
    ap.add_argument('--baseline', required=True)
    ap.add_argument('--registry', required=True)
    ap.add_argument('--quiet', action='store_true')
    a = ap.parse_args()
    packages = None
    if a.package:
        packages = {}
        for item in a.package:
            name, sep, path = item.partition('=')
            if not sep or not name or not path:
                print('BAD  --package 需要 NAME=PATH：%s' % item)
                return 2
            packages[name] = path
    try:
        ok, d = audit(a.tree, a.baseline, a.registry, packages=packages)
    except FileNotFoundError as exc:
        print('前置缺失：%s' % exc)
        return 9
    if not a.quiet:
        print('未纳入=%d[%s] 登记=%d[%s] 多登记=%s' % (
            len(d['未纳入']), ','.join(d['未纳入']), len(d['登记']),
            ','.join(d['登记']), ','.join(d['多登记']) or '无'))
    print('OK' if ok else 'BAD')
    return 0 if ok else 5


if __name__ == '__main__':
    sys.exit(main())
