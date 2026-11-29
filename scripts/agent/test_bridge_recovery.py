#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""BT02 最小恢复语义自测：commit 挂起标记、拒写、recover 收尾、fence 不撤销。

设计边界（按最新设计文档 §2「失联或事务异常」）：
- 异常后**不自动回滚**，只留标记并拒绝继续写；由 recover 校验权威状态可解析后清除。
- 不做快照、不建通用事务框架；复用既有文件锁与 crosshost 的 recover 入口。
- 退出 CLI 不释放施工权（持有记录在 state.json 里，跨进程可见）。
- recover 不撤销已公开移交的 fence。

判据：
  1. 正常 commit 后不留挂起标记。
  2. 标记存在时写入口一律拒绝，并指向 recover。
  3. recover 清除标记后写入恢复；清除过程不改 state 内容。
  4. state.json 损坏时 recover 拒绝清除（不得拿坏状态当好的）。
  5. transferred/outgoing_transfer 的 fence 不被 recover 触碰。
  6. 落盘中途失败（render 抛错）确实留下标记，且 state 仍可解析。

跑法：python3 scripts/agent/test_bridge_recovery.py
退出码 0 = 全绿。只操作 tempfile 副本，不碰真实 .ai/。
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
BRIDGE = os.environ.get("BRIDGE_UNDER_TEST") or os.path.join(HERE, "bridge.py")
AGENT_DIR = HERE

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


