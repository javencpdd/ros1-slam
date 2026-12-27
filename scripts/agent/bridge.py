#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ros1-slam 跨 Agent 协作黑板 CLI
================================

给 zcode / qoder（以及任何能敲命令的 Agent）用的共享状态机。

设计要点
--------
1. 单一真相源：.ai/state.json（机器读写）+ .ai/HANDOFF.md / TASKS.md（人/LLM 读）
   两者总是由本脚本同步生成，禁止手写，避免出现「两份账本」。
2. epoch 版本号：任何状态迁移都 +1。HANDOFF.md 里写明 epoch，
   Agent 读到的 epoch 落后于 state.json 时，check 会报「快照过期」。
3. 任务隔离：同一时刻只有一个全局持有者；每个任务带 scope（预计涉及范围，用于交接和审计）。
   resume 只吐 current 任务，从物理上减少串台。

用法
----
  python3 .ai/bridge.py new     "给 slam 节点加 IMU 预积分" --as zcode
  python3 .ai/bridge.py claim   T-20261016-01 --as zcode
  python3 .ai/bridge.py note    T-20261016-01 "发现 /imu topic 时间戳没对齐"
  python3 .ai/bridge.py handoff T-20261016-01 --to qoder --summary "已改完，待你跑 bag 回归"
  python3 .ai/bridge.py done    T-20261016-01
  python3 .ai/bridge.py resume  --as qoder
  python3 .ai/bridge.py status
  python3 .ai/bridge.py check
  python3 .ai/bridge.py knowledge "imu话题时间戳不对齐，odom 里要手动插值"

