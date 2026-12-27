#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pitfall_preflight 自测：scope 敏感性、init/validate、指南变化、过期条目。

跑法：python3 scripts/agent/test_pitfall_preflight.py
退出码 0 = 全绿；非 0 = 有用例失败。
"""

import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pitfall_preflight as pp  # noqa: E402

FAILS = []
CHECKS = [0]


def ok(cond, what, detail=""):
    CHECKS[0] += 1
    if cond:
        return True
    FAILS.append("%s%s" % (what, ("　→ " + detail) if detail else ""))
    return False


def guide_text(last_review="2026-12-07", status="有效"):
    return (
        "# 03 · 测试指南\n\n"
        "> 最新更新时间：2026-12-07 CST\n\n"
        "## P-301 · 测试条目\n"
        "- 登记：2026-12-07 ｜ 最近复核：%s ｜ 状态：%s ｜ 复核深度：文档+脚本核对\n"
        "- 适用环境：测试\n- 现象：测试\n- 根因：测试\n- 处置：测试\n"
        "- 失效条件：测试\n- 复核方法：测试\n- 出处：测试\n" % (last_review, status)
    )


def make_root(last_review="2026-12-07", status="有效"):
    root = tempfile.mkdtemp(prefix="pitfall-test-")
    guide = os.path.join(root, "note", "开发避坑指南")
    os.makedirs(guide)
    with open(os.path.join(guide, "03_文档与协作.md"), "w", encoding="utf-8") as f:
        f.write(guide_text(last_review, status))
    os.makedirs(os.path.join(root, ".ai"))
    with open(os.path.join(root, ".ai", "state.json"), "w", encoding="utf-8") as f:
        json.dump({"tasks": {"T-1": {"id": "T-1", "scope": ["scripts"]}}}, f)
    return root


def test_requirement():
    r = pp.requirement(["scripts/agent"])
    ok(r["required"] is True and r["sensitive"] is True, "T1 代码路径应命中预检")
    ok("03_文档与协作.md" in r["topics"] and "02_测试与验证.md" in r["topics"],
       "T2 scripts 应带 02/03 候选", str(r))
    r = pp.requirement(["note/开发避坑指南"])
    ok(r["required"] is False and r["topics"] == [], "T3 docs-only 应豁免", str(r))
    r = pp.requirement(["docker"])
    ok(r["required"] is True and r["topics"] == ["01_容器与构建.md"],
       "T4 docker 应只带 01 候选", str(r))
    r = pp.requirement(["subprojects/console", "scripts/agent"])
    ok(r["topics"] == sorted(pp.ALL_TOPICS), "混合路径仍须覆盖未匹配的敏感目录", str(r))
    r = pp.requirement(["README.md", "docker", "note"])
    ok(r["topics"] == ["01_容器与构建.md", "02_测试与验证.md", "03_文档与协作.md"],
       "非敏感路径不触发全量兜底", str(r))


def test_flow():
    root = make_root()
    try:
        gv = pp.validate_guide(root)
        ok(gv["ok"], "T5 指南自检应通过", str(gv["errors"]))
        p, msg = pp.init_artifact(root, "T-1")
        ok(p and os.path.exists(p), "T6 init 应生成预检文件", msg)
        with open(p, encoding="utf-8") as f:
            art = json.load(f)
        ok(len(art["candidates"]) == 1 and art["candidates"][0]["id"] == "P-301",
           "T7 候选应为 P-301", str(art.get("candidates")))
        valid, errs = pp.validate_artifact(root, "T-1", ["scripts"], require_reviewed=True)
        ok(not valid and any("applicable" in e or "reason" in e for e in errs),
           "T8 未填 reviewed 应失败", str(errs))
        for r in art["reviewed"]:
            r["applicable"] = False
            r["reason"] = "本卡不涉及"
        with open(p, "w", encoding="utf-8") as f:
            json.dump(art, f, ensure_ascii=False, indent=2)
        valid, errs = pp.validate_artifact(root, "T-1", ["scripts"], require_reviewed=True)
        ok(valid, "T9 填写 reviewed 后应通过", str(errs))
        with open(os.path.join(root, "note", "开发避坑指南", "03_文档与协作.md"),
                  "a", encoding="utf-8") as f:
            f.write("\n")
        valid, errs = pp.validate_artifact(root, "T-1", ["scripts"], require_reviewed=True)
        ok(not valid and any("指南已变化" in e for e in errs),
           "T10 指南变化后应失败", str(errs))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_stale():
    root = make_root(last_review="2020-01-01")
    try:
        gv = pp.validate_guide(root)
        ok(not gv["ok"] and any("超过 90 天" in e for e in gv["errors"]),
           "T11 过期条目应被指南自检拒绝", str(gv["errors"]))
        try:
            pp.init_artifact(root, "T-1")
            ok(False, "T12 过期条目 init 应抛 PreflightError")
        except pp.PreflightError as e:
            ok("自检未通过" in str(e), "T12 过期条目 init 应抛 PreflightError", str(e))
    finally:
        shutil.rmtree(root, ignore_errors=True)


class PitfallPreflightTests(unittest.TestCase):
    def setUp(self):
        del FAILS[:]
        CHECKS[0] = 0

    def _run(self, function):
        function()
        self.assertEqual(FAILS, [], "\n".join(FAILS))
        self.assertGreater(CHECKS[0], 0)

    def test_requirement(self):
        self._run(test_requirement)

    def test_flow(self):
        self._run(test_flow)

    def test_stale(self):
        self._run(test_stale)


def main():
    test_requirement()
    test_flow()
    test_stale()
    if FAILS:
        print("✘ %d/%d 条失败：" % (len(FAILS), CHECKS[0]))
        for f in FAILS:
            print("   -", f)
        return 1
    print("✔ %d 条全绿" % CHECKS[0])
    return 0


if __name__ == "__main__":
    sys.exit(main())