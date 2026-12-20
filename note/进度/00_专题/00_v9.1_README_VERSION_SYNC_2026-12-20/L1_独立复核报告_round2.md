# T-20261220-09 独立 L1 复核报告（round2）

- 被审提交：`7ae188330a41b74b51f0c8f9e29e44bb7fad8271`
- 首轮提交：`d006392daba63d4d4015bd27ce03dd8700f79750`
- 基线提交：`9984a8561d819be95ff7b7fb3f9b08b17c1ab2b0`
- 任务卡：`.ai/tasks/T-20261220-09.md`
- 复核时间：2026-12-20
- 复核方式：独立只读复核（新一轮独立上下文，未沿用施工方结论自证；读数现场复跑）

## 结论

**PASS**（blocker 0 / medium 0 / low 0 / info 3）。

被审提交在作用域白名单内仅改 Markdown（20 M + 1 A），无越界/删除/模式变更/`.ai` 入库；首轮 B-01、M-01、L-01 均已闭合：恢复的历史链接靶文件均在工作树存在且可追踪，新增「已清理/取回 git 历史」类不实表述已清除；36 个目标 README 中 146 条 `note/` 相对链接全部解析可达（0 坏链），相对 depth 订正语义未变；manifest 计数 13/54（52 `nav.fw.*` + 2 其他 `nav.*`）与交集 4 件与实物及测试断言一致；首轮报告已归档且哈希与提交一致；未 push、真机/ARM NOT_RUN、未启动 Gazebo/容器、`note/` 无可执行代码、历史面未改。仅余 3 条 info（非阻断）。

## 提交面与白名单

- `git rev-list --parents -n 1 7ae18833` → `7ae188330a41b74b51f0c8f9e29e44bb7fad8271 d006392daba63d4d4015bd27ce03dd8700f79750`（单父，无合并）；父提交即首轮被审提交，再上一级为 `9984a8561d819be95ff7b7fb3f9b08b17c1ab2b0`。
- `git diff --name-status d006392d..7ae18833` → 21 路径：20 `M` + 1 `A`（新增 `note/进度/00_专题/00_v9.1_README_VERSION_SYNC_2026-12-20/L1_独立复核报告.md`）；`git diff --stat` = `21 files changed, 145 insertions(+), 58 deletions(-)`。全部为 `.md`，无代码/配置/脚本。
- 白名单核对：`README.md`、`docker/README.md`、`docker/foxglove/README.md`、`navigation/**`、`subprojects/simulation/ws/src/gazebo_sim/README.md`、`note/进度/00_专题/**` 全部命中任务卡作用域；越界 **0**。
- `git diff --diff-filter=DR --name-status d006392d..7ae18833` 为空（无删除/重命名）；`git diff --raw d006392d..7ae18833` 全部 `100644 100644`，新增为 `000000 100644`，无权限位变更；无 `.ai/` 路径。
- 复核开始时与门禁复跑后 `git status --porcelain` 均为 0 行（本报告落盘前）。

## 逐项核验

### 1. B-01 闭合（历史链接与「已清理」表述）

- 逐项确认恢复链接所指目标在工作树存在且被跟踪（`test -e` 全 OK）：
  - root `README.md:78`：`note/进度/00_专题/v8_map_loc_2026-11-24/README.md`（tracked；`## 52.` 位于 2402 行，§52 存在），与基线原文一致；
  - `docker/README.md`：R1120/R1121（`26-10-29`）、R1122–R1126（`26-11-03`）及 `evidence/R1122..R1126/command.txt`、`evidence/R1124/` 共 12 条链接全部存在，且 4.8–4.13 段与基线逐行一致；
  - `docker/foxglove/README.md:14,171`：`note/进度/v8/M5/26-11-12/evidence/scan-console/foxglove_mode.md` 与 `note/进度/00_专题/v8_map_loc_2026-11-24/evidence/foxglove_20261128/ws_check.log` 存在，与基线原文一致；
  - `navigation/platform/nav_platform/framework/README.md:113`：`note/计划书v8/27_框架改造补丁-v0.1.md`、`note/进度/v8/README.md` 存在，恢复为可点击链接并把 depth 从 5 级订正为 4 级（可解析）；
  - `navigation/platform/nav_bt/README.md:183`：`note/进度/v8/M5/26-11-10/BT回执活体实测.md` 存在，与基线原文一致；
  - `navigation/algorithms/planning/local/spatial/scan/README.md:23`：`note/进度/v8/M5/26-11-12/SCAN真机接入清单.md` 存在，与基线原文一致（同时把该文件顶部两条 `note/` 链接 depth 从 4 级订正为 6 级）；
  - `subprojects/simulation/ws/src/gazebo_sim/README.md:100`：`note/进度/v8/M5/26-11-03/evidence/R1122/` 存在，与基线原文一致。
