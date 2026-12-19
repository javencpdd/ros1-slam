# L1 独立复核报告 · T-20261220-01

被审提交：a57000cd3f1c96b79b9ac385ac41f6f5ed32ae70（HEAD，`feat(T-20261220-01): Console 收窄为 x86 仿真测试并并入仿真工具任务`）。复核者：独立只读复核（L1），未参与施工；本次未修改源码/配置/测试/既有文档，未 commit/push，仅新增本报告。

**总体结论：PASS**（0 blocker / 3 medium / 4 low）。核心收窄目标已达成：公开作业栈 UI/API 与真机栈已移除，x86 仿真能力已并入固定/自由任务，测试与实跑证据可复现且与提交一致；存在若干中低风险的清理/文档/回归与测试覆盖问题（见下）。

## 1. 提交与差异核对

命令：`git show --stat --oneline a57000cd3f1c96b79b9ac385ac41f6f5ed32ae70`、`git diff a57000cd^ a57000cd --`（全量逐文件审阅）。

- 提交规模：37 files changed, 1267 insertions(+), 575 deletions(-)；全部改动落在任务卡作用域内（`subprojects/console/console`、`docker/foxglove/README.md`、`note/进度/00_专题`、`note/04_配置改动diff.md`、`note/索引`、`note/编译`、`scripts/ops`），未改导航源码/阈值/判据/第三方包。
- 分支/远端：`git status -sb` 为 `## main...origin/main [领先 11]`，`git rev-parse HEAD` = `a57000cd…`，`origin/main` 指向 `4d156c38…`；满足只 commit 不 push。
- 旧账本不回改：`git diff a57000cd^ a57000cd -- note/04_配置改动diff.md` 仅末尾追加 1 段（+6 行，L10346 起），旧条目未改；`note/索引/04_配置改动diff_主题速查.md` 与 `note/编译/索引.md` 为计数重生成（590→591）；`python3 scripts/ops/compile_notes.py --check` → `[check] 应有页 43｜缺失/过期 0｜多余 0｜断链 0`、`一致`、rc=0。

PASS：提交信息与改动一致；未改阈值判据；旧证据/旧账本未改写。

## 2. UI 与公开作业栈移除

证据（命令与读数）：

- `grep -o 'data-tab="[a-z]*"' subprojects/console/console/ui/console.html` → `task/free/gazebo/mujoco/monitor/route`（6 页签，无 `stacks`）。
- `grep -nE "panel-stacks|stacks-card|stack-list|stack-log|agent-url|agent-refresh|agent-state"` 于 `console.html`/`console.js`/`console.css` → 无命中（NONE）。
- `grep -n -i "stack"` 于 `console.html`/`console.js`/`console.css` → 无命中。
- `console.css` 删除 `.stack-list/.stack-row/.stack-meta/.stack-actions/.stack-empty/.pill.stack-*`（diff -15 行）。
- `console.js` 删除 `bindStacks/refreshStacks/renderStacks/stackAction` 与 `/api/stacks*` 调用；`TAB_NAMES` 变为 6 项；新增 `bindFreeTool/dispatchFreeTool/applyFreeToolControls` 与 `free-tool-*` 事件接线；移除 Foxglove 切换时对 `/api/stacks/voxel_stream/stop` 的 POST，改为只停网页侧负载（`stopServerVoxels` 保留本地清理）。
- 前端测试：`test_console_ui_features.py` 断言新页签、11 个 `free-tool-*` 元素、无 `/api/stacks`/`bindStacks`/`⑤ 作业栈`/`scan_real`；`test_mission_events.js` 全部 `PASS`（含 `console.html removed stack tab/real stack and exposes x86 simulation tools`、`console.js ... js.indexOf('/api/stacks') < 0`）。

PASS。

## 3. 后端 agent.py / stacks.json / world_registry.json

证据（命令与读数）：

