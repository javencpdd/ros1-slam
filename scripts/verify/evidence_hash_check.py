#!/usr/bin/env python3
"""Check per-directory SHA256SUMS against disk and an optional top-level manifest.

用于 R3 起的统一证据自检：每个证据目录一份 SHA256SUMS.txt（不含自身），
顶层 HASHES.tsv 可再登记目录清单本身。只读，不写任何文件。

退出码：0 全一致；1 有缺失/不一致；2 用法错误。
"""
import argparse
import hashlib
import sys
from pathlib import Path


def read_sums(path):
    rows = {}
    for line in path.read_text(encoding='utf-8').splitlines():
        parts = line.split()
        if len(parts) == 2:
            rows[parts[1]] = parts[0]
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', default='.')
    parser.add_argument('--manifest', default='',
                        help='顶层清单（路径相对 root），列为 "<sha>  <path>"')
    parser.add_argument('dirs', nargs='+', help='含 SHA256SUMS.txt 的证据目录')
    args = parser.parse_args()
    root = Path(args.root).resolve()
    top = read_sums(root / args.manifest) if args.manifest else {}
    checked = 0
    bad = 0
    for name in args.dirs:
        directory = (root / name).resolve()
        sums = directory / 'SHA256SUMS.txt'
        if not sums.is_file():
            print('MISSING_SUMS', sums)
            bad += 1
            continue
        for filename, expected in read_sums(sums).items():
            path = directory / filename
            checked += 1
            if not path.is_file():
                print('MISSING_FILE', path)
                bad += 1
                continue
            actual = hashlib.sha256(path.read_bytes()).hexdigest()
            if actual != expected:
                print('SHA_MISMATCH', path)
                bad += 1
                continue
            if top:
                key = str(path.relative_to(root))
                if top.get(key) != actual:
                    print('MANIFEST_MISMATCH', key)
                    bad += 1
    print('checked %d, bad %d' % (checked, bad))
    return 0 if bad == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