- 在本次改动的活跃 README 中检索 `已从工作树清理|可从 git 历史取回|git 历史取回|historical BT receipt|保存在 git 历史|见历史记录` → 0 命中（仅证据 `README.md` 的处置说明文字提及旧措辞）。未发现新增不实「已清理」表述。

### 2. M-01 闭合（`note/` 相对链接可达性）

- 独立解析首轮 36 个目标 README 中所有 Markdown 链接：`note/` 相关相对链接 **146 条**，不可达 **0** 条。
- 本提交修正 depth 的 13 个文件分别为 `scan`、`nav_platform`、`adapters`、`contracts`、`framework`、`fixtures/manifests`、`orchestrator`、`probe_mode3`、`registry`、`scenarios`、`src/nav_platform/adapters/boundary`、`validator`、`bringup`；逐行核对仅调整 `../` 级数、链接文字与目标文件名未变，无语义误改；13 个文件全部解析到仓根 `note/...` 实际文件。
- 对比基线：同一批 37 个 README 文件本地链接不可达集合（去重）`80 → 47`，**新增坏链 0**；余下 47 条（48 处）均非 `note/` 链接且基线即存在（见 I-02）。

### 3. L-01 闭合（manifest 计数与交集）

- 独立统计实物：`registry/data/manifests/*.json` = **13** 件（13 个唯一 id，全部 `nav.*`）；`framework/fixtures/manifests/*.json` = **54** 件（52 `nav.fw.*` + `nav.boundary.adapter` + `nav.nav2d.mux`）；两目录 id 交集 = **4** 件（`nav.fw.carrier`、`nav.fw.global3d_topic`、`nav.fw.local_native`、`nav.fw.map_file`）。
- README 现文（`registry/data/manifests/README.md`、`framework/fixtures/manifests/README.md`）已写为 13 / 54（52 + 2）/ 交集 4 件，与实物一致；测试断言一致：`test_registry.py:173-174` 断言 13、`:259-260` 断言交集 4 id 集合、`test_manifest_versions.py:78-79` 断言 13、`test_framework.py:275-279` 断言 54 组件。
- 存量失真仅余测试 docstring/函数名及表格一行（见 I-03），非本提交引入，不阻断。

### 4. 首轮清理目标与门禁

- 36 目标 README：33 个相对基线仍有净改动；3 个（`README.md`、`navigation/platform/nav_bt/README.md`、`subprojects/simulation/ws/src/gazebo_sim/README.md`）因首轮唯一改动就是 B-01 不实表述，本轮按原文恢复后与基线逐字节相同（见 I-01）。
- `docker/README.md:142` 现为「…并通过窗口预检」，全仓活跃 README 无「原v8预检」（仅证据说明与 T-08 归档历史记录文字）。
- 活跃 README（排除 `note/`、`data/`、`archive/`、`third_party/`、`thirdparty/`）`v8|V8` 命中 23 行：`a5_v8x1_*` 8 行（regression 6、locomotion_lab 2）、`V8BD`/`V8TM` 2 行、仍有效历史链接 13 行（root P4 1、docker 6、foxglove 2、scan 1、nav_bt 1、framework 1、gazebo_sim 1），与证据 README 口径一致；无当前口径 v8 残留。
- `PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/dev/dev.py docs --check` → `[check] 应有页 43｜缺失/过期 0｜多余 0｜断链 0`、`[check] 一致`，rc=0。
- `git diff --check` → rc=0。
- `PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/dev/dev.py lint` → rc=5；断链 3 条，分别为 `00_v9.1_ACTIVE_LEGACY_TOKEN_CLEANUP_2026-12-20/L1_独立复核报告_round2.md`（T-06 归档，1）与 `00_v9.1_HISTORY_LABEL_CLEANUP_2026-12-20/L1_独立复核报告.md`、`.../L1_独立复核报告_round2.md`（T-08 归档，2），均指向不存在的 `scenarios/two_floor_nav/README.md`。三文件在基线已存在且本任务两提交均未触碰（`git log`/diff 核验），属既有；孤儿 660、戳失真 29、空件 0 为既有巡检提示。
- 首轮报告归档：`L1_独立复核报告.md` 在 `7ae18833` 以 `A` 新增，79 行，内容含完整 40 位被审提交 `d006392d...` 与基线 `9984a856...`、结论 FAIL（blocker 1 / medium 1 / low 1 / info 2）及 B-01/M-01/L-01/I-01/I-02；git blob `675c0987c3dd151c09722e0c1d2a093a5f339208`，文件 sha256 `5e4dd0c80149315b247ae0aa98e8411e0b38b509799df88ff5d1442e593398e1`；`git diff 7ae18833 --` 该目录为空（工作树与提交一致）。证据 `README.md` blob `7c8d09756f6a33091d4f43665cef3e8483c1158a`，sha256 `cfe0bc4badffbd65cbdb2a477a1e0638a3a3685a92be474e213803f7c58a879b`，已更新 L1 复核与低项处置记录。