- `grep -nE "public_stack|goal_authority_conflict|local_only|'api', 'stacks'|ros1-slam-ros1|ThreadPoolExecutor" subprojects/console/console/agent.py` → `NONE`；文件头注释已改写为 x86 仿真任务 API；`public_stack` 函数与 `/api/stacks*` GET/GET log/POST start/stop 分支已删除；未匹配路由统一 404。
- `grep -n ALLOWED_CONTAINERS` → `agent.py:60: ALLOWED_CONTAINERS = {'ros1-slam-sim-viz'}`；`/api/health` 返回 `{'ok': True, 'sim_tools': len(STACKS)}`。
- Python 解析 `stacks.json`：count=7，`['sim_m1', 'mapping_save', 'stairstudy', 'sim_nist_s020x170', 'voxel_stream', 'loc_sim_hdl', 'bag_record']`；全部 `container='ros1-slam-sim-viz'`；`local_only` 0 项；`goal_authority` 0 项；`scan_real/scan_flat/scan_ramp/mapping_m1/safety_mux/bt_console` 均不在清单。
- `world_registry.json`：清理 `scan_flat`/`scan_ramp` 绑定（`ramp_scan10.stacks=[]`）；脚本核对 worlds 中栈绑定 `sim_m1/loc_sim_hdl/sim_nist_s020x170/stairstudy` 均在 7 栈集合内，`unknown refs []`；`python3 subprojects/console/console/ops/world_registry.py --check` / `check_console.sh` 的 `world registry` PASS。
- `stairstudy.ready_topics=['/clock','/livox/lidar']`；`bag_record.cmd` 已包含 `/livox/lidar`；`bag_record.requires_world=true`。
- `test_agent_contract.py` 改为断言 7 栈精确集合、删除的 6 栈不在、容器仅 `ros1-slam-sim-viz`、`local_only` 不在文本、`/api/stacks` 路由串不在 `agent.py`、拒绝 `ros1-slam-ros1` 容器。

PASS。

## 4. 新增仿真工具任务与兼容性

证据：

- `subprojects/console/console/sim_tools.py` 新增（139 行）：`TOOL_SPECS` 含 `mapping_save/stairstudy/sim_nist_s020x170/loc_sim_hdl`；`stairstudy.supports_voxel=False`、`sim_nist_s020x170.supports_bag/voxel=False`、`mapping_save`/`loc_sim_hdl` 支持 bag/voxel；`validate_tool_request` 校验 tool 枚举、duration 数值 finite 且 5..300、bool 类型、能力支持；`execute_tool` 正序启动、sleep、`finally` 反序 `stop_stack(cascade=False)`，返回 `ok/label/stacks/stop_results/failures/logs`。
- `test_tasks.py`：固定任务新增 `sim_world_test_yard`（tool=`stairstudy`）、`sim_world_nist_s020x170`（tool=`sim_nist_s020x170`）、`loc_sim_hdl`（tool=`loc_sim_hdl`），`_sim_tool_params` 按能力生成 `duration_s`/`record_bag`/`voxel_stream`；`free_catalog.tools=[mapping_save]`，默认 `tool_duration_s=15`、`tool_record_bag/tool_voxel_stream=False`；`prepare_dispatch` 增加 `kind='sim_tool'` 与 `flow=free, task_type=tool` 分支（`_prepare_free_tool`）。
- `agent.py`：`dispatch_test_task` 增加 `sim_tool` 分支调 `launch_sim_tool_task`；`launch_sim_tool_task` 校验工具请求、`TOOL_KEYS` 幂等（同 payload 200 duplicate / 异 payload 409）、与 `SCENARIO_PROCESSES`/`TOOL_RUNS` 单活跃互斥（409）、run_id/状态文件/日志/result.json 落 `paths.DATA_DIR/scenario_runs`；`_sim_tool_worker` 成功/失败写 `status/success/returncode/error/output_ready/finished_at` 并在 `finally` 移出 `TOOL_RUNS`；`/api/tasks/runs/<id>` 复用 `_read_scenario_state` 读取完整状态与日志。
- `start_stack`：新增 `allow_stale=False` 参数；受管任务以 `allow_stale=True` 启动，遇 `stale` 清 pidfile 后继续；`simulation_setup_prefix()` 依次读取 `V8_SIM_INSTALL_PREFIX`/`V8_P4_HDL_INSTALL_PREFIX`/`V8_FAR_SCAN_INSTALL_PREFIX`，再回退 `V8_R5_WORKSPACES_ROOT` 最新 `install/setup.bash`；优先 source 安装代际 setup，旧 `ws/devel` 回退保留。实跑环境已设置 `V8_P4_HDL_INSTALL_PREFIX`/`V8_FAR_SCAN_INSTALL_PREFIX`/`V8_R5_WORKSPACES_ROOT`，证据日志显示实际来源为 `workspaces/.../install/share/...`。
- `start_agent.sh` / `check_console.sh`：help/注释同步；`check_console.sh` 将 `agent /api/stacks` 检查改为 `agent /api/tasks/catalog`，并把 `sim_tools.py` 纳入 `py_compile`。
- 测试：`cd subprojects/console/console && python3 -m unittest test_bt_tree test_capability test_capability_runner test_route_planner test_console_features_api test_console_ui_features test_scenarios_api test_r5_api test_tasks_api test_console_tasks_api test_sim_tools test_voxel_stream` → `Ran 75 tests ... OK`（与证据一致）；另加 `test_agent_contract` → `Ran 91 tests ... OK`；`PYTHONPATH=subprojects/console/console python3 -m pytest subprojects/console/console/test_agent_contract.py subprojects/console/console/test_maps_guard.py subprojects/console/console/test_deploy_guard.py -q` → `25 passed`；`PYTHONPATH=subprojects/console/console/ops python3 -m pytest subprojects/console/console/ops -q` → `7 passed`；`node subprojects/console/console/test_mission_events.js` → `ALL PASS (0 failures)`、rc=0；`node -e "new Function(...console.js...)"` OK；`bash subprojects/console/console/check_console.sh` → 25 行 PASS + `ALL PASS` rc=0（`/api/voxels/meta|latest` 亦 PASS）。

