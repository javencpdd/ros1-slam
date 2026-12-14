#!/usr/bin/env python3
"""第三方源码树的**逐件 pin**：把「同字节」从口头声明变成可复跑的清单。

为什么要单独一件：`sha256sum -c` 只能证明「清单里的件没变」，不能证明「没有多件、
没有少件、没有整包消失」。树一旦搬出仓库，git 的 blob 级自证也随之离开工作树，
pin 清单成为跨位置核对同一棵树的最小凭据。

判据只有三条，全部可复跑：
  1. 清单覆盖 `git ls-files` 在该树下回报的每个跟踪件，一件不多一件不少；
  2. 每件 sha256 与清单一致；
  3. 整树哈希（对「相对路径\t哈希」按路径排序后再 sha256）一致 —— 用于一句话对表。

只用 git 跟踪面：未跟踪产物（PCD、build/、内嵌 .git）不属于源码树，不参与 pin；
移出工作树前须单独核对它们，见 `--list-untracked`。

用法：
  python3 -B scripts/verify/pin_third_party_tree.py --tree ${ROS1_SLAM_THIRD_PARTY_ROOT:-/home/jack/ros1-slam-archive/third_party/navigation}/vendored \\
      --out note/进度/00_专题/<专题>/baseline_sha256.tsv
  python3 -B scripts/verify/pin_third_party_tree.py --tree ${ROS1_SLAM_THIRD_PARTY_ROOT:-/home/jack/ros1-slam-archive/third_party/navigation}/vendored \\
      --verify note/进度/00_专题/<专题>/baseline_sha256.tsv
  rc=0 一致；rc=5 不一致；rc=9 前置缺失（树/清单不存在、不是 git 仓）
"""
import argparse
import hashlib
import os
import subprocess
import sys


def git(repo, *args):
    proc = subprocess.run(["git", "-C", str(repo)] + list(args),
                          capture_output=True, text=True)
    if proc.returncode != 0:
        raise SystemExit(f"[pin] git {' '.join(args)} failed: {proc.stderr.strip()}")
    return proc.stdout


def repo_root(path):
    out = subprocess.run(["git", "-C", str(path), "rev-parse", "--show-toplevel"],
                         capture_output=True, text=True)
    if out.returncode != 0:
        raise SystemExit(f"[pin] not inside a git repository: {path}")
    return out.stdout.strip()


def tracked(tree, root):
    """该树下被跟踪的相对路径（相对 tree），按字节序排序。"""
    raw = git(root, "ls-files", "-z", "--", str(tree))
    names = [item for item in raw.split("\0") if item]
    prefix = os.path.relpath(os.path.abspath(tree), root)
    out = []
    for name in names:
        rel = os.path.relpath(name, prefix) if prefix != "." else name
        if rel.startswith(".."):
            continue
        out.append(rel)
    return sorted(out)


def digest(path):
    sha = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            sha.update(block)
    return sha.hexdigest()


def tree_hash(rows):
    sha = hashlib.sha256()
    for rel, _, item in sorted(rows):
        sha.update(f"{rel}\t{item}\n".encode("utf-8"))
    return sha.hexdigest()


def read_pin(path):
    rows = []
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            line = line.rstrip("\n")
            if not line or line.startswith("#"):
                continue
            parts = line.split("\t")
            if len(parts) != 3:
                raise SystemExit(f"[pin] malformed line in {path}: {line!r}")
            rows.append((parts[0], int(parts[1]), parts[2]))
    return rows


