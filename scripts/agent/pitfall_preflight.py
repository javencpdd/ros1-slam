#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""坑位预检（pitfall_preflight/v1）。

给 Bridge 提供机械前置：命中代码 / 构建 / 运行 scope 的新任务，claim/done 前
必须有一份已填写的 .ai/pitfall/<task>.json。它只强制留痕，不能证明模型读过
指南；reviewed 与实际改动是否对应，由 L1 抽查。

用法（仓根）：
  python3 scripts/agent/pitfall_preflight.py init --task T-xxx
  # 填 .ai/pitfall/T-xxx.json 的 reviewed[].applicable / reason
  python3 scripts/agent/pitfall_preflight.py validate --task T-xxx --require-reviewed
  python3 scripts/agent/pitfall_preflight.py scope scripts/agent
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone

sys.dont_write_bytecode = True

CST = timezone(timedelta(hours=8))
POLICY = "pitfall_preflight/v1"
GUIDE_REL = os.path.join("note", "开发避坑指南")
ARTIFACT_REL = os.path.join(".ai", "pitfall")

# 命中这些前缀的新任务需要预检；note/ 等纯文档任务豁免。
SENSITIVE_PREFIXES = (
    "navigation/", "ws/", "subprojects/", "docker/", "scripts/", "tooling/", "workspaces/",
)

# scope 前缀 → 候选坑文件；未命中任何规则的敏感路径按全量候选处理。
TOPIC_RULES = (
    (("docker/", "tooling/", "workspaces/", "scripts/build/", "scripts/dev/"),
     ("01_容器与构建.md",)),
    (("ws/", "navigation/"), ("01_容器与构建.md", "02_测试与验证.md")),
    (("scripts/verify/", "navigation/verification/"), ("02_测试与验证.md",)),
    (("scripts/", "note/"), ("02_测试与验证.md", "03_文档与协作.md")),
    (("scripts/agent/", "scripts/ops/"), ("03_文档与协作.md",)),
    (("subprojects/simulation/", "navigation/robots/"), ("05_仿真与真机.md",)),
)
ALL_TOPICS = ("01_容器与构建.md", "02_测试与验证.md", "03_文档与协作.md", "05_仿真与真机.md")

ENTRY_RE = re.compile(r"^## (P-\d{3}) · (.+)$", re.M)
LINK_RE = re.compile(r"\]\(([^)]+)\)")
STAMP_RE = re.compile(r"最新更新时间[：:]\s*(20\d{2}-\d{2}-\d{2})")
FIELD_RE = {
    "registered": re.compile(r"登记[：:]\s*(20\d{2}-\d{2}-\d{2})"),
    "last_review": re.compile(r"最近复核[：:]\s*(20\d{2}-\d{2}-\d{2})"),
    "status": re.compile(r"状态[：:]\s*(有效|待复核|已过期)"),
    "depth": re.compile(r"复核深度[：:]\s*(实跑复现|文档\+脚本核对)"),
}


class PreflightError(Exception):
    pass


def _root(root=None):
    if root:
        return os.path.abspath(root)
    env = os.environ.get("AI_BRIDGE_ROOT")
    if env:
        return os.path.abspath(env)
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _norm_scope(items):
    out = []
    for raw in items or []:
        s = str(raw).strip().replace("\\", "/")
        while s.endswith("/"):
            s = s[:-1]
        if s:
            out.append(s)
    return sorted(set(out))


def _hit(path, prefix):
    """scope 归一化后不带尾斜杠；前缀同时接受 `scripts` 与 `scripts/...`。"""
    return path == prefix.rstrip("/") or path.startswith(prefix)


def requirement(scope):
    """scope → 是否必须预检 + 候选 topic 文件。"""
    norm = _norm_scope(scope)
    sensitive_paths = {p for p in norm if any(_hit(p, pref) for pref in SENSITIVE_PREFIXES)}
    sensitive = bool(sensitive_paths)
    topics = set()
    if sensitive:
        for p in norm:
            # 逐路径兜底，避免追加有明确规则的路径后丢失其他路径的预检主题。
            matched = False
            for prefixes, files in TOPIC_RULES:
                if any(_hit(p, pref) for pref in prefixes):
                    matched = True
                    topics.update(files)
            if p in sensitive_paths and not matched:
                topics.update(ALL_TOPICS)
    return {
        "required": sensitive,
        "sensitive": sensitive,
        "topics": sorted(topics),
        "policy": POLICY,
        "scope": norm,
    }


def task_policy(scope):
    """Bridge 建卡时存进 task 的稳定字段。"""
    req = requirement(scope)
    return {"required": req["required"], "policy": POLICY}


def _guide_dir(root):
    return os.path.join(root, GUIDE_REL)


def _guide_files(root):
    d = _guide_dir(root)
    if not os.path.isdir(d):
        return []
    return sorted(os.path.join(d, n) for n in os.listdir(d) if n.endswith(".md"))