PASS（代码路径与实跑、单测一致；schema 与 `/api/tasks/runs/<run_id>`、UI 轮询字段 `status/task_kind/task_id/returncode/error/visualize` 兼容）。注意：遗留状态/日志/结果文件扩展名与场景运行复用，`/api/scenarios/runs` 亦会列出 `scenario='sim_tool'` 的运行，未见消费方冲突。

## 5. 全仓残余搜索（排除 note 历史证据/旧账本、.git、缓存）

命令：`grep -rn --exclude-dir=.git --exclude-dir=note --exclude-dir=archive --exclude-dir=data --exclude='*.pyc' --exclude-dir=.ros -E "/api/stacks|⑤ 作业栈|local_only|scan_real" . | grep -v '^./.ai/'`

命中仅限：

- 负控/契约测试：`test_sim_tools.py`（拒绝 `scan_real` 工具请求、`/api/stacks*` 404 断言）、`test_agent_contract.py`（删除符号/容器断言）、`test_console_ui_features.py`（负断言）、`test_mission_events.js`（负断言）、`test_tasks_api.py`（`scan_real` 不在 `STACKS`）。
- 删除说明/当前文档：`subprojects/console/console/README.md`（L16/L20/L110/L129 说明移除）。
- 无关代码：`scripts/ops/compile_notes.py` 变量名 `local_only`、`navigation/.../real_preflight.py` 节点名 `scan_real_preflight`、`navigation/.../test_capability_selection.py` 测试名 `test_local_only_...`。
- `.pytest_cache` 中为历史缓存 nodeid（非源码）。

未发现公开作业栈 UI/API 或真机栈配置。PASS。

## 6. 文档一致性