只依赖标准库，Python 3.7+ 可跑。
"""

import argparse
import fcntl
import json
import os
import re
import shutil
import socket
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import pitfall_preflight  # noqa: E402
from datetime import datetime, timezone, timedelta

# 本项目 note/02_问题与坑.md 坑17 明确记录：
#   ① temp+rename 式写入会冲掉已补的 ACL；
#   ② ysc 落盘会让属主漂移成 ysc:ysc，导致 ros1-slam 落到 other::r-- 写不动。
# 因此本脚本一律「原地写 + 每次写完补 setfacl」，不可改成 os.replace。
# 需要补 ACL 的账号（本项目为 ros1-slam），可用环境变量覆盖。
ACL_USER = os.environ.get("AI_BRIDGE_ACL_USER", "ros1-slam")

# ---------------------------------------------------------------- 常量路径

try:
    ROOT = os.environ.get("AI_BRIDGE_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
except NameError:  # pragma: no cover
    ROOT = os.getcwd()

AI_DIR     = os.path.join(ROOT, ".ai")
STATE      = os.path.join(AI_DIR, "state.json")
LOCK       = os.path.join(AI_DIR, ".state.lock")
# ★BT02 最小恢复★：commit 期间的挂起标记。存在即表示上一次提交没走完
# （state 已写、派生视图/日志未写，或写坏），此时拒绝任何写入，由 recover 校验后清除。
PENDING    = os.path.join(AI_DIR, "commit.pending.json")
TASKS_MD   = os.path.join(AI_DIR, "TASKS.md")
HANDOFF_MD = os.path.join(AI_DIR, "HANDOFF.md")
JOURNAL    = os.path.join(AI_DIR, "JOURNAL.md")
KNOWLEDGE  = os.path.join(AI_DIR, "knowledge.md")
TASKS_DIR  = os.path.join(AI_DIR, "tasks")
TEMPLATE   = os.path.join(TASKS_DIR, "_template.md")

CST = timezone(timedelta(hours=8))

VALID_AGENTS  = ("zcode", "qoder", "workbuddy", "codex", "kimi", "human", "unknown")
# ★2026-11-30：不再有默认身份★ 未给 --as 也没设 AI_BRIDGE_AGENT 时是 None，
# 由 require_agent() 明确拒绝。历史默认值 human/unknown 让「谁动的」无从追溯。
_AGENT_DEFAULT = os.environ.get("AI_BRIDGE_AGENT") or None
VALID_STATUS  = ("todo", "in_progress", "blocked", "review", "done", "abandoned", "transferred")
OPEN_STATUS   = ("todo", "in_progress", "blocked", "review")
# 终态：不可 claim 复活、不可写入（BR-01 裁决）。transferred 仍由跨机隔离单独挡。
TERMINAL_STATUS = ("done", "abandoned", "transferred")

# 卡片出生时 `render_task_card` 写进去的占位符。判「目标/验收是否真的填了」只认这两个串，
# 不去猜语义——历史上 115 张卡里 100 张从生到死都带着它，却一路 claim/handoff/done 走完了。
PLACEHOLDER_GOAL   = "一句话说清要交付什么"
PLACEHOLDER_ACCEPT = "- [ ]"
SCOPE_LABEL = "预计范围（可按任务目标扩展）"


# ---------------------------------------------------------------- 会话与施工权（2026-11-30 单战线收口）

def session_key(agent, session):
    """会话身份 = agent@session_id。

    `--session` 显式传入，不自动从 PID 猜——PID 会复用，猜出来的身份会串台。
    未传时返回 None，走旧的全局 `current_task` 兼容路径（老调用方零改动）。
    """
    if not session:
        return None
    return "%s@%s" % (agent or "unknown", session)


def get_holder(st):
    """全局施工权记录（单战线）：同一时刻全项目只有一个有效持有者。

    记录形如 {key, agent, session, task, role, generation, host, workspace, since}。
    `key` 即 agent@session，是判断「是不是你」的唯一依据；任务归属 owner 是责任
    归属，不等同施工权（设计文档 §2）。
    """
    h = st.get("holder")
    return h if isinstance(h, dict) and h.get("key") else None


def holder_brief(h):
    if not h:
        return "（无）"
    return "`%s` 持有 `%s`（代次 %s，host=%s，自 %s）" % (
        h.get("key"), h.get("task"), h.get("generation"),
        h.get("host") or "-", h.get("since") or "-")


def acquire_holder(st, key, agent, session, task, generation, role="build"):
    """写入全局持有记录。调用方必须已在锁内并已确认无人持有。"""
    st["holder"] = {
        "key": key,
        "agent": agent,
        "session": session,
        "task": task,
        "role": role,
        "generation": int(generation),
        "host": socket.gethostname(),
        "workspace": os.path.realpath(ROOT),
        "since": ts(),
    }
    return st["holder"]


def release_holder(st, tid=None):
    """释放全局持有记录；给了 tid 则只在持有者确实是该任务时释放。"""
    h = get_holder(st)
    if not h:
        return None
    if tid is not None and h.get("task") != tid:
        return None
    st["holder"] = None
    return h


def normalize_scope(items, for_write=False):
    """scope 规范化 + 路径安全校验（BR-01）。

    claim 和 note --add-scope 要求非空仓内相对路径，用于预检与交接。
    统一分隔符，拒绝绝对路径、盘符及 '.'、'..'、'.git' 路径段。
    只读兼容历史数据。实际改动按任务目标审查。
    """
    out = []
    for raw in (items or []):
        s = str(raw).strip().replace("\\", "/")
        if not s:
            continue
        bad = (s.startswith("/") or re.match(r"^[A-Za-z]:", s) or "\x00" in s
               or any(p in (".", "..", ".git") for p in s.split("/")))
        norm = "" if bad else os.path.normpath(s).replace("\\", "/")
        if bad or norm in (".", "..") or norm.startswith("../"):
            # 只读路径容忍历史脏 scope（跳过该项），施工路径才硬拒。
            if for_write:
                die("scope 非法（绝对/盘符/'.'/'..'/'.git'/逃逸）：%r" % raw)
            continue
        out.append(norm)
    out = sorted(set(out))
    if for_write and not out:
        die("未限定 scope，拒绝施工（历史空 scope 卡只读兼容，不可 claim）")
    return out


def check_scope_symlinks(items):
    """声明的 scope 指向软链或 realpath 逃出 ROOT 时拒绝（BR-01）。"""
    root_real = os.path.realpath(ROOT)
    for s in items or []:
        target = os.path.join(ROOT, s)
        if os.path.islink(target):
            die("scope 指向软链，拒绝：%s" % s)
        real = os.path.realpath(target)
        if not (real == root_real or real.startswith(root_real + os.sep)):
            die("scope realpath 逃出项目根，拒绝：%s → %s" % (s, real))


def scope_overlap(a, b):
    """两条 scope 预计范围是否相交（规范化后按路径前缀判，空集不算冲突）。

    历史兼容函数：当前单战线 holder 已经禁止并发施工，scope 不再承担文件白名单职责。
    'scripts' 与 'scripts/agent/bridge.py' 算相交；'ws' 与 'note' 不相交。
    """
    for x in normalize_scope(a):
        for y in normalize_scope(b):
            if x == y or x.startswith(y + "/") or y.startswith(x + "/"):
                return True
    return False


def active_cursor_tasks(st):
    """返回 {session_key: task_id}，只保留仍指向活跃任务的条目（自愈旧游标）。"""
    out = {}
    for key, val in (st.get("cursors") or {}).items():
        tid = val.get("task") if isinstance(val, dict) else val
        t = st["tasks"].get(tid) if tid else None
        if t and t["status"] in OPEN_STATUS:
            out[key] = tid
    return out


# ---------------------------------------------------------------- 基础工具

def now():
    return datetime.now(CST)


def ts():
    return now().strftime("%Y-%m-%d %H:%M:%S")


def die(msg, code=1):
    sys.stderr.write("ERROR: %s\n" % msg)
    sys.exit(code)


def _git(*argv):
    try:
        p = subprocess.run(["git"] + list(argv), cwd=ROOT, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, universal_newlines=True, timeout=15)
    except (OSError, subprocess.SubprocessError):
        return 127, "", "git 不可执行"
    return p.returncode, p.stdout.strip(), p.stderr.strip()


def resolve_commit(sha, flag="--commit"):
    """BT04：done 只认仓库里真实存在、且已并入当前 HEAD 的提交。

    「做完了」必须能指到一个提交；工作区里没提交的改动不算完成 —— 否则下一棒
    既无法复核，也无法分辨「真入库」和「本地改完忘了提交」。
    """
    sha = (sha or "").strip()
    if not sha:
        die("done 必须给出 %s <提交SHA>（可用 HEAD）——没有提交就没有可复核的交付物。" % flag)
    if sha != "HEAD" and not re.fullmatch(r"[0-9a-fA-F]{7,40}", sha):
        die("%s 必须是提交 SHA（7-40 位十六进制）或 HEAD：%r" % (flag, sha))
    rc, out, err = _git("rev-parse", "--verify", sha + "^{commit}")
    if rc != 0 or not out:
        die("%s 不是本仓库的提交：%r（%s）" % (flag, sha, err or "rev-parse 失败"))
    full = out.splitlines()[-1].strip()
    rc, _, _ = _git("merge-base", "--is-ancestor", full, "HEAD")
    if rc != 0:
        die("%s %s 不在当前 HEAD 的祖先链上（未入库或已被丢弃）" % (flag, full[:12]))
    return full


def require_agent(args):
    """写入口必须显式说明自己是谁（--as 或 AI_BRIDGE_AGENT）。

    没有默认身份：默认 human/unknown 会让「谁动的」无从追溯，也让持有权判断
    变成「谁都能算作持有者」。
    """
    a = (getattr(args, "as_agent", None) or "").strip()
    if not a:
        die("必须显式指定 --as <工具名>（或设 AI_BRIDGE_AGENT）——"
            "没有默认身份，否则授权与追溯都失效。\n"
            "  例：--as zcode｜qoder｜workbuddy｜codex｜kimi｜human")
    return a


def _setfacl(path, default=False):
    """给单个路径补 ACL，让 ros1-slam 账号始终可写（坑17 要求：每次编辑后都要补）。"""
    if not ACL_USER or not shutil.which("setfacl"):
        return
    args = ["setfacl"]
    if default:
        args.append("-d")
    args += ["-m", "u:%s:rwx" % ACL_USER, path]
    try:
        subprocess.run(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
    except Exception:
        pass


def write_text(path, content):
    """统一写入口：原地写 + 写完补 ACL。所有落盘都必须走这里。"""
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    _setfacl(path)


def append_text(path, text):
    with open(path, "a", encoding="utf-8") as f:
        f.write(text)
    _setfacl(path)


def _ensure_dirs():
    created = []
    for d in (AI_DIR, TASKS_DIR):
        if not os.path.isdir(d):
            os.makedirs(d, exist_ok=True)
            created.append(d)
    for d in created:
        _setfacl(d)
        _setfacl(d, default=True)


class Lock(object):
    """跨进程文件锁，防止两个 Agent 同时改状态。"""

    def __init__(self, allow_pending=False):
        self.allow_pending = allow_pending

    def __enter__(self):
        _ensure_dirs()
        self.f = open(LOCK, "a+")
        try:
            fcntl.flock(self.f.fileno(), fcntl.LOCK_EX)
            if not self.allow_pending:
                if os.path.lexists(os.path.join(AI_DIR, 'transfer.pending.json')):
                    raise ValueError('移交事务未完整结束；先运行recover，禁止覆盖部分状态')
                if os.path.lexists(os.path.join(AI_DIR, 'commit.pending.json')):
                    raise ValueError('上一次提交未完整结束（commit.pending.json 仍在）；'
                                     '先运行 recover 确认，禁止继续写入')
        except (OSError, ValueError):
            self.f.close()
            raise
        return self

    def __exit__(self, *a):
        try:
            fcntl.flock(self.f.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass
        self.f.close()
        return False


def _sync_root():
    """跨机器同步后的自愈：state.json 里的 root 可能还写着另一台机器的路径。

    例：在 103（/home/ros1-slam）写的状态，git pull 到本机（/home/jack/ysc-code/ros1-slam）后，
    root 字段仍指向 103。运行期 ROOT 由脚本位置推导，不受影响，但把它改干净能避免误导。
    """
    if not os.path.exists(STATE):
        return
    try:
        with open(STATE, "r", encoding="utf-8") as f:
            st = json.load(f)
    except Exception:
        return
    old = st.get("root")
    if old and old != ROOT:
        st["root"] = ROOT
        save_state(st)
        journal("root 由 %s 修正为本机 %s（跨机器同步）" % (old, ROOT))
        print("提示：root 已由 %s 修正为 %s" % (old, ROOT))


def _handoff_file_epoch():
    """读 HANDOFF.md 顶部写着的 epoch（渲染产物里唯一可信的版本号）。"""
    try:
        with open(HANDOFF_MD, "r", encoding="utf-8") as f:
            head = f.read(2000)
    except OSError:
        return None
    m = re.search(r"epoch[:`\s]+(\d+)", head)
    return int(m.group(1)) if m else None


def epoch_drift():
    """检测 state.json 与渲染产物是否脱节 —— 跨机器 git 同步的核心风险点。

    返回 None 表示正常；返回字符串表示异常原因。

    典型故障：git pull 只带回 HANDOFF.md/TASKS.md（别人的新渲染产物），
    而 state.json 被合并回退成旧的。此时若直接跑 bridge.py，
    会把刚 pull 下来的 HANDOFF.md 覆盖回旧状态 —— 静默丢别人的工作。
    """
    if not os.path.exists(STATE) or not os.path.exists(HANDOFF_MD):
        return None
    try:
        with open(STATE, "r", encoding="utf-8") as f:
            st = json.load(f)
    except Exception:
        return None
    fe = _handoff_file_epoch()
    if fe is None:
        return None
    if fe > int(st.get("epoch", 0)):
        return ("HANDOFF.md 的 epoch=%d 大于 state.json 的 epoch=%d —— state.json 是旧快照，"
                "多半是 git pull 只拿到渲染产物、或合并时把 state.json 回退了。"
                "若强行写命令会用旧状态覆盖别人的交接卡。" % (fe, st.get("epoch", 0)))
    return None


def load_state():
    if not os.path.exists(STATE):
        die("找不到 %s —— 请先运行 python3 .ai/bridge.py init" % STATE)
    with open(STATE, "r", encoding="utf-8") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError as exc:
            die("state.json 已损坏（%s）。禁止自动重写覆盖；请从 Git 版本历史或备份恢复。"
                % exc)


def save_state(st):
    """原地写，避免 temp+rename 冲掉 ACL（坑17）。写完立刻补 ACL 并读回校验。"""
    _ensure_dirs()
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=2)
    _setfacl(STATE)
    # 读回校验（BR-01）：原地写崩溃会留下半截 JSON，必须当场发现而不是下一次 load 才炸。
    try:
        with open(STATE, "r", encoding="utf-8") as f:
            back = json.load(f)
    except json.JSONDecodeError as exc:
        die("state.json 写后读回发现损坏（%s），立即停手，勿继续写入。" % exc)
    if int(back.get("epoch", -1)) != int(st.get("epoch", -1)) \
            or set(back.get("tasks", {})) != set(st.get("tasks", {})):
        die("state.json 写后读回与内存不一致（epoch/tasks），立即停手。")


def bump(st):
    st["epoch"] = int(st.get("epoch", 0)) + 1
    return st["epoch"]


def journal(line):
    if not os.path.exists(JOURNAL):
        return
    append_text(JOURNAL, "- %s | %s\n" % (ts(), line))


# ---------------------------------------------------------------- 渲染

STATUS_ICON = {
    "todo":        " ",
    "in_progress": "▶",
    "blocked":     "⛔",
    "review":      "👀",
    "done":        "✔",
    "abandoned":   "✘",
    "transferred": "⇢",
}


def render(st):
    """由 state.json 生成 TASKS.md 和 HANDOFF.md，保证两者永不分叉。"""
    tasks = st["tasks"]

    # ---- TASKS.md
    lines = [
        "# 任务账本 · ros1-slam",
        "",
        "> **本文件由 bridge.py 自动生成，请勿手改。**",
        "> 改状态请跑：`python3 .ai/bridge.py claim|note|handoff|done <ID>`",
        "> 当前 epoch：`%d`（每次状态迁移 +1，读到比这小的说明快照过期）" % st["epoch"],
        "> 单战线：全项目同一时刻只有一个会话持有施工权；`*` = 最后活动任务（兼容视图）。",
        "",
        "| | ID | 状态 | 负责人 | 标题 | 更新于 |",
        "|---|---|---|---|---|---|",
    ]
    order = sorted(tasks.values(), key=lambda t: (t.get("created_at", ""), t["id"]), reverse=True)
    for t in order:
        mark = "*" if t["id"] == st.get("current_task") else " "
        lines.append("| %s | `%s` | %s %s | %s | %s | %s |" % (
            mark, t["id"], STATUS_ICON.get(t["status"], "?"), t["status"],
            t.get("owner") or "-", t["title"], t.get("updated_at", ""),
        ))
    lines += [
        "",
        "图例：`*` = 最后活动任务（兼容视图）。单战线：同时在办最多一张卡。",
        "",
        "## 未闭合任务明细",
        "",
    ]
    opened = [t for t in order if t["status"] in OPEN_STATUS]
    if not opened:
        lines.append("_（无）_")
    for t in opened:
        lines.append("### `%s` %s" % (t["id"], t["title"]))
        lines.append("- 状态：`%s`　负责人：`%s`　创建：`%s`" % (
            t["status"], t.get("owner") or "-", t.get("created_at", "")))
        if t.get("scope"):
            lines.append("- 预计范围：%s" % ", ".join("`%s`" % s for s in t["scope"]))
        if t.get("blocked_by"):
            lines.append("- 阻塞于：%s" % ", ".join("`%s`" % s for s in t["blocked_by"]))
        lines.append("- 详情：[`.ai/tasks/%s.md`](tasks/%s.md)" % (t["id"], t["id"]))
        lines.append("")

    write_text(TASKS_MD, "\n".join(lines).rstrip() + "\n")

    # ---- HANDOFF.md
    cur = tasks.get(st.get("current_task") or "")
    h = [
        "# 交接卡 · HANDOFF",
        "",
        "> **本文件由 bridge.py 自动生成，请勿手改。它是「当前施工权」的视图；"
        "全局持有者见 `python3 .ai/bridge.py json` 的 holder 字段。**",
        "",
        "**epoch: `%d`**　最后更新：%s" % (st["epoch"], ts()),
        "",
    ]
    if not cur:
        h += [
            "## 当前没有进行中的任务",
            "",
            "新开一个：",
            "",
            "```bash",
            "python3 .ai/bridge.py new \"任务标题\" --as zcode",
            "```",
            "",
            "或接手一个：`python3 .ai/bridge.py claim <ID> --as zcode`",
        ]
    else:
        h += [
            "## ▶ 当前任务：`%s` %s" % (cur["id"], cur["title"]),
            "",
            "| 字段 | 值 |",
            "|---|---|",
            "| 责任 Agent | `%s` |" % (cur.get("owner") or "-"),
            "| 状态 | `%s` |" % cur["status"],
            "| 创建 | %s |" % cur.get("created_at", ""),
            "| 最后更新 | %s |" % cur.get("updated_at", ""),
            "| 任务卡 | [`.ai/tasks/%s.md`](tasks/%s.md) |" % (cur["id"], cur["id"]),
            "",
        ]
        if cur.get("scope"):
            h += ["**%s**：" % SCOPE_LABEL, ""]
            h += ["- `%s`" % s for s in cur["scope"]]
            h += [""]
        if (cur.get("pitfall") or {}).get("required"):
            h += ["**坑位预检**：必须（`.ai/pitfall/%s.json`）；claim/done 会自动校验。"
                  % cur["id"], ""]
        if cur.get("latest_handoff"):
            h += ["## 上一棒留下的话", "", "> %s" % cur["latest_handoff"].replace("\n", "\n> "), ""]
        h += [
            "## 接手后先做这三件事",
            "",
            "1. 读全卡：`cat %s/.ai/tasks/%s.md`" % (ROOT, cur["id"]),
            "2. 核 epoch：上面写的 `%d` 必须等于 `python3 .ai/bridge.py check` 报的当前 epoch" % st["epoch"],
            "3. 认领：`python3 .ai/bridge.py claim %s --as <你>`" % cur["id"],
            "",
            "## 收工格式（必须执行，不能直接停）",
            "",
            "```bash",
            "python3 .ai/bridge.py note    %s \"本次做了什么 / 关键发现\"" % cur["id"],
            "python3 .ai/bridge.py handoff %s --to qoder --summary \"下一步是什么、坑在哪、别碰什么\"" % cur["id"],
            "```",
        ]
    write_text(HANDOFF_MD, "\n".join(h).rstrip() + "\n")


def refresh_card_meta(t):
    """把任务卡的「元信息」段同步成 state.json 里的最新值。

    早期版本只在 `new` 时渲染一次卡头，之后 claim/handoff/done 只往卡里追加笔记，
    导致卡头长期停留在 `状态：todo`——Agent 读到会误判任务还没开始，甚至重做。
    """
    tf = os.path.join(TASKS_DIR, "%s.md" % t["id"])
    if not os.path.exists(tf):
        return
    try:
        with open(tf, "r", encoding="utf-8") as f:
            content = f.read()
    except OSError:
        return

    scope_lines = "\n".join("  - `%s`" % s for s in t.get("scope", [])) or "  - （认领前需提供预计路径）"
    extra = ""
    if t.get("plan_id"):
        extra += "- plan_id：`%s`\n" % t["plan_id"]
    if t.get("blocked_by"):
        extra += "- 前置：`%s`\n" % ", ".join("`%s`" % d for d in t["blocked_by"])
    if t.get("source_refs"):
        extra += "- 引用：`%s`\n" % ", ".join("`%s`" % r for r in t["source_refs"])
    if t.get("baseline"):
        extra += "- 基线：`%s`\n" % t["baseline"]
    if t.get("generation") is not None:
        extra += "- 代次：`%s`\n" % t.get("generation")
    if t.get("pitfall"):
        extra += "- 坑位预检：%s\n" % (
            "必须（`.ai/pitfall/%s.json`）" % t["id"]
            if t["pitfall"].get("required") else "豁免（docs-only / 未命中敏感路径）")
    if t.get("commit"):
        extra += "- 完成提交：`%s`\n" % t["commit"][:12]
    if t.get("l1"):
        extra += "- 独立复核：`%s`（提交 `%s`）\n" % (
            t["l1"].get("agent"), (t["l1"].get("commit") or "")[:12])
        if t["l1"].get("unit"):
            extra += "- 复核单元：`%s`%s\n" % (
                t["l1"]["unit"],
                ("；会话 `%s`" % t["l1"]["session"]) if t["l1"].get("session") else "")
        if t["l1"].get("scope"):
            extra += "- 复核范围：%s\n" % t["l1"]["scope"]
    new_block = (
        "## 元信息\n\n"
        "- ID：`%s`\n"
        "- 负责人：`%s`\n"
        "- 状态：`%s`\n"
        "- 创建：%s\n"
        "- 最后更新：%s\n"
        f"- {SCOPE_LABEL}：\n%s\n"
        "%s"
        % (t["id"], t.get("owner") or "-", t["status"],
           t.get("created_at", ""), t.get("updated_at", ""), scope_lines, extra)
    )

    m = re.search(r"## 元信息\n.*?(?=\n## )", content, re.S)
    if not m:
        return
    # 规范化：段末固定一个空行，且对重复调用幂等
    # （不能加「内容相同就跳过」的短路——strip() 会把要修的换行差异也吃掉，
    #   导致第二次刷新永远不动，老卡的格式缺陷修不掉）
    tail = content[m.end():].lstrip("\n")
    content = content[:m.start()] + new_block.rstrip() + "\n\n" + tail
    write_text(tf, content)


def write_pending(st, what):
    """commit 前落挂起标记（只记上下文，不做快照回滚 —— 不建通用事务框架）。"""
    data = {
        "ts": ts(),
        "pid": os.getpid(),
        "host": socket.gethostname(),
        "root": os.path.realpath(ROOT),
        "epoch": int(st.get("epoch", 0)),
        "task": st.get("current_task"),
        "what": (what or "")[:200],
    }
    write_text(PENDING, json.dumps(data, ensure_ascii=False, indent=1))
    return data


def clear_pending():
    if os.path.lexists(PENDING):
        try:
            os.unlink(PENDING)
        except OSError:
            pass


def commit(st, note_line):
    st["updated_at"] = ts()
    # 先落挂起标记，再写权威状态，最后清标记。中间任何一步崩掉，标记都会留下，
    # 下一次写入被 Lock 拒绝并指向 recover —— 这就是「异常后未确认退净不得抢占」。
    write_pending(st, note_line or "")
    save_state(st)
    render(st)
    if note_line:
        journal(note_line)
    clear_pending()


# ---------------------------------------------------------------- 命令

def cmd_init(args):
    with Lock():
        _init_state(args)


def _init_state(args):
    if args.force and os.path.exists(STATE):
        old = load_state()
        if old.get("transfers") or any(t.get("outgoing_transfer") or t.get("status") == "transferred"
                                      for t in old.get("tasks", {}).values()):
            die("移交记录存在，init --force 不得清除源端隔离或接收收据")
        # ★2026-11-30：init --force 不得成为绕过闸门的后门★
        live = sorted(t["id"] for t in old.get("tasks", {}).values()
                      if t.get("status") in OPEN_STATUS)
        if get_holder(old) or live:
            die("存在未闭合任务或活跃持有记录，init --force 不得清除：\n"
                "  持有者=%s\n  未闭合=%s\n"
                "  处置：逐张 done/handoff，或由授权人确认后手工换 state.json（本工具不代删）。"
                % (holder_brief(get_holder(old)), ", ".join(live[:10]) or "（无）"))
    if os.path.exists(STATE) and not args.force:
        die("state.json 已存在，加 --force 覆盖")
    _ensure_dirs()
    st = {
        "project": os.path.basename(ROOT) or "ros1-slam",
        "root": ROOT,
        "version": 1,
        "epoch": 1,
        "created_at": ts(),
        "updated_at": ts(),
        "current_task": None,
        # 全局施工权：同一时刻全项目只有一个持有者（单战线）。
        "holder": None,
        # 兼容视图：{session_key: {"task": tid, "epoch": n, "at": ts}}
        # ★不参与授权★ —— 仅供旧调用方读取与受控迁移；授权只看 holder。
        "cursors": {},
        "counters": {},
        "tasks": {},
    }
    save_state(st)
    if not os.path.exists(TEMPLATE):
        write_template(st)
    render(st)
    print("初始化完成：%s" % STATE)
    print("  epoch=%d  root=%s" % (st["epoch"], ROOT))


def write_template(st):
    if os.path.exists(TEMPLATE):
        return
    content = f"""# 任务卡模板

