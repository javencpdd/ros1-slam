# T-20261223-07：自由建图改为全程手动遥控；自动建图归固定任务；Console 后端遥控接通

> 边界：仅 x86 仿真与受控测试；真机与 ARM **NOT_RUN**；仅本地提交，不 push；未触碰既有他人改动（`navigation/platform/nav_bt/trees/navigate_with_planner.xml`、`docs/architecture/`）。

## 1. 问题与目标

- 用户反馈：自由建图测试点击「开始建图」后不知道如何控制移动；「③ Gazebo 视图与遥控 → 仿真机器人遥控」点击无反应。
- 根因：
  1. `subprojects/console/console/sim_tools.py` 的 `mapping_save` 在 `m1_world`/`m1_world_v2` 自动追加 `mapping_drive`，自由建图被定时自动行驶，且允许 `manual=false` + `duration_s`，与“自由建图从头到尾手动遥控”不符；
  2. `subprojects/console/console/ui/assets/console/console.js` 的遥控区调用 `teleopBlocked()` 直接返回、`/api/whoami` 声明 `capabilities.teleop=false`，`AD_TOPICS` 只做 advertise，浏览器没有任何可用的后端/ROS 发布路径；
  3. 固定测试任务没有自动建图入口。
- 目标实现：
  1. 自由建图仅 `mapping_save` 手动模式：`sim_m1 + mapping_save + mapping_mux`，不启动 `mapping_drive`，拒绝 `manual=false` 与 `duration_s`；
  2. 固定任务新增 `sim_mapping_auto`（`mapping_auto`）：仅 m1 走廊 world，`sim_m1 + mapping_save + mapping_drive`，按 `duration_s` 自动建图并归档 PCD；
  3. 「仿真机器人遥控」经 Console 后端 HTTP → rosbridge → 安全 mux 的 app/estop 源实际驱动机器人，浏览器仍不直写 ROS。

## 2. 实现

- `subprojects/console/console/stacks.json`
  - 新增内部栈 `mapping_mux`（`roslaunch navigation_safety console_demo_mux.launch`，`requires: [mapping_save]`，`pid_match: console_demo_mux.launch`），栈数 6→7；
  - `mapping_drive` 说明限定为固定自动建图 `mapping_auto`，自由手动不启动。
  - 复用既有 `navigation/platform/navigation_safety/launch/console_demo_mux.launch` / `config/cmd_vel_mux_demo.yaml`（未改 ROS 源码，未重建安装树）。
- `subprojects/console/console/sim_tools.py`
  - `TOOL_SPECS['mapping_save']` 变为 `manual_only=True`、`default_duration_s=None`、`stacks=('sim_m1','mapping_save','mapping_mux')`、无 `motion_stack`；`validate_tool_request` 对 `manual_only` 工具拒绝非 manual，对 manual 拒绝 `duration_s`；
  - 新增 `TOOL_SPECS['mapping_auto']`：`stacks=('sim_m1','mapping_save')`、`motion_stack='mapping_drive'`、`worlds=CORRIDOR_WORLDS`（仅 `m1_world.world`/`m1_world_v2.world`）、`supports_manual` 无（默认 false）、`default_duration_s=15`；
  - `tool_options()` 保留 manual-only 标记、无时长工具不输出 `default_duration_s`。
- `subprojects/console/console/test_tasks.py`
  - `_fixed_tasks()` 新增 `sim_mapping_auto`（`kind=sim_tool`, `tool=mapping_auto`）；`_sim_tool_params()` 对带 `worlds` 的工具生成世界下拉参数（`world`），固定 `prepare_dispatch` 传递 world；
  - `free_catalog()['mapping']` 默认 `manual: True`，无 `duration_s`；描述改为仅手动遥控；
  - `_prepare_free_mapping()` 强制 `manual=true`、拒绝 `manual=false`；`FREE_MAPPING_FIELDS` 移除 `duration_s`，携带 `duration_s` 直接拒绝（extra field）。
