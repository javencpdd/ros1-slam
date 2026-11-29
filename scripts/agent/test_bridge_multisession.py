#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bridge.py 单战线接力自测：全局唯一持有者 + 代次接力 + 游标不参与授权。

背景（2026-11-30）：2026-11-29 曾把「同一时刻一条战线」改成「多战线 + scope 互斥」，
按任务分片存游标。最新设计文档 §1/§2 又反过来收口为**单战线**：
全项目同一时刻只允许一个会话施工（含不同任务），授权只认 state.json 的全局
`holder`，`cursors` 退化为只读兼容视图、不参与任何授权判断。

本测试钉住六条判据：

  1. 独占：他人持有时，认领任何卡都拒绝（含 scope 完全不相交的另一张）。
  2. 幂等：同会话重复 claim 同一张卡 → rc=0，代次不涨。
  3. 换卡：同会话换另一张卡 → 拒绝，必须先 handoff/done。
  4. 接力：handoff 释放后另一会话可接同一张卡，代次 1→2，旧代次写入被拒。
  5. 游标失权：把 cursors 人为改乱，授权判断不受影响，check 只提示不报错。
  6. 自洽：in_progress 但没有 holder → check 硬错误；无 scope 卡不可施工。

跑法：python3 scripts/agent/test_bridge_multisession.py
退出码 0 = 全绿；非 0 = 有用例失败。只操作 tempfile 副本，不碰真实 .ai/。
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
BRIDGE = os.environ.get("BRIDGE_UNDER_TEST") or os.path.join(HERE, "bridge.py")

FAILS = []
CHECKS = [0]


def ok(cond, what, detail=""):
    CHECKS[0] += 1
    if cond:
        return True
    FAILS.append("%s%s" % (what, ("　→ " + detail) if detail else ""))
    return False


def run(root, *argv):
    cmd = [sys.executable, BRIDGE, "--root", root] + [str(x) for x in argv]
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       universal_newlines=True)
    return p.returncode, p.stdout, p.stderr


def state(root):
    with open(os.path.join(root, ".ai", "state.json"), encoding="utf-8") as f:
        return json.load(f)


