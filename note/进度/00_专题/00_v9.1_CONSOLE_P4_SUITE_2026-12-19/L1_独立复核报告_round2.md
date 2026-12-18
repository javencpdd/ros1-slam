# L1 独立复核报告（第二轮）· T-20261219-01 Console P4 四工况自动准备链与一键 judge 面板

- 复核日期：2026-12-19
- 复核身份：独立只读 L1（第二轮，不改代码/证据，仅落盘本报告）
- 被审提交：`fbb62adb71a154df7bbbe7a36f72f53669b27766`（`fix(T-20261219-01): 按 L1 低项订正复用目录清理、测试清单与文档证据`）
- 父提交：`a36b6549f2485b6ce8e7d7be701235a7b833867c`（第一轮被审提交）
- 基线：`HEAD == 被审提交`，工作树干净（`git status --porcelain` 0 行），`main...origin/main [领先 18]`，`origin/main = e6bcf9e6c1e16e88d17ade4ff3ac42dd0e5224d8`，`git merge-base --is-ancestor HEAD origin/main` rc=1 → **未 push**
- 任务卡：`.ai/tasks/T-20261219-01.md`（代次 1，状态 `in_progress`）
- 结论：**PASS**（阻断 0 / 中等 0 / 低 1 残留 / 信息 4）

---

## 1. 结论摘要

1. 提交 `fbb62adb` 仅改动 6 个文件：`scripts/verify/p4_hdl_suite.sh`（+2 行清理）、`note/04_配置改动diff.md`（2 行文案订正）、本任务证据目录 `README.md`/`docs_gates.txt`/`t14_bad_prefix.txt` 及新增第一轮报告 `L1_独立复核报告.md`。全部落在任务卡作用域（`scripts/verify`、`note/进度/00_专题`、`note/04_配置改动diff.md`），**未越界**。
2. 未改任何阈值/判据：`scripts/verify/p4_judge.py`、`scripts/verify/p4_regression.sh`、`subprojects/console/**`、`p4_suite_live/**` 全部零改动；`note/04_配置改动diff.md` 段数仍 585（`^## ` 计数），`compile_notes.py --check` rc=0。
3. 第一轮五项 low：L-01、L-03、L-04、L-05 **闭合**；L-02 **基本闭合但残留 1 项计数滞后**（见 2.3 R2-L-01，非阻断）：`docs_gates.txt` 记 786 份 md / 孤儿 628，而被审提交树实测 787 / 629（差 1 = 第一轮报告本身在该提交中入库后 `git ls-files` 计入，而门禁输出生成于其入库前）。
4. 无假绿、无回归：独立重放 `p4_judge.py` 仍 3 PASS / 1 未通过（rc=1）；独立复跑 11 模块 73 tests OK、目标 12 tests OK、全量 14 个宿主可跑模块 88 tests OK；各门禁 RC=0；真机/ARM NOT_RUN；`note/` 证据目录无可执行代码副本。

---

## 2. 问题清单（按严重级别）

### 2.1 阻断（blocker）
- 无。

### 2.2 中等（medium）
- 无。

### 2.3 低（low）

**R2-L-01（对应第一轮 L-02 残留）`docs_gates.txt` 的 md 份数/孤儿计数仍与提交树差 1**
- 位置：`note/进度/00_专题/00_v9.1_CONSOLE_P4_SUITE_2026-12-19/docs_gates.txt:12,14,34-35`
- 证据：该件记「范围 786 份 md / 孤儿 628」「`L1_独立复核报告.md` × 80」。在被审提交树（写入本报告前、工作树干净）只读复跑 `python3 scripts/dev/dev.py lint` 实测 **787 份 md / 孤儿 629 / `L1_独立复核报告.md` × 81**，其余读数逐项一致（断链 0、戳失真 28、空件 0、同名 14 组），`RC=0`。
- 成因：`scripts/ops/lint_notes.py` 以 `git ls-files note` 统计已跟踪文件；门禁在 01:08–01:09 生成时第一轮报告（mtime 01:07）尚为未跟踪文件，随后随本提交 `git add`（`A`）入库，故提交树计数 +1。第一轮 L-02 所述「785/627 → 786/628」对应父提交树（`git ls-tree a36b6549` 计 786 份现行面 md）；被审提交树为 787 份。
- 影响：仅证据计数滞后 1，不改变任何门禁结论（两 `--check` 与 `lint`/`docker lint` 均 RC=0），非假绿。建议下次门禁时重生成即可，不阻断验收。

### 2.4 信息（info）