- `subprojects/console/console/teleop.py`（新增）
  - `RosbridgePublisher`：仅用标准库实现最小 WebSocket 客户端（握手、掩码帧、文本 publish、ping/pong、断线标记），首次发布先 `advertise` `/robot/teleop/app_cmd_vel` 与 `/robot/safety/estop_cmd_vel`（`geometry_msgs/Twist`）；
  - `TeleopController`：要求活跃手动自由建图 `run_id`（由 agent 注入回调）；校验数值/有限性/限幅（`v≤1.0 m/s`、`ω≤1.0 rad/s`）与单调 `seq`（旧序号忽略并返回 `stale_seq/last_seq`）；`estop` 锁存并发布急停/ app 零速，锁存期间拒绝非零命令；`tick()` 在急停时每 100 ms 续发急停零速、普通非零命令超过 deadman 0.5 s 自动发 app 零速；`reset()` 发布零速并清锁存/序号。
- `subprojects/console/console/agent.py`
  - 全局 `TELEOP_PUBLISHER`/`TELEOP`；`active_manual_mapping_run()` 只认 `scenario=sim_tool, tool=mapping_save, manual=true, task_kind=free_mapping, status in starting/running, 未 stop_requested` 且存在于 `TOOL_RUNS`/`TOOL_STOP_EVENTS` 的运行；
  - `GET /api/teleop/status`；`POST /api/teleop/cmd`（`run_id/linear/angular/seq`）；`POST /api/teleop/estop`（`run_id/on`），均走既有同源校验 + `Content-Type=application/json` 校验；急停动作写审计；
  - `POST /api/tasks/runs/<run_id>/stop` 先在 `SCENARIO_LOCK` 内写 `stop_requested=true` 使后续命令立即失去活跃运行资格，再调用 `TELEOP.reset(run_id)`（发零速/清锁存）并置停止事件；worker `finally` 对 manual `mapping_save` 再复位；`main()` 启动 100 ms 的 `TELEOP.tick()` 后台线程；
  - worker PCD 归档条件扩展为 `mapping_save` 与 `mapping_auto`；launch state 记录 `world` 与 `teleop_capable`；
  - `/api/whoami` capabilities：`teleop: true, teleop_transport: 'backend-http->rosbridge'`，说明浏览器直写 ROS 仍禁用、遥控仅后端中介且限手动自由建图。
- `subprojects/console/console/ui/assets/console/console.js` & `ui/console.html`
  - 移除 `teleopBlocked()`、浏览器端 `TELEOP_TOPIC`/`ESTOP_TOPIC` 与 `AD_TOPICS` 中 teleop 两项；遥控按钮/滑条/键盘改为 `POST /api/teleop/cmd`（带 `seq`），急停/解锁改为 `POST /api/teleop/estop`；保留 100 ms tick、0.5 s deadman、页面隐藏/失焦/松开按键发零速；
  - 仅当 `freeMappingState.manualActive` 时允许遥控；状态 pill `teleop-status` 显示「需先开始手动建图 / 手动建图可遥控 / 急停锁存」；运行结束/停止自动清本地锁存与遥控状态；
  - 自由建图卡片移除手动/定时勾选与时长输入；开始按钮「开始建图（手动遥控）」；说明改写为 `sim_m1 + mapping_save + mapping_mux` 手动遥控、不启动 `mapping_drive`、自动建图去①固定任务 `sim_mapping_auto`；遥控卡片说明后端 HTTP→rosbridge→安全 mux；
  - 页面文案/状态与 `README.md`、`check_console.sh`（py_compile 增加 `teleop.py`）同步。
- 复核后加固（round2）：
  - 遥控前端 `teleopSeq` 改为以 `Date.now()*1000` 为基线，页面刷新/多标签重开不会从 1 回退被后端当作旧包静默忽略；后端旧序号响应带 `stale_seq/last_seq`，UI 显示「遥控序号过期（页面已刷新或多标签）」并停止保持；新增 HTTP 端到端重载高序号测试（`test_http_teleop_reloaded_page_high_seq_accepted`）；
  - 停止接口调整为先写 `stop_requested` 再复位遥控/置事件，消除复位后到置标志前接受新非零命令的竞态（端到端停止测试新增 `stop_requested=true` 断言）。