def guide_sha256(root):
    h = hashlib.sha256()
    for p in _guide_files(root):
        h.update(os.path.basename(p).encode("utf-8"))
        h.update(b"\0")
        with open(p, "rb") as f:
            h.update(f.read())
        h.update(b"\0")
    return h.hexdigest()


def guide_commit(root):
    try:
        p = subprocess.run(
            ["git", "-C", root, "log", "-1", "--format=%H", "--", GUIDE_REL],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        return p.stdout.strip()
    except Exception:
        return ""


def parse_entries(root, errors=None):
    if errors is None:
        errors = []
    out = []
    for p in _guide_files(root):
        name = os.path.basename(p)
        with open(p, encoding="utf-8", errors="ignore") as f:
            text = f.read()
        ms = list(ENTRY_RE.finditer(text))
        for i, m in enumerate(ms):
            block = text[m.start(): ms[i + 1].start() if i + 1 < len(ms) else len(text)]
            e = {"id": m.group(1), "title": m.group(2).strip(), "file": name}
            for key, rx in FIELD_RE.items():
                mm = rx.search(block)
                e[key] = mm.group(1) if mm else ""
            e["has_origin"] = "- 出处：" in block
            for key in ("registered", "last_review", "status", "depth"):
                if not e[key]:
                    errors.append("%s 缺「%s」" % (e["id"], {
                        "registered": "登记", "last_review": "最近复核",
                        "status": "状态", "depth": "复核深度"}[key]))
            if not e["has_origin"]:
                errors.append("%s 缺「出处」" % e["id"])
            out.append(e)
    return out


def validate_guide(root, today=None):
    root = _root(root)
    errors = []
    entries = parse_entries(root, errors)
    ids = [e["id"] for e in entries]
    dup = sorted({x for x in ids if ids.count(x) > 1})
    if dup:
        errors.append("P 编号重复：%s" % ", ".join(dup))
    for p in _guide_files(root):
        with open(p, encoding="utf-8", errors="ignore") as f:
            text = f.read()
        if not STAMP_RE.search(text):
            errors.append("%s 缺「最新更新时间」" % os.path.basename(p))
        base = os.path.dirname(p)
        for m in LINK_RE.finditer(text):
            t = m.group(1).split("#")[0].split("?")[0]
            if not t or t.startswith(("http", "mailto:")):
                continue
            if not os.path.exists(os.path.normpath(os.path.join(base, t))):
                errors.append("%s 断链 → %s" % (os.path.basename(p), t))
    today = today or datetime.now(CST).date()
    for e in entries:
        if not e["last_review"]:
            continue
        try:
            d = date.fromisoformat(e["last_review"])
        except ValueError:
            errors.append("%s 最近复核日期格式非法：%s" % (e["id"], e["last_review"]))
            continue
        if e["status"] == "有效" and (today - d).days > 90:
            errors.append("%s 状态=有效 但最近复核 %s 超过 90 天" % (e["id"], e["last_review"]))
    return {"ok": not errors, "errors": errors, "entries": entries}


def candidates_for_scope(root, scope, entries=None):
    req = requirement(scope)
    entries = entries if entries is not None else parse_entries(_root(root))
    return [e for e in entries if e["file"] in req["topics"]]


def _state_path(root):
    return os.path.join(root, ".ai", "state.json")


def _load_state(root):
    p = _state_path(root)
    if not os.path.exists(p):
        raise PreflightError("缺少 .ai/state.json（先在仓根 bootstrap/init）")
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def _get_task(st, tid):
    t = (st.get("tasks") or {}).get(tid)
    if not t:
        raise PreflightError("任务不存在：%s" % tid)
    return t


def artifact_path(root, tid):
    return os.path.join(root, ARTIFACT_REL, "%s.json" % tid)


def init_artifact(root, task_id, force=False):
    """生成待填写的预检 JSON；返回 (path|None, message)。"""
    root = _root(root)
    st = _load_state(root)
    t = _get_task(st, task_id)
    scope = _norm_scope(t.get("scope") or [])
    req = requirement(scope)
    if not req["required"]:
        return None, "docs-only / 未命中代码、构建、运行路径：豁免，无需预检"
    gv = validate_guide(root)
    if not gv["ok"]:
        raise PreflightError("指南自检未通过：\n- " + "\n- ".join(gv["errors"]))
    cands = [e for e in gv["entries"] if e["file"] in req["topics"]]
    bad = [e["id"] for e in cands if e["status"] != "有效"]
    if bad:
        raise PreflightError("候选条目状态不是有效：%s；先复核并更新指南" % ", ".join(bad))
    p = artifact_path(root, task_id)
    if os.path.exists(p) and not force:
        raise PreflightError("已存在 %s；确认覆盖请加 --force" % os.path.relpath(p, root))
    art = {
        "schema": POLICY,
        "task_id": task_id,
        "created_at": datetime.now(CST).isoformat(timespec="seconds"),
        "guide_dir": GUIDE_REL.replace(os.sep, "/"),
        "guide_commit": guide_commit(root),
        "guide_sha256": guide_sha256(root),
        "scope": scope,
        "sensitive": req["sensitive"],
        "topics": req["topics"],
        "candidates": [
            {"id": e["id"], "title": e["title"], "file": e["file"],
             "status": e["status"], "last_review": e["last_review"]}
            for e in cands
        ],
        "reviewed": [
            {"id": e["id"], "applicable": None, "reason": ""}
            for e in cands
        ],
    }
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(art, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return p, "已生成 %s（%d 条候选）" % (os.path.relpath(p, root), len(cands))


def validate_artifact(root, task_id, scope=None, require_reviewed=True, path=None):
    """校验预检 JSON；返回 (ok, errors)。Bridge 的 claim/done 用这一入口。"""
    root = _root(root)
    p = path or artifact_path(root, task_id)
    if not os.path.exists(p):
        return False, [
            "缺少预检文件 %s；先跑 python3 scripts/agent/pitfall_preflight.py init --task %s"
            % (os.path.relpath(p, root), task_id)]
    try:
        with open(p, encoding="utf-8") as f:
            art = json.load(f)
    except Exception as e:
        return False, ["预检 JSON 读取失败：%s" % e]
    if art.get("schema") != POLICY:
        return False, ["schema 不是 %s" % POLICY]
    if art.get("task_id") != task_id:
        return False, ["task_id 不符：%r" % art.get("task_id")]
    if scope is None:
        try:
            t = _get_task(_load_state(root), task_id)
            scope = t.get("scope") or []
        except PreflightError as e:
            return False, [str(e)]
    scope = _norm_scope(scope)
    req = requirement(scope)
    if not req["required"]:
        return True, []
    errs = []
    if _norm_scope(art.get("scope")) != scope:
        errs.append("scope 与任务卡不一致；重新 init")
    if art.get("guide_sha256") != guide_sha256(root):
        errs.append("指南已变化（sha256 不符）；重新 init")
    gv = validate_guide(root)
    if not gv["ok"]:
        errs.extend(gv["errors"])
    cands = [e for e in gv["entries"] if e["file"] in req["topics"]]
    cand_ids = [e["id"] for e in cands]
    art_ids = [c.get("id") for c in (art.get("candidates") or [])]
    if sorted(cand_ids) != sorted(art_ids):
        errs.append("候选清单与现行规则 / 指南不一致；重新 init")
    bad = [e["id"] for e in cands if e["status"] != "有效"]
    if bad:
        errs.append("候选状态不是有效：%s；先复核并更新指南" % ", ".join(bad))
    if require_reviewed:
        seen = {}
        for r in art.get("reviewed") or []:
            rid = r.get("id")
            if rid in seen:
                errs.append("reviewed 重复：%s" % rid)
            seen[rid] = r
        missing = [x for x in cand_ids if x not in seen]
        extra = [x for x in seen if x not in cand_ids]
        if missing:
            errs.append("reviewed 缺：%s" % ", ".join(missing))
        if extra:
            errs.append("reviewed 多出：%s" % ", ".join(extra))
        for rid in cand_ids:
            r = seen.get(rid)
            if not r:
                continue
            if not isinstance(r.get("applicable"), bool):
                errs.append("%s reviewed.applicable 必须是 true/false" % rid)
            if not str(r.get("reason") or "").strip():
                errs.append("%s reviewed.reason 不能为空" % rid)
    return not errs, errs


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pitfall_preflight.py")
    ap.add_argument("--root", default=None, help="项目根（缺省从脚本位置或 AI_BRIDGE_ROOT 推导）")
    sub = ap.add_subparsers(dest="cmd", required=True)

    i = sub.add_parser("init", help="生成待填写的预检 JSON")
    i.add_argument("--task", required=True)
    i.add_argument("--force", action="store_true")

    v = sub.add_parser("validate", help="校验预检 JSON")
    v.add_argument("--task", required=True)
    v.add_argument("--require-reviewed", action="store_true")

    s = sub.add_parser("scope", help="查看 scope 的敏感性与候选 topic")
    s.add_argument("scope", nargs="*")

    a = ap.parse_args(argv)
    root = _root(a.root)
    if a.cmd == "init":
        try:
            p, msg = init_artifact(root, a.task, a.force)
        except PreflightError as e:
            print("[fail] %s" % e, file=sys.stderr)
            return 1
        print(msg)
        if p:
            with open(p, encoding="utf-8") as f:
                art = json.load(f)
            for c in art["candidates"]:
                print("  - %s %s" % (c["id"], c["title"]))
            print("请逐条填写 reviewed[].applicable / reason，然后：")
            print("  python3 scripts/agent/pitfall_preflight.py validate --task %s --require-reviewed" % a.task)
        return 0
    if a.cmd == "validate":
        ok, errs = validate_artifact(root, a.task, require_reviewed=a.require_reviewed)
        if ok:
            print("[ok] 坑位预检通过")
            return 0
        print("[fail] 坑位预检未通过：", file=sys.stderr)
        for e in errs:
            print("  - %s" % e, file=sys.stderr)
        return 1
    req = requirement(a.scope)
    print(json.dumps(req, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())