- **I-01** `README.md:26` 的「宿主 Console 11 模块 73 tests OK」清单已显式列出 11 个模块名，独立复跑逐字复现 73 tests OK；该 11 模块是宿主可跑 14 模块的子集——独立跑全部 14 个宿主模块（排除无 `rospy` 的 `test_executor_ros.py`）为 `Ran 88 tests OK`，无失败。`t14_console_all.txt` 是所声明 11 模块口径，非全量口径，未宣称全量通过，不构成假绿；只是首行「宿主 Console 11 模块」的措辞易被读成全量宿主测试，建议后续补一句总模块数口径。
- **I-02** 证据来自修复前脚本：`p4_suite_live/` 实跑发生在 00:46–01:00 CST（早于修复提交 01:09），即由 `a36b6549` 版脚本产生；本次仅新增的 `rm -rf -- "$EV"/"$JR"` 在全新 `P4_SUITE_RUN`（Console `run_id` 每次唯一）下行为与原版完全一致，**证据仍然有效，无需重跑**，修复与证据不矛盾。
- **I-03** `P4_SUITE_RUN` 复用清理的边界：Console 路径下 `P4_SUITE_RUN` 由 `run_id` 正则 `^run-[A-Za-z0-9-]{8,64}$`（`scenarios.py:17,246-248`）与仓库内相对路径校验（`scenarios.py:316-319`）约束，不可指向仓库外/任意目录；但脚本自身不校验 `P4_SUITE_RUN` 是否等于 `$ROOT` 或 `/`，若操作者手工传入极端值，`rm -rf -- "$RUN/$c"` / `"$RUN/judge_root"` 仍会删除该目录下同名子目录（有双引号与 `--` 保护、`c` 为固定循环值、`$EV` 非空）。属操作者环境输入，非 Console 暴露面，仅记录。
- **I-04** 本提交覆写了同任务证据件 `docs_gates.txt` 与 `t14_bad_prefix.txt`（旧内容保留在 `a36b6549`，未改其他任务/历史证据）；`t14_bad_prefix.txt` 新记录含完整命令与 `BAD_PREFIX_RC=2`，与独立复跑一致。

---

## 3. 第一轮 low 项逐项闭合核对

| 编号 | 内容 | 核对结果 | 证据 |
| --- | --- | --- | --- |
| L-01 | 测试模块清单 | **闭合** | `README.md:26` 列出 11 模块名 + 目标 12 tests 模块 `test_scenarios_api test_console_ui_features` + 未纳入说明（`test_executor_ros.py` 宿主无 `rospy`）；`note/04_配置改动diff.md:10313` 注明「模块清单见任务 README」。独立复跑 11 模块 `Ran 73 tests in 6.771s OK`（与 `t14_console_all.txt` 73 tests 一致）；目标 2 模块 `Ran 12 tests in 3.362s OK`（与 `t14_targeted.txt` 12 tests 一致）。 |
| L-02 | `docs_gates.txt` md/孤儿计数 | **残留低项（R2-L-01）** | 件记 786/628，提交树实测 787/629（差 1 = 第一轮报告入库）；断链 0、戳失真 28、空件 0 一致，RC=0；两 `--check` RC=0。 |
| L-03 | `docs_gates.txt` docker lint 完整段 | **闭合** | `docs_gates.txt:43-81` 含完整段：`== 1) Dockerfile RUN 块检查 ==` 19 条 `[OK]`、`== 2) docker-compose.yml 解析 ==`、`== 3) 自带 shell 脚本 bash -n ==` 12 脚本、`lint 全部通过 —— 可以构建了`、`RC=0`；独立复跑 `bash docker/lint.sh` 逐行一致，rc=0。 |
| L-04 | `p4_hdl_suite.sh` 复用目录清理 | **闭合** | `scripts/verify/p4_hdl_suite.sh:82` `rm -rf -- "$EV"`（循环 `c in nav obstacle loc cancel` 固定值）、`:102` `rm -rf -- "$JR"`；`RUN=${P4_SUITE_RUN:-/tmp/p4_suite_run}`（`:-` 防空值，`set -u` 安全），变量全部双引号 + `--` 防选项注入；`PIDS[@]:-` 空数组保护未动；`bash -n` rc=0；非法前缀负控 `FATAL install prefix missing setup.bash` rc=2。`README.md:17` 与 `note/04:10312` 同步说明清理语义。 |
| L-05 | 实跑时间窗 | **闭合** | `README.md:28` 与 `note/04:10313` 均为「00:46–01:00 CST」；`p4_suite_live/suite_stdout.log:1` 起 `[16:46:11]`（UTC）= 00:46:11 CST，`:69` cleanup `[17:00:40]` = 01:00:40 CST，`suite_summary.json.generated_at=2026-12-18T17:00:40`（UTC）= 01:00:40 CST，吻合；任务目录内已无残留「00:52」表述（仅第一轮报告 `L1_独立复核报告.md:52` 作为历史引述保留）。 |

---

## 4. 已运行命令与读数（只读；报告落盘前于提交树执行）