- 测试更新/新增：
  - `test_sim_tools.py`、`test_console_tasks_api.py`、`test_agent_contract.py`、`test_tasks_api.py`、`test_console_ui_features.py`、`test_tasks.py`、`test_mission_events.js` 按新接口/栈契约更新；
  - 新增 `subprojects/console/console/test_teleop.py`：`TeleopController` 单测（活跃运行门禁、限幅/类型/seq、deadman、急停锁存与续发、reset 静默/零速）；`FakeRosbridgeServer` 最小 WS 服务 + 同进程 agent HTTP 端到端（advertise、publish 内容、旧 seq 忽略、超限 400、急停 409/续发、解锁恢复、停止运行复位清锁存、跨源 403、错 Content-Type 415、失效运行 409）。

## 3. 自动化验证

| 套件 | 结果 | 日志 |
| --- | --- | --- |
| 受影响 6 个 Python 套件（含新增 `test_teleop`） | **56 tests OK**, rc=0（4.008 s） | `evidence/tests/console_selected.txt` |
| Console 全量 unittest discover | **123 tests, 1 error**（1 error 为 `test_executor_ros` 导入 `rospy` 失败：宿主 Python 无 ROS，既有环境限制；其余 122 项通过） | `evidence/tests/console_discovery.txt` |
| `node test_mission_events.js` | ALL PASS（0 failures） | `evidence/tests/test_mission_events.txt` |
| `bash subprojects/console/console/check_console.sh` | ALL PASS（含新 `teleop.py` 语法、UI/API/任务目录 health） | `evidence/tests/check_console.txt` |

- 负控/拒绝路径（自动化）：自由建图带 `duration_s`/`manual=false`/工具 `mapping_auto` 均被 `TaskError` 拒绝；固定 `sim_mapping_auto` 世界 `open.world` 被拒；旧 `mapping_save` 非 manual 校验失败；`teleop` 无活跃手动运行 409、急停中非零 409、超限 400、旧 `seq` 忽略、跨源 403、错误 Content-Type 415；锁存/零速由单测与端到端测试覆盖。
- 文档门禁基线（新 note/两份 L1 报告暂存后重跑，日志见 `evidence/tests/docs_check.txt`、`docs_lint.txt`）：`python3 scripts/dev/dev.py docs --check` rc=5，仅既有 `note/索引/计划书代际对照.md` 过期；`lint` rc=5，断链 51（既有，均不含本专题）/ 孤儿 69（既有 66 + 本专题 README 与两份 L1 复核报告共 3 份未建索引入口）/ 戳失真 33（既有）/ 空件 0 / 同名 3 组；未修改既有基线。

## 4. 运行态验证（x86 仿真，Console 8780/临时 8781 agent）

### 4.1 手动自由建图 + 后端遥控（主证据）

