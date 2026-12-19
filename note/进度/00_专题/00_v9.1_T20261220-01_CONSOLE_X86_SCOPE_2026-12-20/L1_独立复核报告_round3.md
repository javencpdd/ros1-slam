# L1 独立复核报告 · round3 · T-20261220-01

被审提交：`1b8c06ae91c040a228d90f129f8fda9148a91182`（HEAD，`fix(T-20261220-01): 地图只读隐藏规则与文案收口`；前置 `51bac3df4ea400607a56324ada9bc010b78a3d49` 与基线 `a57000cd3f1c96b79b9ac385ac41f6f5ed32ae70`）。复核者：独立只读复核（L1 round3），未参与施工；本次未修改源码/配置/测试/现有文档，未 commit/push，仅新增本报告。**总体结论：PASS（0 blocker / 0 medium / 4 low）**。round2 的 2 个 medium 均已闭合：全局 `[hidden]{display:none !important}` 已生效，Headless Chrome 实测地图目标/发送控件 computed style 为 `display:none`、矩形 `0×0`、不可聚焦；HTML/JS/README 已清除「可点选目标/本页只发布目标/在地图上点击添加」等表述，`ui_browser.txt` 读数与本次实测一致；前两轮修复（stale pid 存活拒绝、test_yard 体素口径、幂等/stale 负控）与整体边界仍成立，仅余若干文案/证据计数/测试加固低项。

## 1. 提交与差异边界核对

- `git show --stat --oneline 1b8c06ae`：8 files changed, 125 insertions(+), 11 deletions(-)；实际改动为 `console.css`(+1)、`console.js`(1 行文案)、`console.html`(3 处文案)、`test_console_ui_features.py`(+1 断言)、`console/README.md`(1 行口径)、证据 `README.md` 与 `ui_browser.txt`，以及归档 `L1_独立复核报告_round2_FAIL.md`。无越界文件。
- `git diff --name-status a57000cd 1b8c06ae`：共 13 文件，全部位于 `subprojects/console/console/**` 与本任务证据目录 `note/进度/00_专题/00_v9.1_T20261220-01_CONSOLE_X86_SCOPE_2026-12-20/`；未触及导航源码、世界/阈值/判据配置、第三方包、`note/04` 或其它旧任务证据目录。
- `git diff --check a57000cd 1b8c06ae` 干净；`git diff 51bac3df 1b8c06ae` 仅上述预期内容，CSS 变更仅新增第 7 行全局 `[hidden]{display:none !important}`。
- 分支/远端：`git status -sb` → `## main...origin/main [领先 13]`，HEAD=`1b8c06ae…`、`origin/main`=`65f94dde…`，未 push；复核前工作树干净（本报告写入前再次确认 `git status --short` 为空）。
- 旧证据/旧账本：本任务 4 组运行时 `*_state.json`/`*.log` 与 `data/console/scenario_runs/<run>.json|log` `cmp` 全部 SAME，4 份 `*_result.json` 与对应 `result.json` sha256 两两一致；旧任务证据目录与 `note/04` 旧条目 0 改动。真机/ARM 仍为 NOT_RUN；未改阈值/判据。
- 运行服务：生产 agent 进程 PID `1176759`（启动 `Sun Dec 20 03:44:21 2026`），`agent.py` mtime `03:43:38`（进程晚于代码，且本提交未改 `agent.py`）；静态 HTML/CSS/JS mtime `03:49:02–03`，服务按请求读取磁盘，浏览器实测已加载新 `[hidden]` 规则。

PASS。

## 2. round2 M1：CSS hidden 真实生效（computed style / 触达实测）

