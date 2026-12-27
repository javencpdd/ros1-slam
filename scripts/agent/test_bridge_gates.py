#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bridge.py 四道质量闸的自测：A new / B check / C claim / D done。

为什么要这四道闸
----------------
历史读数：115 张任务卡里 100 张「目标」停在占位符、99 张「验收标准」为空，
却一路 claim/handoff/done 走完了。原因不是谁偷懒，而是**工具全程没问过**
「要交付什么」「怎么算做完」「凭什么说做完了」。本自测就是钉住这四问。

三连结构（缺一条就是空测）
--------------------------
1. 主测：正反两向都观测——该拦的拦住、该放的放行。
2. 注入有效性：把占位符原文当目标喂进去，必须仍被判空；否则「判空」只是判了它自己。
3. 反控：补齐目标/给出真证据后必须放行，证明拦截来自目标与证据本身，
   不是无脑拒绝（无脑拒绝也能让主测全绿）。

跑法：python3 scripts/agent/test_bridge_gates.py
退出码 0 = 全绿；非 0 = 有用例失败（会逐条打印期望与实际）。
"""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
# 允许指向被注入缺陷的副本，用来证明这套自测真的会红（自测自己也可能是瞎的）
BRIDGE = os.environ.get("BRIDGE_UNDER_TEST") or os.path.join(HERE, "bridge.py")
PREFLIGHT = os.path.join(HERE, "pitfall_preflight.py")
PLACEHOLDER_GOAL = "一句话说清要交付什么"

FAILS = []
CHECKS = [0]


def ok(cond, what, detail=""):
    CHECKS[0] += 1
    if cond:
        return True
    FAILS.append("%s%s" % (what, ("　→ " + detail) if detail else ""))
    return False


def run(root, *argv):
    """跑 bridge.py，返回 (rc, stdout, stderr)。--root 必须放在子命令之前。"""
    cmd = [sys.executable, BRIDGE, "--root", root] + [str(x) for x in argv]
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       universal_newlines=True)
    return p.returncode, p.stdout, p.stderr


def run_pre(root, *argv):
    cmd = [sys.executable, PREFLIGHT, "--root", root] + [str(x) for x in argv]
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       universal_newlines=True)
    return p.returncode, p.stdout, p.stderr


def fill_preflight(report, reason, applicable=True):
    data = json.loads(report.read_bytes())
    for row in data["reviewed"]:
        row.update(applicable=applicable, reason=reason)
    report.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data["topics"]


def git_init(root):
    """BT04 起 done 要绑定真实提交，夹具必须是个有提交的 Git 仓。"""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "AI_BRIDGE_"))}
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = "/dev/null"
    with open(os.path.join(root, "baseline.txt"), "w", encoding="utf-8") as f:
        f.write("baseline\n")
    for argv in (["init", "-q"],
                 ["config", "user.name", "t"],
                 ["config", "user.email", "t@example.invalid"],
                 ["add", "-A"], ["commit", "-qm", "baseline"]):
        subprocess.run(["git"] + argv, cwd=root, env=env, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def card(root, tid):
    with open(os.path.join(root, ".ai", "tasks", "%s.md" % tid), encoding="utf-8") as f:
        return f.read()


def section(text, heading):
    """取某个二级小节的正文（到下一个 ## 之前）。"""
    i = text.find(heading + "\n")
    if i < 0:
        return ""
    start = i + len(heading) + 1
    j = text.find("\n## ", start)
    return text[start:j if j >= 0 else len(text)].strip()


def still_open(root, tid, what):
    """拒绝类用例之后核对卡仍没收口：否则后续断言会红在"任务已终态"而非判据本身。"""
    with open(os.path.join(root, ".ai", "state.json"), encoding="utf-8") as f:
        status = json.load(f)["tasks"][tid]["status"]
    ok(status != "done", what, "status=%s（说明前面某条误放行）" % status)


