#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bridge.py 真实并发自测（BR-01 / BT01）：用独立进程同步抢占同一张卡。

为什么不用顺序 subprocess：test_bridge_multisession.py 的两次 claim 是串行的，
只能证明「第二个人被拒」，证明不了「同时抢只有一个人赢」。这里用
multiprocessing.Barrier 让 N 个进程在发 claim 前对齐，真正并发进入 flock。

夹具：临时 git 仓库 + bridge bootstrap，不复制本机 .ai（CI 可复跑）。
退出码 0 = 全绿；非 0 = 有用例失败。
"""

import hashlib
import json
import multiprocessing
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT_REPO = os.path.dirname(os.path.dirname(HERE))
BRIDGE = os.path.join(ROOT_REPO, "scripts", "agent", "bridge.py")

FAILS = []
CHECKS = [0]


def ok(cond, what, detail=""):
    CHECKS[0] += 1
    if cond:
        return True
    FAILS.append("%s%s" % (what, ("　→ " + detail) if detail else ""))
    return False


def git(root, *args):
    p = subprocess.run(["git", *args], cwd=str(root), stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, universal_newlines=True)
    return p.returncode, p.stdout


def cli(root, *args):
    p = subprocess.run([sys.executable, BRIDGE, "--root", str(root), *[str(x) for x in args]],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
    return p.returncode, p.stdout, p.stderr


def make_repo(root):
    git(root, "init", "-q")
    git(root, "config", "user.email", "br01@test.local")
    git(root, "config", "user.name", "BR01 Test")
    # bootstrap 会核对 bridge.py/crosshost.py 与 HEAD 逐字一致（clean_tools），
    # 因此必须把被测脚本本身纳入临时仓库并提交，形成真实代码基线。
    dst = os.path.join(root, "scripts", "agent")
    os.makedirs(dst, exist_ok=True)
    for name in ("bridge.py", "crosshost.py", "__init__.py"):
        src = os.path.join(HERE, name)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(dst, name))
    os.makedirs(os.path.join(root, "note"), exist_ok=True)
    # bootstrap 还要求项目协作契约文件存在
    contract = os.path.join(ROOT_REPO, "note", "09_跨工具协作契约.md")
    if os.path.exists(contract):
        shutil.copy2(contract, os.path.join(root, "note", "09_跨工具协作契约.md"))
    with open(os.path.join(root, "note", "seed.txt"), "w") as f:
        f.write("seed\n")
    git(root, "add", "scripts/agent", "note")
    git(root, "commit", "-qm", "seed with bridge tools")
    rc, out, err = cli(root, "bootstrap", "--platform", "x86_sim", "--as", "codex")
    if rc != 0:
        raise RuntimeError("bootstrap failed: %s %s" % (out, err))


def new_card(root, title, scope):
    rc, out, err = cli(root, "new", title, "--as", "codex", "--scope", scope,
                       "--goal", title, "--accept", "完成 " + title)
    m = re.search(r"T-\d{8}-\d+", out)
    if rc != 0 or not m:
        raise RuntimeError("new failed: %s %s" % (out, err))
    return m.group()


def _claim_worker(root, tid, agent, session, barrier, q):
    barrier.wait()
    rc, out, err = cli(root, "claim", tid, "--as", agent, "--session", session)
    q.put((rc, out + err))


def race_same_card(root, tid, n=4):
    """N 进程同步抢同一张卡，返回 (rc列表, 输出列表)。"""
    barrier = multiprocessing.Barrier(n)
    q = multiprocessing.Queue()
    procs = []
    for i in range(n):
        p = multiprocessing.Process(target=_claim_worker,
                                    args=(root, tid, "workbuddy", "race%02d" % i, barrier, q))
        p.start()
        procs.append(p)
    for p in procs:
        p.join(timeout=60)
    results = []
    while not q.empty():
        results.append(q.get())
    return results


def digest(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def main():
    root = tempfile.mkdtemp(prefix="bridge-concurrency-")
    try:
        make_repo(root)
        tid = new_card(root, "RaceCard", "scripts")
        state_path = os.path.join(root, ".ai", "state.json")
        before = digest(state_path)

        # 主测：多进程同抢一张卡，恰好一个赢家
        results = race_same_card(root, tid, 4)
        wins = [r for r in results if r[0] == 0]
        ok(len(results) == 4, "四个进程都返回结果", str(len(results)))
        ok(len(wins) == 1, "抢同卡仅一个赢家", "wins=%d" % len(wins))
        ok(len(wins) == 1 and "generation=1" in wins[0][1],
           "赢家拿到代次=1", wins[0][1][:200] if wins else "")
        losers = [r for r in results if r[0] != 0]
        # 陈旧快照（epoch 脱节）也是合法的并发拒绝：说明守卫挡住了旧 epoch 写入。
        ok(all(("双持" in r[1]) or ("单战线" in r[1]) or ("scope" in r[1])
               or ("epoch" in r[1]) for r in losers),
           "败者均被闸门拒绝（非崩溃）", str([r[1][:120] for r in losers]))

        # 拒绝前后状态语义：epoch 单调、state 仍可解析、卡主唯一
        with open(state_path, encoding="utf-8") as f:
            st = json.load(f)
        t = st["tasks"][tid]
        ok(t["status"] == "in_progress" and t["session"],
           "赢家成为唯一持有人", "%s %s" % (t["status"], t.get("session")))
        ok(st["epoch"] > 1, "epoch 单调推进", str(st["epoch"]))
        ok(before != digest(state_path), "状态文件实际发生变化（未空转）")

        # 赢家的 session 字段是完整 key（agent@session），--session 只收原始 session id
        winner_session = t["session"].split("@", 1)[1] if "@" in t["session"] else t["session"]

        # 单战线：同会话再抢别的卡应被拒（一人一卡，换卡要先释放）
        other = new_card(root, "OtherCard", "note")
        rc, out, err = cli(root, "claim", other, "--as", "workbuddy",
                           "--session", winner_session)
        ok(rc == 1 and "已持有" in out + err,
           "同会话再认领第二卡被拒", out + err)

        # 反控：持有者释放后，另一会话认领不相交 scope 的卡必须成功
        rc, out, err = cli(root, "handoff", tid, "--to", "human", "--summary", "让位",
                           "--as", "workbuddy", "--session", winner_session,
                           "--generation", "1")
        ok(rc == 0, "赢家能正常 handoff 释放施工权", out + err)
        rc, out, err = cli(root, "claim", other, "--as", "workbuddy", "--session", "fresh")
        ok(rc == 0, "反控：释放后新会话可认领", out + err)
        # 交还回去，后面的并发 note 用例仍以原会话为持有者
        rc, out, err = cli(root, "handoff", other, "--to", "human", "--summary", "交还",
                           "--as", "workbuddy", "--session", "fresh", "--generation", "1")
        ok(rc == 0, "新会话也能 handoff 释放", out + err)
        rc, out, err = cli(root, "claim", tid, "--as", "workbuddy",
                           "--session", winner_session)
        ok(rc == 0 and "generation=2" in out, "原会话重新认领，代次涨到 2", out + err)

        # 并发读写：多进程同时 note 同一卡，代次闸门应只放过一个
        barrier = multiprocessing.Barrier(3)
        q = multiprocessing.Queue()

        def note_worker(i):
            barrier.wait()
            rc, out, err = cli(root, "note", tid, "并发笔记%d" % i,
                               "--as", "workbuddy", "--session", winner_session,
                               "--generation", "2")
            q.put((rc, out + err))

        ps = [multiprocessing.Process(target=note_worker, args=(i,)) for i in range(3)]
        for p in ps:
            p.start()
        for p in ps:
            p.join(timeout=60)
        nres = []
        while not q.empty():
            nres.append(q.get())
        ok(len(nres) == 3, "三个进程都返回 note 结果", str(len(nres)))
        # generation 是「认领代次」而非每次写递增：同一代次的并发笔记应全部保留（不丢数据）。
        # 既有 epoch 守卫会在并发写时拒绝持有陈旧快照的进程（rc=2 / epoch 脱节），
        # 这是刻意的安全行为：宁可让写入方重试，也不静默覆盖别人的交接卡。
        # 本轮不改 epoch 守卫（属 BR-04 跨机协议范围），只验证：
        # 至少一个成功、其余被明确拒绝（非崩溃丢数据）、state 仍一致。
        ok(sum(1 for r in nres if r[0] == 0) >= 1,
           "并发 note 至少一个成功", str([(r[0], r[1][:120]) for r in nres]))
        ok(all(r[0] == 0 or "epoch" in r[1] for r in nres),
           "其余并发 note 被 epoch 守卫明确拒绝（非静默丢数据）",
           str([(r[0], r[1][:120]) for r in nres]))
        rc, out, err = cli(root, "note", tid, "旧代次回写",
                           "--as", "workbuddy", "--session", winner_session,
                           "--generation", "1")
        ok(rc == 1 and "代次不符" in out + err,
           "旧代次（1）回写被拒", out + err)

        # 并发知识写入：无锁追加会互相截断，四条必须全在
        kb = os.path.join(root, ".ai", "knowledge.md")
        barrier2 = multiprocessing.Barrier(4)
        q2 = multiprocessing.Queue()

        def know_worker(i):
            barrier2.wait()
            rc, out, err = cli(root, "knowledge", "并发知识-%d" % i, "--as", "workbuddy")
            q2.put((rc, out + err))

        ps = [multiprocessing.Process(target=know_worker, args=(i,)) for i in range(4)]
        for p in ps:
            p.start()
        for p in ps:
            p.join(timeout=60)
        kres = []
        while not q2.empty():
            kres.append(q2.get())
        ok(len(kres) == 4 and all(r[0] == 0 for r in kres),
           "并发 knowledge 全部成功", str([(r[0], r[1][:80]) for r in kres]))
        ktext = open(kb, encoding="utf-8").read() if os.path.exists(kb) else ""
        ok(sum(ktext.count("并发知识-%d" % i) for i in range(4)) == 4,
           "四条并发知识全部落盘（无截断/丢失）", "尾部=%r" % ktext[-300:])
        with open(state_path, encoding="utf-8") as f:
            after = json.load(f)
        ok(after["epoch"] >= st["epoch"], "并发后 epoch 不回退",
           "%d -> %d" % (st["epoch"], after["epoch"]))
    finally:
        shutil.rmtree(root, ignore_errors=True)

    print("检查项=%d  失败=%d" % (CHECKS[0], len(FAILS)))
    for f in FAILS:
        print("FAIL:", f)
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