- 静态核对：`ui/assets/console/console.css:7` 新增全局 `[hidden]{display:none !important}`（全文件唯一 `!important` 规则）；原有 `.toolbar{display:flex}`(`:42`)、`.toolbar label{display:inline-flex}`(`:43`)、`.buttons{display:flex}`(`:50`) 均被其覆盖。`test_console_ui_features.py:112` 新增 `self.assertIn('[hidden]{display:none !important}', text)`，unittest 通过。
- 浏览器实测：`google-chrome --headless=new --remote-debugging-port=9335` + CDP `Runtime.evaluate`，访问生产页 `http://127.0.0.1:8780/console.html#free`（Chrome 158）：
  - 顶部页签 6 个（固定测试任务/自由场景测试/Gazebo 视图与遥控/MuJoCo ONNX/监控 指南/路网风险规划），`stackTab=false`；地图卡标题为「地图与参考预览 只读预览；手动目标/发送已停用，请用①固定测试任务或②自由场景测试」；`freeTool=true`（自由仿真工具任务卡存在）。
  - `#task-card [hidden]` 共 6 个节点：4 个 `label[hidden]`、`.buttons[hidden]`、guard `.toolbar[hidden]`，全部 `getComputedStyle().display = "none"`、`getBoundingClientRect()` 宽高 `0×0`、`offsetParent = null`。
  - 控件级：`#mode-goal/#mode-start/#send/#send-all/#bt-send/#bt-cancel/#clear/#overlay-toggle` 自身 `display=inline-block`，但因父 `.buttons` 为 `none`，矩形均 `0×0`、`offsetParent=null`；`#map-guard/#goal-timeout/#mission-continue/#surface/#goal-z/#goal-yaw` 均 `0×0`、`offsetParent=null`。`#task-card` 中实际渲染可见按钮仅 `view-3d-jump` 与 `map-refresh`；`#map-refresh` `display=block`、`94×38`、`offsetParent=BODY`、可聚焦，未受隐藏规则影响。
  - 键盘/点击触达：对隐藏控件逐个 `el.focus()` 后 `document.activeElement !== el`（均不可聚焦，Tab 不可达）；在 `.buttons` 原位置调用 `document.elementFromPoint` 命中 `HEADER`，无可点击层。
  - 画布点击：对 `#map-canvas` 中央派发 click 后日志新增「地图卡为只读预览，手动目标已停用；请在「① 固定测试任务」或「② 自由场景测试」下发」，目标表仍 0 行，空态文案为「地图卡只读；请在任务卡下发测试」。
  - 脚本触达：程序化 `click()` 隐藏的 `#mode-goal/#mode-start/#send/#send-all/#bt-send/#clear` 后仅追加日志「先在地图上加一个目标 / 没有目标 / 先在地图上选一个目标」，目标行仍 0、`.buttons` 仍 `display:none`；代码路径 `goalOwner()` 恒返回 `null`、`publishGoal()` 返回 `false`，不会下发目标 API。
- 证据一致性：`ui_browser.txt` 新记录（`.buttons` computed `display=none`、`#send` bounding width=0、guard toolbar `display=none`、空目标文案、标题、6 页签、`stackTab=false`、`freeTool=true`）与本次实测逐项一致，round2 L4 已闭合。

PASS。

## 3. round2 M2：只读文案收口

- 已清除（HTML/JS/README 检索与页面实测）：
  - `support_map` 可点选/设点表述：`console.html:67` 改为「支撑图与参考预览均不可点选/设点」；`:433` 改为「均为只读查看，手动目标/发送已停用」；原指南「支撑图用于点选目标」已删除。
  - 「本页只发布目标/起点」：`console.html:69` 改为「本页仅作只读地图/参考预览，手动目标与发送已停用」；`:103` 改为「地图卡为只读预览，不再发布目标/起点…测试目标由任务台内部流程下发，不由本卡手动发送」。
  - 「在地图上点击添加」：`console.js:1287` 空态改为「地图卡只读；请在任务卡下发测试」，页面渲染已实测为该文案。
  - `subprojects/console/console/README.md:150` 视图口径改为「支撑图与参考预览均不可点选目标」。
  - 对 `点选目标|点击添加|只发布目标|可点目标` 的全量 grep：仅剩 `console/README.md:150` 的否定表述「均不可点选目标」，无肯定性宣称。