> 用 bridge.py new 建卡。关联文件可直接修改，记录原因并按实际差异验证。

## 元信息

- ID：`T-YYYYMMDD-NN`
- 负责人：`<zcode|qoder|workbuddy|codex|kimi|human>`
- 状态：`todo`
- 创建：
- {SCOPE_LABEL}：
  - `src/xxx/`

## 目标（做什么）

<一句话说清要交付什么>

## 非目标（不做什么）

- 不顺手重构无关模块

## 已尝试 / 已知结论

- （填，防止下一棒重复踩坑）

## 阻塞 & 风险

- （无则写「无」）

## 验收标准

- [ ] <可执行的验证命令>

## 工作笔记（按时间追加，不要覆盖）

### <时间戳> · <agent>

<做了什么 / 发现什么>

## 交接记录

### <时间戳> · 交给 <agent>

摘要：<下一步是什么、坑在哪、别碰什么>
"""
    write_text(TEMPLATE, content)


def next_id(st):
    day = now().strftime("%Y%m%d")
    key = "T-%s" % day
    counters = st.setdefault("counters", {})
    n = counters.get(key, 0) + 1
    while ("%s-%02d" % (key, n) in st.get("tasks", {}) or
           os.path.lexists(os.path.join(TASKS_DIR, "%s-%02d.md" % (key, n)))):
        n += 1
    counters[key] = n
    return "%s-%02d" % (key, n)


def cmd_new(args):
    require_agent(args)
    with Lock():
        st = load_state()
        tid = next_id(st)
        form_date = now().strftime("%Y-%m-%d")
        goal = (getattr(args, "goal", "") or "").strip()
        accept = [x for x in (getattr(args, "accept", None) or []) if str(x).strip()]
        plan_id = (getattr(args, "plan_id", "") or "").strip() or None
        # plan_id 唯一映射（BR-02）：同一计划不重复建卡，返回现有卡避免重做。
        if plan_id:
            for old_tid, old in st["tasks"].items():
                if old.get("plan_id") == plan_id:
                    die("plan_id `%s` 已有任务 `%s`（%s）；拒绝重复建卡。"
                        % (plan_id, old_tid, old["status"]))
        st["tasks"][tid] = {
            "id": tid,
            "title": args.title,
            "status": "todo",
            "owner": args.as_agent or None,
            "session": None,
            "generation": 0,               # 每次成功 claim +1（BR-01 持有权代次）
            "created_at": ts(),
            "updated_at": ts(),
            "created_date": form_date,
            "scope": args.scope or [],
            "pitfall": pitfall_preflight.task_policy(args.scope or []),
            "blocked_by": [x for x in (getattr(args, "blocked_by", None) or []) if str(x).strip()],
            "plan_id": plan_id,
            "source_refs": [x for x in (getattr(args, "source_refs", None) or []) if str(x).strip()],
            "baseline": (getattr(args, "baseline", "") or "").strip() or None,
            "needs_l1": bool(getattr(args, "needs_l1", False)),
            "review_ref": None,
            "workspace": None,
            "run_slot": None,
            "file": "tasks/%s.md" % tid,
            "latest_handoff": "",
            "goal": goal,
            "accept": accept,
        }
        # 依赖合法性：未知/循环在建卡时就拒绝（BR-02）
        check_dependencies(st, st["tasks"][tid], building=True)
        # 第一个任务自动成为 current
        if not st.get("current_task"):
            st["current_task"] = tid
        bump(st)

        write_template(st)
        tf = os.path.join(TASKS_DIR, "%s.md" % tid)
        write_text(tf, render_task_card(st["tasks"][tid]))

        commit(st, "新建任务 `%s`「%s」 by %s" % (tid, args.title, args.as_agent or "-"))
    print(tid)
    if not goal or not accept:
        missing = []
        if not goal:
            missing.append("--goal")
        if not accept:
            missing.append("--accept")
        sys.stderr.write(
            "警告：`%s` 缺少 %s，卡片已留占位符。claim 这张卡会被拒绝，"
            "补法：python3 .ai/bridge.py goal %s \"<目标>\" --accept \"<验收项>\"\n"
            % (tid, " ".join(missing), tid))


def _goal_block(t):
    goal = (t.get("goal") or "").strip()
    if goal:
        return goal
    return "<%s —— 请第一时间补上（空目标会让 claim 被拒）>" % PLACEHOLDER_GOAL


def _card_body(tid):
    try:
        with open(os.path.join(TASKS_DIR, "%s.md" % tid), "r", encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def _card_section(text, heading):
    head = heading + "\n"
    i = text.find(head)
    if i < 0:
        return ""
    start = i + len(head)
    j = text.find("\n## ", start)
    return text[start:j if j >= 0 else len(text)].strip()


def effective_goal(t):
    """这条卡到底有没有目标。

    先读 state 字段；没有就回落卡片正文——历史卡的目标只写在正文里，state 里没这个键。
    只读 state 会把「正文写得很全的老卡」误判成空（假红），比闸门闭眼更坏：
    人会学会无视这条提示。所以判据必须两面都看。
    """
    raw = (t.get("goal") or "").strip()
    if not raw:
        raw = _card_section(_card_body(t["id"]), "## 目标")
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
    lines = [ln for ln in lines if PLACEHOLDER_GOAL not in ln]
    return "\n".join(lines).strip()


def effective_accept(t):
    items = [str(x).strip() for x in (t.get("accept") or []) if str(x).strip()]
    if items:
        return items
    body = _card_section(_card_body(t["id"]), "## 验收标准")
    out = []
    for ln in body.splitlines():
        s = ln.strip()
        if s.startswith("- [ ]") or s.startswith("- [x]"):
            v = s[5:].strip()
            if v:
                out.append(v)
    return out


def _accept_block(t):
    items = [str(x).strip() for x in (t.get("accept") or []) if str(x).strip()]
    if items:
        return "\n".join("- [ ] %s" % x for x in items)
    return PLACEHOLDER_ACCEPT


def render_task_card(t):
    scoped = "\n".join("  - `%s`" % s for s in t.get("scope", [])) or "  - （认领前需提供预计路径）"
    pit = t.get("pitfall") or {}
    if pit.get("required"):
        pit_line = ("必须（命中代码 / 构建 / 运行 scope）；先跑 "
                    "`python3 scripts/agent/pitfall_preflight.py init --task %s`，"
                    "填 `.ai/pitfall/%s.json` 的 reviewed，再 "
                    "`validate --task %s --require-reviewed`" % (t["id"], t["id"], t["id"]))
    elif pit:
        pit_line = "豁免（docs-only / 未命中敏感路径）"
    else:
        pit_line = "未登记（历史卡，不追溯）"
    return f"""# `%s` %s

