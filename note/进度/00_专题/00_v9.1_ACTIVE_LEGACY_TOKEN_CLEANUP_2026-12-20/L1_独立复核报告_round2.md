# T-20261220-06 独立 L1 复核报告（round2）

- 被审提交：848526d84debbe9df2a65ddd23314c4ce7bc5025
- 首轮提交：f20fef6dbc10c10c6cd9b3a2853370de212a78bc
- 基线：bfa3e34a3472e1c7b5c5ba6bb8075fb561ed7913
- 复核时间：2026-12-20

## 结论

**PASS**（blocker 0 / medium 0 / low 1 / info 3）。被审提交 `848526d84debbe9df2a65ddd23314c4ce7bc5025` 相对 `f20fef6dbc10c10c6cd9b3a2853370de212a78bc` 仅改 6 个白名单内文件（5 M + 1 A，+111/−8），全部为 Markdown 文档与一处 XML 注释，无行为逻辑/配置变化；L-01/L-02/L-03 首轮所述位置均已闭合且措辞与仓库真实配置一致；L-04 仍属白名单外并已如实记录；首轮报告已归档且内容与首轮事实一致；只读门禁复跑通过，未 push、真机/ARM NOT_RUN、无越界。新发现 1 条不阻断 low（`gazebo_sim/README.md:48` 仍余「原v8预检」措辞，非首轮 L-02 所列位置）与 3 条 info。

## L-01/L-02/L-03 闭合核对

### L-01（framework/README.md 过时 `real_robot/lite3`）——**已关闭**

- 现文 `navigation/platform/nav_platform/framework/README.md:73`：`真实模板固定 real_robot/robot`；`:75`：`--real 必须与显式 real_robot/robot app 一致`、`不能让真机模板伪装成容器仿真`。两处均不再出现 `real_robot/lite3` 或 `Lite3 模板`。
- 与真实配置核对：`configs/robot/robot_real_3d.app.yaml:5-6` 为 `execution_mode: real_robot` / `robot_id: robot`；`robot_real_3d_far.app.yaml:9-10` 同为 `real_robot` / `robot`；`graph_3d_robot_bt.yaml:2-3` 同为 `real_robot` / `robot`。措辞与仓库现状一致。
- 文件内其余 `lite3`/`v8` 提及仅 `:86`（Lite3 carrier 实物描述）与 `:113`（`note/计划书v8/`、`note/进度/v8/` 历史链接），属保留边界，未改。

### L-02（gazebo_sim README/launch 的 v8/V8-X1 文字）——**首轮所列 3 处已关闭**

- `subprojects/simulation/ws/src/gazebo_sim/README.md:33`：`gazebo_carrier3d 是另一种运动学载体`（已去「v8 」）；`:84`：`真机/物理四足不在本仿真线验收范围`（已去「仍走 V8-X1/V8-X2」）。
- `subprojects/simulation/ws/src/gazebo_sim/launch/m2_mapping.launch:57`：`而定位节点按 frame: map 工作、每条 /Odometry 都要查 map←camera_init`；文件内 `grep -niE 'v8'` 零命中；改动位于 `<!-- ... -->` 注释块（56–60 行）内，`ElementTree` 解析通过（`XML_OK`）。
- 残留（新 low，见发现项 L2-01）：同文件 `:48` 仍有「并通过原v8预检」；`:100` 为历史证据路径 `note/进度/v8/M5/...`，按保留边界不改；其余 `Lite3` 提及（`:25,50,97,119,133`）为真实模型/包络/演示对象名，属保留边界。

### L-03（nav_bt/README.md 旧包名说明）——**已关闭**

- 现文 `navigation/platform/nav_bt/README.md:11-13`：`The package name is nav_bt; lite3 appears only in historical package references and denoted the deployment domain. It does not mean the BT orchestration algorithm must depend on Lite3 hardware.`
- 与真实配置核对：`navigation/platform/nav_bt/package.xml:3` `<name>nav_bt</name>`；历史包名 `lite3_bt` 的引用仅见于 `archive/architecture/current-2026-11-13*.md` 等历史归档，与「historical package references」相符。原「in this package name denotes…」过时表述已纠正。

