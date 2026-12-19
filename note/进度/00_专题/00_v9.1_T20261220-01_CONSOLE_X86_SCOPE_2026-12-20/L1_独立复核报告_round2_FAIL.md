# L1 独立复核报告 · round2 · T-20261220-01

被审提交：`51bac3df4ea400607a56324ada9bc010b78a3d49`（HEAD，`fix(T-20261220-01): 修复首轮 L1 中风险项`；基线 `a57000cd3f1c96b79b9ac385ac41f6f5ed32ae70`）。复核者：独立只读复核（L1 round2），未参与施工；本次未修改源码/配置/测试/既有文档，未 commit/push，仅新增本报告。**总体结论：FAIL（0 blocker / 2 medium / 5 low）**。首轮 3 个 medium 中，(b) stale 存活负控与 (c) test_yard 体素文档已修到位；(a) 地图卡只读仅完成“画布点击提示”，控件实际未被隐藏且多处文案仍宣称手动目标可用，构成遗留 medium。

## 1. 提交与差异核对

- `git show --stat --oneline 51bac3df`：10 files changed, 195 insertions(+), 22 deletions(-)；`git diff --check a57000cd 51bac3df` 干净。
- 修复提交范围：`agent.py`、`test_deploy_guard.py`、`test_sim_tools.py`、`ui/console.html`、`ui/assets/console/console.js`、`console/README.md`、证据目录 `README.md`/`verification.txt`/`ui_browser.txt`，并归档 `L1_独立复核报告_round1.md`。未见越界文件。
- 与上轮整体范围核对：`git diff --name-status d59ee123 51bac3df` 共 39 文件，全部落在 Console 作用域（`subprojects/console/console/**`）、`docker/foxglove/README.md`、`note/04_配置改动diff.md`、`note/索引/04_配置改动diff_主题速查.md`、`note/编译/索引.md`、`scripts/ops/compile_notes.py` 与本任务证据目录；未触及导航源码、阈值/判据配置、第三方包。
- 旧账本/旧证据：`note/04_配置改动diff.md` 仅末尾追加 6 行（L10346 起），旧条目 0 删除/0 修改；索引计数 590→591 三处一致；旧任务证据目录无改动；本任务 4 组运行时 state/log/result 文件在修复提交中未改（当前仍与运行目录逐字节/哈希一致）。
- 分支/远端：`git status -sb` → `## main...origin/main [领先 12]`，未 push；工作树复核前干净。

PASS。

## 2. 首轮 3 个 medium 修复核对

### (a) 地图卡只读 — **未完全修复（M1/M2）**

已落实部分：
- `console.html:59` 标题与 `:70-71` 的「执行边界」已改为只读预览、手动目标与发送停用、任务走①/②。
- `console.js:2941-2945` 画布点击不再调用 `setStart/addGoal`，仅 `log('地图卡为只读预览，手动目标已停用；请在「① 固定测试任务」或「② 自由场景测试」下发', 'err')`。
- `console.js:1296-1308` 仍为 `goalOwner()` 返回 `null`、`publishGoal()` 返回 false，因此即使触发按钮也不会真正下发目标 API。

未达成部分（见 Medium M1/M2）：
- `console.html:62-65,78,88` 使用了 `hidden` 属性，但 `console.css:41/42/49` 的 `.toolbar{display:flex}`、`.toolbar label{display:inline-flex}`、`.buttons{display:flex}` 覆盖了 UA 的 `[hidden]{display:none}`；全 CSS 仅有 `.tab-panel[hidden]{display:none}`（`:130`），无通用 `[hidden]` 规则。
- 用本机 Headless Chrome 实测生产页 `http://127.0.0.1:8780/console.html#free`（`google-chrome --headless=new --remote-debugging-port=9334` + CDP `Runtime.evaluate`）：
  - `.buttons[hidden]`：`hidden=true`，但 `display=flex`、渲染尺寸 `703×83`；
  - 两个 `.toolbar[hidden]`：`display=flex`、`703×76`；
  - 4 个 `label[hidden]`：`display=flex`，宽 172~205、高 29~33；
  - `#send`：`display=block`、`78×38`、`disabled=false`；`mode-goal/mode-start/send-all/bt-send/bt-cancel/clear` 均可见且 `disabled=false`（默认地图 `two_floor_nav` 为支撑图，`updateTargetControls` 的 `readOnly=!current||isReferenceMap()` 对支撑图返回 false，故不置灰）。
- 文案仍多处宣称手动目标/点选可用（详见 M2），且 `console.js:1287` 目标表格空态仍显示「还没有目标；在地图上点击添加」。

