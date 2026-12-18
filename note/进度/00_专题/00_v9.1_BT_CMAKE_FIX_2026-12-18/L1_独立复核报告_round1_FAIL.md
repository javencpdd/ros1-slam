# L1 独立复核报告 · T-20261218-13（FAIL）

- 复核身份：独立只读 L1 验收复核子代理（未参与施工，仅只读检查与宿主只读复跑，未启动仿真/未重启服务/未改容器配置）
- 复核日期：2026-12-19
- 任务卡：`.ai/tasks/T-20261218-13.md`（基线 `351303fb`，代次 1，负责人 qoder；作用域白名单：`navigation/platform/nav_bt`、`navigation/platform/nav_platform`、`navigation/algorithms/mapping/super_lio`、`subprojects/console`、`note/进度/00_专题`、`note/04_配置改动diff.md`、`note/索引`、`note/编译`、`scripts/ops`）
- 被审提交：`bb20122dab0478c42a619596d49341b895d7b501`（`fix(T-20261218-13): 修复 BT profile 键集基线并加 CMake CONFIGURE_DEPENDS`）
- 父提交：`351303fb`（`docs(T-20261218-12): 归档 R4-03 残余收口 L1 报告`）
- 仓库状态：复核开始时 `git status --porcelain` 为空；分支 `main` 跟踪 `origin/main`，`origin/main..HEAD` 含 14 个本地提交（本卡之前已有 13 个历史未 push 提交），被审提交未 push
- 范围：只读审查 `351303fb..bb20122d` 的 diff、证据目录、新代际安装物与宿主只读复跑；仅新建本报告文件

## 检查表