- 运行：`run-20261223-161637-79e44e`（`free_mapping_mapping_save`，`world=m1_world.world`，`manual=true`，`record_bag=false`）；日志/状态/结果见 `evidence/runtime/manual/`（`run.log`、`run_state.json`、`result.json`、`dispatch.json`、`collection_info.json`、`collection_pcd_sha256.txt`）。
- 栈与禁自动行驶：`result.json.stacks=["sim_m1","mapping_save","mapping_mux"]`；运行中容器进程/话题见 `processes_topics.txt`：有 `m1_gazebo.launch`、`m2_mapping.launch`、`console_demo_mux.launch`/`safe_cmd_vel_mux.py`，**无 `mapping_drive`**；话题含 `/robot/teleop/app_cmd_vel`、`/robot/safety/estop_cmd_vel`、`/cmd_vel`、`/cloud_registered` 等。
- 手动前进：`POST /api/teleop/cmd` 以 10 Hz 发送 `linear=0.3`（`/cmd_vel` 经 mux 输出）；odom `x`：`1.14e-12`（`odom_before.txt`）→ `0.17881396004600666`（`odom_pre_forward.txt`，首段）→ `0.4320839001179426`（`odom_post_forward.txt`）；非零命令全部 HTTP 200。
- 急停：`POST /api/teleop/estop {on:true}` 返回 `estop_latched=true`（`estop_on.json`）；急停期间两次非零命令均 409 `estop latched`；1.2 s 后 odom `x` 仍为 `0.4320839001179426`（`odom_during_estop.txt`，与急停前完全一致），`status_estop.json` 显示 `estop_latched=true` 且 `last_linear/angular=0`；解锁 200（`estop_off.json`）。
- 转向：解锁后 `angular=0.4` 10 Hz 发送；odom 姿态四元数 `z` 从 ~`2.8e-15` 变为 `0.09471465861648246`（`odom_after_turn.txt`），x 保持；非零命令 HTTP 200。
- ROS 话题探针（`ros_probe.json`）：`/robot/teleop/app_cmd_vel` 36 条/31 条非零（样本 `v=0.3` 与 `w=0.4`）；`/robot/safety/estop_cmd_vel` 55 条/0 条非零；`/cmd_vel` 280 条/27 条非零（样本 `v=0.3`），且 `result.json.logs.mapping_mux` 记录 `NONE -> teleop_app`、`teleop_app 超时 → NONE`、`NONE -> estop`、`estop 超时 → NONE` 及之后恢复 `teleop_app` 的源切换。
- 结束与归档：点击/请求 `POST /api/tasks/runs/<run_id>/stop` 返回 202（`stop.json`）；日志显示停止顺序 `mapping_mux → mapping_save（导出 PCD）→ sim_m1`，保存 `m1_world/map2026122302`（250092 点，`info.json` 中 `tool=mapping_save`、`run_id=run-20261223-161637-79e44e`）；停止后 `POST /api/teleop/cmd` 返回 409 `active manual free mapping run required`（`post_stop_reject.json`），`/api/teleop/status` 为 `active=false, run_id=null, estop_latched=false`；停止后容器无残留相关进程。

### 4.2 固定自动建图（`sim_mapping_auto`）

- 运行：`run-20261223-161939-0a632f`（`task_id=sim_mapping_auto`, `tool=mapping_auto`, `world=m1_world.world`, `duration_s=5.0`, `manual=false`, `teleop_capable=false`）；日志/状态/结果见 `evidence/runtime/fixed_auto/`。
- 栈与结果：`result.json.stacks=["sim_m1","mapping_save","mapping_drive"]`（**不含 `mapping_mux`**）；日志 `start mapping_drive` → 运行到期 → `stop mapping_drive → mapping_save（保存 PCD）→ sim_m1`；归档 `m1_world/map2026122303`（33113 点，`info.json` 中 `tool=mapping_auto`、`duration_s=5.0`、`run_id=run-20261223-161939-0a632f`）；`failures=[]`。
- 负控（运行态 HTTP 400）：自由建图携带 `duration_s` → `{"ok": false, "error": "mapping test does not accept field(s): duration_s"}`（`negative_free_duration.json`）；固定 `sim_mapping_auto` 选 `open.world` → `{"ok": false, "error": "invalid world: 'open.world'"}`（`negative_bad_world.json`）。

### 4.3 Console UI 实测（内置 Browser，hidden 限制已披露）