结论：FAIL（medium M1/M2）。

### (b) `start_stack(..., allow_stale=True)` stale 存活探测 — **PASS（低项见 L1）**

- `agent.py:1169-1192`：`stale` 且 `allow_stale=True` 时先校验 `pid` 为纯数字（`:1173`），`docker exec ... bash -lc 'if kill -0 -- -<pid> ... echo alive; else echo dead; fi'`（`:1176-1179`），`alive` 为真时在 `:1182-1184` 直接返回 `stale pidfile (pid ...) 进程组仍存活；拒绝自动清理`，位于 `rm -f` pidfile（`:1186-1192`）与启动（`:1196+`）之前，满足“仍存活时不删 pidfile、不启动”。
- 真实 bash 语义核对：`bash -lc 'kill -0 -- -999999'` → rc=1（不存活）；`bash -lc 'kill -0 -- -1'` → rc=0（极特殊 pid=1 会判存活，倾向拒绝清理，安全侧）。进程组查询语法可用。
- 负控单测已补：`test_deploy_guard.py:77-93` `test_allow_stale_refuses_live_process_group`，patch `stack_state` 为 `('stale','4242',None)`，mock 对 `kill -0 -- -4242` 返回 `alive`，断言 `ok=False`、消息含「进程组仍存活」、无 `nohup` 调用；本次 `pytest` 通过（26 passed）。
- 低项：存活判断为 `stdout.strip() == 'alive'`，若探测 docker exec 非零/空输出会被当作 dead 继续尝试 `rm -f`（未要求显式 `dead`）；测试只断言无 `nohup`，未断言无 `rm -f`，也未补 dead 分支正控（见 L1）。

### (c) Console README 体素口径 — **PASS（低项见 L3）**

- `subprojects/console/console/README.md:123` 已改为「可观察/录包（雷达话题 `/livox/lidar`）；不支持服务端体素」。
- 实现核对：`sim_tools.py:19-27` `stairstudy` `supports_bag=True, supports_voxel=False`；生产 `GET /api/tasks/catalog` 中 `sim_world_test_yard` 参数仅 `['duration_s','record_bag']`、tool=`stairstudy`；`sim_tools.validate_tool_request` 拒绝 `stairstudy` + `voxel_stream`（`test_sim_tools.py` 已覆盖）。与前轮 M3 的体素矛盾已消除。
- 残留低项：`README.md:201` 仍写「控制台只启停白名单 demo 栈」；`:150` 仍写「（支撑图可点选目标）」（见 L3/M2）。

## 3. 前轮整体交付范围复核

- 公开 UI/API 移除：`/api/health` → `{"ok": true, "sim_tools": 7}`（HTTP 200）；`GET /api/stacks`、`GET /api/stacks/sim_m1/log`、`POST /api/stacks/sim_m1/start` 均 HTTP 404；Console 页签 6 个、无 `stacks`/`scan_real`（`test_console_ui_features.py`、`test_mission_events.js` 通过）。
- 7 内部配置与 world_registry：`stacks.json` 7 项、容器均 `ros1-slam-sim-viz`、`ALLOWED_CONTAINERS` 收窄；`check_console.sh` 中 `world registry` PASS。
- 固定三观察任务 + 自由工具：生产 `GET /api/tasks/catalog` 的 `fixed` 为 11 项，含 `sim_world_test_yard`/`sim_world_nist_s020x170`/`loc_sim_hdl`；`free.tools=[('mapping_save', supports_bag=True, supports_voxel=True)]`。`sim_world_test_yard` 参数为 `['duration_s','record_bag']`。
- 安装代际 setup 前缀/报告/证据：`simulation_setup_prefix()` 仍在（`agent.py:999` 附近），修复提交未改动；4 组运行时证据与产物保持有效。
- 运行服务：生产 agent 进程 PID `1176759`，启动时间 `Sun Dec 20 03:44:21 2026`，晚于 `agent.py`/`console.html`/`console.js` 修改时间 `03:43:38`，当前实测对应修复后代码。
- 未改阈值/判据；未发现旧证据/旧账本旧条目被回改；真机/ARM 仍为 NOT_RUN；只 commit 未 push。

PASS（除上述 M1/M2 外）。

## 4. 测试、门禁与证据复跑读数

