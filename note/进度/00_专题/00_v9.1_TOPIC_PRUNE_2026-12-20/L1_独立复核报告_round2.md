# L1 独立复核报告（round 2）· T-20261220-10

- 被审提交：`283d118ba6da722636c7b8623df654cf20591ed1`
- 首轮被审提交：`734c1b9693aa00d575456cde7f10865dba4eeebe`
- 基线（首轮父提交）：`9aa19a6086c84741ef9b524279ce74667196b108`
- 首轮报告：`L1_独立复核报告.md`（sha256 `00a8a28760274c5d8cbbef795889ab4a833b4a9be36808e8010d60e083b8b403`，122 行，已随被审提交归档）
- 复核日期：2026-12-20 CST
- 复核方式：新一轮独立上下文、只读复核；未改被审文件、未 add/commit/push、未启动容器/长进程（Python 均 `PYTHONDONTWRITEBYTECODE=1 python3 -B`）。
- **结论：FAIL（无 blocker；1 项 medium 未闭合：首轮 M-2 的 6 处 Markdown 链接目标仍有 1 处缺失）**

## 一、结论摘要

| 级别 | 数量 | 摘要 |
| --- | --- | --- |
| blocker | 0 | B-1 已闭合：活动窗口回执与目录恢复，`test_console_tasks_api.py` 9/9 OK |
| medium | 1 | M-2 残项：`note/开发维护入口.md:67` 链接目标 `00_治理收尾验证_2026-11-23.md` 仍缺失；证据说明“6 处链接目标均已恢复”不实 |
| low | 3 | lint 孤儿数说明 25 与实际 37 不符；被审提交 `git diff --check` 实为 rc=2（复原历史日志含尾随空格）；“恢复 86 条/148 行数据”口径不精确 |
| info | 6 | 提交面、B-1/M-1/L-1/L-3/L-2 核验、指定命令读数、边界与可恢复性、归档完整性 |

## 二、medium（未闭合）

### M-2 残留：1 处现行 Markdown 链接仍断，且证据说明称已全部恢复

- 首轮 M-2 列出的 6 处 `](...)` 链接逐一复核：
  - OK `note/09_跨工具协作契约.md` → `进度/00_专题/00_单战线接力交付_2026-11-30.md`
  - **MISSING** `note/开发维护入口.md:67` → `进度/00_专题/00_治理收尾验证_2026-11-23.md`
  - OK `note/开发维护入口.md:95` → `进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/LIO_DIVERGENCE_ROOTCAUSE_TIMELINE_2026-12-10.md`
  - OK `note/tools/协作工具-用户使用手册.md` → `../进度/00_专题/00_单战线接力交付_2026-11-30.md`
  - OK `note/tools/跨Agent协作黑板-使用教程.md` → `../进度/00_专题/交接演练_报错核对_2026-11-30.txt`
  - OK `note/进度/01_批次.md` → `00_专题/vcc_red39_勘误_2026-11-25/README.md`
- 依据：`git show 9aa19a60:note/进度/00_专题/00_治理收尾验证_2026-11-23.md` 存在（10,707 B），于首轮提交 `734c1b96` 被删；本次 `283d118b` 的 86 个 A 中不含该文件（`git ls-files | grep 治理收尾` 无结果；全量 86 A 路径无此件）。`git grep -n '00_治理收尾验证_2026-11-23' 734c1b96 -- '*.md'` 仅命中 `note/开发维护入口.md:67`。
- 该文为现行活跃维护入口（根 `README.md:15`、`note/00_README.md:202` 均指向它），不是历史区；`lint` 的 `CUR`/`CUR_DIRS`（`scripts/ops/lint_notes.py`）不含该文件，故默认 `lint` 仍报断链 0，掩盖该断链。
- 证据说明 `00_v9.1_TOPIC_PRUNE_2026-12-20/README.md:28` 与 `:36` 声称“6 处 Markdown 链接目标均已恢复存在”，与实际不符。
- 全仓非 `00_专题` tracked Markdown 链接指向 `00_专题` 的坏链实测恰为 1 条（即本条）。
- 建议：从 `9aa19a60` 恢复 `00_治理收尾验证_2026-11-23.md`，或按 R1-05 口径把 `note/开发维护入口.md:67` 的链接改为历史文字；二选一并订正说明。

## 三、low

### L-A lint 孤儿数说明与实物不符（25 vs 37）

