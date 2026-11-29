#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bridge.py 多战线改造自测：会话分片游标 + scope 机械互斥 + 显式 --session。

背境（2026-11-29）：原状态机只有全局 `current_task` 一个标量，
`claim` 无条件覆盖它，`owner` 只存 agent 名 —— 同一 agent 的两个会话
在状态机里完全不可区分，`resume` 只吐全局那一个，互相串台。
本测试钉住改造后的五条判据：

  1. 主测：两会话认领不同 scope 的任务 → 均成功，cursors 分片并存。
  2. 主测：scope 相交的第三张卡 → claim 硬拒绝（rc=1），不进 cursors。
  3. 主测：同一任务被另一会话抢 → 双持硬拒绝（rc=1）。
  4. 主测：resume --session s1/s2 各吐各的卡；handoff 后旧会话不再拿到死卡。
  5. 注入有效性 + 反控：把 scope 清空后应放行（证明拦截来自 scope 本身，
     不是无脑拒绝）；不带 --session 的老调用仍走全局 current 兼容路径。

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


def main():
    root = tempfile.mkdtemp(prefix="bridge-multi-")
    try:
        src = os.path.join(HERE, "..", "..", ".ai")
        shutil.copytree(src, os.path.join(root, ".ai"))
        # 跨机 root 保护：副本的 state.root 必须改成本机路径
        sp = os.path.join(root, ".ai", "state.json")
        with open(sp, encoding="utf-8") as f:
            st = json.load(f)
        st["root"] = root
        with open(sp, "w", encoding="utf-8") as f:
            json.dump(st, f, ensure_ascii=False, indent=2)

        rc, out, err = run(root, "new", "A任务", "--as", "workbuddy",
                           "--scope", "scripts", "--goal", "A", "--accept", "A")
        a = out.strip().splitlines()[-1] if out.strip() else ""
        rc2, out2, err2 = run(root, "new", "B任务", "--as", "workbuddy",
                              "--scope", "note", "--goal", "B", "--accept", "B")
        b = out2.strip().splitlines()[-1] if out2.strip() else ""
        ok(rc == 0 and rc2 == 0 and a and b, "两张不同 scope 的卡建立成功", err + err2)

        rc, out, err = run(root, "claim", a, "--as", "workbuddy", "--session", "s1")
        ok(rc == 0, "会话 s1 认领 A 成功", err)
        rc, out, err = run(root, "claim", b, "--as", "workbuddy", "--session", "s2")
        ok(rc == 0, "会话 s2 认领 B 成功（多战线允许）", err)
        cur = state(root).get("cursors") or {}
        ok("workbuddy@s1" in cur and "workbuddy@s2" in cur,
           "cursors 按会话分片并存", str(cur))

        rc, out, err = run(root, "check")
        ok(rc == 0, "两 scope 不相交的活跃任务 check 通过", out + err)

        rc, out, err = run(root, "new", "C任务", "--as", "workbuddy",
                           "--scope", "scripts/agent", "--goal", "C", "--accept", "C")
        c = out.strip().splitlines()[-1] if out.strip() else ""
        rc, out, err = run(root, "claim", c, "--as", "workbuddy", "--session", "s3")
        ok(rc == 1 and "scope 冲突" in out + err,
           "scope 相交任务被硬拒绝（rc=1）", out + err)
        ok("workbuddy@s3" not in state(root).get("cursors", {}),
           "被拒任务未进 cursors")

        rc, out, err = run(root, "claim", a, "--as", "workbuddy", "--session", "s2")
        ok(rc == 1 and "双持" in out + err,
           "同一任务被别的会话抢被硬拒绝（rc=1）", out + err)

        rc, out, err = run(root, "resume", "--as", "workbuddy", "--session", "s1")
        ok(a in out, "resume s1 吐出 A", out[:200])
        ok(b not in out, "resume s1 不串出 B", out[:200])
        rc, out, err = run(root, "resume", "--as", "workbuddy", "--session", "s2")
        ok(b in out and a not in out, "resume s2 只吐 B", out[:200])

        rc, out, err = run(root, "handoff", a, "--to", "human", "--summary", "交接")
        ok(rc == 0, "不带 --as 的 handoff 也能释放游标", err)
        ok("workbuddy@s1" not in state(root).get("cursors", {}),
           "handoff 后 s1 游标被清除")
        rc, out, err = run(root, "resume", "--as", "workbuddy", "--session", "s1")
        ok("无进行中任务" in out and a not in out,
           "交接后旧会话 resume 不再拿到死卡", out[:200])
        rc, out, err = run(root, "resume", "--as", "workbuddy", "--session", "s2")
        ok(b in out, "交接不影响 s2 的游标", out[:200])

        # 注入有效性 + 反控：无 scope 的卡不被 scope 闸门误拦
        rc, out, err = run(root, "new", "D任务", "--as", "workbuddy",
                           "--goal", "D", "--accept", "D")
        d = out.strip().splitlines()[-1] if out.strip() else ""
        rc, out, err = run(root, "claim", d, "--as", "workbuddy", "--session", "s4")
        ok(rc == 0, "反控：无 scope 的卡不被误拦（拦截来自 scope 本身）", out + err)

        # 反控：老调用方不带 --session 走全局 current 兼容路径
        rc, out, err = run(root, "resume", "--as", "human")
        ok("当前任务" in out, "老调用方无 --session 仍走全局 current 兼容路径", out[:200])
    finally:
        shutil.rmtree(root, ignore_errors=True)

    print("检查项=%d  失败=%d" % (CHECKS[0], len(FAILS)))
    for f in FAILS:
        print("FAIL:", f)
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