| 命令/检查 | 读数 |
| --- | --- |
| `git rev-parse HEAD` / `git status --porcelain` | `fbb62adb71a154df7bbbe7a36f72f53669b27766` / 空 |
| `git show --name-status fbb62adb` | 6 文件：M `note/04_配置改动diff.md`、A `…/L1_独立复核报告.md`、M `…/README.md`、M `…/docs_gates.txt`、M `…/t14_bad_prefix.txt`、M `scripts/verify/p4_hdl_suite.sh` |
| `git diff a36b6549..fbb62adb -- scripts/verify/p4_judge.py scripts/verify/p4_regression.sh subprojects/` | 空 |
| `git diff a36b6549..fbb62adb --check` | rc=0 无输出 |
| `git show --check --format='' HEAD` | rc=0 |
| `git merge-base --is-ancestor HEAD origin/main` | rc=1（未 push） |
| `bash -n scripts/verify/p4_hdl_suite.sh` | rc=0 |
| `P4_SUITE_INSTALL_PREFIX=/opt/ros1-slam/nonexistent bash scripts/verify/p4_hdl_suite.sh` | `FATAL install prefix missing setup.bash: /opt/ros1-slam/nonexistent`，rc=2 |
| `python3 scripts/ops/compile_notes.py --check` | 应有页 43｜缺失/过期 0｜多余 0｜断链 0｜一致，rc=0 |
| `python3 scripts/dev/dev.py docs --check` | 同上，rc=0 |
| `python3 scripts/dev/dev.py lint` | 范围 **787** 份 md / 断链 0 / 孤儿 **629** / 戳失真 28 / 空件 0 / 同名 14 组，rc=0（见 R2-L-01） |
| `python3 scripts/ops/verify_design_baseline.py` | 通过（15 页全文与链接 / 32 原包及 AND 前置 / AR 11、X 14、OPN 9 / Git 基线摘要），rc=0 |
| `bash docker/lint.sh` | 19 RUN + compose + 12 脚本全 `[OK]`，`lint 全部通过`，rc=0 |
| `node --check subprojects/console/console/ui/assets/console/console.js` | rc=0 |
| `node subprojects/console/console/test_mission_events.js` | `ALL PASS (0 failures)`，rc=0 |
| 11 模块 unittest（`test_bt_tree test_capability test_capability_runner test_route_planner test_console_features_api test_console_ui_features test_scenarios_api test_agent_contract test_maps_guard test_runs_api test_deploy_guard`） | `Ran 73 tests in 6.771s OK`，rc=0 |
| 目标 2 模块 unittest | `Ran 12 tests in 3.362s OK`，rc=0 |
| 14 个宿主可跑模块 unittest（不含 `test_executor_ros.py`） | `Ran 88 tests in 7.288s OK`，rc=0 |
| `python3 scripts/verify/p4_judge.py --root …/p4_suite_live/judge_root` | 3 PASS / 1 未通过（定位失效 FAIL），rc=1（与证据一致） |
| `grep -c '^## ' note/04_配置改动diff.md` | 585 |
| 证据目录扩展名分布 / 可执行副本搜索 | json 41 / log 40 / md 2（报告前）/ rc 8 / tsv 4 / txt 12；`*.py/*.sh/*.launch/*.xml/*.js/*.yaml` 0 命中 |

提交树与 docs_gates 计数差异复核：`git ls-tree -r --name-only HEAD -- note` 现行面 md = **787**；父提交 `a36b6549` = **786**（`fbb62adb` 新增 md 仅 `L1_独立复核报告.md` 1 份）。

实跑证据复核：`p4_suite_live/suite_stdout.log` 起点 `16:46:11` UTC（00:46:11 CST）、四工况开始 `16:46:18 / 16:50:34 / 16:52:53 / 16:57:57`、清理 `17:00:40`（01:00:40 CST）、`SUITE_LIVE_RC=1`；`suite_summary.json` `ok=false` `judge_rc=1` `install_prefix=…/553e41ce…/install` `generated_at=2026-12-18T17:00:40`；`judge_root` 13 份 JSON（`nav_probe.json`/`loc_stop.json` mtime 01:00:40）；`p4_suite_live/**` 在 `a36b6549..fbb62adb` 无改动。

---

## 5. 边界确认

- **只改修复文件/未越界**：6 文件全部在任务卡作用域；未改 `p4_judge.py`/`p4_regression.sh`/阈值/判据/`subprojects/console`；`p4_suite_live/**` 与本任务目录外任何旧证据未回改。
- **未造绿**：`ok=false`、`judge_rc=1`、`SUITE_LIVE_RC=1`，定位失效 FAIL 原件保留；独立重放判定一致。
- **note 证据无代码副本（P-302）**：`00_v9.1_CONSOLE_P4_SUITE_2026-12-19/` 仅 md/json/log/rc/tsv/txt，无 `.py/.sh/.launch/.xml/.js/.yaml`。
- **真机/ARM**：**NOT_RUN**（仅复核既有 x86 仿真证据与宿主静态/单测）。
- **未 push**：`origin/main` 不含 HEAD，领先 18 个提交；工作树干净。
- **复核过程边界**：未修改任何代码/证据，未执行 `git add/commit/push`，未启动仿真容器；负控运行仅在 `/tmp/p4_suite_run` 留空目录（已 `rmdir` 清理）；仅落盘本报告文件。

---

## 6. 复核总结

阻断 0 / 中等 0 / 低 1（残留计数滞后）/ 信息 4。第一轮 5 项 low 中 4 项完全闭合，L-02 仅残留计数 1 的滞后（不影响任何门禁 RC=0 与实质结论）；无新回归、无假绿、无越界、无阈值/判据改动、证据仍有效。判定 **PASS**。