| 检查项 | 命令/方法 | 本次读数 | 证据文件对照 |
| --- | --- | --- | --- |
| Console unittest 75 | `cd subprojects/console/console && python3 -m unittest test_bt_tree test_capability test_capability_runner test_route_planner test_console_features_api test_console_ui_features test_scenarios_api test_r5_api test_tasks_api test_console_tasks_api test_sim_tools test_voxel_stream` | `Ran 75 tests in 6.254s`，`OK` | `verification.txt`：`Ran 75 tests in 6.287s`，`OK` |
| pytest 契约/地图/部署守卫 | `PYTHONPATH=subprojects/console/console python3 -m pytest subprojects/console/console/test_agent_contract.py subprojects/console/console/test_maps_guard.py subprojects/console/console/test_deploy_guard.py -q` | `26 passed in 2.85s` | `verification.txt`：`26 passed in 2.87s`；注意证据 `README.md:22` 仍写 `25 passed`（见 L2） |
| pytest ops | `PYTHONPATH=subprojects/console/console/ops python3 -m pytest subprojects/console/console/ops -q` | `7 passed in 0.24s` | `verification.txt`：`7 passed in 0.30s` |
| 事件测试 | `node subprojects/console/console/test_mission_events.js` | `ALL PASS (0 failures)`，rc=0 | 一致 |
| JS 语法 | `node --check subprojects/console/console/ui/assets/console/console.js` | OK | 一致 |
| 门禁 | `bash subprojects/console/console/check_console.sh` | 全部 PASS（含 world registry、json schema、BT config、web 3d_runs、agent API），`ALL PASS`，rc=0 | 一致 |
| 文档门禁 | `python3 scripts/ops/compile_notes.py --check` | `应有页 43｜缺失/过期 0｜多余 0｜断链 0`、`一致`，rc=0（附带 `[v7] 现场未跟踪文件 27 个` 本机提示） | 一致 |
| 生产 API | curl `127.0.0.1:8780` | `/api/health` 200 `sim_tools=7`；`/api/stacks*` 404；`/api/tasks/catalog` fixed 11 + free tool mapping_save | 一致 |

证据目录一致性（`note/进度/00_专题/00_v9.1_T20261220-01_CONSOLE_X86_SCOPE_2026-12-20/`）：
- 4 组 `*_state.json`/`*.log` 与 `data/console/scenario_runs/<run>.json|log` 逐字节 `cmp` → 全部 SAME；4 份 `*_result.json` 与 `data/console/scenario_runs/<run>/result.json` sha256 两两一致。
- 证据 README 已补充首轮 3 个中间失败 run 的排障披露（前轮 L2 已闭合）。
- `ui_browser.txt:13-14` 新增「After L1 medium fixes... sendVisible=false」：该读数与本次 Headless Chrome 实测（控件计算样式可见、矩形非零）矛盾，更可能是读取 `hidden` 属性而非可见性/计算样式；不能作为“控件已隐藏”的有效证据（并入 M1/L4）。

## 5. 问题列表

### Blocker

- 无。

### Medium

- **M1 · 地图卡目标/发送控件实际未隐藏，仍可见且默认支撑图下可点击**（`ui/console.html:62-65,78,88`、`ui/assets/console/console.css:41,42,49,130`、`ui/assets/console/console.js:1461-1467,2943-2945`）
  - 现象：`hidden` 属性被 `.toolbar{display:flex}`、`.toolbar label{display:inline-flex}`、`.buttons{display:flex}` 覆盖（无通用 `[hidden]` 规则）。Headless Chrome 实测生产页：`.buttons[hidden]` 仍 `display:flex`、`703×83`；2 个隐藏 toolbar `703×76`；4 个隐藏 label 宽 172~205；`#send` 等按钮 `disabled=false`、高 38px。画布点击虽已改为只读提示、`publishGoal` 因 `goalOwner()=null` 不会真正发目标，但控件呈现与「只读预览」承诺冲突，且支撑图下 `updateTargetControls` 不置灰；`mode-goal`/`mode-start` 仍会切换高亮但无效果。
  - 证据：`ui_browser.txt:14` 的 `sendVisible=false` 与实测计算样式/渲染尺寸不符；未新增自动化测试断言隐藏/禁用（`test_console_ui_features.py` 无相关断言）。
  - 建议：显式 `[hidden]{display:none!important}` 或给隐藏容器加 `display:none` 类/直接移除这些控件；同步 `updateTargetControls` 对全图只读；补静态测试（解析 HTML 与 CSS 规则或断言无相关控件）并重录浏览器可见性证据（记录 computedStyle/rect）。