- `subprojects/console/console/README.md`：整体已同步（新增收敛段、内部配置表 7 项、6 页签、测试命令含 `test_sim_tools`、权限/体素/存图说明）。**存在 2 处不一致（见问题 M3）**：内部配置表 `stairstudy` 行仍写「可观察/录包/体素」与 `supports_voxel=False` 矛盾；文末仍写「控制台只启停白名单 demo 栈」。
- `docker/foxglove/README.md`：已改为「服务端体素流由自由场景工具任务按时长自动收尾」，与 console.js 移除 `/api/stacks/voxel_stream/stop` 一致。
- `note/04_配置改动diff.md`：新增段与实现、验证读数一致；旧段未改。
- `note/索引/04_配置改动diff_主题速查.md` / `note/编译/索引.md` / `scripts/ops/compile_notes.py`：591 段计数三处一致，`compile_notes.py --check` rc=0。
- 作用域外旧文档仍有遗留（见问题 L1）：`subprojects/console/README.md` 仍写「13 栈白名单」「白名单启停栈」「`console/README.md §栈与权限`」（章节已更名）；`web/README.md` 仍写「栈白名单」；`note/计划书v9.1/09_MissionConsole任务控制台架构.md:158` 仍保留 `local_only` 黑名单表述。因不在任务作用域内未改，建议后续单独同步。

## 7. 证据与实跑复核

证据目录：`note/进度/00_专题/00_v9.1_T20261220-01_CONSOLE_X86_SCOPE_2026-12-20/`（README.md、verification.txt、ui_browser.txt、4 组 state/log/result）。

- 证据真实性与一致性：
  - 将 4 组 `*_state.json`/`*.log` 与运行目录 `data/console/scenario_runs/run-20261220-033114-d6c96a.{json,log}`、`run-20261220-033137-167b68.{json,log}`、`run-20261220-033356-71bac0.{json,log}`、`run-20261220-033503-e5897b.{json,log}` 逐字节 `cmp` → 全部 `SAME`；4 份 `*_result.json` 与 `data/console/scenario_runs/<run>/result.json` 的 sha256 全部一致（2020/10966/7289/4466 bytes）。
  - 语义与 README/verification 对齐：`sim_world_nist_s020x170` `done rc=0` 仅 sim_nist；自由 `mapping_save` `voxel_stream=true, record_bag=false` 顺序 `sim_m1 → mapping_save → voxel_stream`，停止结果含 `stopped；saved data/console/saved_maps/archive/map_20261220_033210.pcd`；`sim_world_test_yard` `record_bag=true` 顺序 `stairstudy → bag_record`；`loc_sim_hdl` 单栈启停；全部 `failures=[]`、`returncode=0`。
  - 产物存在：`data/console/saved_maps/archive/map_20261220_033210.pcd`（254908 B，2026-12-20 03:32）、`data/bags/nav_2026-12-19-19-34-20_0.bag`（873777 B，03:34，UTC 命名与 CST 03:34 对应）、`data/console/voxels/latest.bin` 与 `meta.json`（03:32）。
- 生产 API 实测（当前运行 agent PID 1059237，03:33:53 启动，晚于 `agent.py` 03:31:07/`sim_tools.py` 03:33:48 落盘）：
  - `GET /api/health` → `{"ok": true, "sim_tools": 7}` HTTP 200；
  - `GET /api/tasks/catalog` → HTTP 200，fixed 11 项（含 `sim_world_test_yard`/`sim_world_nist_s020x170`/`loc_sim_hdl`），free.tools=[`mapping_save`]（`supports_bag=true, supports_voxel=true`）；
  - `GET /api/stacks` → 404；`GET /api/stacks/sim_m1/log` → 404；`POST /api/stacks/sim_m1/start` → 404。
- 残留检查：`docker ps` 容器均在；`docker exec ros1-slam-sim-viz bash -lc "ps ... | grep -E 'roslaunch|roscore|rosmaster|gzserver|voxel_stream|rosbag record'"` → 无匹配进程；容器 `/tmp/v8-console/` 仅余 7 个本次运行日志（无 pid 文件）；宿主 `/tmp/v8-console/*.pid` → 无。
- 缺失/不实/冒称：
  - 未发现冒称真机/ARM 执行（明确 `NOT_RUN`）；未发现旧证据回改；运行读数与实物一致；`ui_browser.txt` 为界面核对自述，本次未复用浏览器，但 HTML/JS 静态结构与测试独立吻合。
  - 发现 3 个中间失败 run 未列入证据（见问题 L2），不改变最终成功读数。
- 文档门禁：`python3 scripts/ops/compile_notes.py --check` → 43 页 0 缺失/过期/多余/断链，一致，rc=0。

PASS（证据可复现、无造假迹象；有 L2 披露完整性小项）。