## L-04 状态

- L-04 属白名单外活跃源码/文档的历史切片号等文字残留，本提交未越界修改；证据 README 新增「独立 L1 复核与低项处置」如实记录「约 118 行/73 文件，留待后续按白名单另卡清理」。
- 独立复扫（`git grep -nE '\bV8-[A-Za-z0-9]|V8 support'`，排除 `note/ data/ archive/ opt/ third_party/ thirdparty/ logs/ *.log`）实测 **120 行 / 73 文件**；文件数与记录一致，行数为近似值（约 118）偏差 2 行，属如实范围描述，不构成虚报。
- 不阻断：该残留全部在任务卡白名单之外，红线禁止本卡修改；证据 README 已明示另卡处理。

## 发现

### [blocker]

无。

### [medium]

无。

### [low]

- [low] **L2-01（白名单内同类措辞残留）**：`subprojects/simulation/ws/src/gazebo_sim/README.md:48` 仍写「按[场景说明](scenarios/two_floor_nav/README.md)登记窗口并通过**原v8预检**」。该文件在任务卡白名单内，措辞性质与首轮 L-02 列举的对照性文字相同，本轮订正未覆盖此行；同类措辞亦见于白名单外的 `docker/README.md:142`（不归本卡）。属纯文档措辞，不影响配置/运行/测试，不阻断。

### [info]

- [info] **I-01（L-04 计数口径为近似）**：证据 README 记「约 118 行/73 文件」，独立复扫为 120 行/73 文件（同一口径下文件数吻合、行数差 2）；「约」字表述可接受，无虚报。
- [info] **I-02（nav_bt README L-03 措辞略宽）**：`:11` 的 `lite3 appears only in historical package references` 指包名语境成立（`package.xml:3` 为 `nav_bt`），但 `package.xml:5` 描述仍含 `ROS1 Lite3 testbed`、README `:16` 也如实说明现有 `stop_topic` 有 Lite3 特定默认绑定；`lite3` 作为硬件/测试台描述词仍存在，属可读性层面，不影响 L-03 闭合。
- [info] **I-03（首轮报告归档形式）**：`L1_独立复核报告.md` 在 `f20fef6db` 树中不存在，系在 `848526d8` 首次以新增文件入仓（97 行，blob `384c40d1dbe9dfa53c3189fe5561a11c041f7369`，与工作区文件 `git hash-object` 一致）；入仓后无后续修改提交（HEAD 即被审提交且工作区洁净），内容与首轮事实核对一致（被审 SHA `f20fef6d…`、基线 `bfa3e34a…`、26 files +142/−82、`f20fef6db` 时 README 8093 B 均实测吻合），未见篡改。

## 验证读数

以下为本次只读复核实际执行的命令与读数（写入本报告前 `git status --short` 为 0 行；未联网、未启动长期进程）：

1. 提交面与白名单
   - `git rev-list --parents -n 1 848526d84debbe9df2a65ddd23314c4ce7bc5025` → `848526d8… f20fef6d…`（父为首轮提交）；`git log --oneline bfa3e34a..HEAD` 仅 `848526d8`、`f20fef6d` 两提交。
   - `git diff --name-status f20fef6d..848526d8` → 5 M + 1 A：`navigation/platform/nav_bt/README.md`(M)、`navigation/platform/nav_platform/framework/README.md`(M)、`note/进度/00_专题/00_v9.1_ACTIVE_LEGACY_TOKEN_CLEANUP_2026-12-20/README.md`(M)、`note/进度/00_专题/00_v9.1_ACTIVE_LEGACY_TOKEN_CLEANUP_2026-12-20/L1_独立复核报告.md`(A)、`subprojects/simulation/ws/src/gazebo_sim/README.md`(M)、`subprojects/simulation/ws/src/gazebo_sim/launch/m2_mapping.launch`(M)。6 个路径逐一命中 `.ai/tasks/T-20261220-06.md` 作用域白名单（`note/进度/00_专题` 覆盖两个 note 文件）。
   - `git diff --numstat f20fef6d..848526d8` → nav_bt README 3/3、framework README 2/2、报告 97/0、证据 README 6/0、gazebo_sim README 2/2、launch 1/1（合计 +111/−8）。
   - 变更性质：5 个 `.md` + 1 个 `.launch`；`m2_mapping.launch` 唯一变更行在 XML 注释块内，`python3 -B` `ElementTree.parse` → `XML_OK`；无 `.py`/C++/CMake/配置值改动，无行为逻辑变化。
   - `git show --name-only --format= 848526d8 | grep -c '^\.ai/'` → 0（未提交 `.ai` 生成文件）。

