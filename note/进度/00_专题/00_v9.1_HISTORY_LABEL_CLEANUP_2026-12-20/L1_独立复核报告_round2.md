# T-20261220-08 独立 L1 复核报告（round 2）

- 被审提交：`d684689396ab2492b322625a76b45cf7e3db2db7`
- 首轮被审提交（父提交）：`58e09b4b8131f65855038b97f8ae4fb30d6208b7`
- 基线（首轮父提交）：`b708e049e7c41953c5fb33e28ebcad282f724324`
- 复核时间：2026-12-20
- 复核方式：独立只读复核（新一轮独立上下文，未沿用施工方结论自证；所有读数均现场复跑）

## 结论

**PASS**（blocker 0 / medium 0 / low 1 / info 2）。被审提交 `d684689396ab2492b322625a76b45cf7e3db2db7` 仅 4 个路径（3 M + 1 A：`GAIT_PARAM_CONTRACT.md`、`scenarios.py`、证据 `README.md`、归档的 `L1_独立复核报告.md`），全部命中任务卡 `T-20261220-08` 作用域白名单，无越界、无删除、无模式变更、无 `.ai` 入库；首轮 low L-01 已闭合（`GAIT_PARAM_CONTRACT.md:118` 改为不带引号的同义禁令表述，全仓同口径 `V8-`/`V8 support` 扫描仍为 0）；首轮 info I-02（证据 README 计数改 77 文件口径）与 I-06（`scenarios.py` SC04 `note` 去除孤立 `（B2）`）均已闭合且与提交事实/复跑读数一致；首轮报告归档内容与首轮事实一致、与 HEAD blob 哈希一致、未被回改；首轮 77 文件清理仍完整、基线→HEAD 扫描仍为 120→0、`compile_notes.py --check`/`docs --check`/`git diff --check` 均 rc=0、20 个定向测试文件 254 项独立复跑全过（含改动的 `test_scenarios` 7 项）；只 commit 未 push，真机/ARM NOT_RUN，未启动 Gazebo/容器，`note/` 无代码脚本，历史面未改。本轮新发现 1 条不阻断 low（归档报告内嵌相对链接导致 `lint` 断链由 1 增为 2）与 2 条 info。

## 提交面与白名单

- `git rev-list --parents -n 1 d6846893` → `d684689396ab2492b322625a76b45cf7e3db2db7 58e09b4b8131f65855038b97f8ae4fb30d6208b7`（单父提交，无合并）。
- `git diff --name-status 58e09b4b..d6846893` → 仅 4 路径：`M` 3 个（`navigation/platform/nav_platform/configs/robot/GAIT_PARAM_CONTRACT.md`、`navigation/platform/nav_platform/scenarios/scenarios.py`、`note/进度/00_专题/00_v9.1_HISTORY_LABEL_CLEANUP_2026-12-20/README.md`）+ `A` 1 个（`note/进度/00_专题/00_v9.1_HISTORY_LABEL_CLEANUP_2026-12-20/L1_独立复核报告.md`）；`git show --shortstat 58e09b4b..d6846893` 合计 4 文件，+115/−3（逐文件 numstat：GAIT +1/−1、scenarios +1/−1、L1 报告 +105/−0、README +8/−1）。
- `git diff --raw 58e09b4b..d6846893`：三个 `M` 均 `100644 → 100644`（`be499ce6→cbd8dab2`、`0e5ba06f→759f5024`、`70aa7736→93851e10`），一个 `A` `00000000→e811427c`（`100644`）；`git diff --summary` 仅 `create mode 100644`，无删除、无重命名、无 100755/权限位变更。
- 白名单核对：GAIT/scenarios 位于 `navigation/platform/nav_platform`（目录前缀命中）；README/报告位于 `note/进度/00_专题`（目录前缀命中）；越界 **0**。`git show --name-only --format= d6846893 | grep -c '^\.ai/'` → **0**。