## 8. 高风险缺陷审查（线程/幂等/停止清理/安全边界/残留/schema）

- 线程/锁：`TOOL_RUNS`/`TOOL_KEYS`/`SCENARIO_PROCESSES` 读写均在 `SCENARIO_LOCK` 内；worker 状态更新持锁且 `write_json_atomic`；线程 daemon；`finally` 移出 `TOOL_RUNS`。未见竞态导致双活跃（launch 持锁检查并写入 `TOOL_RUNS` 后才起线程）。发现清理边界风险见 M2、L4。
- 幂等：`TOOL_KEYS` 以剔除 `idempotency_key/task_label` 的规范化 payload 为签名，重复同签 200 duplicate、异签 409 conflict；单活跃对 `SCENARIO_PROCESSES`/`TOOL_RUNS` 双向互斥。`TOOL_KEYS` 与 `SCENARIO_KEYS`/R5 key 命名空间分离、且与既有键表一样不淘汰（L4 观察）；`launch_sim_tool_task` 本身不强制 key 非空（仅内部调用，`prepare_dispatch` 已校验 8..128；L4 观察）。
- 停止清理：`execute_tool` `finally` 反序停止已启动栈，单栈停止失败记入 `failures` 并使整体 `ok=false`；成功/失败均写 state；已停进程无残留。发现 M2 pidfile-only 清理与 L4 进程中断风险。
- 安全边界：工具枚举与 duration 5..300、bool 类型、能力开关校验；栈命令来自仓库白名单且 `validate_stacks` 容器仅 `ros1-slam-sim-viz`、禁 shell 元字符；install prefix 经 `shlex.quote`；`output_path` 为内部绝对路径未提供任意读写接口；未新增命令注入面或容器逃逸面；`ALLOWED_CONTAINERS` 收窄后真机容器名被启动拒绝。
- 任务状态 schema：sim_tool state 字段覆盖 UI/API 所需（`status/task_kind/task_id/task_label/scenario/case/algorithm/duration_s/record_bag/voxel_stream/returncode/error/output_path/log_path/created_at/updated_at/started_at/finished_at/success/output_ready`），`status` 终态 `done|failed`，`/api/tasks/runs` 排序依赖 `updated_at` 存在；`list_scenario_runs` 兼容。无 schema 兼容问题。

## 9. 问题列表

### Blocker

- 无。

### Medium

- **M1 · 地图手动发目标路径永久失效且文案/控件自相矛盾**（`subprojects/console/console/ui/assets/console/console.js:1296-1308`、`ui/console.html` 地图/指南区）
  - 现象：`goalOwner()` 直接 `return null`，`publishGoal()` 在 `!goalOwner()` 时一律拒绝，`send/send-all/bt-send` 全部必败；但页面仍保留可点击的加目标/发送按钮，HTML 仍写「支撑图可点目标」「手动 3D 目标需要已有运行中的 BT 控制台/作业环境」，README 亦写支撑图可点选目标。移除 `bt_console` 栈后 Console 已无法探测/启动控制台域 BT，此路径实际无法满足。相对改动前是既有行为回归，且未同步隐藏/禁用或改写说明（`test_console_ui_features` 仍断言 `/nav/bt/goal` 等文案）。
  - 建议：二选一——通过 rosbridge 等只读方式探测运行中 BT/作业环境后再允许发送；或显式禁用/隐藏手动目标发送控件并同步 HTML/README/测试文案，避免「可点目标」承诺。
- **M2 · `start_stack` 清理只删 pidfile、不确认/终止进程组，存在孤儿/重复启动风险**（`subprojects/console/console/agent.py:1170-1178`、`1245-1261`）
  - 现象：`allow_stale=True` 恰遇 `stale` 时仅 `rm -f pidfile` 后继续启动；启动后 1.5 s 检查 `state != 'running'` 分支也仅删除 pidfile 再返回失败，不调用 `stop_stack`。若 pid 组实际存活但 `/proc/<pid>/cmdline` 未匹配（慢启动仍为 bash、或 PID 复用），会丢失追踪并可能启动第二个实例；若 1.5 s 后进程才 exec 就绪，则留下无 pidfile 的孤儿仿真进程（后续 `docker ps`/ps 难以按栈发现）。
  - 建议：失败/清理路径先按进程组终止（带同容器与 `pid_match` 校验）或至少保留 pidfile 供 `stop_stack` 处理；stale 清理前确认组内无匹配 `pid_match` 存活进程；补一条单测覆盖 stale/启动未保持运行分支。
