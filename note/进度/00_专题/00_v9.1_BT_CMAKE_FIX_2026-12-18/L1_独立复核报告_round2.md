# L1 独立复核报告（round2） · T-20261218-13（PASS）

- 复核身份：独立只读 L1 二轮验收复核子代理（未参与施工；仅只读检查、宿主只读复跑与容器内只读校验；未启动仿真/未重启服务/未改容器配置/未修改除本报告以外的任何仓库文件）
- 复核日期：2026-12-19
- 任务卡：`.ai/tasks/T-20261218-13.md`（基线 `351303fb`，代次 1，负责人 qoder；作用域白名单：`navigation/platform/nav_bt`、`navigation/platform/nav_platform`、`navigation/algorithms/mapping/super_lio`、`subprojects/console`、`note/进度/00_专题`、`note/04_配置改动diff.md`、`note/索引`、`note/编译`、`scripts/ops`）
- 被审修复提交：`ac4fb8d24b895bce1079a9376cf36275c30c34f7`（`docs(T-20261218-13): 订正代际引用并归档 L1 首轮报告`）
- 父提交：`bb20122dab0478c42a619596d49341b895d7b501`（`fix(T-20261218-13): 修复 BT profile 键集基线并加 CMake CONFIGURE_DEPENDS`）
- 基线提交：`351303fb`（`docs(T-20261218-12): 归档 R4-03 残余收口 L1 报告`；`git merge-base --is-ancestor 351303fb bb20122d` 成立）
- 仓库状态：复核开始/结束时 `git status --porcelain` 为空；分支 `main` 跟踪 `origin/main`，领先 15 个本地提交（`git log --branches --not --remotes` 共 15 个；修复前为 14 个），修复提交未 push
- 范围：只读审查 `bb20122d..ac4fb8d2` 的 diff（4 文件）、证据目录、最终新代际 `/data` 安装物，以及宿主只读复跑测试与文档门禁；仅新建本报告文件

## 检查表