- 说明写 `lint` “孤儿 25”（`README.md:25`）；实测 `python3 -B scripts/dev/dev.py lint` rc=0，范围 177 份 md（现行面）：断链 0、**孤儿 37**、戳失真 29、空件 0、同名 2 组。差额来自恢复的 12 份未被入口引用的恢复文档（如 R3-06F/R3-06H README、NIST-EVAL/R3-06F L1 报告、windows README 等）。数值属说明滞后，不影响 lint 退出码（0）。

### L-B 被审提交 `git diff --check` 实为 rc=2

- 工作区干净时 `git diff --check` rc=0 成立（说明仅写该命令）；但对被审提交范围 `git diff --check 734c1b96..283d118b` 与 `git show --check 283d118b` 均 rc=2：复原的 10 个历史日志/diff（R3-06F 6 个 build log、R3-06H 2 个 build log + `r306h_name_anchor.diff` 等）共 606 行尾随空格（CMake/PCL 输出原文）。属逐字恢复历史证据的固有内容，非逻辑问题，但“`git diff --check` rc=0”的读数需限定为“工作区无改动”。

### L-C 说明口径小幅不精确

- “整改提交恢复 86 条”：86 个 A 实为 **85 条与基线 `9aa19a60` blob 完全一致的恢复件 + 1 条新归档首轮 L1 报告**（逐件 `git hash-object` 对比，85/85 一致、0 不一致）。
- “剩余 148 行数据第 2 列目录 0 缺失”：148 为文件总行数（含 5 行 `#` 注释），数据行实为 **143 行**，143 个第 2 列目录全部存在。
- 若把本复核报告落盘，`00_专题` 工作区普通文件将变为 207（tracked 仍 206）；属允许的注释性差异。

## 四、已闭合项与独立读数（info）

### I-1 提交面与白名单（通过）

- `git rev-list --parents -n 1 283d118b` → 唯一父 `734c1b9693aa00d575456cde7f10865dba4eeebe`。
- `git diff --name-status 734c1b96..283d118b`：**86 A + 1 D + 2 M = 89 路径**，全部落在白名单 `note/进度/00_专题`、`note/进度/README.md`、`scripts/verify/_window_receipt.tsv`；越界 0 条；`.ai/` 0 条；无 `.py/.sh/.launch/.xml` 入库。
- D 为 tracked 悬空软链 `00_v9.1_R3-02_迁移实施_2026-12-05/.../ros_logs/latest`（父提交 mode `120000`，blob 指向 `2c1ad194-f024-11f1-b617-9a8e0c31f53f`；该对象在父树/当前均不存在，确认悬空，删除合理）。
- M 为 `00_v9.1_TOPIC_PRUNE_2026-12-20/README.md`（+25/-11）与 `scripts/verify/_window_receipt.tsv`（+4）。
- 85 条恢复件与基线 blob 逐件一致（含 bag、目录内 README/日志/夹具）；1 条新增为归档首轮报告。

### I-2 B-1 闭合（通过）

- `scripts/verify/_window_receipt.tsv` 现 148 行（5 注释 + 143 数据）；第 145–148 行为 `T20261219-BT-{upstairs,downstairs,upper_detour,blocked}`，第 2 列均指向 `note/进度/00_专题/00_v9.1_CONSOLE_TASKS_2026-12-19/windows`，目录及 `README.md` 存在。
- 相对基线 `9aa19a60`（165 行）：删 17 条窗口 ID（全部指向已被删除的 `00_专题` 目录：R3-01 7 条、T08-SIM-CANON 5 条、T11-TWO-FLOOR 5 条），0 新增；父提交 144 行全部保留未误删；剩余 143 条数据第 2 列目录缺失 0。
- 测试实测：`python3 -B -m unittest discover -s subprojects/console/console -p 'test_console_tasks_api.py'` → **9 tests OK**（无 `window_id is not registered`）；全量 console 套件 107 tests 仅 1 error（`test_executor_ros` 宿主缺 `rospy`，与本次无关）；代码复核 `subprojects/console/console/scenarios.py:248` 仍校验回执册、`test_tasks.py` 的 `TWO_FLOOR_WINDOWS` 4 个 ID 已在册。

### I-3 M-1 闭合（通过）