def put_state(root, st):
    with open(os.path.join(root, ".ai", "state.json"), "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1)


def pending(root):
    return os.path.join(root, ".ai", "commit.pending.json")


def make_repo():
    """临时 git 仓：recover 要求精确 Git 仓根，所以夹具得是真仓库。"""
    root = tempfile.mkdtemp(prefix="bridge-recovery-")
    dst = os.path.join(root, "scripts", "agent")
    os.makedirs(dst)
    for name in ("bridge.py", "crosshost.py", "__init__.py"):
        src = os.path.join(AGENT_DIR, name)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(dst, name))
    note = os.path.join(root, "note")
    os.makedirs(note)
    with open(os.path.join(note, "09_跨工具协作契约.md"), "w", encoding="utf-8") as f:
        f.write("# contract placeholder\n")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "AI_BRIDGE_"))}
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = "/dev/null"
    for argv in (["init", "-q"],
                 ["config", "user.name", "t"], ["config", "user.email", "t@example.invalid"],
                 ["add", "-A"], ["commit", "-qm", "baseline"]):
        subprocess.run(["git"] + argv, cwd=root, env=env, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return root


def main():
    root = make_repo()
    try:
        rc, out, err = run(root, "init")
        ok(rc == 0, "临时仓库 init 成功", out + err)
        rc, out, err = run(root, "new", "A任务", "--as", "workbuddy", "--scope", "scripts",
                           "--goal", "A", "--accept", "A")
        a = out.strip().splitlines()[-1] if out.strip() else ""
        ok(rc == 0 and a, "建卡成功", out + err)

        # 1. 正常提交不留标记
        rc, out, err = run(root, "claim", a, "--as", "workbuddy", "--session", "s1")
        ok(rc == 0, "正常认领成功", out + err)
        ok(not os.path.exists(pending(root)), "正常 commit 后不留挂起标记")

        # 6'. 退出 CLI 不释放施工权（另起进程仍看到持有者）
        rc, out, err = run(root, "json")
        holder = (json.loads(out) if out.strip().startswith("{") else {}).get("holder") or {}
        ok(holder.get("key") == "workbuddy@s1" and holder.get("task") == a,
           "退出进程后施工权仍在（跨进程可见）", str(holder))

        # 2. 挂起标记存在 → 写入口拒绝
        with open(pending(root), "w", encoding="utf-8") as f:
            json.dump({"ts": "2026-11-30 01:00:00", "epoch": 99, "task": a,
                       "host": "x", "root": root, "what": "注入"}, f)
        rc, out, err = run(root, "note", a, "标记在时不该写进去",
                           "--as", "workbuddy", "--session", "s1", "--generation", "1")
        ok(rc != 0 and "recover" in out + err, "有挂起标记时写入被拒并指向 recover", out + err)
        rc, out, err = run(root, "claim", a, "--as", "workbuddy", "--session", "s9")
        ok(rc != 0 and "recover" in out + err, "有挂起标记时认领也被拒", out + err)
        rc, out, err = run(root, "check")
        ok(rc == 1 and "commit.pending.json" in out, "check 把挂起标记报为硬错误", out + err)

        # 3. recover 清标记后写入恢复，且不改 state 内容
        before = state(root)
        rc, out, err = run(root, "recover")
        ok(rc == 0 and not os.path.exists(pending(root)), "recover 清除挂起标记", out + err)
        after = state(root)
        ok(after["epoch"] == before["epoch"] and set(after["tasks"]) == set(before["tasks"]),
           "recover 不改动 state 内容（epoch/tasks 不变）")
        rc, out, err = run(root, "note", a, "恢复后可以继续写",
                           "--as", "workbuddy", "--session", "s1", "--generation", "1")
        ok(rc == 0, "recover 后写入恢复正常", out + err)

        # 4. state 损坏时 recover 拒绝清除
        good = open(os.path.join(root, ".ai", "state.json"), encoding="utf-8").read()
        with open(os.path.join(root, ".ai", "state.json"), "w", encoding="utf-8") as f:
            f.write("{ this is not json")
        with open(pending(root), "w", encoding="utf-8") as f:
            json.dump({"ts": "x", "epoch": 1, "task": a, "host": "x",
                       "root": root, "what": "注入"}, f)
        rc, out, err = run(root, "recover")
        ok(rc != 0 and os.path.exists(pending(root)),
           "state 损坏时 recover 拒绝清除标记", out + err)
        with open(os.path.join(root, ".ai", "state.json"), "w", encoding="utf-8") as f:
            f.write(good)
        rc, out, err = run(root, "recover")
        ok(rc == 0 and not os.path.exists(pending(root)), "修好 state 后 recover 可清除", out + err)

        # 5. fence 不被 recover 触碰
        st = state(root)
        rc, out, err = run(root, "new", "已转出的卡", "--as", "workbuddy", "--scope", "docs",
                           "--goal", "B", "--accept", "B")
        b = out.strip().splitlines()[-1] if out.strip() else ""
        st = state(root)
        st["tasks"][b]["status"] = "transferred"
        st["tasks"][b]["outgoing_transfer"] = {"package_id": "pid", "hop": 1}
        put_state(root, st)
        with open(pending(root), "w", encoding="utf-8") as f:
            json.dump({"ts": "x", "epoch": st["epoch"], "task": b, "host": "x",
                       "root": root, "what": "注入"}, f)
        rc, out, err = run(root, "recover")
        after = state(root)
        ok(rc == 0 and after["tasks"][b]["status"] == "transferred"
           and after["tasks"][b].get("outgoing_transfer"),
           "recover 不撤销 transferred 的跨机 fence", out + err)

        # 6. 落盘中途失败确实留下标记，state 仍可解析
        code = ("import os,sys; sys.path.insert(0,%r); import bridge;"
                "st=bridge.load_state(); bridge.bump(st);"
                "bridge.render=lambda s:(_ for _ in ()).throw(RuntimeError('boom'));"
                "bridge.commit(st,'inject')") % AGENT_DIR
        env = dict(os.environ)
        env["AI_BRIDGE_ROOT"] = root
        p = subprocess.run([sys.executable, "-c", code], env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           universal_newlines=True)
        ok(p.returncode != 0, "render 失败时 commit 非零退出", p.stderr[-200:])
        ok(os.path.exists(pending(root)), "落盘中途失败留下挂起标记")
        try:
            st2 = state(root)
            valid = isinstance(st2.get("tasks"), dict) and isinstance(st2.get("epoch"), int)
        except ValueError:
            valid = False
        ok(valid, "失败后 state.json 仍可解析")
        rc, out, err = run(root, "recover")
        ok(rc == 0 and not os.path.exists(pending(root)), "注入失败后 recover 可收尾", out + err)
    finally:
        shutil.rmtree(root, ignore_errors=True)

    print("检查项=%d  失败=%d" % (CHECKS[0], len(FAILS)))
    for f in FAILS:
        print("FAIL:", f)
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