def main():
    root = tempfile.mkdtemp(prefix="bridge-gates-")
    git_init(root)
    try:
        rc, out, err = run(root, "init")
        if rc != 0:
            print("准备失败：init rc=%d\n%s\n%s" % (rc, out, err))
            return 2
        os.makedirs(os.path.join(root, "scripts"), exist_ok=True)
        os.makedirs(os.path.join(root, "note"), exist_ok=True)

        # ---------------- A：new 收目标与验收
        rc, out, err = run(root, "new", "空卡", "--as", "human", "--scope", "note")
        tid_empty = out.strip().splitlines()[-1] if out.strip() else ""
        ok(rc == 0 and tid_empty, "A1 空卡应创建成功", "rc=%d out=%r" % (rc, out))
        body = card(root, tid_empty)
        ok(PLACEHOLDER_GOAL in body, "A2 不带 --goal 时正文应留占位符")
        ok("- [ ]" in section(body, "## 验收标准"), "A3 不带 --accept 时验收标准应为空占位")
        ok("警告" in err and "--goal" in err, "A4 不带 --goal 应打警告并给出补法", "err=%r" % err)

        rc, out, err = run(root, "new", "满卡", "--as", "human", "--scope", "note",
                           "--goal", "把 X 做成 Y", "--accept", "验一条", "验二条")
        tid_full = out.strip().splitlines()[-1] if out.strip() else ""
        ok(rc == 0 and tid_full, "A5 带目标/验收的卡应创建成功", "rc=%d out=%r" % (rc, out))
        body = card(root, tid_full)
        ok("把 X 做成 Y" in section(body, "## 目标"), "A6 目标应原样落进正文")
        ok(PLACEHOLDER_GOAL not in body, "A7 带目标时不应残留占位符")
        acc = section(body, "## 验收标准")
        ok("- [ ] 验一条" in acc and "- [ ] 验二条" in acc, "A8 验收项应逐条成 checkbox",
           "实际=%r" % acc)
        ok("警告" not in err, "A9 带全参数时不应打警告", "err=%r" % err)

        ai = Path(root) / ".ai"
        label = "预计范围（可按任务目标扩展）"
        ok(label in body and label in card(root, "_template"), "新卡和模板应明确支持关联改动")

        # ---------------- C：claim 拒绝空目标，补齐后放行（反控）
        rc, out, err = run(root, "claim", tid_empty, "--as", "workbuddy", "--session", "s1")
        ok(rc != 0, "C1 空目标卡 claim 应失败", "rc=%d" % rc)
        ok("拒绝认领" in err, "C2 失败原因应写明拒绝认领", "err=%r" % err)
        ok("bridge.py goal" in err, "C3 失败信息里应给出补救命令", "err=%r" % err)

        # 注入有效性：占位符原文当目标，必须仍被判空
        rc, out, err = run(root, "goal", tid_empty, PLACEHOLDER_GOAL, "--as", "human")
        ok(rc != 0 and "占位符" in err, "C4 把占位符原文当目标写入应被拒",
           "rc=%d err=%r" % (rc, err))
        ok(PLACEHOLDER_GOAL in card(root, tid_empty), "C5 被拒后正文不应被改动")

        rc, out, err = run(root, "goal", tid_empty, "补上的目标", "--as", "human",
                           "--accept", "可核一条")
        ok(rc == 0, "C6 补目标应成功", "rc=%d err=%r" % (rc, err))
        body = card(root, tid_empty)
        ok("补上的目标" in section(body, "## 目标"), "C7 补的目标应落进正文")
        ok(PLACEHOLDER_GOAL not in body, "C8 补目标后占位符应消失")
        ok("- [ ] 可核一条" in section(body, "## 验收标准"), "C9 补的验收项应落进正文")

        rc, out, err = run(root, "claim", tid_empty, "--as", "workbuddy", "--session", "s1")
        ok(rc == 0, "C10 反控：补齐目标后 claim 必须放行", "rc=%d err=%r" % (rc, err))

        rc, out, err = run(root, "resume", "--as", "workbuddy", "--session", "s1")
        for view in (out, card(root, tid_empty), (ai / "HANDOFF.md").read_text(encoding="utf-8")):
            ok(rc == 0 and label in view and "note" in view and "之外不要动" not in view,
               "恢复、刷新卡头和交接时保留预计路径并允许扩展", view + err)

        # C11/C12 单战线：同一会话重复认领幂等，换卡必须先释放
        rc, out, err = run(root, "claim", tid_empty, "--as", "workbuddy", "--session", "s1")
        ok(rc == 0 and "幂等" in out, "C11 同会话重复 claim 同一卡应幂等放行", out + err)
        rc, out, err = run(root, "claim", tid_full, "--as", "workbuddy", "--session", "s1")
        ok(rc != 0 and "要换卡先" in out + err, "C12 同会话换卡应被拒", out + err)

        # 释放施工权，后续 D 组要认领别的卡
        rc, out, err = run(root, "handoff", tid_empty, "--to", "human", "--summary", "C组收尾",
                           "--as", "workbuddy", "--session", "s1", "--generation", "1")
        ok(rc == 0, "C13 claim 后必须能 handoff 释放施工权", "rc=%d err=%r" % (rc, err))

        # ---------------- B：check 报出空目标/空验收，不误报已填的
        rc, out, err = run(root, "new", "又一张空卡", "--as", "human", "--scope", "scripts")
        tid_bad = out.strip().splitlines()[-1] if out.strip() else ""
        rc, out, err = run(root, "check")
        ok("`%s` 没有目标" % tid_bad in out, "B1 check 应报出空目标的卡", "out=%r" % out)
        ok("`%s` 没有验收标准" % tid_bad in out, "B2 check 应报出空验收的卡", "out=%r" % out)
        ok("`%s` 没有目标" % tid_full not in out, "B3 check 不应误报已填目标的卡")
        ok("`%s` 没有目标" % tid_empty not in out, "B4 check 不应误报补过目标的卡")
        ok("历史积压" in out, "B5 应对历史空目标卡给一行汇总而不刷屏", "out=%r" % out)

        # ---------------- D：done 必须给真证据
        rc, out, err = run(root, "claim", tid_full, "--as", "workbuddy", "--session", "d1")
        ok(rc == 0, "D0 done 前必须先认领（单战线：无持有者不得写）", out + err)
        rc, out, err = run(root, "done", tid_full, "--as", "workbuddy")
        ok(rc != 0, "D1 无证据 done 应失败", "rc=%d" % rc)
        ok("必须给出证据" in err, "D2 失败原因应写明要证据", "err=%r" % err)

        rc, out, err = run(root, "done", tid_full, "--as", "workbuddy",
                           "--evidence", "note/并不存在.md")
        ok(rc != 0 and "不存在" in err, "D3 证据路径不存在应失败", "rc=%d err=%r" % (rc, err))
        ok("已完成。" not in card(root, tid_full), "D4 失败时不应把卡改成完成")

        # 普通关联改动无需事先补路径，完成提交可以包含预计路径之外的文件。
        (Path(root) / "README.md").write_text("related documentation\n", encoding="utf-8")
        subprocess.run(["git", "add", "README.md"], cwd=root, check=True)
        subprocess.run(["git", "commit", "-qm", "related documentation"], cwd=root, check=True)
        real = os.path.join(root, "note", "证据.md")
        with open(real, "w", encoding="utf-8") as f:
            f.write("evidence\n")
        rc, out, err = run(root, "done", tid_full, "--summary", "做完了",
                           "--as", "workbuddy", "--session", "d1", "--generation", "1",
                           "--commit", "HEAD", "--evidence", "note/证据.md")
        ok(rc == 0, "D5 反控：给了真实证据必须放行", "rc=%d err=%r" % (rc, err))
        body = card(root, tid_full)
        ok("证据：" in body and "note/证据.md" in body, "D6 完成记录应写入证据清单")
        ok("状态：`done`" in body, "D7 卡头状态应刷新成 done")

        rc, out, err = run(root, "check")
        ok("`%s` 没有目标" % tid_full not in out, "D8 done 后不应再报该卡缺目标")

        # ---------------- E：老卡的目标只写在正文里（state 无该字段），判据不得假红
        # 历史 115 张卡就是这么来的：正文有目标，state.json 里根本没有 goal 这个键。
        # 若判据只读 state，会把它们全误判成空 —— 假红比闸门闭眼更坏，人会学会无视它。
        # scope 用 note：与主测卡区分开，本组只验证「正文目标兼容」，与 scope 无关。
        # 单战线下一人一卡，E 组认领前上一张卡已 done 释放施工权。
        rc, out, err = run(root, "new", "老卡", "--as", "human", "--scope", "note")
        tid_legacy = out.strip().splitlines()[-1] if out.strip() else ""
        tf = os.path.join(root, ".ai", "tasks", "%s.md" % tid_legacy)

        def _rewrite(text, heading, body):
            head = heading + "\n"
            i = text.find(head)
            if i < 0:
                return text
            start = i + len(head)
            j = text.find("\n## ", start)
            return text[:start] + "\n" + body + "\n" + text[j:]

        with open(tf, encoding="utf-8") as f:
            txt = f.read()
        txt = _rewrite(txt, "## 目标", "正文里写全的老目标")
        txt = _rewrite(txt, "## 验收标准", "- [ ] 正文里的老验收项")
        with open(tf, "w", encoding="utf-8") as f:
            f.write(txt)

        rc, out, err = run(root, "check")
        ok("`%s` 没有目标" % tid_legacy not in out,
           "E1 目标只写在正文的老卡不应被判空（假红）", "out=%r" % out)
        ok("`%s` 没有验收标准" % tid_legacy not in out,
           "E2 验收只写在正文的老卡不应被判空（假红）")
        rc, out, err = run(root, "claim", tid_legacy, "--as", "workbuddy", "--session", "e1")
        ok(rc == 0, "E3 正文有目标的老卡应能正常 claim", "rc=%d err=%r" % (rc, err))

    finally:
        shutil.rmtree(root, ignore_errors=True)

    # ---------------- F：BR-02 最小依赖、plan_id 唯一、resume 瘦身、claim --next
    root2 = tempfile.mkdtemp(prefix="bridge-br02-")
    git_init(root2)
    try:
        run(root2, "init")
        rc, out, err = run(root2, "new", "前置", "--as", "workbuddy", "--scope", "note",
                           "--goal", "前置目标", "--accept", "前置验收", "--plan-id", "PLAN-1")
        pre = out.strip().splitlines()[-1]
        rc, out, err = run(root2, "new", "后置", "--as", "workbuddy", "--scope", "docs",
                           "--goal", "后置目标", "--accept", "后置验收", "--plan-id", "PLAN-2",
                           "--blocked-by", pre)
        post = out.strip().splitlines()[-1]
        ok(rc == 0, "带 blocked_by/plan_id 建卡成功", out + err)

        # plan_id 唯一映射
        rc, out, err = run(root2, "new", "重复", "--as", "workbuddy", "--scope", "scripts",
                           "--goal", "dup", "--accept", "dup", "--plan-id", "PLAN-1")
        ok(rc == 1 and "已有任务" in out + err, "重复 plan_id 建卡被拒", out + err)

        # 依赖未满足 → claim 拒绝；循环依赖在建卡时拒
        rc, out, err = run(root2, "claim", post, "--as", "workbuddy", "--session", "f1")
        ok(rc == 1 and "未验收" in out + err, "前置未 done 时 claim 被拒", out + err)
        rc, out, err = run(root2, "new", "循环", "--as", "workbuddy", "--scope", "ws",
                           "--goal", "cyc", "--accept", "cyc", "--blocked-by", "循环")
        ok(rc == 1 and ("依赖循环" in out + err or "未知前置" in out + err),
           "循环/自引用依赖建卡被拒", out + err)
        rc, out, err = run(root2, "new", "未知", "--as", "workbuddy", "--scope", "ws",
                           "--goal", "unk", "--accept", "unk", "--blocked-by", "T-NOPE-00")
        ok(rc == 1 and "未知前置" in out + err, "未知前置建卡被拒", out + err)

        # 前置 done 后后置可认领
        rc, out, err = run(root2, "claim", pre, "--as", "workbuddy", "--session", "f2")
        ok(rc == 0, "前置可认领", out + err)
        rc, out, err = run(root2, "done", pre, "--as", "workbuddy", "--session", "f2",
                           "--generation", "1", "--commit", "HEAD", "--evidence", ".ai/TASKS.md")
        ok(rc == 0, "前置可 done", out + err)
        rc, out, err = run(root2, "claim", post, "--as", "workbuddy", "--session", "f3")
        ok(rc == 0, "前置 done 后后置可认领", out + err)

        # resume 瘦身：不再强制读全局 HANDOFF/JOURNAL，且吐出前置与原件指针
        rc, out, err = run(root2, "resume", "--as", "workbuddy", "--session", "f3")
        ok("强制阅读顺序" not in out and "HANDOFF.md" not in out,
           "resume 不再强制读全局 HANDOFF", out[:300])
        ok("前置" in out and "plan_id" in out, "resume 吐前置与 plan_id", out[:400])

        # resume 只吐「本会话持有」的卡；别人持有时明确说明并停手
        rc, out, err = run(root2, "resume", "--as", "workbuddy", "--session", "f9")
        ok("施工权不在你手上" in out, "resume 对非持有者应明确停手", out[:400])
        ok("可认领候选" not in out, "有人持有时不应再列可领候选", out[:400])

        # 释放施工权，--next 才有机会走到"无合格卡"
        rc, out, err = run(root2, "handoff", post, "--to", "human", "--summary", "F组收尾",
                           "--as", "workbuddy", "--session", "f3", "--generation", "1")
        ok(rc == 0, "F 认领后 handoff 释放施工权", out + err)

        # status 分组列未结束任务，并给出下一步
        rc, out, err = run(root2, "status")
        ok("未结束任务 1 张" in out and "[阻塞/暂停 1]" in out,
           "status 按状态分组列未结束任务", out[:400])
        ok("→ 暂停待接续" in out, "status 每行给下一步提示", out[:400])

        # claim --next：原子挑选合格卡，且与 ID 互斥
        rc, out, err = run(root2, "claim", post, "--next", "--as", "workbuddy", "--session", "f4")
        ok(rc == 1 and "互斥" in out + err, "--next 与 ID 互斥", out + err)
        rc, out, err = run(root2, "claim", "--next", "--as", "workbuddy", "--session", "f4",
                           "--plan-id", "PLAN-2")
        ok(rc == 1 and "没有合格" in out + err, "--next 无合格卡时拒绝且不自动建卡", out + err)

        # ---------------- G：身份缺省拒绝 / init 闸门 / 知识写入（BR-01 补漏）
        rc, out, err = run(root2, "note", post, "无身份", "--session", "gx", "--generation", "1")
        ok(rc == 1 and "必须显式指定 --as" in out + err, "G1 缺 --as 的笔记写入被拒", out + err)
        rc, out, err = run(root2, "new", "无身份建卡", "--scope", "docs")
        ok(rc == 1 and "必须显式指定 --as" in out + err, "G2 缺 --as 的建卡被拒", out + err)
        rc, out, err = run(root2, "claim", post, "--session", "gx")
        ok(rc == 1 and "必须显式指定 --as" in out + err, "G3 缺 --as 的认领被拒", out + err)
        rc, out, err = run(root2, "knowledge", "无身份写知识")
        ok(rc == 1 and "必须显式指定 --as" in out + err, "G4 缺 --as 的知识写入被拒", out + err)
        rc, out, err = run(root2, "knowledge", "加锁写入的知识", "--as", "workbuddy")
        ok(rc == 0, "G5 带身份的 knowledge 写入成功", out + err)
        know = os.path.join(root2, ".ai", "knowledge.md")
        ok(os.path.exists(know) and "加锁写入的知识" in open(know, encoding="utf-8").read(),
           "G6 知识条目落盘且带署名")
        rc, out, err = run(root2, "init", "--force")
        ok(rc == 1 and "不得清除" in out + err, "G7 init --force 不得清掉未闭合任务", out + err)
        rc, out, err = run(root2, "check")
        ok(rc == 0, "G8 上述拒绝后 check 仍一致", out + err)
    finally:
        shutil.rmtree(root2, ignore_errors=True)

    # ---------------- H：BT04 done 绑真实提交与独立复核
    root3 = tempfile.mkdtemp(prefix="bridge-done-")
    git_init(root3)
    try:
        run(root3, "init")
        rc, out, err = run(root3, "new", "需复核卡", "--as", "workbuddy", "--scope", "note",
                           "--goal", "H", "--accept", "H", "--needs-l1")
        tid3 = out.strip().splitlines()[-1] if out.strip() else ""
        ok(rc == 0 and tid3, "H0 建带 needs_l1 的卡", out + err)
        rc, out, err = run(root3, "claim", tid3, "--as", "workbuddy", "--session", "h1")
        ok(rc == 0, "H1 认领", out + err)
        rc, out, err = run(root3, "done", tid3, "--as", "workbuddy", "--session", "h1",
                           "--generation", "1", "--evidence", "baseline.txt")
        ok(rc == 1 and "--commit" in out + err, "H2 done 缺 --commit 被拒", out + err)
        rc, out, err = run(root3, "done", tid3, "--as", "workbuddy", "--session", "h1",
                           "--generation", "1", "--evidence", "baseline.txt",
                           "--commit", "deadbeef")
        ok(rc == 1 and "不是本仓库的提交" in out + err, "H3 假提交被拒", out + err)
        rc, out, err = run(root3, "done", tid3, "--as", "workbuddy", "--session", "h1",
                           "--generation", "1", "--evidence", "baseline.txt", "--commit", "HEAD")
        ok(rc == 1 and "独立 L1" in out + err, "H4 needs_l1 缺复核被拒", out + err)
        # 2026-12-01 裁决：同工具可由独立子代理做正式 L1，但必须可核验
        sha3 = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root3,
                              stdout=subprocess.PIPE, universal_newlines=True).stdout.strip()
        with open(os.path.join(root3, "report_ok.md"), "w", encoding="utf-8") as f:
            f.write("# L1 复核\n\n被审提交：%s\n结论：PASS\n" % sha3[:12])
        rc, out, err = run(root3, "done", tid3, "--as", "workbuddy", "--session", "h1",
                           "--generation", "1", "--evidence", "baseline.txt", "--commit", "HEAD",
                           "--l1", "workbuddy", "--l1-commit", "HEAD", "--l1-ref", "report_ok.md")
        ok(rc == 1 and "独立审查单元" in out + err,
           "H5 同 agent 无 --l1-unit 被拒（禁自签）", out + err)
        rc, out, err = run(root3, "done", tid3, "--as", "workbuddy", "--session", "h1",
                           "--generation", "1", "--evidence", "baseline.txt", "--commit", "HEAD",
                           "--l1", "workbuddy", "--l1-commit", "HEAD", "--l1-ref", "report_ok.md",
                           "--l1-unit", "h1", "--l1-session", "sess-x", "--l1-scope", "全量")
        ok(rc == 1 and "自签" in out + err,
           "H5b 复核单元等于施工会话被拒", out + err)
        rc, out, err = run(root3, "done", tid3, "--as", "workbuddy", "--session", "h1",
                           "--generation", "1", "--evidence", "baseline.txt", "--commit", "HEAD",
                           "--l1", "workbuddy", "--l1-commit", "HEAD", "--l1-ref", "report_ok.md",
                           "--l1-unit", "sub-h1-a", "--l1-session", "sess-x", "--l1-scope", "全量")
        ok(rc == 1 and "自签" in out + err,
           "H5c 复核单元包含施工会话标识被拒", out + err)
        rc, out, err = run(root3, "done", tid3, "--as", "workbuddy", "--session", "h1",
                           "--generation", "1", "--evidence", "baseline.txt", "--commit", "HEAD",
                           "--l1", "workbuddy", "--l1-commit", "HEAD", "--l1-ref", "report_ok.md",
                           "--l1-unit", "l1-sub-a", "--l1-session", "workbuddy@h1",
                           "--l1-scope", "全量")
        ok(rc == 1 and "不是独立上下文" in out + err,
           "H5d 复核会话等于施工会话被拒", out + err)
        rc, out, err = run(root3, "done", tid3, "--as", "workbuddy", "--session", "h1",
                           "--generation", "1", "--evidence", "baseline.txt", "--commit", "HEAD",
                           "--l1", "workbuddy", "--l1-commit", "HEAD", "--l1-ref", "report_ok.md",
                           "--l1-unit", "l1-sub-a", "--l1-session", "sess-a")
        ok(rc == 1 and "l1-scope" in out + err,
           "H5e 同工具缺 --l1-scope 被拒", out + err)
        rc, out, err = run(root3, "done", tid3, "--as", "workbuddy", "--session", "h1",
                           "--generation", "1", "--evidence", "baseline.txt", "--commit", "HEAD",
                           "--l1", "workbuddy", "--l1-commit", "HEAD", "--l1-ref", "report_ok.md",
                           "--l1-unit", "l1-sub-a", "--l1-scope", "全量")
        ok(rc == 1 and "l1-session" in out + err,
           "H5f 同工具缺 --l1-session 被拒", out + err)
        rc, out, err = run(root3, "done", tid3, "--as", "workbuddy", "--session", "h1",
                           "--generation", "1", "--evidence", "baseline.txt", "--commit", "HEAD",
                           "--l1", "workbuddy", "--l1-commit", "HEAD", "--l1-ref", "nope.md",
                           "--l1-unit", "l1-sub-a", "--l1-session", "sess-a", "--l1-scope", "全量")
        ok(rc == 1 and "复核记录不存在" in out + err,
           "H5g 复核报告不存在被拒", out + err)
        with open(os.path.join(root3, "report_nosha.txt"), "w", encoding="utf-8") as f:
            f.write("我审过了，PASS。\n")
        rc, out, err = run(root3, "done", tid3, "--as", "workbuddy", "--session", "h1",
                           "--generation", "1", "--evidence", "baseline.txt", "--commit", "HEAD",
                           "--l1", "workbuddy", "--l1-commit", "HEAD", "--l1-ref", "report_nosha.txt",
                           "--l1-unit", "l1-sub-a", "--l1-session", "sess-a", "--l1-scope", "全量")
        ok(rc == 1 and "没有出现被审提交" in out + err,
           "H5h 报告没绑被审 SHA 被拒", out + err)
        # 换工具同样不能拿一个无关文件冒充报告（这是复核实测出来的绕过面）
        rc, out, err = run(root3, "done", tid3, "--as", "workbuddy", "--session", "h1",
                           "--generation", "1", "--evidence", "baseline.txt", "--commit", "HEAD",
                           "--l1", "codex", "--l1-commit", "HEAD", "--l1-ref", "baseline.txt")
        ok(rc == 1 and "没有出现被审提交" in out + err,
           "H5i 换工具也不许报告不绑 SHA", out + err)
        rc, out, err = run(root3, "done", tid3, "--as", "workbuddy", "--session", "h1",
                           "--generation", "1", "--evidence", "baseline.txt", "--commit", "HEAD",
                           "--l1", "unknown", "--l1-commit", "HEAD", "--l1-ref", "report_ok.md")
        ok(rc == 1 and "只接受真实工具身份" in out + err,
           "H5k unknown 占位身份被拒（不能当换工具用）", out + err)
        os.makedirs(os.path.join(root3, "report_dir"), exist_ok=True)
        with open(os.path.join(root3, "report_dir", "old.md"), "w", encoding="utf-8") as f:
            f.write("历史文档，恰好提到 %s\n" % sha3[:12])
        rc, out, err = run(root3, "done", tid3, "--as", "workbuddy", "--session", "h1",
                           "--generation", "1", "--evidence", "baseline.txt", "--commit", "HEAD",
                           "--l1", "codex", "--l1-commit", "HEAD", "--l1-ref", "report_dir")
        ok(rc == 1 and "必须是单个文件" in out + err,
           "H5l 目录不能当复核报告（防拼历史文档凑 SHA）", out + err)
        still_open(root3, tid3, "H5m 上述拒绝都没把卡误收口")
        rc, out, err = run(root3, "done", tid3, "--as", "workbuddy", "--session", "h1",
                           "--generation", "1", "--evidence", "baseline.txt", "--commit", "HEAD",
                           "--l1", "随便写", "--l1-commit", "HEAD", "--l1-ref", "report_ok.md")
        ok(rc != 0 and "invalid choice" in (out + err),
           "H5j 未知工具名被参数层拒绝（堵换工具分支绕过）", out + err)
        rc, out, err = run(root3, "done", tid3, "--as", "workbuddy", "--session", "h1",
                           "--generation", "1", "--evidence", "baseline.txt", "--commit", "HEAD",
                           "--l1", "codex", "--l1-commit", "HEAD", "--l1-ref", "report_ok.md")
        ok(rc == 0, "H6 换工具复核后可 done", out + err)
        with open(os.path.join(root3, ".ai", "state.json"), encoding="utf-8") as f:
            t3 = json.load(f)["tasks"][tid3]
        ok(t3["status"] == "done" and len(t3.get("commit") or "") == 40,
           "H7 记录完整 commit", str(t3.get("commit")))
        ok((t3.get("l1") or {}).get("agent") == "codex", "H8 记录独立复核者", str(t3.get("l1")))
        ok(t3.get("accept_snapshot") == ["H"], "H9 记录验收快照", str(t3.get("accept_snapshot")))

        # 反控：同工具 + 独立单元 + 绑 SHA 的报告 ⇒ 必须放行（否则上面的拒绝可能是无脑拒绝）
        rc, out, err = run(root3, "new", "同工具复核卡", "--as", "workbuddy", "--scope", "note",
                           "--goal", "H2", "--accept", "H2", "--needs-l1")
        tid4 = out.strip().splitlines()[-1] if out.strip() else ""
        ok(rc == 0 and tid4, "H10 建第二张 needs_l1 卡", out + err)
        run(root3, "claim", tid4, "--as", "workbuddy", "--session", "h2")
        sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root3, stdout=subprocess.PIPE,
                             universal_newlines=True).stdout.strip()
        with open(os.path.join(root3, "l1_report.md"), "w", encoding="utf-8") as f:
            f.write("# L1 复核\n\n被审提交：%s\n结论：PASS\n" % sha[:12])
        rc, out, err = run(root3, "done", tid4, "--as", "workbuddy", "--session", "h2",
                           "--generation", "1", "--evidence", "baseline.txt", "--commit", "HEAD",
                           "--l1", "workbuddy", "--l1-commit", "HEAD", "--l1-ref", "l1_report.md",
                           "--l1-unit", "l1-subagent-b", "--l1-session", "sess-l1-b",
                           "--l1-scope", "设计/源码/差异/证据/判据")
        ok(rc == 0, "H11 同工具独立单元复核后可 done", out + err)
        with open(os.path.join(root3, ".ai", "state.json"), encoding="utf-8") as f:
            t4 = json.load(f)["tasks"][tid4]
        ok((t4.get("l1") or {}).get("unit") == "l1-subagent-b",
           "H12 记录复核单元与范围", str(t4.get("l1")))
        ok("l1-subagent-b" in card(root3, tid4), "H13 卡片元信息回写复核单元")
    finally:
        shutil.rmtree(root3, ignore_errors=True)

    # ---------------- K：失联强制收回（BT01 例外口的审计约束）
    root4 = tempfile.mkdtemp(prefix="bridge-reclaim-")
    git_init(root4)
    try:
        run(root4, "init")
        rc, out, err = run(root4, "new", "失联卡", "--as", "workbuddy", "--scope", "note",
                           "--goal", "K", "--accept", "K")
        tid4 = out.strip().splitlines()[-1] if out.strip() else ""
        ok(rc == 0 and tid4, "K0 建卡", out + err)
        rc, out, err = run(root4, "claim", tid4, "--as", "codex", "--session", "gone")
        ok(rc == 0, "K1 原持有者认领", out + err)

        bad = [
            ("缺理由", ("--by", "human", "--confirm", tid4)),
            ("缺裁定人", ("--reason", "失联", "--confirm", tid4)),
            ("确认不符", ("--reason", "失联", "--by", "human", "--confirm", "WRONG")),
        ]
        for name, tail in bad:
            rc, out, err = run(root4, "reclaim", tid4, "--as", "workbuddy", *tail)
            ok(rc == 1, "K2 %s 被拒" % name, out + err)
        with open(os.path.join(root4, ".ai", "state.json"), encoding="utf-8") as f:
            st4 = json.load(f)
        ok(st4.get("holder", {}).get("key") == "codex@gone", "K3 拒绝后 holder 未被误放")

        rc, out, err = run(root4, "reclaim", tid4, "--as", "workbuddy", "--session", "w9",
                           "--reason", "授权人裁定失联", "--by", "human", "--confirm", tid4)
        ok(rc == 0 and "reclaimed" in out, "K4 三件套齐全后成功收回", out + err)
        with open(os.path.join(root4, ".ai", "state.json"), encoding="utf-8") as f:
            st4 = json.load(f)
        ok(st4.get("holder") is None, "K5 全局 holder 已清除", str(st4.get("holder")))
        log = st4.get("reclaims") or []
        ok(len(log) == 1 and log[0]["from"]["key"] == "codex@gone"
           and log[0]["by"] == "human" and log[0]["reason"] == "授权人裁定失联",
           "K6 审计记下原持有者/裁定人/理由", str(log))
        ok("codex@gone" not in (st4.get("cursors") or {}), "K7 旧会话游标已清", str(st4.get("cursors")))
        ok(st4["tasks"][tid4]["status"] == "blocked"
           and st4["tasks"][tid4]["session"] is None,
           "K8 任务转 blocked 等接手方 claim", st4["tasks"][tid4]["status"])
        rc, out, err = run(root4, "claim", tid4, "--as", "workbuddy", "--session", "w9")
        ok(rc == 0 and "generation=2" in out, "K9 接手方正常 claim 且代次递增", out + err)
        rc, out, err = run(root4, "check")
        ok(rc == 0, "K10 收回后 check 一致", out + err)
    finally:
        shutil.rmtree(root4, ignore_errors=True)

    # ---------------- L：坑位预检（Bridge 前置 + docs-only 豁免）
    root5 = tempfile.mkdtemp(prefix="bridge-pitfall-")
    git_init(root5)
    try:
        run(root5, "init")
        guide = os.path.join(root5, "note", "开发避坑指南")
        os.makedirs(guide)
        with open(os.path.join(guide, "03_文档与协作.md"), "w", encoding="utf-8") as f:
            f.write(
                "# 03 · 测试指南\n\n"
                "> 最新更新时间：2026-12-07 CST\n\n"
                "## P-301 · 测试条目\n"
                "- 登记：2026-12-07 ｜ 最近复核：2026-12-07 ｜ 状态：有效 ｜ "
                "复核深度：文档+脚本核对\n"
                "- 适用环境：测试\n- 现象：测试\n- 根因：测试\n- 处置：测试\n"
                "- 失效条件：测试\n- 复核方法：测试\n- 出处：测试\n")
        rc, out, err = run(root5, "new", "敏感卡", "--as", "workbuddy", "--scope", "scripts",
                           "--goal", "测试预检", "--accept", "预检")
        tid5 = out.strip().splitlines()[-1] if out.strip() else ""
        ok(rc == 0 and tid5, "L0 建敏感卡", out + err)
        ok("坑位预检：必须" in card(root5, tid5), "L1 敏感卡应标必须预检")
        rc, out, err = run(root5, "claim", tid5, "--as", "workbuddy", "--session", "l1")
        ok(rc != 0 and "坑位预检" in out + err, "L2 缺预检 claim 应被拒", out + err)
        rc, out, err = run_pre(root5, "init", "--task", tid5)
        ok(rc == 0, "L3 preflight init 应成功", out + err)
        ai = Path(root5) / ".ai"
        fill_preflight(ai / "pitfall" / (tid5 + ".json"), "测试：本卡不涉及该条", applicable=False)
        rc, out, err = run_pre(root5, "validate", "--task", tid5, "--require-reviewed")
        ok(rc == 0, "L4 填写 reviewed 后 validate 应通过", out + err)
        rc, out, err = run(root5, "claim", tid5, "--as", "workbuddy", "--session", "l1")
        ok(rc == 0, "L5 预检通过后 claim 应放行", out + err)
        rc, out, err = run(root5, "new", "文档卡", "--as", "workbuddy", "--scope", "note",
                           "--goal", "文档", "--accept", "文档")
        tid5d = out.strip().splitlines()[-1] if out.strip() else ""
        ok("坑位预检：豁免" in card(root5, tid5d), "L6 文档卡应标豁免")
        with open(os.path.join(guide, "03_文档与协作.md"), "a", encoding="utf-8") as f:
            f.write("\n")
        ev = os.path.join(root5, "note", "证据.md")
        with open(ev, "w", encoding="utf-8") as f:
            f.write("evidence\n")
        rc, out, err = run(root5, "done", tid5, "--as", "workbuddy", "--session", "l1",
                           "--generation", "1", "--commit", "HEAD", "--evidence", "note/证据.md")
        ok(rc != 0 and "坑位预检" in out + err, "L7 指南变化后 done 应拒绝", out + err)
        run(root5, "handoff", tid5, "--to", "human", "--summary", "L收尾",
            "--as", "workbuddy", "--session", "l1", "--generation", "1")
        rc, out, err = run(root5, "check")
        ok(rc == 0, "L8 拒绝后 check 仍一致", out + err)

        # 纯文档任务涉及开发工具时，可在原代次补预检，不需要交权。
        rc, out, err = run(root5, "claim", tid5d, "--as", "workbuddy", "--session", "docs")
        ok(rc == 0, "文档卡可直接认领", out + err)
        before = (ai / "state.json").read_bytes()
        note = ("note", tid5d, "需更新协作工具", "--as", "workbuddy")
        (Path(root5) / "escape").symlink_to("..")
        for session, gen, path in (("other", 1, "scripts"), ("docs", 2, "scripts"),
                                   ("docs", 1, "../other"), ("docs", 1, "escape/file"),
                                   ("docs", 1, ".git/config"), ("docs", 1, "/tmp")):
            rc, out, err = run(root5, *note, "--session", session, "--generation", gen,
                               "--add-scope", path)
            ok(rc != 0 and (ai / "state.json").read_bytes() == before,
               "追加路径须核持有者、代次与路径安全", path + out + err)
        owner = ("--session", "docs", "--generation", "1")
        rc, out, err = run(root5, *note, *owner, "--add-scope", "scripts/", "scripts")
        updated = json.loads((ai / "state.json").read_bytes())
        ok(rc == 0 and updated["holder"] == json.loads(before)["holder"]
           and updated["tasks"][tid5d]["scope"] == ["note", "scripts"]
           and "坑位预检：必须" in card(root5, tid5d) and "补充预计路径" in card(root5, tid5d),
           "追加预计路径去重、更新预检与任务卡，保留持有记录", out + err)
        done = ("done", tid5d, "--as", "workbuddy", *owner, "--commit", "HEAD",
                "--evidence", "note/证据.md")
        rc, out, err = run(root5, *done)
        ok(rc != 0 and "坑位预检" in err, "文档扩至代码后不能沿用文档豁免", out + err)
        rc, out, err = run_pre(root5, "init", "--task", tid5d)
        ok(rc == 0, "原卡可生成预检", out + err)
        report = ai / "pitfall" / (tid5d + ".json")
        topics = fill_preflight(report, "补查工具变更")
        ok(topics == ["02_测试与验证.md", "03_文档与协作.md"],
           "文档加 scripts 仅覆盖 02/03", str(topics))
        rc, out, err = run(root5, *note, *owner, "--add-scope", "subprojects")
        ok(rc == 0 and "重新生成" in out, "追加未匹配的敏感路径须提示更新预检", out + err)
        rc, out, err = run(root5, *done)
        ok(rc != 0 and "坑位预检" in err, "追加新主题后旧预检失效", out + err)
        rc, out, err = run_pre(root5, "init", "--task", tid5d, "--force")
        all_topics = ["01_容器与构建.md", "02_测试与验证.md", "03_文档与协作.md", "05_仿真与真机.md"]
        topics = fill_preflight(report, "已补查新增路径")
        ok(rc == 0 and topics == all_topics, "追加 subprojects 后应覆盖全量主题", str(topics))
        rc, out, err = run(root5, *note, *owner, "--add-scope", "subprojects/")
        ok(rc == 0 and "重新生成" not in out, "重复追加保留原预检", out + err)
        rc, out, err = run(root5, *done)
        ok(rc == 0, "补齐预检后在原代次完成", out + err)

        # 反向追加文档也不能缩减原敏感路径所需的主题。
        rc, out, err = run(root5, "new", "子项目卡", "--as", "workbuddy", "--scope", "subprojects",
                           "--goal", "验证追加文档", "--accept", "主题完整")
        sub_id = out.strip()
        sub_report = ai / "pitfall" / (sub_id + ".json")
        rc, out, err = run_pre(root5, "init", "--task", sub_id)
        topics = fill_preflight(sub_report, "已查子项目")
        ok(rc == 0 and topics == all_topics, "未匹配的敏感路径需全量预检", str(topics))
        rc, out, err = run(root5, "claim", sub_id, "--as", "workbuddy", "--session", "docs")
        ok(rc == 0, "预检完成可认领子项目卡", out + err)
        rc, out, err = run(root5, "note", sub_id, "补交接文档", "--as", "workbuddy", *owner,
                           "--add-scope", "note")
        ok(rc == 0, "子项目卡可追加文档", out + err)
        rc, out, err = run_pre(root5, "init", "--task", sub_id, "--force")
        data = json.loads(sub_report.read_bytes())
        ok(rc == 0 and data["topics"] == all_topics, "追加 note 后仍覆盖全量主题", str(data))
    finally:
        shutil.rmtree(root5, ignore_errors=True)

    total = CHECKS[0]
    if FAILS:
        print("✘ %d/%d 条失败：" % (len(FAILS), total))
        for f in FAILS:
            print("   -", f)
        return 1
    print("✔ %d 条全绿" % total)
    return 0


if __name__ == "__main__":
    sys.exit(main())