## L-01 闭合核对（Runbook §8 引文）

- 现文 `navigation/platform/nav_platform/configs/robot/GAIT_PARAM_CONTRACT.md:118`：「在册禁止事项见 `Runbook §8`（仿真步态的 PASS 不得作为真机可用性证据），以及 `web/index.html` 03 页 B 区「不得由 SLAM 读数推出导航或四足物理能力」。」——已由引号直引改为括号内同义禁令表述（+1/−1 单行 diff），不再引用/照抄 Runbook 含 `V8-X1` 的原文。
- 语义核对：`note/10_真机上机Runbook.md:267` 原文为「把 V8-X1 仿真步态的 PASS 当真机可用性证据」属禁止事项；新表述「仿真步态的 PASS 不得作为真机可用性证据」语义等值、约束对象一致；与同目录 `GAIT_RUNTIME_WIRING.md:64`（「仿真 PASS 不得当真机证据（Runbook §8）」）及 `gait_param_contract.yaml.template:168`（「不得把仿真步态 PASS 当真机可用性证据（Runbook §8）」）的同义写法一致。
- 同口径扫描（`git grep -nE '\bV8-[A-Za-z0-9]|V8 support'`，排除 `note/** data/** archive/** opt/** third_party/** thirdparty/** logs/** *.log`）：
  - 工作区：0 命中（rc=1）；`d6846893`：0 命中（rc=1）；`58e09b4b`：0 命中（rc=1）；基线 `b708e049`：120 行 / 73 文件（阳性对照）。
  - `GAIT_PARAM_CONTRACT.md` 单文件 `git grep -nE 'V8-|V8 support|v8'` → 零命中（rc=1），无新增命中。
- L-01 闭合：**是**。

## I-02 / I-06 闭合核对

- I-02（证据 README 计数）：`README.md:12` 现文「提交 `58e09b4b` 含 77 个已跟踪文件（76 M + 1 A，+163/−125）：73 个 L-04 文件 + `gazebo_sim/README.md` + 2 个编译索引页 + 本 README（38 行）。」独立核对：
  - `git show --shortstat 58e09b4b` → `77 files changed, 163 insertions(+), 125 deletions(-)`；
  - `git diff --name-status b708e049..58e09b4b` → 76 `M` + 1 `A`；
  - `git show 58e09b4b:<README> | wc -l` → 38 行；
  - 基线命中 73 文件全部在被审提交修改集内（差集 0）；修改但非基线命中恰为 4 个：`gazebo_sim/README.md`、`note/编译/索引.md`、`note/编译/工作包/未分类.md`、新增 `README.md`，73+1+2+1=77，计数口径自洽。
  - I-02 闭合：**是**。
- I-06（`scenarios.py` SC04 `note`）：现文 `scenarios.py:119` 为 `'note': 'mode3 抽稀吞段对照归运行面；设计层验证台阶边可达'`；`git grep -n '（B2）\|(B2)\|B2' -- scenarios.py` → 零命中（rc=1）；全 `nav_platform` 检索 `抽稀吞段` 仅此 1 处；无测试/脚本断言该 `note` 文案。
- 语法/测试：`compile(scenarios.py)` 通过（rc=0）；按任务卡给定环境独立运行 `ROS1_SLAM_ROOT=$PWD NAV_ASSET_ROOT=$PWD PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest navigation/platform/nav_platform/scenarios/test_scenarios.py -v` → `Ran 7 tests ... OK`（rc=0）。
- I-06 闭合：**是**。
- README 新增「## 独立 L1 复核与低项处置」段对 I-01/I-03/I-04/I-05 的保留说明与首轮报告一致（白名单外登记、生成器零幻觉边界、默认输出文案、作用域保留），表述准确。

## 首轮报告归档完整性