## 元信息

- ID：`%s`
- 负责人：`%s`
- 状态：`%s`
- 创建：%s
- 最后更新：%s
- {SCOPE_LABEL}：
%s
- 坑位预检：%s

## 目标

%s

## 非目标

- 不顺手重构无关模块

## 已尝试 / 已知结论

-

## 阻塞 & 风险

- 无

## 验收标准

%s

## 工作笔记（按时间追加）

## 交接记录
""" % (t["id"], t["title"], t["id"], t.get("owner") or "-", t["status"],
       t.get("created_at", ""), t.get("updated_at", ""), scoped, pit_line,
       _goal_block(t), _accept_block(t))


def get_task(st, tid, for_write=False):
    t = st["tasks"].get(tid)
    if not t:
        die("没有任务 `%s`。现有任务：%s" % (tid, ", ".join(sorted(st["tasks"])) or "(空)"))
    if t.get("outgoing_transfer") or t.get("status") == "transferred":
        die("任务已跨主机移交，源端写入已隔离；只能重发/续期原包或接收合法回流")
    if for_write and t["status"] in ("done", "abandoned"):
        die("任务 `%s` 已终态（%s），拒绝写入/复活；请另开新卡承接。" % (tid, t["status"]))
    return t


def _requested_generation(args):
    """代次来源：CLI --generation 优先，其次本会话环境变量；两者都无则 None。"""
    g = getattr(args, "generation", None)
    if g is None:
        g = os.environ.get("AI_BRIDGE_GENERATION")
    try:
        return int(g) if g not in (None, "") else None
    except (ValueError, TypeError):
        die("--generation 必须是整数")


def require_holder(st, t, args, need_generation=True):
    """统一写权限入口（单战线）：只认全局持有者本人 + 同一张卡 + 同一代次。

    设计文档 §2：任务 owner 是责任归属，施工权在 state.json 的全局 holder 上；
    他人持有（哪怕是别的任务）一律拒绝。老状态若只有 t["session"] 而没有 holder，
    在这一步按任务归属做一次性受控迁移，之后一切都走 holder。
    """
    if t["status"] in TERMINAL_STATUS or t.get("outgoing_transfer"):
        die("任务 `%s` 已终态（%s），拒绝写入" % (t["id"], t["status"]))
    key = session_key(args.as_agent, getattr(args, "session", None))
    h = get_holder(st)
    if h is None:
        legacy = t.get("session")
        if legacy and key and legacy == key:
            h = acquire_holder(st, key, args.as_agent,
                               getattr(args, "session", None), t["id"],
                               int(t.get("generation", 0)))
        else:
            die("当前无人持有施工权（全项目同一时刻只允许一个会话施工）；"
                "先 claim `%s`。" % t["id"])
    if h.get("key") != key:
        die("非持有者写入：%s；请求=%s。先让持有者 handoff/done 释放。"
            % (holder_brief(h), key or "（无会话）"))
    if h.get("task") != t["id"]:
        die("你持有的是 `%s`，不是 `%s`；单战线下一人一卡。"
            % (h.get("task"), t["id"]))
    if need_generation:
        want = _requested_generation(args)
        if want is None:
            die("写入必须带 --generation（或 AI_BRIDGE_GENERATION）——"
                "沿用 claim 返回的代次，别自己猜。")
        cur = int(h.get("generation", 0))
        if want != cur:
            die("代次不符：持有代次=%d 请求=%d（旧代次操作已拒绝）" % (cur, want))
    return key


def check_dependencies(st, t, building=False, stack=None):
    """前置依赖闸门（BR-02）：未知/循环/废弃/未验收/DEFERRED 无授权一律拒。

    building=True 用于 new（只校验结构与循环，不要求前置已完成）；
    claim 时用默认 False，要求所有前置 done。
    """
    deps = t.get("blocked_by") or []
    tid = t.get("id")
    stack = list(stack or [])
    if tid and tid in stack:
        die("依赖循环：%s" % " -> ".join(stack + [tid]))
    stack = stack + ([tid] if tid else [])
    for dep in deps:
        d = st["tasks"].get(dep)
        if not d:
            die("未知前置 `%s`（任务 `%s`）" % (dep, tid or "-"))
        if building:
            check_dependencies(st, d, building=True, stack=stack)
            continue
        if d["status"] in ("abandoned", "transferred") or d.get("outgoing_transfer"):
            die("前置 `%s` 已废弃/转出，不满足（任务 `%s`）" % (dep, tid))
        if d.get("deferred") and not d.get("deferred_authority_ref"):
            die("前置 `%s` 为 DEFERRED 且无正式授权引用，不等于 PASS" % dep)
        if d["status"] != "done":
            die("前置 `%s` 未验收（%s），拒绝认领 `%s`" % (dep, d["status"], tid))


SECTION_NOTES   = "## 工作笔记"
SECTION_HANDOFF = "## 交接记录"


def append_to_card(tid, section_heading, heading, body):
    """把一段内容插到任务卡指定的二级小节里（该小节末尾、下个 ## 之前）。

    这样「工作笔记」和「交接记录」永远各归各位，不会像简单 append 那样全堆到文末。
    """
    tf = os.path.join(TASKS_DIR, "%s.md" % tid)
    if not os.path.exists(tf):
        return
    with open(tf, "r", encoding="utf-8") as f:
        content = f.read()
    block = "\n### %s\n\n%s\n" % (heading, body)
    i = content.find(section_heading)
    if i < 0:
        content = content.rstrip() + "\n" + block
    else:
        j = content.find("\n## ", i + len(section_heading))
        if j < 0:
            content = content.rstrip() + "\n" + block
        else:
            content = content[:j].rstrip() + "\n" + block + content[j:]
    write_text(tf, content)


def set_section(tid, section_heading, body):
    """把任务卡某个二级小节的内容整体替换成 body（保留 `## 标题` 行本身）。

    与 `append_to_card` 的分工：笔记/交接是「只增不改」，目标/验收是「应当被改」。
    没有这个函数，`--goal` 就只能写进 state.json，卡片正文永远停在占位符上——
    而那正是一张卡从生到死没人补目标的根本原因。
    """
    tf = os.path.join(TASKS_DIR, "%s.md" % tid)
    if not os.path.exists(tf):
        die("任务卡不存在：%s" % tf)
    with open(tf, "r", encoding="utf-8") as f:
        content = f.read()
    head = section_heading + "\n"
    i = content.find(head)
    if i < 0:
        die("任务卡缺少 `%s` 段，无法定位：%s" % (section_heading, tf))
    start = i + len(head)
    j = content.find("\n## ", start)
    if j < 0:
        die("`%s` 段之后没有下级小节，无法确定替换边界：%s" % (section_heading, tf))
    write_text(tf, content[:start] + "\n" + body.strip() + "\n" + content[j:])


def _read_card_section(tid, heading, limit=600):
    """只读任务卡某二级小节正文（缺卡/缺段返回空），供 resume 短摘要用。

    注意不要叫 `_card_section` —— 本文件已有同名函数接收 text 而非 tid，
    同名会被后者覆盖，导致 effective_goal 的正文回退静默失效。
    """
    tf = os.path.join(TASKS_DIR, "%s.md" % tid)
    if not os.path.exists(tf):
        return ""
    with open(tf, "r", encoding="utf-8") as f:
        content = f.read()
    i = content.find(heading + "\n")
    if i < 0:
        return ""
    start = i + len(heading) + 1
    j = content.find("\n## ", start)
    return content[start:(j if j >= 0 else len(content))].strip()[:limit]


def _pick_next(st, args):
    """claim --next：按创建顺序原子挑第一张合格卡（BR-02）。不新建、不导入工作包。"""
    for t in sorted(st["tasks"].values(), key=lambda x: (x.get("created_at", ""), x["id"])):
        if t["status"] != "todo":
            continue
        if not effective_goal(t) or not effective_accept(t) or not t.get("scope"):
            continue
        if getattr(args, "plan_id", None) and t.get("plan_id") != args.plan_id:
            continue
        try:
            check_dependencies(st, t)
        except SystemExit:
            continue
        # 单战线：能进到这里说明当前无人持有施工权，不必再判 scope 冲突。
        return t["id"]
    die("没有合格的可认领任务（需目标/验收/scope 齐全、依赖满足）。不会自动新建任务。")


def cmd_claim(args):
    require_agent(args)
    if getattr(args, "next", False) and args.id:
        die("--next 与任务ID互斥；二选一。")
    if not getattr(args, "next", False) and not args.id:
        die("请给任务ID，或使用 --next 让工具原子挑选合格卡。")
    with Lock():
        st = load_state()
        key = session_key(args.as_agent, getattr(args, "session", None))
        if key is None:
            die("claim 必须带 --session <本会话自选的稳定ID>（身份=agent@session）。\n"
                "  工具不替你猜会话：猜出来的身份一旦被别的进程复用，授权就会串台。\n"
                "  例：python3 .ai/bridge.py claim T-xxx --as %s --session s1" % args.as_agent)
        # ★硬闸门0：施工权预检★ 单战线——他人持有则任何卡都不许领，先于挑卡报错，
        # 免得 --next 先挑一张再被拒，看起来像"挑到了但不给你"。
        h = get_holder(st)
        if h:
            if h.get("key") == key:
                # 同会话同任务重复 claim = 幂等；同会话换卡 = 必须先释放。
                if getattr(args, "next", False) or h.get("task") == args.id:
                    print("already held %s -> %s generation=%d（重复 claim 幂等）"
                          % (h.get("task"), args.as_agent, int(h.get("generation", 0))))
                    return
                die("你已持有 `%s`，要换卡先 handoff 或 done 释放（单战线一人一卡）。"
                    % h.get("task"))
            die("单战线：%s，拒绝认领。先让持有者 handoff/done 释放施工权。"
                % holder_brief(h))
        if getattr(args, "next", False):
            args.id = _pick_next(st, args)
        t = get_task(st, args.id, for_write=True)
        if not effective_goal(t):
            die("任务 `%s` 没有目标（或仍是占位符），拒绝认领——接一张不知道要交付什么的卡，"
                "结果只能是各按各的理解做一遍。\n"
                "  补目标：python3 .ai/bridge.py goal %s \"<一句话说清要交付什么>\" "
                "--accept \"<可执行的验收项>\" --as %s\n"
                "  先看卡：%s" % (args.id, args.id, args.as_agent,
                                  os.path.join(TASKS_DIR, "%s.md" % args.id)))
        # 校验用于预检和交接的路径。实际改动由提交者按任务目标核对。
        scope = normalize_scope(t.get("scope"), for_write=True)
        check_scope_symlinks(scope)
        # ★硬闸门2：状态里若残留别的 in_progress（旧数据），先人工对账★
        stale = [x["id"] for x in st["tasks"].values()
                 if x["status"] == "in_progress" and x["id"] != args.id]
        if stale:
            die("状态里有残留 in_progress 任务 %s 但无全局持有者 —— 账本自相矛盾，"
                "先 `check` 对账再认领（不自动选赢家）。" % ", ".join(sorted(stale)))
        # ★硬闸门3：前置依赖必须完成（BR-02）★
        check_dependencies(st, t)
        # ★硬闸门4：坑位预检★ 命中代码 / 构建 / 运行 scope 的新任务，必须先有
        # 已填写的 .ai/pitfall/<ID>.json；docs-only 与历史卡没有该字段，自动豁免。
        if (t.get("pitfall") or {}).get("required"):
            ok, errs = pitfall_preflight.validate_artifact(
                ROOT, args.id, scope, require_reviewed=True)
            if not ok:
                die("坑位预检未通过，拒绝 claim：\n  - " + "\n  - ".join(errs) +
                    "\n  先生成并填写：python3 scripts/agent/pitfall_preflight.py "
                    "init --task %s" % args.id)
        t["owner"] = args.as_agent
        t["session"] = key
        t["status"] = "in_progress"
        t["generation"] = int(t.get("generation", 0)) + 1
        t["updated_at"] = ts()
        st["current_task"] = args.id          # 兼容视图：最后活动任务
        bump(st)
        acquire_holder(st, key, args.as_agent, getattr(args, "session", None),
                       args.id, t["generation"])
        # 兼容视图：老调用方仍可读 cursors，但它已经不再参与任何授权判断。
        st.setdefault("cursors", {})[key] = {
            "task": args.id, "generation": t["generation"],
            "epoch": st["epoch"], "at": ts()}
        append_to_card(args.id, SECTION_NOTES, "%s · %s 认领" % (ts(), args.as_agent),
                       "开始接手本任务。代次=%d。\n\n%s"
                       % (t["generation"], args.summary or "（无备注）"))
        refresh_card_meta(t)
        commit(st, "`%s` 被 %s 认领（代次 %d）" % (args.id, args.as_agent, t["generation"]))
    print("claimed %s -> %s generation=%d" % (args.id, args.as_agent, t["generation"]))


def cmd_note(args):
    require_agent(args)
    with Lock():
        st = load_state()
        t = get_task(st, args.id, for_write=True)
        require_holder(st, t, args)
        body = args.text
        refresh_preflight = False
        if args.add_scope:
            # 仅在需要更新预检或交接索引时补录。普通笔记不改动 scope。
            paths = normalize_scope(args.add_scope, for_write=True)
            check_scope_symlinks(paths)
            added = sorted(set(paths) - set(normalize_scope(t["scope"])))
            if added:
                t["scope"].extend(added)
                t["pitfall"] = pitfall_preflight.task_policy(t["scope"])
                refresh_preflight = t["pitfall"]["required"]
                body += "\n\n补充预计路径：" + "、".join(added)
        t["updated_at"] = ts()
        bump(st)
        append_to_card(args.id, SECTION_NOTES, "%s · %s" % (ts(), args.as_agent or "unknown"),
                       body)
        refresh_card_meta(t)
        commit(st, "`%s` 笔记 by %s" % (args.id, args.as_agent or "unknown"))
    print("noted")
    if refresh_preflight:
        print("预计路径已更新，请重新生成并核对坑位预检："
              "python3 scripts/agent/pitfall_preflight.py init --task %s --force" % args.id)


def cmd_goal(args):
    """补写/改写「目标」与「验收标准」两段 —— 这是唯一被允许改正文的命令。"""
    require_agent(args)
    goal = (args.text or "").strip()
    if not goal or PLACEHOLDER_GOAL in goal:
        die("目标不能为空，也不能是占位符。")
    accept = [str(x).strip() for x in (args.accept or []) if str(x).strip()]
    with Lock():
        st = load_state()
        # goal 常用于给尚未认领的 todo 卡补目标（claim 前置），故不强制 require_holder；
        # 但终态卡禁止改写目标。
        t = get_task(st, args.id, for_write=True)
        t["goal"] = goal
        if accept:
            t["accept"] = accept
        t["updated_at"] = ts()
        bump(st)
        set_section(args.id, "## 目标", goal)
        if accept:
            set_section(args.id, "## 验收标准",
                        "\n".join("- [ ] %s" % a for a in accept))
        refresh_card_meta(t)
        commit(st, "`%s` 补目标 by %s" % (args.id, args.as_agent or "unknown"))
    print("goal set %s (epoch=%d)" % (args.id, load_state()["epoch"]))


def cmd_handoff(args):
    require_agent(args)
    with Lock():
        st = load_state()
        t = get_task(st, args.id, for_write=True)
        require_holder(st, t, args)
        summary = args.summary or "（未填写摘要 —— 请回去补）"
        t["status"] = args.status if args.status else "blocked"
        t["owner"] = args.to
        t["updated_at"] = ts()
        t["latest_handoff"] = summary
        # ★按任务的实际持有会话释放★，不靠调用方再报一次 --as/--session：
        # 交接方常常不写 --as（默认 unknown），靠请求身份释放会漏删记录，旧会话 resume 拿到死卡。
        holder = t.get("session")
        t["session"] = None                 # 交接即释放持有权
        st["current_task"] = args.id
        release_holder(st, args.id)         # 全局施工权一并交还
        if holder:
            (st.get("cursors") or {}).pop(holder, None)
        bump(st)
        append_to_card(args.id, SECTION_HANDOFF,
                       "%s · %s 交给 %s" % (ts(), args.as_agent or "unknown", args.to),
                       "摘要：%s\n\n接续状态：`%s`　现任：`%s`"
                       % (summary, t["status"], args.to))
        refresh_card_meta(t)
        commit(st, "`%s` 由 %s 交接给 %s" % (args.id, args.as_agent or "unknown", args.to))
    print("handed off %s -> %s (epoch=%d)" % (args.id, args.to, load_state()["epoch"]))


def cmd_reclaim(args):
    """授权人裁定失联后收回施工权 —— 唯一不检查 holder 的写入口。

    设计边界（2026-12-03 真人裁定 codex 失联）：
    - 它存在的理由就是 holder 无法自行释放；若再加 require_holder 就成了永远打不开的锁。
    - 因此用三重强制约束代替持有权检查：理由、裁定人、二次确认（逐字等于任务ID），
      三者缺一拒绝；原持有记录、裁定人与理由全部落 `state["reclaims"]` 审计数组，
      并由 commit() 同步进 JOURNAL.md 与任务卡交接段。
    - 只释放施工权，不替失联方宣称完成；任务转 blocked 等接手方正常 claim，代次继续递增。
    """
    require_agent(args)
    tid = (args.id or "").strip()
    reason = (args.reason or "").strip()
    by = (args.by or "").strip()
    confirm = (args.confirm or "").strip()
    if not reason:
        die("强制收回必须写明理由（--reason），例如『授权人裁定某工具失联』。")
    if not by:
        die("强制收回必须写明裁定人（--by），不能由施工者自己裁定。")
    if not confirm or confirm != tid:
        die("二次确认失败：--confirm 必须与任务ID逐字一致（%s）。" % tid)
    with Lock():
        st = load_state()
        t = get_task(st, tid, for_write=True)
        h = get_holder(st)
        if not h:
            die("当前无人持有施工权，无需收回；请正常 claim。")
        if h.get("task") != tid:
            die("当前施工权由 `%s` 持有任务 `%s`，不是 `%s`；"
                "强收会打断无关工作，已拒绝。" % (h.get("key"), h.get("task"), tid))
        audit = {
            "ts": ts(), "task": tid, "reason": reason, "by": by,
            "executor": args.as_agent, "session": getattr(args, "session", None),
            "epoch": int(st.get("epoch", 0)),
            "from": dict(h),
        }
        st.setdefault("reclaims", []).append(audit)
        # 释放全局施工权与旧会话游标；不碰 owner（责任归属另行裁定）
        st.pop("holder", None)
        (st.get("cursors") or {}).pop(h.get("key"), None)
        t["session"] = None
        t["status"] = "blocked"          # 接手方仍需正常 claim，代次继续涨
        t["updated_at"] = ts()
        t["latest_handoff"] = "【强制收回】%s（裁定人 %s）" % (reason, by)
        bump(st)
        append_to_card(tid, SECTION_HANDOFF,
                       "%s · %s 强制收回施工权" % (ts(), args.as_agent),
                       "理由：%s\n\n裁定人：%s\n\n原持有者：%s（代次 %s，自 %s）\n\n"
                       "执行者：%s\n\n接续状态：`blocked`　接手方须正常 `claim` 取权，"
                       "不得沿用原代次。\n"
                       % (reason, by, h.get("key"), h.get("generation"), h.get("since"),
                          args.as_agent))
        refresh_card_meta(t)
        commit(st, "`%s` 强制收回：%s（裁定人 %s）" % (tid, reason, by))
    print("reclaimed %s from %s (by %s, epoch=%d)"
          % (tid, h.get("key"), by, load_state()["epoch"]))


def _l1_report_text(path):
    """读取复核报告正文；目录则拼接其下文本文件。读不到返回 None。"""
    full = path if os.path.isabs(path) else os.path.join(ROOT, path)
    if os.path.isdir(full):
        chunks = []
        for name in sorted(os.listdir(full)):
            child = os.path.join(full, name)
            if os.path.isfile(child):
                try:
                    with open(child, "r", encoding="utf-8", errors="replace") as f:
                        chunks.append(f.read())
                except OSError:
                    continue
        return "\n".join(chunks) if chunks else None
    if os.path.isfile(full):
        try:
            with open(full, "r", encoding="utf-8", errors="replace") as f:
                return f.read()
        except OSError:
            return None
    return None


def check_l1_independence(t, args, l1, l1_unit, l1_session, l1_scope, l1c):
    """正式 L1 的独立性判据（2026-12-01 主理人裁决，2026-12-01 复核后收紧）。

    两条合法形态：
      ① 换工具：`--l1` 是另一个**已知工具身份**（`VALID_AGENTS`）——沿用原判据；
      ② 同工具内的**独立审查单元**：`--l1` 是施工工具本身，另须
         `--l1-unit`（子代理/审查单元身份）、`--l1-session`（独立会话标识）、
         `--l1-scope`（复核范围），且单元不得等于/包含施工会话标识。

    两种形态共同要求：`--l1-ref` 指向真实存在的复核报告，且正文写明被审提交 SHA。
    没有报告或报告不绑 SHA，"审过了"就无从核对——这条对换工具同样成立，
    否则随便写个工具名 + 一个已存在文件就能整链通过（复核实测出来的口子）。
    """
    if l1 not in VALID_AGENTS or l1 == "unknown":
        # `unknown` 是缺省占位，不是审查者：放它过去等于给"随便写个名字"留后门。
        die("--l1 只接受真实工具身份 %s；同工具复核填本工具名并配 --l1-unit"
            % (sorted(a for a in VALID_AGENTS if a != "unknown"),))
    builder = (t.get("owner") or "").strip()
    builder_session = (t.get("session") or "").strip()
    same_tool = bool(builder) and l1 == builder
    ref = (getattr(args, "l1_ref", None) or "").strip()

    if not ref:
        die("正式 L1 必须给 --l1-ref <复核记录路径>："
            "只有复核者的结论而没有可核对的报告，等于没有复核")
    full = ref if os.path.isabs(ref) else os.path.join(ROOT, ref)
    if not os.path.exists(full):
        die("复核记录不存在：%s（先落报告再收口）" % ref)
    if not os.path.isfile(full):
        # 目录会把它下面所有文件拼起来：历史文档里偶然出现的 SHA 就能充当"报告"。
        die("复核记录必须是单个文件，不能是目录：%s" % ref)
    text = _l1_report_text(ref)
    if text is None:
        die("复核记录读不出来：%s" % ref)
    if l1c[:12] not in text:
        die("复核记录正文里没有出现被审提交 %s —— "
            "报告必须绑定同一 SHA，否则无法证明它审的就是这次交付" % l1c[:12])

    if not same_tool:
        return

    if not l1_unit:
        die("同一工具内复核必须给出 --l1-unit <独立审查单元>（子代理身份）；"
            "缺它就等同于施工者自签：施工者=%s 复核者=%s" % (builder, l1))
    if not l1_session:
        die("同一工具内复核必须给出 --l1-session <独立会话标识>："
            "裁决要求保留子代理的真实会话，留空就无法证明是独立上下文")
    token = builder_session.split("@")[-1] if "@" in builder_session else builder_session
    reviewer_token = l1_session.split("@")[-1]
    if token and (l1_unit == token or token in l1_unit):
        die("复核单元与施工会话相同（%s）⇒ 自签；须由独立上下文的子代理执行" % l1_unit)
    if builder_session and (l1_session == builder_session or reviewer_token == token):
        die("复核会话与施工会话相同（%s）⇒ 不是独立上下文" % l1_session)
    if not l1_scope:
        die("同工具复核必须给 --l1-scope：写明复核者实际读了什么"
            "（设计/源码/差异/原始证据/判据），否则无法判断它是不是只复述了总结")


def cmd_done(args):
    require_agent(args)
    ev = [str(x).strip() for x in (getattr(args, "evidence", None) or []) if str(x).strip()]
    if not ev:
        die("done 必须给出证据（--evidence <路径> [<路径>...]）——否则「做完了」只是自报，"
            "下一棒没法复核，也没法分辨「真做完」和「以为做完」。\n"
            "  例：python3 .ai/bridge.py done %s --evidence note/架构/xxx.md "
            "scripts/verify/out/gate.log" % args.id)
    missing = [p for p in ev
               if not os.path.exists(p if os.path.isabs(p) else os.path.join(ROOT, p))]
    if missing:
        die("证据路径不存在（相对项目根 %s）：%s" % (ROOT, ", ".join(missing)))
    commit_sha = resolve_commit(getattr(args, "commit", None))
    with Lock():
        st = load_state()
        t = get_task(st, args.id, for_write=True)
        require_holder(st, t, args)
        # ★坑位预检★ done 再核一次：指南变化或 reviewed 不完整都拒绝。
        if (t.get("pitfall") or {}).get("required"):
            ok, errs = pitfall_preflight.validate_artifact(
                ROOT, args.id, t.get("scope"), require_reviewed=True)
            if not ok:
                die("坑位预检未通过或指南已变化，拒绝 done：\n  - " +
                    "\n  - ".join(errs) +
                    "\n  重新 init / 填写 reviewed / validate 后再 done")
        # ★BT04：施工身份 + 独立复核 + 复核失效★
        l1 = (getattr(args, "l1", None) or "").strip()
        l1_unit = (getattr(args, "l1_unit", None) or "").strip()
        l1_session = (getattr(args, "l1_session", None) or "").strip()
        l1_scope = (getattr(args, "l1_scope", None) or "").strip()
        if t.get("needs_l1") and not l1:
            die("任务 `%s` 要求独立 L1 复核才能收口：done 需带 --l1 <复核者> "
                "--l1-commit <同一提交> --l1-ref <复核记录路径>"
                "（同工具复核另需 --l1-unit/--l1-session/--l1-scope）" % args.id)
        if l1:
            l1c = resolve_commit(getattr(args, "l1_commit", None), "--l1-commit")
            if l1c != commit_sha:
                die("复核针对的提交 %s 与本次完成提交 %s 不一致 —— "
                    "修改后原复核失效，须对最终提交重做复核"
                    % (l1c[:12], commit_sha[:12]))
            check_l1_independence(t, args, l1, l1_unit, l1_session, l1_scope, l1c)
            t["l1"] = {"agent": l1,
                       "unit": l1_unit or None,
                       "session": l1_session or None,
                       "scope": l1_scope or None,
                       "ref": (getattr(args, "l1_ref", None) or "").strip(),
                       "commit": l1c, "at": ts()}
        t["commit"] = commit_sha
        t["accept_snapshot"] = effective_accept(t)
        t["status"] = "done"
        t["owner"] = "human"
        t["session"] = None
        t["updated_at"] = ts()
        t["evidence"] = ev
        t["latest_handoff"] = "已完成。%s" % (args.summary or "")
        released = [k for k, v in (st.get("cursors") or {}).items()
                    if (v.get("task") if isinstance(v, dict) else v) == args.id]
        for k in released:
            st["cursors"].pop(k, None)
        release_holder(st, args.id)         # done 同时交还全局施工权
        bump(st)
        if st.get("current_task") == args.id:
            # 自动顶替一个还没做完的
            rest = sorted([x["id"] for x in st["tasks"].values() if x["status"] in OPEN_STATUS])
            st["current_task"] = rest[0] if rest else None
        body = (args.summary or "标记完成。") + \
               "\n\n提交：`%s`\n\n证据：\n" % commit_sha[:12] + "\n".join("- `%s`" % p for p in ev)
        if l1:
            body += "\n\n独立复核：%s　记录：%s" % (
                l1, (getattr(args, "l1_ref", None) or "-"))
        append_to_card(args.id, SECTION_HANDOFF, "%s · 完成" % ts(), body)
        refresh_card_meta(t)
        commit(st, "`%s` 完成" % args.id)
    print("done %s (%d 份证据)" % (args.id, len(ev)))


def _status_hint(st, t, h):
    """每一行补一句「下一步该干什么」，避免人对着状态名猜。"""
    if t["status"] == "in_progress":
        if h and h.get("task") == t["id"]:
            return "→ 你在施工，继续；做完 handoff 或 done"
        return "→ 别人在施工，只读等待 handoff/done"
    if t["status"] == "review":
        need = "（done 需 --commit" + ("，且需 --l1 独立复核）" if t.get("needs_l1") else "）")
        return "→ 等人复核/收口" + need
    if t["status"] == "blocked":
        first = ((t.get("latest_handoff") or "").strip().splitlines() or [""])[0]
        return "→ 暂停待接续，看交接摘要决定是否接手" + ("：" + first[:36] if first else "")
    unmet = [d for d in (t.get("blocked_by") or [])
             if not st["tasks"].get(d) or st["tasks"][d]["status"] != "done"]
    if unmet:
        return "→ 前置未完成：" + ",".join(unmet)
    if not effective_goal(t) or not effective_accept(t) or not t.get("scope"):
        return "→ 缺目标/验收/scope，还不能认领"
    return "→ 可认领"


def cmd_status(args):
    st = load_state()
    h = get_holder(st)
    open_tasks = [t for t in st["tasks"].values() if t["status"] in OPEN_STATUS]
    groups = [("in_progress", "在办"), ("review", "待复核"),
              ("blocked", "阻塞/暂停"), ("todo", "待办")]
    print("epoch=%s　施工权：%s" % (st["epoch"], holder_brief(h)))
    if not open_tasks:
        print("未结束任务 0 张。")
        return
    tally = "　".join("%s %d" % (label, sum(1 for t in open_tasks if t["status"] == k))
                     for k, label in groups if any(t["status"] == k for t in open_tasks))
    print("未结束任务 %d 张：%s" % (len(open_tasks), tally))
    for k, label in groups:
        items = sorted([t for t in open_tasks if t["status"] == k], key=lambda x: x["id"])
        if not items:
            continue
        print("")
        print("[%s %d]" % (label, len(items)))
        for t in items:
            who = t.get("session") or t.get("owner") or "-"
            print("  %-15s %-20s gen=%-3s %s"
                  % (t["id"], who, t.get("generation", "-"), t["title"]))
            print("  %-15s %s" % ("", _status_hint(st, t, h)))


def cmd_check(args):
    st = load_state()
    problems, warnings = [], []
    if os.path.lexists(PENDING):
        try:
            with open(PENDING, encoding="utf-8") as f:
                p = json.load(f)
        except (OSError, ValueError):
            p = {}
        problems.append("上一次提交未完整结束（commit.pending.json）：%s —— 先运行 `recover`"
                        % ("epoch=%s task=%s what=%s" % (p.get("epoch"), p.get("task"),
                                                         p.get("what") or "-")))
    drift = epoch_drift()
    if drift:
        problems.append(drift)
    cur = st.get("current_task")
    if cur and cur not in st["tasks"]:
        problems.append("current_task `%s` 不在任务表里" % cur)
    inprog = [t for t in st["tasks"].values() if t["status"] == "in_progress"]
    # ★单战线★：同时在办超过一张即账本自相矛盾。
    if len(inprog) > 1:
        problems.append("单战线下有 %d 张 in_progress（%s）—— 只允许一张"
                        % (len(inprog), ", ".join(sorted(t["id"] for t in inprog))))
    h = get_holder(st)
    if h:
        ht = st["tasks"].get(h.get("task") or "")
        if not ht:
            problems.append("全局持有者指向不存在的任务 `%s`" % h.get("task"))
        else:
            if ht["status"] != "in_progress":
                problems.append("全局持有者的任务 `%s` 状态是 %s，不是 in_progress"
                                % (ht["id"], ht["status"]))
            if ht.get("session") != h.get("key"):
                problems.append("全局持有者 `%s` 与任务归属 `%s` 不一致"
                                % (h.get("key"), ht.get("session")))
            if int(ht.get("generation", 0)) != int(h.get("generation", -1)):
                problems.append("代次不一致：持有者 %s，任务 %s"
                                % (h.get("generation"), ht.get("generation")))
            if h.get("workspace") and h["workspace"] != os.path.realpath(ROOT):
                problems.append("持有者记录的规范工作区 %s 与当前根 %s 不符"
                                % (h.get("workspace"), os.path.realpath(ROOT)))
    elif inprog:
        problems.append("有 in_progress 任务但没有全局持有者 —— 状态不自洽，先对账")
    for key, entry in (st.get("cursors") or {}).items():
        tid = entry.get("task") if isinstance(entry, dict) else entry
        t = st["tasks"].get(tid)
        if not t:
            warnings.append("兼容游标 `%s` 指向不存在的任务 `%s`（仅提示，不参与授权）"
                            % (key, tid))
        elif t["status"] not in OPEN_STATUS:
            warnings.append("兼容游标 `%s` 指向已闭合任务 `%s`（%s），resume 会跳过"
                            % (key, tid, t["status"]))
        elif t.get("session") and t.get("session") != key:
            warnings.append("兼容游标 `%s` 指向 `%s`，实际持有者是 `%s`（游标已不参与授权）"
                            % (key, tid, t.get("session")))
    for t in st["tasks"].values():
        fp = os.path.join(AI_DIR, t.get("file", ""))
        if not os.path.exists(fp):
            problems.append("`%s` 的任务卡缺失：%s" % (t["id"], fp))
        if t["status"] in OPEN_STATUS and not t.get("scope"):
            warnings.append("`%s` 没有限定 scope，只读兼容但不可 claim 施工" % t["id"])
        if t["status"] == "in_progress" and "generation" not in t:
            warnings.append("`%s` 缺少 generation 字段（老卡兼容，新卡必须带）" % t["id"])
        if t["status"] in OPEN_STATUS:
            if not effective_goal(t):
                warnings.append("`%s` 没有目标（占位符还在）—— claim 会被拒绝" % t["id"])
            if not effective_accept(t):
                warnings.append("`%s` 没有验收标准 —— done 时无据可核" % t["id"])
        if t["status"] == "in_progress" and args.stale_days >= 0:
            try:
                d = datetime.strptime(t["updated_at"], "%Y-%m-%d %H:%M:%S")
                if (now().replace(tzinfo=None) - d).days > args.stale_days:
                    warnings.append("`%s` 已 %d 天没更新，可能已经烂尾或被遗忘" % (
                        t["id"], (now().replace(tzinfo=None) - d).days))
            except ValueError:
                pass
    if problems:
        print("✘ 硬错误：")
        for p in problems:
            print("   -", p)
    if warnings:
        print("⚠ 提示：")
        for w in warnings:
            print("   -", w)
    backlog = [t["id"] for t in st["tasks"].values() if not effective_goal(t)]
    if backlog:
        print("ℹ 历史积压：%d 张卡没有目标（多为已 done/abandoned 的老卡，不计入上面的提示，"
              "只作存量观察）" % len(backlog))
    nocommit = [t["id"] for t in st["tasks"].values()
                if t["status"] == "done" and not t.get("commit")]
    if nocommit:
        print("ℹ 历史积压：%d 张 done 卡没有 commit 记录（改造前老卡，不计入提示）"
              % len(nocommit))
    if not problems and not warnings:
        print("✔ 一致，epoch=%d" % st["epoch"])
    return 1 if problems else 0


def cmd_resume(args):
    """换 Agent 后第一件事：把 resume 的完整输出贴给新 Agent。"""
    st = load_state()
    who = args.as_agent or "unknown"
    key = session_key(who, getattr(args, "session", None))
    h = get_holder(st)
    cur = None
    if h and key and h.get("key") == key:
        cur = st["tasks"].get(h.get("task") or "")
        if cur and cur["status"] not in OPEN_STATUS:
            cur = None                      # 已交接/完成，别吐旧卡
    elif h is None and key is None:
        # 老调用兼容：无 --session 且无人持有时，只读回退到 current_task
        cur = st["tasks"].get(st.get("current_task") or "")
    out = []
    out.append("=" * 72)
    out.append("RESUME PACKET · epoch=%d · 生成于 %s · 请求方=%s%s"
               % (st["epoch"], ts(), who, (" · 会话=%s" % key) if key else ""))
    out.append("=" * 72)
    if not cur:
        if h:
            out.append("施工权不在你手上：%s。" % holder_brief(h))
            out.append("单战线：同一时刻全项目只允许一个会话施工。你现在只能只读查看；"
                       "要接手，先等对方 handoff/done 释放，再 claim。")
            out.append("想了解进度：`python3 .ai/bridge.py status`")
            print("\n".join(out))
            return
        out.append("当前会话无进行中任务（不自动新建）。")
        # 可领候选：todo + 目标/验收齐 + scope 非空 + 依赖满足
        cands = []
        for t in st["tasks"].values():
            if t["status"] != "todo" or not effective_goal(t) or not effective_accept(t) \
                    or not t.get("scope"):
                continue
            try:
                check_dependencies(st, t)
            except SystemExit:
                continue
            cands.append(t)
        if cands:
            out.append("可认领候选（按创建顺序）：")
            for t in sorted(cands, key=lambda x: x.get("created_at", ""))[:8]:
                out.append("  - `%s` %s（scope=%s）" % (t["id"], t["title"], t["scope"]))
        else:
            blocked_todo = [t for t in st["tasks"].values() if t["status"] == "todo"]
            if blocked_todo:
                out.append("有 %d 张 todo 但不满足领取条件（缺目标/验收/scope 或前置未完成）。"
                           % len(blocked_todo))
        print("\n".join(out))
        return
    out.append("▶ 本会话持有：%s  %s" % (cur["id"], cur["title"]))
    out.append("   状态=%s  现任=%s  代次=%s  角色=%s"
               % (cur["status"], cur.get("owner") or "-", cur.get("generation", "legacy"),
                  (h or {}).get("role", "build")))
    out.append("   施工权：%s" % holder_brief(h))
    if cur.get("owner") and cur["owner"] not in (who, "human", "unknown"):
        out.append("   ⚠ 归属 `%s`，你是 `%s`；接手需先 claim。" % (cur["owner"], who))
    out.append("")
    out.append("目标：%s" % effective_goal(cur))
    non_goal = _read_card_section(cur["id"], "## 非目标")
    if non_goal:
        out.append("非目标：%s" % non_goal[:300])
    out.append(f"{SCOPE_LABEL}：%s"
               % (", ".join(cur["scope"]) if cur.get("scope") else "认领前需提供预计路径"))
    if (cur.get("pitfall") or {}).get("required"):
        out.append("坑位预检：必须（.ai/pitfall/%s.json）；未通过 claim/done 会被拒"
                   % cur["id"])
    if cur.get("blocked_by"):
        states = []
        for dep in cur["blocked_by"]:
            d = st["tasks"].get(dep)
            states.append("%s=%s" % (dep, d["status"] if d else "UNKNOWN"))
        out.append("前置：%s" % ", ".join(states))
    if cur.get("latest_handoff"):
        out.append("上一棒：%s" % cur["latest_handoff"][:500])
    ptrs = ["任务卡：%s" % os.path.join(ROOT, ".ai", "tasks", "%s.md" % cur["id"])]
    if cur.get("plan_id"):
        ptrs.append("plan_id=%s" % cur["plan_id"])
    if cur.get("source_refs"):
        ptrs.append("source_refs=%s" % ", ".join(cur["source_refs"]))
    if cur.get("baseline"):
        ptrs.append("baseline=%s" % cur["baseline"])
    if cur.get("evidence"):
        ptrs.append("evidence=%s" % ", ".join(cur["evidence"]))
    out.append("原件：%s" % "；".join(ptrs))
    out.append("下一步：按任务卡验收标准执行；完成走 done --evidence，交接走 handoff。")
    print("\n".join(out))


def cmd_knowledge(args):
    """手动沉淀跨工具共享的长期事实 —— 因为两边的 Auto-Memory 互不通用。"""
    require_agent(args)
    text = (args.text or "").strip()
    if not text:
        die("知识条目不能为空。")
    # ★必须在锁内★：这是跨进程追加，无锁并发会互相截断（BR-01 补漏）。
    with Lock():
        if not os.path.exists(KNOWLEDGE):
            write_text(KNOWLEDGE,
                       "# 长期知识库（跨工具共享，请勿删历史条目）\n\n"
                       "> zcode 的 Project Memory 与 qoder 的 Auto-Memory 都只存在各自本机、\n"
                       "> 且互不可导出。**想让另一个工具也知道，就必须手写到这里。**\n\n"
                       "> 注意区分：本项目既有的 `note/02_问题与坑.md` 走「坑N 登记制」，\n"
                       "> 面向四人分角色 + 计划书同步；本文件只收**工具协作本身**的经验，\n"
                       "> 两者不要混。\n\n")
        append_text(KNOWLEDGE, "- [%s] %s · %s\n" % (ts(), args.as_agent, text))
    print("已写入 .ai/knowledge.md")


def cmd_mcp(args):
    """打印给 Agent 用的极简状态 JSON（方便脚本化解析）。"""
    st = load_state()
    cur = st["tasks"].get(st.get("current_task") or "")
    print(json.dumps({
        "epoch": st["epoch"],
        "current": st.get("current_task"),
        "holder": get_holder(st),
        "cursors": st.get("cursors") or {},
        "task": cur,
        "open": [{
            "id": t["id"], "status": t["status"], "owner": t.get("owner"),
            "session": t.get("session"), "generation": t.get("generation"),
            "blocked_by": t.get("blocked_by") or [], "plan_id": t.get("plan_id"),
            "source_refs": t.get("source_refs") or [],
        } for t in st["tasks"].values() if t["status"] in OPEN_STATUS],
    }, ensure_ascii=False, indent=2))


# ---------------------------------------------------------------- CLI

MUTATING = ("init", "new", "claim", "note", "goal", "handoff", "done", "knowledge", "mem")


def main():
    p = argparse.ArgumentParser(prog="bridge.py", description="ros1-slam 跨 Agent 黑板")
    p.add_argument("--root", default=None, help="项目根目录，默认由scripts/agent所在位置推导")
    sub = p.add_subparsers(dest="cmd")

    def add(name, *aliases):
        return sub.add_parser(name, aliases=aliases)

    sp = add("init")
    sp.add_argument("--force", action="store_true")
    sp.set_defaults(func=cmd_init)

    sp = add("new")
    sp.add_argument("title")
    sp.add_argument("--as", dest="as_agent", default=_AGENT_DEFAULT,
                    choices=list(VALID_AGENTS))
    sp.add_argument("--scope", nargs="*", default=[],
                    help="预计涉及的仓内路径，认领前需填写，可按任务目标扩展")
    sp.add_argument("--goal", default="", help="一句话说清要交付什么（缺了 claim 会被拒）")
    sp.add_argument("--accept", nargs="*", default=[], help="可执行的验收项，逐条一条")
    sp.add_argument("--plan-id", default="", help="计划ID（BR-02 唯一映射，重复建卡拒绝）")
    sp.add_argument("--blocked-by", nargs="*", default=[], help="前置任务ID（必须 done 才能 claim）")
    sp.add_argument("--source-refs", nargs="*", default=[], help="设计/债/原T-ID等引用")
    sp.add_argument("--baseline", default="", help="源码基线 commit")
    sp.add_argument("--needs-l1", action="store_true",
                    help="本卡要求独立L1复核，done 时必须给 --l1/--l1-commit/--l1-ref")
    sp.set_defaults(func=cmd_new)

    def add_session(sp):
        sp.add_argument("--session", default=None,
                        help="显式会话ID；会话身份=agent@session，不传则走旧全局游标兼容路径")

    def add_generation(sp):
        sp.add_argument("--generation", type=int, default=None,
                        help="认领代次；claim 返回值或 AI_BRIDGE_GENERATION。多会话写入必填")

    sp = add("claim")
    sp.add_argument("id", nargs="?", default=None, help="任务ID；与 --next 互斥")
    sp.add_argument("--next", action="store_true", help="原子挑选第一张合格卡（BR-02），不新建任务")
    sp.add_argument("--plan-id", default=None, help="--next 时按 plan_id 收窄候选")
    sp.add_argument("--as", dest="as_agent", default=_AGENT_DEFAULT,
                    choices=list(VALID_AGENTS))
    sp.add_argument("--summary", default="")
    add_session(sp)
    add_generation(sp)
    sp.set_defaults(func=cmd_claim)

    sp = add("note")
    sp.add_argument("id")
    sp.add_argument("text")
    sp.add_argument("--add-scope", nargs="+", metavar="PATH",
                    help="为预检或跨机交接补充预计路径，保持当前持有者和代次")
    sp.add_argument("--as", dest="as_agent", default=_AGENT_DEFAULT,
                    choices=list(VALID_AGENTS))
    add_session(sp)
    add_generation(sp)
    sp.set_defaults(func=cmd_note)

    sp = add("handoff")
    sp.add_argument("id")
    sp.add_argument("--to", required=True, choices=list(VALID_AGENTS))
    sp.add_argument("--summary", required=True)
    sp.add_argument("--status", default="blocked", choices=[s for s in VALID_STATUS if s != "transferred"])
    sp.add_argument("--as", dest="as_agent", default=_AGENT_DEFAULT,
                    choices=list(VALID_AGENTS))
    add_session(sp)
    add_generation(sp)
    sp.set_defaults(func=cmd_handoff)

    sp = add("goal")
    sp.add_argument("id")
    sp.add_argument("text", help="目标正文；空或占位符会被拒")
    sp.add_argument("--accept", nargs="*", default=[], help="不给则保留原有的验收标准")
    sp.add_argument("--as", dest="as_agent", default=_AGENT_DEFAULT,
                    choices=list(VALID_AGENTS))
    add_session(sp)
    add_generation(sp)
    sp.set_defaults(func=cmd_goal)

    sp = add("done")
    sp.add_argument("id")
    sp.add_argument("--summary", default="")
    sp.add_argument("--evidence", nargs="*", default=[],
                    help="完成证据路径（相对项目根或绝对路径），至少一条且必须真实存在")
    sp.add_argument("--commit", default=None, help="完成所对应的提交SHA（可用 HEAD）")
    sp.add_argument("--l1", default=None, choices=list(VALID_AGENTS),
                    help="正式复核者 agent；换工具时填对方工具名，同工具时填本工具名并配 --l1-unit")
    sp.add_argument("--l1-commit", default=None, help="复核针对的提交；须与 --commit 一致")
    sp.add_argument("--l1-ref", default=None, help="复核记录路径（必须真实存在）")
    sp.add_argument("--l1-unit", default=None,
                    help="独立审查单元/子代理身份（同工具复核必填；禁止等于施工会话）")
    sp.add_argument("--l1-session", default=None, help="复核会话标识（独立上下文的会话ID）")
    sp.add_argument("--l1-scope", default=None,
                    help="复核范围（同工具复核必填）：读了哪些设计/源码/差异/证据/判据")
    sp.add_argument("--as", dest="as_agent", default=_AGENT_DEFAULT,
                    choices=list(VALID_AGENTS))
    add_session(sp)
    add_generation(sp)
    sp.set_defaults(func=cmd_done)

    # 失联裁定专用：不检查 holder，但强制 --reason/--by/--confirm 三重审计。
    # 故意不加入 MUTATING：它存在的意义就是打破 holder 死锁，不能在死循环里等 holder 放行。
    sp = add("reclaim")
    sp.add_argument("id")
    sp.add_argument("--reason", default="", help="强制收回理由（必填，进审计）")
    sp.add_argument("--by", default="", help="裁定人（必填，不得是施工者自签）")
    sp.add_argument("--confirm", default="", help="二次确认：必须与任务ID逐字一致")
    sp.add_argument("--as", dest="as_agent", default=_AGENT_DEFAULT,
                    choices=list(VALID_AGENTS))
    add_session(sp)
    sp.set_defaults(func=cmd_reclaim)

    sp = add("status", "ls")
    sp.set_defaults(func=cmd_status)

    sp = add("check")
    sp.add_argument("--stale-days", type=int, default=3)
    sp.set_defaults(func=cmd_check)

    sp = add("resume")
    sp.add_argument("--as", dest="as_agent", default=_AGENT_DEFAULT,
                    choices=list(VALID_AGENTS))
    add_session(sp)
    sp.set_defaults(func=cmd_resume)

    sp = add("knowledge", "mem")
    sp.add_argument("text")
    sp.add_argument("--as", dest="as_agent", default=_AGENT_DEFAULT,
                    choices=list(VALID_AGENTS))
    sp.set_defaults(func=cmd_knowledge)

    sp = add("json")
    sp.set_defaults(func=cmd_mcp)

    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import crosshost
    crosshost.register_cli(sub)
    args = p.parse_args()
    if args.root:
        globals()["ROOT"] = os.path.abspath(args.root)
        globals()["AI_DIR"] = os.path.join(ROOT, ".ai")
        globals()["STATE"] = os.path.join(AI_DIR, "state.json")
        globals()["LOCK"] = os.path.join(AI_DIR, ".state.lock")
        globals()["PENDING"] = os.path.join(AI_DIR, "commit.pending.json")
        globals()["TASKS_MD"] = os.path.join(AI_DIR, "TASKS.md")
        globals()["HANDOFF_MD"] = os.path.join(AI_DIR, "HANDOFF.md")
        globals()["JOURNAL"] = os.path.join(AI_DIR, "JOURNAL.md")
        globals()["KNOWLEDGE"] = os.path.join(AI_DIR, "knowledge.md")
        globals()["TASKS_DIR"] = os.path.join(AI_DIR, "tasks")
        globals()["TEMPLATE"] = os.path.join(TASKS_DIR, "_template.md")

    if getattr(args, "crosshost", False):
        return crosshost.dispatch(sys.modules[__name__], args)
    if not getattr(args, "func", None):
        p.print_help()
        return 1
    try:
        crosshost.guard_legacy(sys.modules[__name__], args)
    except crosshost.TransferError as exc:
        sys.stderr.write("ERROR: %s\n" % exc)
        return 2

    # 跨机器同步自愈 + 漂移守卫（见 _sync_root / epoch_drift 的 docstring）
    _sync_root()
    drift = epoch_drift()
    if drift:
        if args.cmd in MUTATING:
            die("检测到状态脱节，已阻止写入（避免覆盖别人的交接卡）。\n  %s\n"
                "  处置：确认以哪一侧为准后，把另一侧的 state.json 换成它的，再重跑。" % drift)
        sys.stderr.write("警告：%s\n" % drift)

    try:
        return args.func(args) or 0
    except (OSError, ValueError) as exc:
        sys.stderr.write("ERROR: %s\n" % exc)
        return 2


if __name__ == "__main__":
    sys.exit(main())