def main():
    parser = argparse.ArgumentParser(description="pin a third-party source tree by content hash")
    parser.add_argument("--tree", required=True, help="third-party tree, e.g. <external_navigation>/vendored")
    parser.add_argument("--out", help="write the pin manifest here")
    parser.add_argument("--verify", help="compare the tree against an existing manifest (strict, rc=5 on any drift)")
    parser.add_argument("--report", help="list drift against a snapshot without failing (rc=0); use after third-party code is modified")
    parser.add_argument("--list-untracked", action="store_true",
                        help="also report untracked/ignored entries that a move would leave behind")
    args = parser.parse_args()

    tree = os.path.abspath(args.tree)
    if not os.path.isdir(tree):
        print(f"[pin] tree missing: {tree}", file=sys.stderr)
        return 9
    if not args.out and not args.verify and not args.report:
        print("[pin] one of --out / --verify / --report is required", file=sys.stderr)
        return 9
    if args.report:
        if args.out or args.verify:
            print("[pin] --report is exclusive: report against a snapshot, write a new one, or verify strictly",
                  file=sys.stderr)
            return 9
        if not os.path.isfile(args.report):
            print(f"[pin] snapshot missing: {args.report}", file=sys.stderr)
            return 9
    if args.verify and not os.path.isfile(args.verify):
        print(f"[pin] manifest missing: {args.verify}", file=sys.stderr)
        return 9

    root = repo_root(tree)
    names = tracked(tree, root)
    rows = []
    for rel in names:
        path = os.path.join(tree, rel)
        if not os.path.isfile(path):
            print(f"[pin] tracked entry is not a regular file: {rel}", file=sys.stderr)
            return 5
        rows.append((rel, os.path.getsize(path), digest(path)))

    if args.list_untracked:
        raw = git(root, "status", "--porcelain", "--ignored", "-z", "--", str(tree))
        entries = [item for item in raw.split("\0") if item]
        for entry in entries:
            print(f"[pin] untracked/ignored under tree: {entry}", file=sys.stderr)

    total_bytes = sum(row[1] for row in rows)
    whole = tree_hash(rows)

    if args.report:
        expected = read_pin(args.report)
        got = {rel: (size, item) for rel, size, item in rows}
        want = {rel: (size, item) for rel, size, item in expected}
        missing = sorted(set(want) - set(got))
        extra = sorted(set(got) - set(want))
        changed = sorted(rel for rel in set(got) & set(want) if got[rel] != want[rel])
        print(f"[pin] snapshot={len(want)} tree={len(got)} "
              f"snapshot_hash={tree_hash(expected)[:16]} tree_hash={whole[:16]}")
        print(f"[pin] summary: removed={len(missing)} added={len(extra)} modified={len(changed)}")
        for label, items in (("removed", missing), ("added", extra), ("modified", changed)):
            if not items:
                continue
            print(f"[pin] {label} ({len(items)}):")
            for rel in items:
                if label == "modified":
                    print(f"  {rel}  {want[rel][1][:12]} -> {got[rel][1][:12]}")
                else:
                    print(f"  {rel}")
        print("[pin] report only: rc=0 by design — drift is expected once third-party code may be modified")
        return 0

    if args.out:
        out = os.path.abspath(args.out)
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
        with open(out, "w", encoding="utf-8") as handle:
            handle.write(f"# pin of {os.path.relpath(tree, root)} @ {git(root, 'rev-parse', 'HEAD').strip()}\n")
            handle.write("# relpath\tsize\tsha256\n")
            for rel, size, item in rows:
                handle.write(f"{rel}\t{size}\t{item}\n")
        print(f"[pin] wrote {len(rows)} entries, {total_bytes} bytes, tree={whole[:16]} -> {out}")
        return 0

    expected = read_pin(args.verify)
    got = {rel: (size, item) for rel, size, item in rows}
    want = {rel: (size, item) for rel, size, item in expected}
    missing = sorted(set(want) - set(got))
    extra = sorted(set(got) - set(want))
    changed = sorted(rel for rel in set(got) & set(want) if got[rel] != want[rel])
    print(f"[pin] manifest={len(want)} tree={len(got)} tree_hash={whole[:16]} "
          f"manifest_hash={tree_hash(expected)[:16]}")
    for label, items in (("missing", missing), ("extra", extra), ("changed", changed)):
        if items:
            print(f"[pin] {label} ({len(items)}):", file=sys.stderr)
            for rel in items[:20]:
                print(f"  {rel}", file=sys.stderr)
    if missing or extra or changed:
        return 5
    print("[pin] OK: tree matches manifest byte for byte")
    return 0


if __name__ == "__main__":
    sys.exit(main())