- `note/进度/00_专题/00_v9.1_HISTORY_LABEL_CLEANUP_2026-12-20/L1_独立复核报告.md` 在 `58e09b4b` 不存在（`git cat-file -e` rc=128），在 `d6846893` 以 `A` 新增（105 行）。
- 哈希一致：工作区 `git hash-object` 与 `git rev-parse d6846893:<path>` 同为 `e811427c156eb86449ff7b1c683f2519b5874434`；工作区与 `git show d6846893:<path>` 的 sha256 同为 `e126749b192ee82b986fc85118db5f638c98b3c7b8af3f27247784ac3d43754a` → 归档后未被回改。
- 内容与首轮事实逐项交叉核对（独立复跑）：
  - 头部 SHA：被审 `58e09b4b8131f65855038b97f8ae4fb30d6208b7`、基线 `b708e049e7c41953c5fb33e28ebcad282f724324` 正确；结论 PASS（blocker 0/medium 0/low 1/info 6）。
  - 文件面：77 文件（76 M + 1 A，+163/−125）、51 `.py`/17 `.json`/8 `.md`/1 `.html`、新增 README 38 行，均与 `git diff b708e049..58e09b4b` 实测一致；非命中而修改 3 个 + 新增 README 一致；基线命中 73 文件差集 0 一致。
  - 扫描：基线 120 行/73 文件、`58e09b4b` 0 命中，一致。
  - 测试：20 个定向测试文件独立复跑全部 rc=0 / OK，逐文件计数与报告第 69–70 行完全吻合，合计 **254 tests**（support_map 12、elevation 5、support_planner 12、ros_node 6、map_service 11、step_criteria 6、contracts 10、registry 21、delivery 5、orchestrator 15、scenarios 7、composer 22、declarations 4、io_match 6、calibration 63、regression 9、a5_v8x1_bridge 8、enforcement 14、tracking 7、trajectory_checker 11）。
  - 门禁读数：`compile_notes.py --check` 43 页/断链 0/一致 rc=0、`docs --check` 一致 rc=0、`git diff --check` rc=0，与报告一致。
  - lint 快照：报告称「rc=5、仅 1 条断链（ACTIVE_LEGACY round2 报告 → scenarios/two_floor_nav/README.md，基线既有）」，经核该文件在 `b708e049` 已存在且第 49 行同位链接（`git log` 仅 `b708e049` 一次归档），`58e09b4b` 时点成立；报告第 75 行亦已预告本报告写入后 lint 读数可能变化（见本轮 low）。

## 首轮整体结论复核

- `git diff --name-status 58e09b4b..d6846893` 仅上述 4 文件，原 77 文件清理集未回退、未扩大；基线 `b708e049` → HEAD `d6846893` 同口径扫描仍为 120 行/73 文件 → 0 行/0 文件。
- L2-01：`git grep -n '原v8预检\|原 v8 预检' d6846893 -- subprojects/simulation/ws/src/gazebo_sim/README.md` → 零命中（rc=1）；`:48` 现文仍为「…按[场景说明](scenarios/two_floor_nav/README.md)登记窗口并通过**窗口预检**…」。
- 门禁复跑：`python3 -B scripts/ops/compile_notes.py --check` → `[check] 应有页 43｜缺失/过期 0｜多余 0｜断链 0`、`[check] 一致`，rc=0；`python3 -B scripts/dev/dev.py docs --check` → 同读数，rc=0；`git diff --check`（工作区）rc=0，`git diff --check 58e09b4b..d6846893` rc=0。
- 测试：20 个定向测试文件独立进程复跑共 254 项全过（含本次改动的 `test_scenarios` 7 项）；`lint` rc=5、断链 2（既有 1 + 归档报告新增 1，见 low）。

## 发现

### [blocker]

无。

### [medium]

无。

### [low]