- **M2 · 只读文案未收口，仍多处宣称支撑图可点选目标/本页只发布目标**（`ui/console.html:67,103,104,434,440`、`ui/assets/console/console.js:295,1241,1258,1287`、`subprojects/console/console/README.md:150`）
  - 现象：页面主提示 `:67` 仍写「支撑图（two_floor_nav、nist_stairs）可点选目标」，`:68` 仍按“仅参考预览禁用”表述；`:103`「支撑图可作目标底图」；`:104`「本页只发布目标/起点…目标统一发 /nav/bt/goal」；指南 `:434`「支撑图…可点目标」、`:440`「支撑图用于点选目标」；空目标表 `console.js:1287` 显示「还没有目标；在地图上点击添加」；`addGoal/setStart` 仍提示「请选支撑图」；`console.js:295` 标签「支撑图（可作目标底图）」；README `:150`「（支撑图可点选目标）」。与 `console.html:59/70` 新标题/边界及 README `:137` 自相矛盾，不满足「文案不再宣称手动目标可用」。
  - 建议：统一改为只读预览口径（支撑图仅作预览/参考，手动目标与发送已停用），同步删除或改写上述各句与空态提示，并补文案断言测试。

### Low

- **L1 · stale 探测“仅 dead 才清理”可再收紧，测试断言可加强**（`agent.py:1176-1192`、`test_deploy_guard.py:77-93`）
  - `alive = stdout.strip() == 'alive'` 使探测异常（docker exec rc≠0/空 stdout）落入 dead 分支并尝试 `rm -f`；建议要求显式 `dead` 且探测 rc==0 才清理。新增负控测试只断言无 `nohup`，建议同时断言未调用 `rm -f` pidfile，并补 stale dead 正常清理路径。
- **L2 · 证据 README 读数与复跑不一致 / 修复结论略超前**（证据 `README.md:22`、`:31`、`verification.txt:10`）
  - `README.md:22` 仍写 `pytest 契约/地图/部署守卫 25 passed`，而 `verification.txt` 与本次复跑均为 `26 passed`（新增 stale 负控测试后未同步该行）；`:31` 写「3 个 medium 已修复」，但 M1/M2 尚未闭合。`note/04` 旧条目保留 25 属 append-only 历史，无需改，但证据 README 应纠正。
- **L3 · README 旧口径残留**（`subprojects/console/console/README.md:201`，并见 `:150`）
  - 文末仍写「控制台只启停白名单 demo 栈」；`:150` 仍写支撑图可点选目标。前轮 M3 建议只改了表格行，文末与视图口径未同步。
- **L4 · `ui_browser.txt` 的证据口径需修正**（`ui_browser.txt:13-14`）
  - `sendVisible=false` 未说明测量方式且与 Headless Chrome 实际渲染（可见、非零矩形、按钮未禁用）相反；建议记录 `getComputedStyle().display`/`getBoundingClientRect()` 或截图核对，避免以 `hidden` 属性误判隐藏生效。
- **L5 · 测试覆盖仍有限（承接前轮 L3/L4）**
  - 已补：同 payload 幂等重复 200 duplicate 同 run_id（`test_sim_tools.py:138-147`）通过；stale alive 负控通过。仍缺：同 key 异 payload 409、活跃工具/场景互斥 409、stale dead 清理、只读 UI 控件/文案静态断言。前轮 L4（运行中工具任务无取消入口/SIGTERM 遗留清理）仍未处理，属既有模式遗留低风险。

## 6. 复核结论

- 被审提交 `51bac3df4ea400607a56324ada9bc010b78a3d49` 边界合规：只 commit 不 push、未改阈值/判据、旧证据与旧账本旧条目未回改、真机/ARM NOT_RUN；首轮 (b) stale 存活拒绝清理与 (c) README 体素口径修复到位，新增幂等重复与 stale alive 负控测试真实通过；75 单测、pytest 26+7、node 事件、check_console、文档门禁与生产 API 读数均可复现，证据文件与运行目录逐字节/哈希一致。
- 但 (a) 地图卡只读修复只完成画布点击提示：控件因 CSS `display` 覆盖 `hidden` 而仍可见/可点，且 HTML/JS/README 多处文案仍宣称支撑图可点选目标或本页只发布目标，`ui_browser.txt` 的 `sendVisible=false` 与实测不符，属于遗留 medium 风险。
- 判定：**FAIL**（0 blocker / 2 medium / 5 low）。建议最小修复：对地图卡隐藏控件改用 `display:none!important` 或直接移除并同步只读文案与测试、修正证据 README 计数与浏览器核对记录、按 L1 收紧 stale 探测；其余低项可随后收口。