def patch_state(root, **kw):
    st = state(root)
    st.update(kw)
    with open(os.path.join(root, ".ai", "state.json"), "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1)


def main():
    root = tempfile.mkdtemp(prefix="bridge-single-")
    try:
        # 干净 init 夹具：不复制本机 .ai（真实活跃卡会污染判据，也让 CI 无法复跑）。
        rc, out, err = run(root, "init")
        ok(rc == 0, "干净临时仓库 init 成功", out + err)

        rc, out, err = run(root, "new", "A任务", "--as", "workbuddy",
                           "--scope", "scripts", "--goal", "A", "--accept", "A")
        a = out.strip().splitlines()[-1] if out.strip() else ""
        rc2, out2, err2 = run(root, "new", "B任务", "--as", "workbuddy",
                              "--scope", "note", "--goal", "B", "--accept", "B")
        b = out2.strip().splitlines()[-1] if out2.strip() else ""
        ok(rc == 0 and rc2 == 0 and a and b, "两张不同 scope 的卡建立成功", err + err2)

        # ---- 1. 认领与全局持有记录
        rc, out, err = run(root, "claim", a, "--as", "workbuddy", "--session", "s1")
        ok(rc == 0 and "generation=1" in out, "s1 认领 A 成功且代次=1", out + err)
        h = state(root).get("holder") or {}
        ok(h.get("key") == "workbuddy@s1" and h.get("task") == a,
           "state.json 落全局 holder（key/task）", str(h))
        ok(h.get("role") == "build" and h.get("host") and h.get("workspace")
           and h.get("generation") == 1,
           "holder 记录含 role/host/workspace/generation", str(h))

        rc, out, err = run(root, "claim", a, "--as", "workbuddy")
        ok(rc == 1 and "--session" in out + err, "claim 不带 --session 被拒", out + err)

        # ---- 2. 单战线：他人持有时不同任务也拒绝
        rc, out, err = run(root, "claim", b, "--as", "workbuddy", "--session", "s2")
        ok(rc == 1 and "单战线" in out + err,
           "他人持有时认领不同 scope 的卡也拒绝", out + err)
        ok((state(root).get("holder") or {}).get("task") == a, "被拒后持有者不变")

        # ---- 3. 幂等 / 换卡
        rc, out, err = run(root, "claim", a, "--as", "workbuddy", "--session", "s1")
        ok(rc == 0 and "幂等" in out, "同会话重复 claim 同一卡幂等放行", out + err)
        ok((state(root).get("holder") or {}).get("generation") == 1,
           "幂等重复 claim 不涨代次", str(state(root).get("holder")))
        rc, out, err = run(root, "claim", b, "--as", "workbuddy", "--session", "s1")
        ok(rc == 1 and "要换卡先" in out + err, "同会话换卡被拒（一人一卡）", out + err)

        # ---- 4. 代次闸门
        rc, out, err = run(root, "note", a, "缺代次", "--as", "workbuddy", "--session", "s1")
        ok(rc == 1 and "--generation" in out + err, "缺代次写入被拒", out + err)
        rc, out, err = run(root, "note", a, "旧代次", "--as", "workbuddy", "--session", "s1",
                           "--generation", "99")
        ok(rc == 1 and "代次不符" in out + err, "错误代次写入被拒", out + err)
        rc, out, err = run(root, "note", a, "非持有者", "--as", "workbuddy", "--session", "s2",
                           "--generation", "1")
        ok(rc == 1 and "非持有者" in out + err, "非持有者写入被拒", out + err)
        rc, out, err = run(root, "note", a, "正确代次", "--as", "workbuddy", "--session", "s1",
                           "--generation", "1")
        ok(rc == 0, "持有者带正确代次写入放行", out + err)

        rc, out, err = run(root, "check")
        ok(rc == 0, "持有者与任务一致时 check 通过", out + err)

        # ---- 5. resume 只吐本会话持有的卡
        rc, out, err = run(root, "resume", "--as", "workbuddy", "--session", "s1")
        ok("A任务" in out and "B任务" not in out, "resume s1 只吐 A", out[:300])
        ok("施工权：" in out, "resume 同时交代施工权归属", out[:300])
        rc, out, err = run(root, "resume", "--as", "workbuddy", "--session", "s2")
        ok("施工权不在你手上" in out, "非持有者 resume 明确停手", out[:300])
        ok("可认领候选" not in out, "有人持有时不列可领候选", out[:300])

        # ---- 6. 接力：handoff 后换会话接同一张卡，代次 1→2
        rc, out, err = run(root, "handoff", a, "--to", "human", "--summary", "交接",
                           "--as", "workbuddy", "--session", "s1", "--generation", "1")
        ok(rc == 0, "持有者带正确代次 handoff 成功", out + err)
        ok(state(root).get("holder") is None, "handoff 后全局施工权已释放",
           str(state(root).get("holder")))
        ok("workbuddy@s1" not in (state(root).get("cursors") or {}),
           "handoff 后兼容游标被清除")

        rc, out, err = run(root, "resume", "--as", "workbuddy", "--session", "s1")
        ok("A任务" not in out, "交接后旧会话不再拿到死卡", out[:300])

        rc, out, err = run(root, "claim", a, "--as", "workbuddy", "--session", "s2")
        ok(rc == 0 and "generation=2" in out, "另一会话接力同一张卡，代次涨到 2", out + err)
        h2 = state(root).get("holder") or {}
        ok(h2.get("key") == "workbuddy@s2" and h2.get("generation") == 2,
           "接力后 holder 换成 s2 且代次=2", str(h2))
        rc, out, err = run(root, "note", a, "旧代次回写", "--as", "workbuddy", "--session", "s1",
                           "--generation", "1")
        ok(rc == 1 and ("代次不符" in out + err or "非持有者" in out + err),
           "交接后旧会话/旧代次写入被拒", out + err)

        # ---- 7. 游标不参与授权：人为改乱 cursors，授权判断不受影响
        patch_state(root, cursors={"workbuddy@s2": {"task": "T-NOPE-99", "generation": 99},
                                   "codex@s9": {"task": a}})
        rc, out, err = run(root, "note", a, "游标改乱后仍可写", "--as", "workbuddy",
                           "--session", "s2", "--generation", "2")
        ok(rc == 0, "cursors 被改乱不影响持有者写入（已不参与授权）", out + err)
        rc, out, err = run(root, "note", a, "幽灵仍被拒", "--as", "codex", "--session", "s9",
                           "--generation", "2")
        ok(rc == 1 and "非持有者" in out + err,
           "往 cursors 里塞假条目也拿不到授权", out + err)
        rc, out, err = run(root, "check")
        ok(rc == 0 and "兼容游标" in out,
           "游标不一致只提示不报硬错误", out + err)

        # ---- 8. 自洽性：in_progress 但没有 holder → 硬错误
        st = state(root)
        saved = st["holder"]
        patch_state(root, holder=None)
        rc, out, err = run(root, "check")
        ok(rc == 1 and "没有全局持有者" in out, "有 in_progress 但无 holder → check 硬错误",
           out + err)
        patch_state(root, holder=saved)
        rc, out, err = run(root, "check")
        ok(rc == 0, "恢复 holder 后 check 重新一致", out + err)

        # ---- 9. 无 scope 卡：只读兼容，施工硬拒
        rc, out, err = run(root, "new", "D任务", "--as", "workbuddy",
                           "--goal", "D", "--accept", "D")
        d = out.strip().splitlines()[-1] if out.strip() else ""
        rc, out, err = run(root, "check")
        ok("没有限定 scope" in out, "无 scope 卡在 check 中仅告警（兼容历史卡）", out)
        rc, out, err = run(root, "handoff", a, "--to", "human", "--summary", "让位",
                           "--as", "workbuddy", "--session", "s2", "--generation", "2")
        ok(rc == 0, "接力者也能正常 handoff 释放", out + err)
        rc, out, err = run(root, "claim", d, "--as", "workbuddy", "--session", "s4")
        ok(rc == 1 and "未限定 scope" in out + err,
           "无 scope 卡施工被硬拒（拦截来自 scope 本身）", out + err)

        # ---- 10. 反控：合法卡可认领；老调用无 --session 只在无人持有时回退只读
        rc, out, err = run(root, "resume", "--as", "human")
        ok("A任务" in out or "当前会话无进行中任务" in out,
           "无人持有时无 --session 的老调用仍可只读回退", out[:300])
        rc, out, err = run(root, "new", "E任务", "--as", "workbuddy",
                           "--scope", "docs", "--goal", "E", "--accept", "E")
        e = out.strip().splitlines()[-1] if out.strip() else ""
        rc, out, err = run(root, "claim", e, "--as", "workbuddy", "--session", "s5")
        ok(rc == 0, "反控：合法 scope 的卡可认领（不是无脑拒绝）", out + err)
    finally:
        shutil.rmtree(root, ignore_errors=True)

    print("检查项=%d  失败=%d" % (CHECKS[0], len(FAILS)))
    for f in FAILS:
        print("FAIL:", f)
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