- **M3 · Console README 与实现事实不一致（test_yard 体素能力/旧栈启停表述）**（`subprojects/console/console/README.md:123`、`:204`）
  - 现象：内部配置表 `stairstudy` 行写「可观察/录包/体素」，但 `sim_tools.TOOL_SPECS['stairstudy']['supports_voxel']=False`，`sim_world_test_yard` 参数只有 `duration_s, record_bag`，`test_console_tasks_api` 亦断言无 `voxel_stream`；与任务要求「test_yard 不支持 voxel 的同步」及证据 README「不提供服务器体素」冲突。文末仍写「控制台只启停白名单 demo 栈」。
  - 建议：该行改为「可观察/录包（不支持服务端体素）」，文末改为「控制台仅通过固定/自由仿真任务启停内部白名单 x86 配置」。

### Low

- **L1 · 作用域外遗留文档未同步**：`subprojects/console/README.md:5/9/12` 仍写「白名单启停栈」「13 栈白名单」「`console/README.md` §栈与权限」（章节已改名）；`web/README.md:49` 仍写「栈白名单」；`note/计划书v9.1/09_MissionConsole任务控制台架构.md:158` 仍保留 `local_only` 栈黑名单表述。均在任务作用域外，未改不违规，但建议另立任务同步，避免后续误读。
- **L2 · 证据遗漏 3 个中间失败 run**：`data/console/scenario_runs/` 存在 `run-20261220-032924-cd75c1`（启动未保持运行）、`run-20261220-033056-b83f34`（stale pidfile）、`run-20261220-033235-70c913`（stairstudy 缺 `/rslidar_points` 就绪失败），时间与 `agent.py`/`stacks.json` 修复前一致，说明调试过程真实；证据 README/verification 仅列 4 次最终成功 run，未声称只有 4 次运行，不构成造假，但作为完整披露建议在证据中补一行「中间失败试跑已由后续修复覆盖」。
- **L3 · 新任务幂等/冲突/互斥与 stale 清理缺少自动化单测**：`test_sim_tools.py` 覆盖顺序/失败停止/参数校验/launch 状态落盘/404 负控，但未覆盖同一 key 重复 200 duplicate、同 key 异 payload 409、活跃 tool/scenario 互斥 409、`start_stack(allow_stale=True)` 清理/失败路径；本次人工走读逻辑正确，建议补测以固化回归。
- **L4 · 运行中工具任务无取消入口/进程级清理兜底**：工具任务在 agent 内线程 sleep 至到期，无 `/cancel` 路由；若 agent 进程被 kill/重启，`finally` 不会执行，已启动的仿真栈可能滞留到下次任务/手工清场（且当前无 `SIGTERM` 信号处理）。`TOOL_KEYS` 与 `SCENARIO_KEYS`/R5 键空间相互独立，同一幂等键可在不同池各下发一次（沿用既有架构）；`TOOL_KEYS` 不淘汰（沿用既有模式）。属既有模式延续与低概率残留，建议后续加取消/启动时遗留清理或文档记录。

## 10. 复核结论

- 功能目标（公开作业栈移除、真机栈退出 Console、x86 仿真工具任务并入固定/自由任务、stairstudy/bag 话题同步、world_registry 同步、安装代际 setup 与 stale 处理）均已落实，实跑证据与运行产物逐字节/哈希吻合，单测/pytest/check_console/node 事件测试/文档检查全部复现通过；真机/ARM NOT_RUN、旧证据与旧账本未回改、只 commit 不 push 均满足。
- 判定：**PASS**（0 blocker；3 medium 建议在本任务或紧邻修复任务收口，其中 M1 属既有交互回归、M2 属清理/残留风险、M3 属当前文档同步缺陷；4 low 建议跟进）。