- 重新加载 `http://127.0.0.1:8780/console.html`（重启 8780 agent 以加载新代码）：控制台错误/警告 0；固定任务下拉出现 `sim_mapping_auto`；自由建图说明为新手动文案；遥控状态初始「需先开始手动建图」；PCD 下拉出现新归档 `map2026122302`、`map2026122303`。
- 通过 UI 点击「开始建图（手动遥控）」→ 运行 `run-20261223-162133-21fc82`，状态 `running`，结束按钮启用，遥控状态变「手动建图可遥控」；运行日志同手动栈 `sim_m1 + mapping_save + mapping_mux`；通过 UI 点击「结束建图并保存」→ 状态 `done`，归档 `m1_world/map2026122304`（171207 点），见 `evidence/runtime/ui_manual/`（含 `ui_browser_summary.txt`）。
- 遥控 UI 接线：在「③ Gazebo 视图与遥控」对前进按钮派发 `pointerdown` 后 `#deadman` 显示「按住发送」；抬起后通过 `/api/teleop/cmd` 发送零速并显示「空闲」。**内置 Browser 页签处于 hidden（`document.hidden=true`），Chrome 对隐藏页暂停/节流 100 ms 定时器，故隐藏页内按住期间的周期非零 tick 未观测到**；连续 10 Hz 发送由 4.1 同一后端 HTTP + ROS 探针验证，可见浏览器中的按住连续发送记为未单独验证（非阻断，已披露）。页面隐藏/失焦本身会调用 `stopTeleop(true)` 发零速，符合安全预期。

## 5. 残余与边界

- 真机、ARM **NOT_RUN**；不 push；未改 ROS 源码/安装树，因此未重跑构建；复用已安装的 `console_demo_mux.launch` 与 `safe_cmd_vel_mux.py`（未改动）。
- 既有 `safe_cmd_vel_mux.py` 在 SIGINT 关闭阶段记录一条 timer 线程 `publish() to a closed topic` traceback（`result.json.logs.mapping_mux` 可见）；该节点仍正常以 rc=0 停止，属既有组件 shutdown 行为，本卡未扩大范围修改。
- Console 全量 unittest 在宿主环境因 `test_executor_ros.py` 导入 `rospy` 失败（1 error），属既有宿主无 ROS 环境限制；受影响套件与 `check_console.sh` 全通过。
- 内置 Browser 隐藏页的 teleop 连续 tick 限制如上；UI 真实可见浏览器按住驾驶未单独自动化验证；后端 HTTP/ROS mux 运动、转向、急停锁存与停止后拒绝已实测。
- 8780 常驻 agent 已重启以加载新代码；临时 8781 agent 已停止；仿真容器无残留相关进程。既有他人改动 `M navigation/platform/nav_bt/trees/navigate_with_planner.xml` 与 `?? docs/architecture/` 未触碰。

## 6. 独立 L1 复核

- Round1：`L1_独立复核报告.md` 对提交 `cefa4070` 四条验收判据全部 **PASS**；非阻断残余包括刷新/多标签 seq 回退、stop 先 reset 后置标志竞态、409 原始响应缺独立文件、固定自动建图 5 s 未见掉头点/record_bag 未实测、最小 WS 客户端边界、既有 mux 收尾 traceback。
- Round2：`L1_独立复核报告_r2.md` 对 HEAD `a16a7117`（含 round2 修复）最终 **PASS**，确认 round1 残余 #1（页面刷新/多标签序号）与 #2（stop 竞态）**CLOSE**；只读复跑 56 tests OK、mission events ALL PASS、check_console ALL PASS、discover 123 tests/1 error（`test_executor_ros` 缺 rospy 基线）、pitfall preflight ok；三组运行证据与三份 PCD 哈希逐项一致；8780 agent 已加载最新代码；专题 42 文件 ACL 完整、无代码件。
- 仍作为非阻断残余保留（详见 round2 报告第 8 节）：多标签旧页序号过期提示文案/pill 的 UX 精度；活跃检查与遥控锁之间的固有 TOCTOU（worker finally/mux 0.5 s 超时兜底）；固定自动建图 5 s 实测仅前进约 1.75 m、掉头返回与 `record_bag=true` 仍依赖既有脚本/参数测试而非本轮实跑；急停 409 原始 HTTP 响应未单独归档（有端到端测试、mux 日志与审计）；最小 WebSocket 客户端未校验 Accept/不分片/仅 ws；既有 mux 收尾 traceback。真机/ARM NOT_RUN，不 push。