| 项 | 读数 | 结论 |
| --- | --- | --- |
| 修复提交范围 | `git show --stat` 仅 4 文件：`note/04_配置改动diff.md`（1 行改：`a99d439c…`→`553e41ce…`）、`note/进度/00_专题/00_v9.1_BT_CMAKE_FIX_2026-12-18/README.md`（文内日期 2026-12-18→2026-12-19；identity `88bd70f2…`→`70b89f90…`）、同目录 `docs_gates.txt`（仅删除末尾 `git diff --cached --check` 段 2 行）、新增 `L1_独立复核报告_round1_FAIL.md`（80 行，与一轮 FAIL 报告正文一致）；全为 note 文档/证据，无代码/算法/阈值/判据/旧证据改动，均在任务卡白名单内 | PASS |
| 工作树/未 push | `git status --porcelain` 空（本报告写入前）；`origin/main..HEAD` 含 `bb20122d` 与 `ac4fb8d2`，共 15 个未 push 提交 | PASS |
| `git show --check` | 无输出，rc=0；`git diff --check` rc=0 | PASS |
| 一轮中等问题 F-01（note04 代际引用） | `note/04_配置改动diff.md:10307` 现写新 x86_sim 代际 `553e41ce…`，与 `generation_build_and_verify.txt`/`generation_ready.json`/`generation_identity.json`/`install.ready.json` 及最终代际目录一致；全 `note/` 递归 grep `a99d439c`：仅命中 `L1_独立复核报告_round1_FAIL.md` 的历史/被取代说明（行 29/34/48/49/53/64/72，均明确标注「被取代」「旧重建」），`note/04` 与证据目录正文无残留 | **已关闭（PASS）** |
| 一轮中等问题 F-02（README identity） | 证据 `README.md:29` 现写 `install.ready.json` identity `70b89f90…`，与最终代际 `install.ready.json` 实测 `70b89f90cc3c1a348deab23b8417e8a38bf21922ea190089839d69fded8c4ae4` 一致；全 `note/` grep `88bd70f2`：仅命中 `L1_独立复核报告_round1_FAIL.md` 的历史说明（行 34/52/53/72），README/note04/其余证据无残留；`70b89f90` 命中 `README.md:29`、`generation_ready.json:2`、`generation_build_and_verify.txt:4` | **已关闭（PASS）** |
| 一轮低项 F-03（lint 戳失真） | README 文内日期已改 `2026-12-19`，与提交日期 `2026-12-19` 相等；当前 `dev.py lint` 实测 `戳失真: 28`（**28，不是 29**），与 `docs_gates.txt` 记录的 28 一致 | **已关闭（PASS）** |
| 一轮 FAIL 报告保留 | `L1_独立复核报告_round1_FAIL.md` 已入仓（13 KB/80 行），正文保留一轮 FAIL 结论与 F-01/F-02/F-03 原始描述，未被改写为 PASS | PASS |
| ACL | `note/04`、`README.md`、`L1_独立复核报告_round1_FAIL.md` 均 `user:ros1-slam:rwx` 且 `mask::rwx`（effective rwx，mode `-rw-rwxr--`）；`docs_gates.txt` 含 `user:ros1-slam:rwx` 但 `mask::r--`、mode `-rw-r--r--`（effective r--），与同目录其余证据不一致，见 L-02 | PASS（低项 L-02） |
| 敏感信息 | 修复提交新增行扫描 password/secret/token/api_key/PRIVATE KEY：唯一命中为 `L1_独立复核报告_round1_FAIL.md` 检查表「敏感信息」一行的关键词自述，非实际凭据；无敏感信息 | PASS |
| `docs_gates` 与复跑一致（compile_notes/docs） | `python3 -B scripts/ops/compile_notes.py --check` → `未跟踪 27`、`应有页 43｜缺失/过期 0｜多余 0｜断链 0`、`一致` rc=0；`dev.py docs --check` 同上 rc=0；与 `docs_gates.txt` 一致 | PASS |
| `docs_gates` 与复跑一致（lint） | `python3 -B scripts/dev/dev.py lint` → rc=0；`范围 784 份 md`、`断链: 0`、`孤儿: 626`、`戳失真: 28`、`空件: 0`、同名文件 14 组（`L1_独立复核报告_round1_FAIL.md × 21`）。`docs_gates.txt` 记录 783 份/孤儿 625/戳失真 28/同名 ×20：戳失真一致，md 与孤儿各差 +1 系快照采集于 round1 报告入仓前（本轮已在 ac4fb8d2 中提交该报告），lint 仍 rc=0，见 L-01 | PASS（低项 L-01） |
| `docs_gates` 与复跑一致（其余） | `python3 -B scripts/ops/verify_design_baseline.py` → `通过：15 页全文与链接 / 32 原包及 AND 前置 / AR 11、X 14、OPN 9 / Git 基线摘要` rc=0；`bash docker/lint.sh` → 19 RUN 块/ compose / 12 脚本全 `[OK]`，`lint 全部通过` rc=0；`git diff --check` rc=0；均与 `docs_gates.txt` RC=0 一致（`docs_gates.txt` 末尾 `git diff --cached --check` 段已移除，`git diff --check` 段保留） | PASS |
| 索引/EXPECT 同步 | `note/04_配置改动diff.md` `^## ` 计数 = 584；`scripts/ops/compile_notes.py:44` `EXPECT['sec04']=584`；`compile_notes --check`/`dev.py docs --check` 一致 rc=0 | PASS |
| 功能抽查：BT profile 键集 | `bt_console_demo.yaml` 与 `bt_console_real.yaml.template` 均 27 键、无 `stop_topic`、含 `map_version`；`test_bt_config.py` `STRUCTURAL` 含 `map_version`（5 键） | PASS |
| 功能抽查：`test_bt_config.py` | `python3 -B subprojects/console/console/test_bt_config.py` → 10 行 PASS，`ALL PASS` rc=0（37 param keys、键集相等、无重复、real 无数字物理量、launch 加载） | PASS |
| 功能抽查：`check_console.sh` | `bash subprojects/console/console/check_console.sh` → 25 行 PASS（含 8780 agent `/api/health` `/api/stacks` `/api/whoami`、`BT config profile keys`），仅 `agent /api/voxels` SKIP，`ALL PASS` rc=0 | PASS |
| 功能抽查：Console 11 模块单测 | `python3 -B -m unittest test_bt_tree test_capability test_capability_runner test_route_planner test_console_features_api test_console_ui_features test_scenarios_api test_runs_api test_tasks_api test_deploy_guard test_voxel_stream` → `Ran 66 tests ... OK` rc=0 | PASS |
| 功能抽查：CMake CONFIGURE_DEPENDS | 6 处仍在：`nav_platform/CMakeLists.txt:64,65`（scripts/nodes）、`super_lio/src/super_lio/CMakeLists.txt:60,62`（lib src/headers）、`super_lio/src/basic/CMakeLists.txt:37,41`（src/headers）；`navigation/` 下 `file(GLOB` 无 `CONFIGURE_DEPENDS` 命中 0 | PASS |
| 功能抽查：最终代际实物 | `/data/ros1-slam/workspaces/navigation/x86_sim/x86_64/553e41ce76d1c4e8ee32adc007bdc7a50cbf4111b21a0dc88ab978fbf9bd192b` 存在（12-19 00:11）；`install.ready.json` identity `70b89f90…`、setup `42e35f97…`、python_inventory `e4be182d…`，`identity.json` 实算 sha256 = `70b89f90…`；`build.log.gz` 553e41ce 命中 2223 行、a99d439c 命中 0 | PASS |
| 功能抽查：VerifyGlobs | 最终代际 `build/CMakeFiles/VerifyGlobs.cmake` 存在（12355 B，12-18 23:59），9 条 `file(GLOB/GLOB_RECURSE ...)` 覆盖 6 处调用全部 pattern（nav_platform framework/nodes+scripts、basic include/*.h/*.hpp+src/*.cpp、super_lio include/lio/*.h/*.hpp+src/lio/*.cpp+src/ros/*.cpp） | PASS |
| 功能抽查：源/安装 profile sha | 源码与 `install/share/nav_bt/config/` 一致：`bt_console_demo.yaml` 均 `3a026f7f8852f5dd92ec183d3244da1c9fcf7646f2e1ddecc4c0b7f2600dd68f`；`bt_console_real.yaml.template` 均 `a2ee5a5fef94458fa5c5c197840dec4b5d62cb8d5da5b7f780ba122d3c6ebf11`；安装 profile 无 `stop_topic` | PASS |
| 功能抽查：容器内 verify_install | `docker exec ros1-slam-sim python3 -B /opt/ros1-slam/docker/verify_install.py /opt/ros1-slam/workspaces/navigation/x86_sim/x86_64/553e41ce…/install` → rc=0 | PASS |
| 边界披露 | README/note04 明确「不改算法/阈值/判据/旧证据；真机/ARM **NOT_RUN**；只 commit 不 push」；CMake 依据为重建成功 + VerifyGlobs 产物，未宣称已完成新增源码热加载实测 | PASS |

## 发现

### 阻断

- 无

### 中

- 无（一轮 F-01、F-02 均已按实物订正并关闭；一轮低项 F-03 亦随 README 日期订正关闭）

### 低

1. **L-01（低）`docs_gates.txt` 的 lint 文档/孤儿计数相对入仓后的工作树滞后 1。**
   - `docs_gates.txt` 记录 `范围 783 份 md`、`孤儿: 625`、`同名 L1_独立复核报告_round1_FAIL.md × 20`，系 `ac4fb8d2` 提交前快照；因同一提交将首轮报告入仓，当前 `dev.py lint` 实测为 `范围 784 份 md`、`孤儿: 626`、同名 ×21。`戳失真` 已一致（28，等于 README 日期订正后的实测值，非 29），lint rc=0，其余计数（断链 0、空件 0、同名 14 组）一致，属可解释的提交前快照偏差，不改变结论。

2. **L-02（低）`docs_gates.txt` 的 ACL 有效权限为只读（mask `r--`）。**
   - 四个被改动文件中，`note/04`、`README.md`、`L1_独立复核报告_round1_FAIL.md` 均为 `user:ros1-slam:rwx` + `mask::rwx`（effective rwx）；`docs_gates.txt` 虽含 `user:ros1-slam:rwx` 条目但 `mask::r--`、mode `-rw-r--r--`，对 `ros1-slam` 的有效权限为 `r--`，与同目录其余证据文件不一致。文件为纯文档、条目存在，不阻断，但后续若由 `ros1-slam` 身份更新该文件需先修正 mask/setfacl。

### 信息

1. `a99d439c` 与 `88bd70f2` 的残留引用仅存在于 `L1_独立复核报告_round1_FAIL.md` 中对一轮发现的史实描述，且均标注「被取代/旧重建/残留旧值」，属恰当的历史标注，非最终引用残留。
2. 被取代代际 `a99d439c…` 目录仍保留于 `/data/ros1-slam/workspaces/navigation/x86_sim/x86_64/`，为 README 声明的保留旧代际行为。
3. `docs_gates.txt` 在修复提交中移除了末尾 `git diff --cached --check` 段（仅保留 `git diff --check`），应为阶段快照整理，不影响门禁结论（`git diff --check` rc=0）。
4. `compile_notes --check`/`dev.py docs --check` 的现场未跟踪文件读数为 27 个；本报告落盘后复跑仍为 27（未跟踪计数口径未纳入本报告），属本机读数。
5. `.ai/tasks/T-20261218-13.md` 验收框仍未勾选、状态 `in_progress`，属 `.ai` 接力层，由后续流程更新，不在本次被审提交白名单。
6. 宿主无 `rospy`，`test_executor_ros.py` 未纳入复跑（沿用既有口径，不宣称通过）。
7. CMake `CONFIGURE_DEPENDS` 的生效依据仍为最终代际重建成功与 `VerifyGlobs.cmake` 产物，未做真实新增源码自动重检/重装的热加载实验，与施工方边界披露一致。

## Verdict

**PASS**（被审修复提交 `ac4fb8d24b895bce1079a9376cf36275c30c34f7`，父 `bb20122d`，基线 `351303fb`）。
一轮两个中等问题已按实物订正且无最终引用残留：`note/04_配置改动diff.md:10307` 已改为最终新代际 `553e41ce…`，证据 `README.md:29` 已改为最终 identity `70b89f90…`，残留的 `a99d439c`/`88bd70f2` 仅见于首轮 FAIL 报告的历史说明并已恰当标注；一轮低项修订后 `lint` 戳失真实测为 28（与 docs_gates 一致）。修复提交仅触及 4 个 note 文档/证据文件、工作树干净、未 push、`git show --check` rc=0、首轮 FAIL 报告完整保留。原始功能抽查未被破坏：`test_bt_config.py` ALL PASS（37 keys）、`check_console.sh` ALL PASS（8780 agent 正常）、Console 11 模块 66 tests OK、6 处 CMake `CONFIGURE_DEPENDS` 仍在且覆盖 0 遗漏、最终代际 `553e41ce…` 的 identity `70b89f90…`/VerifyGlobs/profile sha 与源码一致、容器内 `verify_install` rc=0。文档门禁与 `docs_gates.txt` 各项 rc 一致（md/孤儿计数滞后 1 记为低项 L-01，docs_gates ACL mask 记为低项 L-02）。阻断 0 / 中等 0 / 低 2 / 信息 7；按「阻断或中等问题必须 FAIL」判定 PASS。

## 局限

- 本复核为宿主只读检查、只读复跑与容器内只读 `verify_install`；未启动仿真、未重启服务、未改容器配置、未重建构建、未改任何仓库文件（仅新建本报告）。
- 未对「新增源码文件是否被 cmake 自动重跑检出并重新安装」做实际热加载实验；结论依据最终代际构建成功与 `VerifyGlobs.cmake` 产物，与施工方边界披露一致。
- 宿主无 `rospy`，`test_executor_ros.py` 未纳入复跑。
- 真机/ARM 为 NOT_RUN，本次不涉及真机语义验证。
- 本报告未提交（未跟踪）；写入后 `compile_notes --check` 复跑仍为 `一致` rc=0、未跟踪文件读数仍为 27，`dev.py lint` 的 784 份 md 计数不包含未跟踪本报告（如计入将 +1），属正常。