- 残留低项（见 L1）：页面仍可见「支撑图可作目标底图」措辞（`console.html:102` 地图库提示、`console.js:295` map-meta 类型标签，浏览器实测 `#map-meta` 显示「类型 支撑图（可作目标底图）」）；`console.js:1241/1258/2948/1322` 的未用/兜底分支仍写「请选支撑图」等旧口径（`addGoal/setStart` 已无调用点，非 UI 可达）。

功能面口径已收口；文字残留记为 low。

## 4. 前两轮修复仍在 & 无新回归

- stale pid 存活拒绝清理：`agent.py:1162-1192` 保留 `allow_stale=True` 时 `pid` 纯数字校验、`docker exec … kill -0 -- -<pid>` 探测、`alive` 时在 `rm -f` pidfile 与启动之前返回「进程组仍存活；拒绝自动清理」，并捕获探测异常返回 `stale pidfile probe failed`；负控 `test_deploy_guard.py:77-93` `test_allow_stale_refuses_live_process_group` 仍在且本次 pytest 通过。
- test_yard 体素口径：`sim_tools.py:19-24` `stairstudy` `supports_bag=True, supports_voxel=False`；`console/README.md:123` 保留「可观察/录包（雷达话题 `/livox/lidar`）；不支持服务端体素」；生产 catalog 中 `sim_world_test_yard` 仅 `duration_s`/`record_bag` 两参数。
- 幂等/stale 负控：`test_sim_tools.py:138-147` 同 payload 重复提交返回 `duplicate` 且同 `run_id` 仍在并通过；stale alive 负控通过。
- 地图卡只读：画布点击仅提示、`goalOwner()=null`、`publishGoal()` 返回 false、隐藏控件 computed 不可见；其他页面功能按钮 `map-refresh` 可见可聚焦，节点/门禁与生产 API 均无回归；`console/README.md` 只改视图口径一行，未影响此前已验收口径。

PASS。

## 5. 测试、门禁与证据复跑读数

| 检查项 | 命令/方法 | 本次读数（2026-12-20 CST） | 证据文件对照 |
| --- | --- | --- | --- |
| Console unittest | `cd subprojects/console/console && python3 -m unittest test_bt_tree test_capability test_capability_runner test_route_planner test_console_features_api test_console_ui_features test_scenarios_api test_r5_api test_tasks_api test_console_tasks_api test_sim_tools test_voxel_stream` | `Ran 75 tests in 6.288s`，`OK` | `verification.txt`：`Ran 75 tests in 6.287s`，`OK`，一致 |
| pytest 契约/地图/部署守卫 | `PYTHONPATH=subprojects/console/console python3 -m pytest subprojects/console/console/test_agent_contract.py subprojects/console/console/test_maps_guard.py subprojects/console/console/test_deploy_guard.py -q` | `26 passed in 2.89s` | `verification.txt`：`26 passed in 2.87s`，一致；证据 `README.md:22` 仍写 `25 passed`（见 L2） |
| pytest ops | `PYTHONPATH=subprojects/console/console/ops python3 -m pytest subprojects/console/console/ops -q` | `7 passed in 0.22s` | `verification.txt`：`7 passed in 0.30s`，一致 |
| 事件测试 | `node subprojects/console/console/test_mission_events.js` | `ALL PASS (0 failures)`，rc=0（含 read-only guard wired、stack tab removed、fallback test_yard、x86 tools） | 一致 |
| JS 语法 | `node --check subprojects/console/console/ui/assets/console/console.js` | OK | 一致 |
| 门禁 | `bash subprojects/console/console/check_console.sh` | `ALL PASS`，rc=0（含 container roscore/rosbridge、console.html/js、maps/worlds、agent API、world registry、json schema、BT config、web 3d_runs） | 一致 |
| 文档门禁 | `python3 scripts/ops/compile_notes.py --check` | `应有页 43｜缺失/过期 0｜多余 0｜断链 0`、`一致`，rc=0（附带 `[v7] 现场未跟踪文件 27 个` 本机提示） | 一致 |
| 生产 API | `curl 127.0.0.1:8780` | `/api/health` 200 `{"ok": true, "sim_tools": 7}`；`GET /api/stacks` 404、`GET /api/stacks/sim_m1/log` 404、`POST /api/stacks/sim_m1/start` 404；`/api/tasks/catalog` fixed 11 项（含 `sim_world_test_yard`/`sim_world_nist_s020x170`/`loc_sim_hdl`），`free.tools=[('mapping_save', True, True)]` | 一致 |
| 运行时证据 | 4 组 `*_state.json`/`*.log`/`*_result.json` 与 `data/console/scenario_runs/` 对应文件 `cmp`/`sha256sum` | 全部 SAME / 哈希两两一致；`ok=true`，run 与 `verification.txt` 一致（d6c96a/167b68/71bac0/e5897b） | 一致 |