首轮列出的活跃文档行内路径目标全部恢复存在：R3-06F 目录（docker/nav_platform 3 文档/navigation bringup/gazebo_sim README/避坑指南 04）、R3-06H 目录（task_tools README）、NIST-EVAL 目录（data/maps README）、`v8_map_loc_2026-11-24/evidence/a2_tf_contract_20261128`（note/架构 2 文档）、`vcc_red39_勘误_2026-11-25/README.md`。M-2 中其余 4 个目标（单战线接力、LIO timeline、交接演练、`00_v9.1_复核机制调整_裁定_2026-11-30.md`）亦存在。

### I-4 L-1 / L-3 / L-2 核验（通过，含 L-C 口径注）

- L-1：`scripts/verify/lio_offline_bag_deskew_replay.sh:25` 默认 `turn_raw.bag` 存在，74,666,536 B（约 74.7 MB / 71.2 MiB），与基线 blob 一致。
- L-3：`find note/进度/00_专题 -type l` = 0；`git status --ignored --porcelain -- note/进度/00_专题` = 0；206 条 tracked 全为 `100644` 常规文件、全部存在；88M；与说明一致。
- L-2：**tracked 206 / 工作区常规 206 / 软链 0 / ignored 0 / 88M** 与实物一致；基线 tracked 13,040 → 206，净减 12,834；`9aa19a60..734c1b96` 为 12,920 D + 3 M + 1 A（与说明一致）。首轮 L-2 指出的“16,522/16,403 含未跟踪、不可 git 取回”已在说明中改为“清理前工作区约 1.7G、16,522 个普通文件；未跟踪/忽略残件不可恢复”，口径已澄清（清理前数字本身不可由 git 复核，属如实标注的本机读数）。

### I-5 指定命令与独立复跑读数

| 项目 | 独立读数 |
| --- | --- |
| `python3 -B scripts/dev/dev.py docs --check` | rc=0：43 页、缺失/过期 0、多余 0、断链 0，一致 |
| `python3 -B scripts/dev/dev.py lint` | rc=0：断链 0、孤儿 37、戳失真 29、空件 0、同名 2 组 |
| `python3 -B scripts/ops/verify_design_baseline.py` | rc=0：通过（15 页/32 原包/AR 11、X 14、OPN 9） |
| `git diff --check`（工作区） | rc=0；提交范围 rc=2（见 L-B） |
| `subprojects/console/console/test_console_tasks_api.py` | 9 tests OK |
| `two_floor_nav/test_scene.py` | 17 tests OK（28.9 s） |
| `web.build.load_reports('.', None)` | 5 份报告可读；`l1_ref` 文件均存在；`0f48166a/d74ad4b3/fc97f5bc/aaf32bc5` 均解析为提交（R4-04 文件名无提交 hash） |
| `r5_tasks.summary('.', None)` | ok=True；EXIT/MATRIX 存在；exit 段 27、matrix 段 52 |

### I-6 归档完整性、边界与可恢复性

- 首轮报告 `L1_独立复核报告.md` 已在 `283d118b` 入库，工作区与 HEAD 一致（sha256 `00a8a287…`、122 行），含被审/父完整 SHA 与 FAIL 结论，内容完整未改。
- 边界：HEAD `283d118ba6da722636c7b8623df654cf20591ed1`，`origin/main` `fd104a07e54861b64bb6796550530a2906b74205`，本地领先 14，**未 push**；复核开始时 `git status --porcelain` 为空；提交未含 `.ai`、未改代码/脚本逻辑；真机/ARM 未运行（NOT_RUN，提交无相关产物）；本复核未启动容器/Gazebo/长进程。
- 历史可恢复：被删 12,920 个 tracked 文件及本轮相关旧件均可从 `9aa19a60` 取回（实测 `git show` 可取 00_专题/README.md、00_治理收尾验证_2026-11-23.md 等）；未跟踪/忽略残件按说明已删且不可由 git 恢复。

## 五、再复核建议

1. 恢复 `note/进度/00_专题/00_治理收尾验证_2026-11-23.md`（基线 `9aa19a60` 可取），或把 `note/开发维护入口.md:67` 链接改为历史文字；同步订正 `00_v9.1_TOPIC_PRUNE_2026-12-20/README.md` 中“6 处 Markdown 链接目标均已恢复存在”的表述。
2. 订正说明中 `lint` 孤儿数（37）、`git diff --check` 的适用范围（工作区 rc=0；提交含复原历史日志尾随空格）及“恢复 86 条/148 行数据”口径。