### 5. 边界

- 未 push：`git rev-parse origin/main` = `fd104a07e54861b64bb6796550530a2906b74205`；`git rev-list --left-right --count origin/main...HEAD` = `0 11`；`git branch -r --contains 7ae18833` 为空；`git merge-base --is-ancestor 7ae18833 origin/main` rc=1。
- 真机/ARM：**NOT_RUN**（本提交纯文档）。复核过程未启动 Gazebo/容器/长期进程，未写 `/home/ysc`。
- `note/` 本提交仅 2 个 `.md`（归档报告 + 证据 README），无可执行代码/脚本；历史面（`note/进度/v8`、`note/计划书v8`、`note/计划书v8.1`、`archive`、`third_party`、`thirdparty`）`git diff` 0 改动。
- 本次复核仅新增本报告，未修改其他文件，未 `git add`/`commit`/`push`。

## 发现

### [blocker]

- 无。

### [medium]

- 无。

### [low]

- 无。

### [info]

- **I-01（首轮 36 个目标 README 的最终净 diff 口径）**：36 个目标 README 中 33 个相对基线仍有净改动；`README.md`、`navigation/platform/nav_bt/README.md`、`subprojects/simulation/ws/src/gazebo_sim/README.md` 因首轮唯一改动即 B-01 不实表述/误删链接，恢复原文后与基线逐字节相同，属 B-01 正确处置，非清理丢失。证据 README「共 36 个 README 文件」是任务范围口径；相对基线 `9984a856..7ae18833` 累计为 33 `M` README + 2 `A`（证据 README 与首轮归档报告），共 35 路径。可按需在说明中注明净额，不影响验收。
- **I-02（36 README 的既有非 `note/` 坏链）**：36 README 中仍有 47 条（按出现计 48 处）非 `note/` 本地链接不可达（如 `nav_platform/README.md` 中 `../../../../docker/README.md`、`../../../../tooling/build/README.md`、`../../../../subprojects/...`，以及 `framework`/`adapters` 等指向已迁移源码的相对链接）；这些链接在基线即不可达（基线 80 条 → 现 47 条，新增 0 条），不属本卡 M-01 的 `note/` 范围，供后续文档维护参考。
- **I-03（未改的存量文档失真）**：`navigation/platform/nav_platform/registry/test_registry.py:239-245` docstring 仍写「registry 侧（v8.* 领域组件，14 件）」「framework 侧（nav.fw.* 装配单元，49 件）」「交集只有 nav.fw.carrier 一件」，且方法名 `test_cross_catalog_only_shares_carrier_and_versions_agree` 与实际 4 件断言（`:259-260`）及现文口径不一致；`registry/test_manifest_versions.py:4-5` 模块 docstring 仍写 framework 49 件、registry 14 件。另 `registry/data/manifests/README.md` 对照表 framework 侧「id 前缀」仍写 `nav.fw.*`，未体现 2 件其他 `nav.*`（同段正文已如实写 54 件 = 52 + 2）。均为存量失真、非本提交引入，本卡作用域/非目标内可不改，建议后续顺手订正。