2. 证据 README 一致性与首轮报告完整性
   - 证据 README 新增段落（第 45–49 行）：首轮 PASS 计数、L-01/L-02/L-03「仅文档/注释，不改逻辑与配置」、L-04「约 118 行/73 文件」留待另卡——经 diff 与实测核对，陈述与实际一致，无虚报。
   - `git cat-file -s f20fef6db:note/…/README.md` → 8093（与首轮报告记载一致）；旧文件内容未被回改，仅追加 6 行。
   - `git log --all -- 'note/进度/00_专题/00_v9.1_ACTIVE_LEGACY_TOKEN_CLEANUP_2026-12-20/L1_独立复核报告.md'` → 仅 `848526d8` 一次新增；`git hash-object` 工作区文件 = `git rev-parse 848526d8:<path>` = `384c40d1dbe9dfa53c3189fe5561a11c041f7369`。

3. 门禁与状态复跑（只读，`PYTHONDONTWRITEBYTECODE=1`）
   - `PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/dev/dev.py docs --check` → `[v7] 现场未跟踪文件 27 个，仅为本机读数`；`[check] 应有页 43｜缺失/过期 0｜多余 0｜断链 0`；`[check] 一致`；rc=0。
   - `git diff --check` → rc=0；`git status --short` → 0 行（洁净）。
   - 定向 grep：上述 4 个订正文件中 `V8_HOT_SWAP|real_robot/lite3|V8-X1|V8-X2|v8 的 loc` 零命中（rc=1）；`m2_mapping.launch` 的 `v8`（忽略大小写）零命中；`framework/README.md:73,75` 与 `robot_real_3d.app.yaml`/`robot_real_3d_far.app.yaml`/`graph_3d_robot_bt.yaml` 配置逐字核对一致；`nav_bt/package.xml:3` 包名 `nav_bt` 一致。
   - L-04 复扫见上节（120 行/73 文件，白名单外，已如实记录）。

4. 未复跑项
   - 本轮提交无代码/构建/测试夹具变更，未重跑首轮已执行的 C++/Python 测试集；未运行真机/ARM/容器/Gazebo 运行面；未联网 push/fetch。

## 边界确认

- 白名单与越界：6 个变更文件全部在白名单内；无白名单外文件、无删除、无模式变更；`note/` 下仅证据 README 与新增首轮复核报告（均为 Markdown，无可执行代码）；未修改历史 `note/data/archive` 旧证据、未触碰 `/home/ysc`。
- 未 push：`git rev-parse origin/main` = `fd104a07e54861b64bb6796550530a2906b74205`；`git status -sb` 显示 `main...origin/main [领先 5]`；`git branch -r --contains 848526d84debbe9df2a65ddd23314c4ce7bc5025` 为空；`git merge-base --is-ancestor HEAD origin/main` rc=1；仅本地 commit。
- 真机/ARM：**NOT_RUN**。证据 README 边界段仍明示「未进真机、未跑 ARM，真机/ARM NOT_RUN；未启动 Gazebo 运行」，本提交无真机/ARM 相关参数或配置改动，本次复核亦未接触任何真机/ARM/容器环境。
- 只读约束：复核全程除本报告文件外未修改仓库任何文件、未 commit/push、未启动长期进程。