- [low] **L-01（二轮，归档报告引入 1 条新 lint 断链）**：`note/进度/00_专题/00_v9.1_HISTORY_LABEL_CLEANUP_2026-12-20/L1_独立复核报告.md:23` 内嵌了从 `gazebo_sim/README.md:48` 原样抄录的 Markdown 相对链接 `[场景说明](scenarios/two_floor_nav/README.md)`，从报告所在目录解析为不存在的 `note/进度/00_专题/00_v9.1_HISTORY_LABEL_CLEANUP_2026-12-20/scenarios/two_floor_nav/README.md`。`python3 -B scripts/dev/dev.py lint` 现报断链 2：既有 1 条（`00_v9.1_ACTIVE_LEGACY_TOKEN_CLEANUP_2026-12-20/L1_独立复核报告_round2.md:49`，基线 `b708e049` 既有）+ 本次归档新增 1 条（即本文件第 23 行）；`README.md:32` 的 lint 读数（断链 1）相应滞后。首轮报告第 75 行已预告「本复核报告写入后 lint 未来对本目录的读数可能因本报告新链接而变」。`lint` 不在任务卡验收判据内且 rc 前后同为 5，属纯文档链接，不影响配置/运行/测试/门禁，不阻断。后续如需清掉可将该内嵌链接改为反引号代码文本（不回改报告陈述事实即可），或随 `README.md` 验证读数一并更新，留待另卡/收尾决定。

### [info]

- [info] **I-01（二轮，README 验证读数 lint 计数滞后）**：`README.md:32` 仍记「`lint` rc=5：断链 1」，在 HEAD `d6846893` 复跑为 rc=5、断链 2（新增项即 low L-01）。该行记录的是 `58e09b4b` 时点读数，属追加归档后的正常滞后，无虚报；建议（可选）在 README 复核段补一句 HEAD 复跑读数。
- [info] **I-02（二轮，README「38 行」为快照口径）**：`README.md:12` 的「本 README（38 行）」经核对为 `58e09b4b` 快照真实行数（`git show 58e09b4b:…/README.md | wc -l` = 38）；`d6846893` 追加「## 独立 L1 复核与低项处置」后当前文件为 45 行。该句主语已明确限定为「提交 `58e09b4b` 含…」，上下文不构成错报，仅提示勿与当前行数混淆。

## 边界确认

- 白名单与越界：本轮 4 个变更路径全部命中作用域白名单，无白名单外文件、无删除、无模式变更；`.ai` 未入库；`git diff --name-status 58e09b4b..d6846893 -- note/` 仅 2 个 Markdown（报告 A + README M），`note/` 无可执行代码/脚本副本；`git diff --name-status 58e09b4b..d6846893 -- note/进度/v8 note/进度/v7 data archive` 为空，历史面未改；未触碰 `/home/ysc`。
- 只 commit 不 push：`git rev-parse HEAD` = `d684689396ab2492b322625a76b45cf7e3db2db7`；`git rev-parse origin/main` = `fd104a07e54861b64bb6796550530a2906b74205`；`git status -sb` → `main...origin/main [领先 8]`（`git rev-list --count origin/main..HEAD` = 8，较首轮 7 仅增本提交）；`git branch -r --contains d6846893` 输出为空（0 个远程分支包含）；`git merge-base --is-ancestor d6846893 origin/main` rc=1；仅本地 commit。
- 真机/ARM：**NOT_RUN**。本提交无真机/ARM 配置或参数值改动（GAIT 契约仅注释行文字，`scenarios.py` 仅场景说明字符串）；复核全程未接触真机/ARM/容器/Gazebo 运行面。
- 只读约束：复核全程除写入本报告（`note/进度/00_专题/00_v9.1_HISTORY_LABEL_CLEANUP_2026-12-20/L1_独立复核报告_round2.md`，未跟踪、未 `git add`）外未修改仓库任何文件，未 `git add`/`commit`/`push`，未启动长期进程或容器；写入前 `git status --porcelain` 为 0 行（洁净，含测试复跑后仍洁净），全部 Python 复跑均带 `PYTHONDONTWRITEBYTECODE=1` 与 `-B`，未产生字节码残留。