| 项 | 读数 | 结论 |
| --- | --- | --- |
| 作用域/文件清单 | `git show --stat` 共 19 文件：`super_lio/src/basic/CMakeLists.txt`、`super_lio/src/super_lio/CMakeLists.txt`、`nav_bt/config/bt_console_demo.yaml`、`nav_bt/config/bt_console_real.yaml.template`、`nav_platform/CMakeLists.txt`、`test_bt_config.py`、`scripts/ops/compile_notes.py`、`note/04_配置改动diff.md`、`note/索引/04_配置改动diff_主题速查.md`、`note/编译/索引.md` 与专题目录 9 个证据文件；全部落在任务卡作用域白名单内；无算法/阈值/判据/旧证据改动（`super_lio` 仅 CMakeLists） | PASS |
| 工作树/未 push | `git status --porcelain` 空；`git log --branches --not --remotes` 含 `bb20122d` 等 14 个提交（本卡只 commit 不 push） | PASS |
| `git show --check` | 无输出，rc=0 | PASS |
| ACL | 19 个改动文件逐个 `getfacl` 均含 `user:ros1-slam:rwx` | PASS |
| 敏感信息 | 新增行（排除 `build.log.gz`）扫描 password/secret/token/api_key/PRIVATE KEY 0 命中 | PASS |
| 证据目录收敛 | 目录仅 9 文件：`README.md`、`build.log.gz`、`docs_gates.txt`、`generation_build_and_verify.txt`、`generation_identity.json`、`generation_ready.json`、`t13_bt_config.txt`、`t13_check_console.txt`、`t13_console_all.txt`；无 `.py/.sh/.launch` 等可执行代码、无临时件 | PASS |
| 证据可执行代码（note/） | 提交中 `note/**` 下 `.py/.sh/.launch` 新增 0 | PASS |
| BT profile 键集 | demo 与 real template 各 27 键，键集逐一相等、无重复；demo 键集 ⊆ 代码读取键；`stop_topic` 已删除（源码 `bt_console.cpp:1703` 注释确认 S2 之后不再读取） | PASS |
| 11 键补齐语义 | `stop_request_topic=/nav/safety/stop`（cpp:1706 默认）、`goal_meta_topic=/nav/bt/goal_meta`（cpp:1811）、`goal_task_topic=/nav/bt/goal_task`（cpp:1813）、`robot_id=robot`（cpp:138）、`session_id=""`（cpp:141）、`map_id=""`（cpp:142）、`map_version=0`（cpp:143/1720，非正归 0）、`capability_version=""`（cpp:144）、`reference_type=""`（cpp:145）、`transient_plan_reasons=""`（cpp:1731）、`task_enforce=true`（cpp:149）均与代码默认一致；`map_version: 0` 经 cpp 逻辑仍归 0，不改变行为 | PASS |
| STRUCTURAL 增补 `map_version` | 仅加入 `test_bt_config.py` `STRUCTURAL` 集合，只豁免 real template 的「无数字物理量」正则检查；其余 5 项检查（键集、缺失键、重复键、launch 载入、文件存在）未放宽；`map_version` 为地图身份版本号，非物理判据 | PASS |
| 只读复跑 `test_bt_config.py` | `python3 -B subprojects/console/console/test_bt_config.py` → 10 行全 PASS（37 param keys）`ALL PASS` rc=0，与 `t13_bt_config.txt` 一致 | PASS |
| 只读复跑 `check_console.sh` | `bash subprojects/console/console/check_console.sh` → 25 行 ALL PASS（含 8780 agent health/stacks/whoami、BT config profile keys），仅 `agent /api/voxels` SKIP，rc=0，与 `t13_check_console.txt` 一致 | PASS |
| Console 宿主 11 模块单测 | `cd subprojects/console/console && python3 -B -m unittest test_bt_tree test_capability test_capability_runner test_console_features_api test_console_ui_features test_deploy_guard test_route_planner test_runs_api test_scenarios_api test_tasks_api test_voxel_stream` → `Ran 66 tests ... OK` rc=0，与 `t13_console_all.txt` 一致；`test_executor_ros.py` 因宿主无 `rospy` 未纳入（与既有口径一致） | PASS |
| CMake GLOB `CONFIGURE_DEPENDS` | 6 处均为正确语法：`nav_platform/CMakeLists.txt:64-65`（`file(GLOB ... scripts/*.py`、`framework/nodes/*.py`）；`super_lio/src/super_lio/CMakeLists.txt:60,62`（`GLOB_RECURSE` src/headers）；`super_lio/src/basic/CMakeLists.txt:37,41`（`GLOB_RECURSE` src/headers）；仓库 `navigation/` 下 `file(GLOB` 无 `CONFIGURE_DEPENDS` 命中 0 | PASS |
| 新代际实物 | `/data/ros1-slam/workspaces/navigation/x86_sim/x86_64/553e41ce76d1c4e8ee32adc007bdc7a50cbf4111b21a0dc88ab978fbf9bd192b` 存在（12-19 00:11）；`build.log.gz` 全篇为 553e41ce 路径（2223 行命中）且 `a99d439c` 0 命中，末尾 `BUILD_RC=0` | PASS |
| `VerifyGlobs.cmake` | 最终代际 `build/CMakeFiles/VerifyGlobs.cmake` 存在（12355 B），9 条 `file(GLOB/GLOB_RECURSE ...)` 校验项覆盖 6 处调用全部 pattern：nav_platform framework/nodes+scripts、basic include/*.h/*.hpp+src/*.cpp、super_lio include/lio/*.h/*.hpp+src/lio/*.cpp+src/ros/*.cpp | PASS |
| `install.ready.json`/identity | 最终代际 `install.ready.json` identity_sha256 `70b89f90cc3c1a348deab23b8417e8a38bf21922ea190089839d69fded8c4ae4`、setup `42e35f97c20127488ca0b80af92e9711e37a5cadcd381e5a8b7968dba58864a9`、python_inventory `e4be182d…`；`identity.json` 实算 sha256 同 `70b89f90…` 且与 `generation_identity.json` 一致；与 `generation_ready.json`/`generation_build_and_verify.txt` 一致 | PASS（README 例外见 F-02） |
| 容器内 `verify_install`（只读） | `docker exec ros1-slam-sim python3 /usr/local/bin/verify_install.py /opt/ros1-slam/workspaces/navigation/x86_sim/x86_64/553e…/install` → rc=0 | PASS |
| 源/安装 profile 哈希 | 源码与 `install/share/nav_bt/config/`：`bt_console_demo.yaml` 均 `3a026f7f8852f5dd92ec183d3244da1c9fcf7646f2e1ddecc4c0b7f2600dd68f`；`bt_console_real.yaml.template` 均 `a2ee5a5fef94458fa5c5c197840dec4b5d62cb8d5da5b7f780ba122d3c6ebf11`；安装 profile 无 `stop_topic` | PASS |
| 文档代际/哈希一致性 | `README.md:28` 新代际 553e41ce 正确；但 `README.md:29` 写 `install.ready.json` identity `88bd70f2…`（实为被取代 a99d 代际 identity）；`note/04_配置改动diff.md:10307` 写新代际 `a99d439c…`（实为已被 553e41ce 取代的旧重建）；两处均与最终实物/证据不符 | **FAIL**（F-01/F-02） |
| note04/索引/EXPECT 同步 | `note/04_配置改动diff.md` `^## ` 计数=584（末段 T-20261218-13 行 10304）；`compile_notes.py:44` `EXPECT['sec04']=584`；`note/索引/04_配置改动diff_主题速查.md` 头 584 段/738 条/334 命中/250 未命中并含行 10304 条目；`note/编译/索引.md` 584 段；`python3 -B scripts/ops/compile_notes.py --check` → `应有页 43｜缺失/过期 0｜多余 0｜断链 0` `一致` rc=0 | PASS |
| 其余文档门禁复跑 | `python3 -B scripts/dev/dev.py docs --check` 同上 rc=0；`dev.py lint` rc=0（783 份 md、断链 0、孤儿 625、空件 0；戳失真实测 29 见 F-03）；`verify_design_baseline.py` → 通过 rc=0；`bash docker/lint.sh` → 全通过 rc=0；`git diff --check` rc=0 | PASS（lint 戳失真读数偏差见 F-03） |
| 证据 `docs_gates.txt` 与实物 | compile_notes/docs/lint/verify_design_baseline/docker lint/diff check 逐项 rc 一致；唯一读数差异为 lint 戳失真记录 28、实测 29（新增专题 README 文内 2026-12-18 < 提交日期 2026-12-19），lint 仍 rc=0 | 见 F-03（低） |
| 边界披露 | README 明确「不改算法/阈值/判据/旧证据；真机/ARM NOT_RUN；只 commit 不 push；CMake 依据为构建成功+VerifyGlobs 产物」，未宣称已做真实新增源码热加载测试 | PASS |

## 发现

### 阻断

- 无

### 中

1. **F-01（中）`note/04_配置改动diff.md:10307` 将以被取代代际 `a99d439c…` 作为本卡「重建的新代际」记录，与最终实物/证据不一致。**
   - 实物最终代际为 `553e41ce76d1c4e8ee32adc007bdc7a50cbf4111b21a0dc88ab978fbf9bd192b`（`generation_build_and_verify.txt`、`generation_ready.json`、`generation_identity.json`、`install.ready.json` 及最终代际目录均一致）；`a99d439c…` 仅因 CMake 尾随空格修整被重建取代，不应作为最终新代际写入权威台账。台账该段其余表述（6 处 CONFIGURE_DEPENDS、BUILD_RC=0、verify_install rc=0、profile sha 一致、VerifyGlobs 生成）均属实，仅代际哈希为残留旧值。
   - 影响：权威配置改动台账与最终证据/安装物互相矛盾，破坏代际可追溯性。

2. **F-02（中）证据 `README.md:29` 的 `install.ready.json` identity 写作 `88bd70f2…`，与最终代际实物不符。**
   - 最终代际 `install.ready.json` 的 `identity_sha256` 实测为 `70b89f90cc3c1a348deab23b8417e8a38bf21922ea190089839d69fded8c4ae4`（与 `generation_ready.json`、`generation_identity.json` 实算 sha、`identity.json` 实算 sha 一致）；`88bd70f2…` 系被取代代际 `a99d439c…` 的 `install.ready.json` identity（读自其目录）。README:28 的新代际已更新为 553e41ce，但 identity 残留未同步，属记录与实物不符。

### 低

3. **F-03（低）`docs_gates.txt` 中 `dev.py lint` 的「戳失真: 28」在提交后实测为 29。**
   - 新增 `note/进度/00_专题/00_v9.1_BT_CMAKE_FIX_2026-12-18/README.md` 文内最新更新时间 `2026-12-18`，而本提交日期为 `2026-12-19`，按 `lint_notes.py` 戳失真口径（文内日期 < 最后一次提交日期）+1；lint 仍 rc=0、其余计数（783 份、断链 0、孤儿 625、空件 0）与实测一致。证据快照采集于提交前，属可解释的小偏差，但作为落账证据应与提交后读数对齐或在 README 披露。

### 信息

4. `subprojects/console/console/test_bt_config.py` 模块 docstring 仍写「queue_max being the only structural exception」，而 `STRUCTURAL` 实际含 5 键；该 docstring 在父提交即已过时，非本提交引入，仅提示后续顺带同步。
5. `note/04_配置改动diff.md` 新增段将本卡主题归入「导航与规划（47 段）」，`compile_notes --check` 已证实生成页与源件一致，索引同步机制正常。
6. 被取代代际 `a99d439c…` 目录仍保留于 `/data/ros1-slam/workspaces/navigation/x86_sim/x86_64/`（保留旧代际为声明行为），其实物 `verify_install` 亦 rc=0；问题仅在于 note04/README 将其作为最终代际/identity 引用，而非目录保留本身。
7. `t13_bt_config.txt`/`t13_check_console.txt`/`t13_console_all.txt` 时间戳（23:44）早于最终重建（23:58–00:11），但三者在当前工作树只读复跑读数逐行一致（ALL PASS / 66 tests OK），不影响结论。
8. `docs_gates.txt` 与复跑中 `compile_notes.py --check` 的「现场未跟踪文件 27 个」为同口径本机读数；本报告落盘后该计数可能 +1，属正常。
9. `.ai/tasks/T-20261218-13.md` 验收框仍未勾选、状态 `in_progress`，属 `.ai` 接力层，由 L1 结论后流程更新，不在本卡提交白名单。

## Verdict

**FAIL**（被审提交 `bb20122dab0478c42a619596d49341b895d7b501`，父 `351303fb`）。
核心交付（BT profile 键集修复与 11 键默认语义、`test_bt_config.py`/`check_console.sh` ALL PASS、6 处 CMake `CONFIGURE_DEPENDS`、最终代际 `553e41ce…` 构建与安装校验、源/安装哈希一致、VerifyGlobs 产物、门禁与索引同步）均通过；但最终文档与实物不符：权威台账 `note/04:10307` 残留被取代代际 `a99d439c…` 作为最终新代际，证据 `README.md:29` 的 `install.ready.json` identity 残留 `88bd70f2…`（被取代代际的 identity）而非最终 `70b89f90…`。阻断 0 / 中等 2 / 低 1 / 信息 6；按「阻断或中等问题必须 FAIL」判定 FAIL。修复仅需将 `note/04:10307` 改为最终代际 `553e41ce…`、`README.md:29` 改为最终 identity `70b89f90…`，可顺带同步 `docs_gates.txt` 戳失真读数并以新提交订正复核。

## 局限

- 本复核为宿主只读检查与只读复跑，未启动仿真、未重启服务、未改容器配置、未重建构建、未修改任何仓库文件（仅新建本报告）。
- 未对「新增源码文件是否被 cmake 自动重跑检出并重新安装」做实际热加载实验；CMake 依据为最终代际构建成功（`build.log.gz` 指向 553e41ce、`BUILD_RC=0`）与 `VerifyGlobs.cmake` 列出全部 6 处 glob 的产物证据，与施工方边界披露一致。
- 宿主无 `rospy`，`test_executor_ros.py` 未纳入复跑（沿用既有口径，不宣称通过）。
- 真机/ARM 为 NOT_RUN，本次不涉及真机语义验证。
- 本报告未提交（未跟踪）；写入后 `compile_notes --check` 的未跟踪计数可能由 27 变为 28，属正常。