## 6. 问题列表

### Blocker

- 无。

### Medium

- 无。

### Low

- **L1 · 只读文案仍有少量残留（不影响隐藏/不可发布）**（`ui/console.html:102`、`ui/assets/console/console.js:295,1241,1258,2948,1322`）
  - 页面可见文案仍写「支撑图可作目标底图；其余…只读参考预览（非规划底图）」，`#map-meta` 类型标签浏览器实测显示「支撑图（可作目标底图）」，与同卡「只读预览；手动目标/发送已停用」略有口径冲突；未调用的 `addGoal/setStart` 及兜底分支仍有「请选支撑图（two_floor_nav / nist_stairs）」等旧表述。属文字一致性问题，控件已不可见、画布点击与 `publishGoal` 均不会发布。
  - 建议：改为「支撑图（只读预览）」等中性标签，清理未用分支旧文案，并可补文案静态断言（见 L4）。
- **L2 · 证据 README 计数未同步（round2 L2 残留）**（证据 `README.md:22`）
  - 仍写「pytest 契约/地图/部署守卫 25 passed」，而 `verification.txt` 与本次复跑均为 `26 passed`；建议改为 26。
- **L3 · Console README 文末旧口径残留（round2 L3 残留）**（`subprojects/console/console/README.md:201`）
  - 仍写「控制台只启停白名单 demo 栈」，本任务已将公开作业栈收窄为固定/自由测试任务与内部配置；建议改为 x86 仿真测试任务口径。
- **L4 · 测试/探测加固项仍在（承接 round2 L1/L5）**（`test_console_ui_features.py:112`、`test_deploy_guard.py:77-93`、`agent.py:1176-1180`）
  - UI 测试仅断言 CSS 子串（含空格敏感字符串），未断言只读文案或隐藏控件清单；stale 负控仅断言未调用 `nohup`，未断言未 `rm -f` pidfile，也缺 stale dead 正常清理正控；`alive = stdout.strip() == 'alive'` 在探测 rc≠0/空输出时仍会落入清理分支（异常已捕获，但非零退出未显式拦截）。属既有低风险加固建议。

## 7. 复核结论

- 被审提交 `1b8c06ae91c040a228d90f129f8fda9148a91182` 边界合规：只 commit 不 push、未改阈值/判据、旧证据/旧账本未回改、真机/ARM NOT_RUN；变更面全部落在 Console 作用域与任务证据目录。
- round2 两项 medium 均已闭合：全局 `[hidden]{display:none !important}` 使地图目标/发送/guard 控件在 Headless Chrome computed style 下真实不可见（`display:none`、`0×0`、不可聚焦、`elementFromPoint` 无命中、脚本点击仅日志提示），`ui_browser.txt` 与实测一致；「可点选目标/本页只发布目标/在地图上点击添加」等表述已清除，静态测试已加 hidden 规则断言；stale 存活拒绝、test_yard 体素口径、幂等/stale 负控与整体 readonly 行为均保持。
- 75 单测、pytest 26+7、node 事件、check_console、文档门禁、生产 API（health/catalog/stacks 404）与 4 组运行时证据全部复现一致；仅余 4 项 low（文案残留、证据计数、README 旧口径、测试/探测加固）。
- 判定：**PASS**（0 blocker / 0 medium / 4 low）。
